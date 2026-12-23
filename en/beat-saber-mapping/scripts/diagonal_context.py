"""Read-only v3 review of diagonal cuts and their two-sided context. No edits or playability scores."""
from __future__ import annotations

import argparse
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass
import json
import math
from pathlib import Path
import sys
from zipfile import BadZipFile

if __package__:
    from .outer_flow import ARROWS, finite, playable, check_bpm, read_chart, timeline as note_timeline
    from .flow_review import ANGLES
else:
    from outer_flow import ARROWS, finite, playable, check_bpm, read_chart, timeline as note_timeline
    from flow_review import ANGLES


DX = (0, 0, -1, 1, -1, 1, -1, 1, 0)
DY = (1, -1, 0, 0, 1, 1, -1, -1, 0)
# Deliberately separate the direction of travel from the sign of the arrow.
UP = (0, 4, 5)


class ReviewTicks(list):
    """Keep the prior study's per-onset flags, plus hazards *between* onsets."""

    def __init__(self, ticks, chart):
        super().__init__(ticks)
        beats = [t.beat for t in self]
        self.between = defaultdict(set)
        if len(beats) < 2:
            return
        for key, label in (("bombNotes", "bomb"), ("obstacles", "wall"),
                           ("sliders", "arc"), ("burstSliders", "chain")):
            for obj in chart.get(key, []):
                if not playable(obj):
                    continue
                a = finite(obj.get("b", 0))
                if key == "obstacles":
                    x, w = finite(obj.get("x", 0)), finite(obj.get("w", 0))
                    if not obj.get("customData") and (x >= 4 or x+w <= 0):
                        continue
                    b = a + finite(obj.get("d", 0))
                else:
                    b = a if key == "bombNotes" else finite(obj.get("tb", a))
                lo, hi = min(a, b), max(a, b)
                first = max(0, bisect_left(beats, lo) - 1)
                last = min(len(beats)-1, bisect_right(beats, hi))
                for j in range(first, last):
                    if label not in self[j].flags and label not in self[j+1].flags:
                        self.between[j].add("between_" + label)


def timeline(chart, bpm, *, to_ms=None):
    return ReviewTicks(note_timeline(chart, bpm, to_ms=to_ms), chart)


def family(n):
    """Only the left hand at column 1 and the right hand at column 4 are own-edge."""
    h, x, _, d = n
    if x != 1 + 3*h:
        return None
    if d in (0, 1):
        return "vertical_up" if d == 0 else "vertical_down"
    if d in (2, 3, 8):
        return "dot" if d == 8 else "horizontal"
    return ("in" if DX[d] == 1 - 2*h else "out") + ("_up" if DY[d] > 0 else "_down")


def relation(a, b, c, arrow):
    """Compare the central coordinate to its neighbours, never infer a joint angle."""
    if a == b == c:
        return "fixed"
    if (b-a)*(b-c) < 0:
        return "through"
    if arrow == 0:
        return "straight"
    return "with" if (2*b-a-c)*arrow > 0 else "against"


def route(a, b, c):
    if family(b) is None:
        return "inner" if b[1] in (2, 3) else "cross"
    if abs(a[1]-b[1]) == 3 or abs(b[1]-c[1]) == 3:
        return "traverse"
    before, after = a[1] == b[1], c[1] == b[1]
    return ("turn", "enter", "leave", "stay")[2*before+after]


def notation(n):
    return f"{'LR'[n[0]]}{n[1]:g}·{n[2]:g}{ARROWS[n[3]]}"


@dataclass
class Context:
    i: int
    note: tuple
    left: tuple
    right: tuple
    flags: tuple
    gaps: tuple
    partners: tuple
    five_flags: tuple = ()
    fixed_axis_in: bool = False

    def triple(self):
        if not self.left or not self.right:
            return None
        return self.left[-1][1], self.note, self.right[0][1]

    @property
    def comparable(self):
        return not self.flags and self.triple() is not None

    def five(self):
        if self.flags or self.five_flags or len(self.left) != 2 or len(self.right) != 2:
            return None
        return (*[n for _, n in self.left], self.note, *[n for _, n in self.right])


def continuity(ctx):
    """Collect evidence for a tilted axis using the same hand, not adjacent clock ticks."""
    if not ctx.comparable or ctx.note[3] not in (4, 5, 6, 7):
        return ()
    a, b, c = ctx.triple()
    opposite = b[3] ^ 3
    tags = []
    if a[3] == opposite:
        tags.append("axis_in")
    if c[3] == opposite:
        tags.append("axis_out")
    # Both vertical neighbours must have the opposite up/down component.
    vertical = 1 if b[3] in (4, 5) else 0
    if not a[3] == c[3] == vertical:
        return tuple(tags)
    tags.append("between_vertical")
    five = ctx.five()
    if five is None:
        tags.append("five_manual")
        return tuple(tags)
    first, last = five[0][3], five[-1][3]
    if b[3] in (first, last):
        tags.append("diagonal_echo")
    if first == last == 1 - vertical:
        tags.append("isolated_five")
        if len({n[1] for n in five}) == 1:
            tags.append("isolated_column")
            if len({n[2] for n in five}) == 1:
                tags.append("isolated_cell")
    return tuple(tags)


def contexts(ticks, *, min_ms=125, max_ms=700, pair_ms=250):
    """Use complete same-hand history. Never bridge a manual row or a rest."""
    if not 0 <= finite(min_ms) <= finite(max_ms) or finite(pair_ms) < 0:
        raise ValueError("Check same-hand and companion time windows")
    hands = [[], []]
    between = getattr(ticks, "between", {})
    for i, t in enumerate(ticks):
        for h in sorted({v[0] for v in t.blocks}):
            blocks = [v for v in t.blocks if v[0] == h]
            hands[h].append((i, blocks[0] if len(blocks) == 1 else None))

    for h, stream in enumerate(hands):
        for j, (i, n) in enumerate(stream):
            if n is None:
                continue  # Count this compound stroke only as a manual timestamp.
            b = ticks[i]
            left = tuple(stream[max(0, j-2):j])
            right = tuple(stream[j+1:j+3])
            p = left[-1][0] if left else i
            q = right[0][0] if right else i
            gaps = (round(b.ms - ticks[p].ms, 5) if left else None,
                    round(ticks[q].ms - b.ms, 5) if right else None)
            flags = set(b.flags)
            if None in gaps:
                flags.add("boundary")
            if any(v is not None and v < min_ms for v in gaps):
                flags.add("short")
            if any(v is not None and v > max_ms for v in gaps):
                flags.add("rest")
            for k in range(p, q+1):
                flags.update(ticks[k].flags)
                if k < q:
                    flags.update(between.get(k, ()))
            if (left and left[-1][1] is None) or (right and right[0][1] is None):
                flags.add("stack")
            # Inspect both sides of an alternating stream. Do not bind it to a
            # disjoint pair whose identity could change with the excerpt start.
            partners = []
            for direction in (-1, 1):
                k = i if direction == -1 else i+1
                while 0 <= k < len(ticks) and round(abs(ticks[k].ms-b.ms), 5) <= pair_ms:
                    z = ticks[k]
                    found = [v for v in z.blocks if v[0] != h]
                    if found:
                        partners.append((round(z.ms-b.ms, 3), found[0] if z.placed else None))
                        break
                    k += direction
                if partners and partners[0][0] == 0:
                    break
            extra = set()
            for side in (left, right):
                if len(side) != 2:
                    extra.add("boundary")
                    continue
                u, v = side[0][0], side[1][0]
                time = round(ticks[v].ms - ticks[u].ms, 5)
                if time < min_ms:
                    extra.add("short")
                if time > max_ms:
                    extra.add("rest")
                for k in range(u, v+1):
                    extra.update(ticks[k].flags)
                    if k < v:
                        extra.update(between.get(k, ()))
            # A valid alternating arrow axis can still be gratuitous on one cell.
            # This pair check is local even if a rest follows the second cut.
            prior = left[-1][1] if left else None
            fixed_axis = bool(
                prior and 4 <= n[3] <= 7 and n[1:3] == prior[1:3] and prior[3] == n[3] ^ 3
                and min_ms <= gaps[0] <= max_ms
                and not any(ticks[k].flags for k in range(p, i+1))
                and not any(between.get(k) for k in range(p, i)))
            yield Context(i, n, left, right, tuple(sorted(flags)), gaps, tuple(partners),
                          tuple(sorted(extra)), fixed_axis)


def geometry(a, b, c, gaps):
    """A planar drawing with two different stroke extents, not a saber collision model."""
    def point(n, distance):
        x, y, d = n[1:]
        norm = math.hypot(DX[d], DY[d])
        return x + distance*DX[d]/norm, y + distance*DY[d]/norm

    def angle(x, y):
        return abs((ANGLES[x[3]] - ANGLES[y[3]]) % 360 - 180)

    result = {"turn": [angle(a, b), angle(b, c)]}
    for r in (.5, 1.0):
        legs = [math.dist(point(l, r), point(k, -r)) for l, k in ((a, b), (b, c))]
        result[f"gap_{r:g}"] = [round(v, 3) for v in legs]
    result["ms"] = list(gaps)
    return result


def alternatives(ctx):
    """Show the two joins for a small controlled comparison. Never rank automatically."""
    if not ctx.comparable or ctx.note[3] not in (4, 5, 6, 7):
        return None
    a, b, c = ctx.triple()
    d = b[3]
    candidates = [b, (*b[:3], 0 if d < 6 else 1), (*b[:3], d ^ 1)]
    if family(b):
        # Do not introduce a face-level central note just to shorten a gap.
        candidates.append((b[0], 2 + b[0], 1, 0 if d < 6 else 1))
    return [{"cut": notation(n), **geometry(a, n, c, ctx.gaps)} for n in candidates]


def describe(ticks, ctx):
    t = ticks[ctx.i]
    a = ctx.left[0][0] if ctx.left else ctx.i
    b = ctx.right[-1][0] if ctx.right else ctx.i
    result = dict(beat=t.beat, seconds=round(t.ms / 1000, 5), cut=notation(ctx.note),
                  fixed_axis_in=ctx.fixed_axis_in,
                  route=None, gaps_ms=list(ctx.gaps), flags=list(ctx.flags),
                  companion=[[ms, notation(v) if v else "manual"] for ms, v in ctx.partners],
                  path=[[k.beat, k.label(), list(k.flags)] for k in ticks[a:b+1]])
    if ctx.comparable:
        p, n, q = ctx.triple()
        result.update(route=route(p, n, q), x=relation(p[1], n[1], q[1], DX[n[3]]),
                      y=relation(p[2], n[2], q[2], DY[n[3]]))
        if 4 <= n[3] <= 7:
            result["continuity"] = list(continuity(ctx))
            result["outer_pair_flags"] = list(ctx.five_flags)
            result["compare"] = alternatives(ctx)
    return result


def signature(ticks, ctx):
    return tuple((ticks[i].beat, n) for i, n in
                 (*ctx.left[-1:], (ctx.i, ctx.note), *ctx.right[:1]))


def vertical_runs(ticks, start=-math.inf, end=math.inf, *, min_ms=125, max_ms=700, pair_ms=250):
    """Scan overlapping alternating runs on each hand. Anchor a run on its first cut."""
    between = getattr(ticks, "between", {})
    for h in (0, 1):
        seq = []
        for i, tick in enumerate(ticks):
            notes = [v for v in tick.blocks if v[0] == h]
            if not notes:
                continue
            if len(notes) != 1 or not tick.placed or not DY[notes[0][3]]:
                seq.clear()
                continue
            n = notes[0]
            if seq and DY[n[3]] == DY[seq[-1][1][3]]:
                seq.clear()
            seq = seq[-5:] + [(i, n)]
            for length in (4, 6):
                if len(seq) < length:
                    continue
                window = seq[-length:]
                j = window[0][0]
                if not start <= ticks[j].beat < end:
                    continue
                flags = set()
                for k in range(j, i+1):
                    flags.update(ticks[k].flags)
                    if k < i:
                        flags.update(between.get(k, ()))
                gaps = [round(ticks[v].ms-ticks[u].ms, 5)
                        for (u,_), (v,_) in zip(window, window[1:])]
                if min(gaps) < min_ms:
                    flags.add("short")
                if max(gaps) > max_ms:
                    flags.add("rest")
                slants = [m[3]>=4 for k,m in window]
                kind = ("vertical" if not any(slants) else "diagonal_ends"
                        if slants[0] and slants[-1] and not any(slants[1:-1]) else "other")
                span = ("cell" if len({m[1:3] for k,m in window})==1 else "column"
                        if len({m[1] for k,m in window})==1 else "move")
                yield window, span, kind, gaps, sorted(flags)


def run_counts(ticks, start=-math.inf, end=math.inf, **windows):
    stats = defaultdict(Counter)
    for row, span, kind, _, flags in vertical_runs(ticks, start, end, **windows):
        group = stats[f"{len(row)}_{span}"]
        if flags:
            group["manual"] += 1
            if kind == "diagonal_ends":
                group["manual_ends"] += 1
        else:
            group["clear"] += 1
            group[kind] += 1
    return {k:dict(v) for k,v in sorted(stats.items())}


def streams(ticks, stream_ms=250):
    """Maximal per-hand runs with alternating up/down, including movement between lanes.

    Never cut a run at a barline, a double, or a column change. Ambiguous placements
    and interval hazards break continuity. Keep the actual gaps for rhythm checks.
    """
    if finite(stream_ms) <= 0:
        raise ValueError("Expected a positive stream interval")
    between = getattr(ticks, "between", {})
    for h in (0, 1):
        chain = []
        for i, tick in enumerate(ticks):
            if tick.flags:
                if len(chain) >= 4:
                    yield chain
                chain = []
                continue
            n = next((v for v in tick.blocks if v[0] == h), None)
            if n is None:
                continue
            if chain:
                j, last = chain[-1]
                if (round(tick.ms - ticks[j].ms, 5) > stream_ms or
                        DY[n[3]] != -DY[last[3]] or not DY[n[3]] or
                        any(between.get(k) for k in range(j, i))):
                    if len(chain) >= 4:
                        yield chain
                    chain = []
            if DY[n[3]]:
                chain.append((i,n))
        if len(chain) >= 4:
            yield chain


def stroke_axis(n):
    return ("vertical", "vertical", None, None, "↖↘", "↗↙", "↗↙", "↖↘", None)[n[3]]


def stream_changes(row):
    """Describe every axis boundary, including a single cut at the tail."""
    length=1
    for pos in range(1,len(row)):
        a,b=row[pos-1][1],row[pos][1]
        if stroke_axis(a)==stroke_axis(b):
            length+=1
            continue
        where="cell" if a[1:3]==b[1:3] else "row" if a[1]==b[1] else "lane"
        yield pos,length,where
        length=1


def stream_review(ticks, start, end, stream_ms, samples, cases, locations, examples):
    counts=Counter()
    for row in sorted(streams(ticks, stream_ms),key=lambda v:v[0][0]):
        if ticks[row[-1][0]].beat < start or ticks[row[0][0]].beat >= end:
            continue
        counts["runs_touching_window"]+=1
        switches=list(stream_changes(row))
        counts["steady_runs"]+=int(not switches)
        for pos, length, where in switches:
            i, n=row[pos]
            if not start<=ticks[i].beat<end:
                continue
            counts["changes"]+=1
            a=row[pos-1][1]
            tags=["stream_change_"+where]
            if length>=2 and a[3]<=1 and n[3]>=4:
                tags.append("stream_vertical_break")
                if where=="cell":
                    tags.append("stream_vertical_break_cell")
                    if row[pos-2][1][1:3]==n[1:3]:
                        tags.append("stream_fixed_vertical_break")
            if length>=2 and pos==len(row)-1:
                tags.append("stream_last_change")
            if pos<len(row)-1 and stroke_axis(a)==stroke_axis(row[pos+1][1]):
                tags.append("stream_single_change")
            for tag in tags:
                cases[tag]+=1
                locations[tag].append([ticks[i].beat,"LR"[n[0]]])
                if not examples:
                    continue
                lo,hi=max(0,pos-4),min(len(row),pos+5)
                samples[tag].append(dict(
                    beat=ticks[i].beat, seconds=round(ticks[i].ms/1000,5), cut=notation(n),
                    start_beat=ticks[row[0][0]].beat, last_beat=ticks[row[-1][0]].beat,
                    ordinal=pos+1, count=len(row), previous_axis=stroke_axis(a),
                    axis=stroke_axis(n), previous_count=length, position_change=where,
                    same_hand=[[ticks[k].beat,notation(v)] for k,v in row[lo:hi]],
                    gaps_ms=[round(ticks[k].ms-ticks[j].ms,3)
                             for (j,_),(k,_) in zip(row[lo:hi],row[lo+1:hi])],
                    path=[[t.beat,t.label()] for t in ticks[row[lo][0]:row[hi-1][0]+1]]))
    return dict(max_same_hand_ms=stream_ms,**counts)


def review(ticks, start=-math.inf, end=math.inf, *, previous=None, examples=2, stream_ms=250, **windows):
    if not start < end or examples < 0:
        raise ValueError("Expected start < end and a nonnegative example count")
    prior = {}
    if previous is not None:
        prior = {(previous[c.i].beat, c.note[0]): c for c in contexts(previous, **windows)}
    totals, family_by_hand, plain, routes, cases, tick_flags = (Counter() for _ in range(6))
    holds = {"home": Counter(), "edge": Counter()}
    samples = defaultdict(list)
    locations = defaultdict(list)
    order = sorted(contexts(ticks, **windows), key=lambda n: (n.i, n.note[0]))
    for t in ticks:
        if start <= t.beat < end:
            totals["objects"] += len(t.blocks)
            tick_flags.update(t.flags)
            if not t.placed:
                totals["unplaced"] += len(t.blocks)

    for ctx in order:
        t = ticks[ctx.i]
        if not start <= t.beat < end or not t.placed:
            continue
        n = ctx.note
        kind = family(n)
        diag = 4 <= n[3] <= 7
        if kind:
            family_by_hand["LR"[n[0]]+"_"+kind] += 1
            if not t.flags:
                plain[kind] += 1
        if diag:
            totals["diagonal"] += 1
        if not t.flags:
            totals["clear_notes"] += 1
            totals["clear_diagonals"] += int(diag)

        def flag(tag, old=None):
            cases[tag] += 1
            locations[tag].append([t.beat, "LR"[n[0]]])
            if examples and len(samples[tag]) < examples:
                result = describe(ticks, ctx)
                if old:
                    result["before"] = describe(previous, old)
                samples[tag].append(result)

        if ctx.fixed_axis_in:
            flag("fixed_axis_in")
        if ctx.comparable:
            a, b, c = ctx.triple()
            if a[1] == b[1] == c[1] and (kind or b[1] == 2+b[0]):
                counts = holds["edge" if kind else "home"]
                counts["total"] += 1
                counts["diagonal"] += int(diag)
                if not kind and diag:
                    flag("held_home_diagonal")
        if kind == "in_up":
            tag = route(*ctx.triple()) if ctx.comparable else "manual"
            flag("in_up_"+tag)
        if diag and ctx.comparable:
            a, b, c = ctx.triple()
            for tag in continuity(ctx):
                flag(tag)
            r = route(a, b, c)
            h = relation(a[1], b[1], c[1], DX[b[3]])
            routes[f"{r}/{kind or 'other'}/{h}"] += 1
            if h == "against" and not kind:
                flag("other_against")
            if kind and h == "with" and r == "turn":
                flag("out_and_back")
            if r == "stay":
                flag("held_edge_diagonal")
        if not diag and kind == "vertical_up" and ctx.comparable and route(*ctx.triple()) == "stay":
            flag("held_edge_vertical")

        old = prior.get((t.beat, n[0]))
        if diag and old and old.note[3] == n[3] and previous[old.i].placed:
            if old.note[1:3] != n[1:3]:
                flag("moved_same_diagonal", old)
            elif signature(ticks, ctx) != signature(previous, old):
                flag("changed_neighbors_same_diagonal", old)
            if old.partners != ctx.partners:
                flag("changed_companion_same_diagonal", old)
    runs = run_counts(ticks, start, end, **windows)
    for row, span, kind, gaps, flags in sorted(vertical_runs(ticks, start, end, **windows),
                                              key=lambda e:e[0][0][0]):
        if kind != "diagonal_ends":
            continue
        tag = f"ends_{len(row)}_{span}" + ("_manual" if flags else "")
        i, n = row[0]
        cases[tag] += 1
        locations[tag].append([ticks[i].beat, "LR"[n[0]]])
        if examples and len(samples[tag]) < examples:
            samples[tag].append(dict(
                beat=ticks[i].beat, seconds=round(ticks[i].ms/1000,5), gaps_ms=gaps, flags=flags,
                cuts=[[ticks[k].beat, notation(o)] for k,o in row],
                path=[[u.beat,u.label(),list(u.flags)] for u in ticks[i:row[-1][0]+1]]))
    fast = stream_review(ticks, start, end, stream_ms, samples, cases, locations, examples)
    for rows in locations.values():
        rows.sort()
    for tag, rows in samples.items():
        if tag.startswith("stream_"):
            rows.sort(key=lambda d:d["beat"])
            del rows[examples:]
    return dict(scope="v3 · counts overlap · unplaced groups excluded from direction counts",
                streams=fast,
                runs=runs,
                interval_flags=dict(Counter(f for v in getattr(ticks, "between", {}).values() for f in v)),
                totals=dict(totals), tick_flags=dict(tick_flags), by_hand=dict(sorted(family_by_hand.items())),
                clear_ticks=dict(plain), clean_diagonal_triples=dict(sorted(routes.items())),
                same_column={k:dict(v) for k,v in holds.items()},
                cases=dict(cases), locations=dict(locations), samples=dict(samples))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--member", help="ZIP member")
    parser.add_argument("--bpm", type=float, required=True)
    parser.add_argument("--start", type=float, default=-math.inf)
    parser.add_argument("--end", type=float, default=math.inf)
    parser.add_argument("--min-ms", type=float, default=125)
    parser.add_argument("--max-ms", type=float, default=700)
    parser.add_argument("--pair-ms", type=float, default=250)
    parser.add_argument("--stream-ms", type=float, default=250,
                        help="Same-hand observation window for rapid alternating runs")
    parser.add_argument("--examples", type=int, default=2)
    parser.add_argument("--before", type=Path, help="Optional preceding version on the same beat grid")
    parser.add_argument("--before-member")
    args = parser.parse_args()
    try:
        data = read_chart(args.path, args.member)
        check_bpm(args.path, args.member, args.bpm)
        ticks = timeline(data, args.bpm)
        previous = None
        if args.before:
            prior_member = args.before_member
            if args.before.suffix.lower() == ".zip" and not prior_member:
                prior_member = args.member
            old = read_chart(args.before, prior_member)
            check_bpm(args.before, prior_member, args.bpm)
            if old.get("bpmEvents", []) != data.get("bpmEvents", []):
                raise ValueError("A before/after comparison needs the same BPM map")
            previous = timeline(old, args.bpm)
        result = review(ticks, args.start, args.end, min_ms=args.min_ms, max_ms=args.max_ms,
                        pair_ms=args.pair_ms, previous=previous, examples=args.examples, stream_ms=args.stream_ms)
        print(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2))
    except (ValueError, KeyError, TypeError, OSError, OverflowError, AttributeError, BadZipFile) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    main()
