"""Read-only v3 inspection of lateral phrasing. No implied torso pose or automatic edits."""

from __future__ import annotations
import argparse
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import groupby
import json
import math
import sys
from pathlib import Path
from zipfile import BadZipFile

if __package__:
    from .bar_review import ARROWS, read_chart, check_bpm
    from .flow_review import decode, finite
    from .tech_phrase import clock
else:
    from bar_review import ARROWS, read_chart, check_bpm
    from flow_review import decode, finite
    from tech_phrase import clock


def playable(obj):
    if not isinstance(obj, dict) or not isinstance(obj.get("customData", {}), dict):
        raise ValueError("Notes, obstacles and customData must be objects.")
    cd = obj.get("customData") or {}
    return not any(cd.get(k) for k in ("fake", "_fake", "uninteractable", "_uninteractable")) and all(
        cd.get(k) is not False for k in ("interactable", "_interactable")
    )


@dataclass(frozen=True)
class Tick:
    beat: float
    ms: float
    # Each block is (hand, column 1..4, row 1..3, arrow id), including manual groups.
    blocks: tuple
    flags: tuple

    @property
    def placed(self):
        return not {"stack", "overlap", "transform", "off_grid", "rotation"}.intersection(self.flags)

    @property
    def both(self):
        return len(self.blocks) == 2 and self.blocks[0][0] != self.blocks[1][0]

    @property
    def outer(self):
        return tuple(sorted({x for _, x, _, _ in self.blocks if x in (1, 4)}))

    @property
    def shape(self):
        if not self.placed:
            return "manual"
        if self.both and self.outer == (1, 4):
            return "wide" if self.blocks[0][1] == 1 else "crossed"
        return {(): "inner", (1,): "left", (4,): "right"}[self.outer]

    def label(self):
        return " ".join(f"{'LR'[c]}{x:g}·{y:g}{ARROWS[d]}" for c, x, y, d in self.blocks)


def timeline(chart, bpm, *, to_ms=None):
    """Group equal beats without inventing a stroke from a stack. Preserve all context."""
    if not isinstance(chart, dict) or not str(chart.get("version", "")).startswith("3."):
        raise ValueError("Only v3 charts are supported.")
    ms = to_ms if to_ms else clock(bpm, chart.get("bpmEvents", []))
    groups = defaultdict(list)
    tags = defaultdict(set)
    for obj in chart["colorNotes"]:
        if not playable(obj):
            continue
        n = decode(obj)
        b = n.beat
        groups[b].append((n.hand, n.x + 1, n.y + 1, n.direction))
        if (
            n.custom
            or n.transform
            or any(
                k in obj.get("customData", {})
                for k in (
                    "rotation",
                    "position",
                    "definitePosition",
                    "_position",
                    "_animation",
                    "_track",
                    "_rotation",
                    "_localRotation",
                    "_worldRotation",
                    "_scale",
                    "_flip",
                )
            )
        ):
            tags[b].add("transform")
        if not n.on_grid():
            tags[b].add("off_grid")
        if n.offset:
            tags[b].add("offset")
        if n.direction == 8:
            tags[b].add("dot")
    beats = sorted(groups)
    times = [finite(ms(b)) for b in beats]
    if any(a >= b for a, b in zip(times, times[1:])):
        raise ValueError("Timestamps must increase.")

    def mark(start, end, name):
        for i in range(bisect_left(times, start), bisect_right(times, end)):
            tags[beats[i]].add(name)

    for key, name in (("sliders", "arc"), ("burstSliders", "chain")):
        for obj in chart.get(key, []):
            if playable(obj):
                a, b = finite(obj.get("b", 0)), finite(obj.get("tb", 0))
                mark(ms(min(a, b)), ms(max(a, b)), name)
    for obj in chart.get("obstacles", []):
        if not playable(obj):
            continue
        a = finite(obj.get("b", 0))
        b = a + finite(obj.get("d", 0))
        x, width = finite(obj.get("x", 0)), finite(obj.get("w", 0))
        if obj.get("customData") or (x < 3 and x + width > 1):
            mark(ms(min(a, b)) - 300, ms(max(a, b)) + 300, "wall")
    for obj in chart.get("bombNotes", []):
        if playable(obj):
            t = ms(finite(obj.get("b", 0)))
            mark(t - 150, t + 150, "bomb")
    if chart.get("rotationEvents"):
        for b in beats:
            tags[b].add("rotation")
    last = {}
    for b, t in zip(beats, times):
        hands = [c for c, *_ in groups[b]]
        if len(set(hands)) != len(hands):
            tags[b].add("stack")
        elif len({(x, y) for _, x, y, _ in groups[b]}) < len(set(hands)):
            tags[b].add("overlap")
        for hand in set(hands):
            if hand in last and round(t - last[hand][1], 6) < 100:
                tags[b].add("rapid")
                tags[last[hand][0]].add("rapid")
            last[hand] = (b, t)
    return [Tick(b, t, tuple(sorted(groups[b])), tuple(sorted(tags[b]))) for b, t in zip(beats, times)]


def pairs(ticks, gap_ms=250):
    """Pair disjoint, adjacent opposite-hand singles and simultaneous doubles separately."""
    if finite(gap_ms) < 0:
        raise ValueError("The pairing interval must be nonnegative.")
    i = 0
    while i < len(ticks):
        a = ticks[i]
        if a.placed and a.both:
            yield i, i
        elif a.placed and i + 1 < len(ticks):
            b = ticks[i + 1]
            if (
                b.placed
                and not b.both
                and a.blocks[0][0] != b.blocks[0][0]
                and round(b.ms - a.ms, 6) <= gap_ms
            ):
                yield i, i + 1
                i += 1
        i += 1


def trips(ticks):
    """Three consecutive placements of one hand. A missing or stacked target breaks its path."""
    history = [[], []]
    for i, t in enumerate(ticks):
        for hand in sorted({n[0] for n in t.blocks}):
            if not t.placed:
                history[hand].clear()
                continue
            seq = history[hand]
            seq.append((i, next(n for n in t.blocks if n[0] == hand)))
            if len(seq) == 3:
                yield hand, tuple(seq)
                seq.pop(0)


def routes(ticks, start=-math.inf, end=math.inf, pair_ms=250, limit=3):
    """Outer attacks and their own entry/exit. Never estimate torso angle from arrows."""
    joins = Counter()
    clear = Counter()
    marked = Counter()
    positions = []
    near = Counter()
    near_plain = Counter()
    last_side = None
    via_center = False
    responses = []
    groups = []
    transitions = Counter()
    same_side = []
    samples = defaultdict(list)
    for i, j in pairs(ticks, pair_ms):
        if not start <= ticks[j].beat < end:
            continue
        notes = sorted(ticks[i].blocks if i == j else ticks[i].blocks + ticks[j].blocks)
        code = "".join(str(int(n[1])) for n in notes)
        joins[code] += 1
        flags = sorted(set(ticks[i].flags + ticks[j].flags))
        if flags:
            marked[code] += 1
        usable = not set(flags).intersection(("wall", "bomb", "chain", "rapid"))
        if usable:
            clear[code] += 1
        if code in ("12", "34"):
            positions.append([ticks[i].beat, ticks[j].beat, code, flags])
            near[code] += 1
            if usable:
                near_plain[code] += 1
                # Preserve first as well as last onset. The interval between the closest
                # two pairs can be much shorter than the interval between phrase entries.
                if (
                    last_side is None
                    or via_center
                    or code != last_side[1]
                    or ticks[i].beat - ticks[last_side[0]].beat > 16
                ):
                    groups.append({"pair": code, "first": ticks[i].beat, "count": 0})
                groups[-1]["count"] += 1
                groups[-1].update(last=ticks[i].beat, through=ticks[j].beat)
                if last_side is not None:
                    q, prev, prior, prior_flags = last_side
                    gap = ticks[i].beat - ticks[q].beat
                    if prev != code:
                        responses.append(
                            [
                                ticks[q].beat,
                                ticks[i].beat,
                                via_center,
                                round(ticks[i].ms - ticks[q].ms, 2),
                            ]
                        )
                    if 1 <= gap <= 16:
                        kind = "response" if prev != code else "repeat"
                        transitions[kind] += 1
                        if via_center:
                            transitions[kind + "_via_23"] += 1
                        if kind == "repeat":
                            same_side.append([ticks[q].beat, ticks[i].beat, code, via_center])
                        # A geometric mirror can still fail after considering timing and parity.
                        mirrored = tuple(
                            (5 - x, y, (0, 1, 3, 2, 5, 4, 7, 6, 8)[d]) for h, x, y, d in reversed(prior)
                        )
                        match = None
                        if kind == "response" and not (flags or prior_flags):
                            match = mirrored == tuple(n[1:] for n in notes)
                            transitions["direction_checked"] += 1
                            transitions["exact_mirror"] += int(match)
                        if len(samples[kind]) < limit:
                            samples[kind].append(
                                {
                                    "beats": [ticks[q].beat, ticks[i].beat],
                                    "pair": [prev, code],
                                    "via_23": via_center,
                                    "mirrored_positions_and_arrows": match,
                                    "gap_ms": round(ticks[i].ms - ticks[q].ms, 2),
                                }
                            )
                last_side = (i, code, notes, flags)
                via_center = False
        elif code == "23" and usable:
            via_center = True
    routes = defaultdict(Counter)
    examples = defaultdict(list)
    for h, ((i, a), (j, b), (k, c)) in trips(ticks):
        if not start <= ticks[j].beat < end or b[1] != (1 if h == 0 else 4):
            continue
        if (5 - b[1]) in (a[1], c[1]):
            name = "full_traverse"
        else:
            name = ("hold" if a[1] == b[1] else "from_inner") + ("_stay" if c[1] == b[1] else "_return")
        dt = [round(ticks[y].ms - ticks[x].ms, 6) for x, y in ((i, j), (j, k))]
        flags = sorted({f for x in (i, j, k) for f in ticks[x].flags})
        if min(dt) < 125 or max(dt) > 700:
            flags.append("timing")
        if any(not t.placed or "wall" in t.flags for t in ticks[i + 1 : k]):
            flags.append("context")
        radial = (0, 0, -1, 1, -1, 1, -1, 1, 0)[b[3]] * (2 * h - 1)
        sense = (
            "manual" if flags else ("outward" if radial > 0 else "inward" if radial < 0 else "vertical")
        )
        routes[name][sense] += 1
        if len(examples[name, sense]) < limit:
            examples[name, sense].append(
                {
                    "b": ticks[j].beat,
                    "hand": "LR"[h],
                    "steps": [ticks[q].label() for q in (i, j, k)],
                    "gaps_ms": dt,
                    "flags": flags,
                }
            )
    return {
        "pair_ms": pair_ms,
        "pairs": dict(joins),
        "clear_pairs": dict(clear),
        "flagged_pairs": dict(marked),
        "lateral_pairs": dict(near),
        "lateral_clear": dict(near_plain),
        "side_changes": responses,
        "side_groups": groups,
        "side_repeats": same_side,
        "transitions_1_16": dict(transitions),
        "transition_examples": dict(samples),
        "side_pairs": positions,
        "routes": {k: dict(v) for k, v in routes.items()},
        "route_examples": {f"{k}/{s}": v for (k, s), v in examples.items() if v},
    }


def window_kind(window, max_gap_ms=350):
    """Compare equal numbers of distinct attack times. Wide simultaneous cuts are separate."""
    if any(round(b.ms - a.ms, 6) > max_gap_ms for a, b in zip(window, window[1:])):
        return "break"
    if any(not t.placed for t in window):
        return "manual"
    shapes = Counter(t.shape for t in window)
    if shapes["crossed"]:
        return "crossed"
    if shapes["wide"]:
        return "wide_repeat" if shapes["wide"] >= 2 else "wide_once"
    if len({block[0] for t in window for block in t.blocks}) < 2:
        return "one_hand"
    l, r = shapes["left"], shapes["right"]
    if min(l, r) >= 2:
        return "both_edges"
    if l and r:
        return "switch"
    if max(l, r) >= 2:
        return "left_hold" if l else "right_hold"
    return "one_edge" if l + r else "center"


def runs(ticks, size=6, max_gap_ms=350):
    """Merge overlapping windows of a kind, keeping the first/last tick of their union."""
    if type(size) is not int or not 4 <= size <= 32 or finite(max_gap_ms) <= 0:
        raise ValueError("Use a window of 4 to 32 attacks and a positive interval.")
    labels = ((window_kind(ticks[i : i + size], max_gap_ms), i) for i in range(len(ticks) - size + 1))
    for kind, seq in groupby(labels, key=lambda row: row[0]):
        _, a = next(seq)
        b = a
        for _, b in seq:
            pass
        yield kind, a, b + size - 1


def context(ticks, i, j, neighbors=2):
    """Bound sparse excerpts. Check a missing hand on the full timeline."""
    a, b = i, j
    for inc in (-1, 1):
        k = i if inc < 0 else j
        counts = [0, 0]
        while (
            min(counts) < neighbors
            and 0 <= k + inc < len(ticks)
            and abs(k + inc - (i if inc < 0 else j)) <= 12
        ):
            k += inc
            for h in {n[0] for n in ticks[k].blocks}:
                counts[h] += 1
        if inc < 0:
            a = k
        else:
            b = k
    return a, b


def review(ticks, start=-math.inf, end=math.inf, size=6, max_gap_ms=350, limit=3, pair_ms=250):
    """Review whole phrases. Count windows by final beat, including incoming context."""
    if not start < end or limit < 0:
        raise ValueError("Check the start and end beats and the number of examples.")
    beats = [t.beat for t in ticks]
    first, stop = bisect_left(beats, start), bisect_left(beats, end)
    counts = Counter(t.shape for t in ticks[first:stop])
    columns = {label: [0, 0, 0, 0] for label in "LR"}
    for t in ticks[first:stop]:
        if t.placed:
            for hand, x, _, _ in t.blocks:
                columns["LR"[hand]][int(x) - 1] += 1
    flags = Counter(tag for t in ticks[first:stop] for tag in t.flags)
    windows, spans = Counter(), defaultdict(list)
    clear_windows = Counter()
    edge_only = []
    for kind, i, j in runs(ticks, size, max_gap_ms):
        a, b = max(first, i + size - 1), min(stop - 1, j)
        if b < a:
            continue
        windows[kind] += b - a + 1
        if kind not in ("break", "manual", "crossed", "one_hand"):
            for idx in range(a, b + 1):
                seq = ticks[idx - size + 1 : idx + 1]
                if any(set(t.flags).intersection(("wall", "bomb", "chain", "rapid")) for t in seq):
                    continue
                clear_windows[kind] += 1
                if kind == "both_edges" and all(x in (1, 4) for t in seq for _, x, _, _ in t.blocks):
                    edge_only.append([seq[0].beat, seq[-1].beat])
        if kind not in ("break", "center", "one_edge"):
            spans[kind].append((a - size + 1, b))
    samples = {}
    for kind, ranges in spans.items():
        examples = []
        for i, j in sorted(ranges, key=lambda x: (x[0] - x[1], x[0]))[:limit]:
            # Excerpt at first window. Do not print an entire long pattern by default.
            a, b = context(ticks, i, i + size - 1)
            rows = [
                {
                    "b": t.beat,
                    "ms": round(t.ms - ticks[i].ms, 2),
                    "notes": t.label(),
                    "flags": list(t.flags),
                }
                for t in ticks[a : b + 1]
            ]
            examples.append(
                {
                    "from": ticks[i].beat,
                    "through": ticks[j].beat,
                    "excerpt_through": ticks[i + size - 1].beat,
                    "path": rows,
                }
            )
        samples[kind] = examples
    out = {
        "ticks": stop - first,
        "shapes": dict(counts),
        "hand_columns": columns,
        "manual_flags": dict(flags),
        **routes(ticks, start, end, pair_ms, limit),
        "window": size,
        "max_gap_ms": max_gap_ms,
        "windows": dict(windows),
        "spans": {k: [[ticks[i].beat, ticks[j].beat] for i, j in v] for k, v in spans.items()},
        "clear_windows": dict(clear_windows),
        "edge_only": edge_only,
        "examples": samples,
    }
    if 0 < stop - first <= 64:
        a, b = context(ticks, first, stop - 1)
        out["excerpt"] = [
            {
                "b": t.beat,
                "ms": round(t.ms - ticks[first].ms, 2),
                "part": "before" if q < first else "after" if q >= stop else "inside",
                "notes": t.label(),
                "flags": list(t.flags),
            }
            for q, t in enumerate(ticks[a : b + 1], a)
        ]
    return out


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--member", help="Name of a v3 difficulty in the ZIP")
    parser.add_argument("--bpm", type=float, required=True)
    parser.add_argument("--start", type=float, default=-math.inf)
    parser.add_argument("--end", type=float, default=math.inf)
    parser.add_argument("--window", type=int, default=6, help="Consecutive attack times in the window")
    parser.add_argument("--gap-ms", type=float, default=350, help="Maximum gap within a run in ms")
    parser.add_argument("--pair-ms", type=float, default=250, help="Pair neighboring single-hand attacks within this interval in ms")
    parser.add_argument("--examples", type=int, default=3)
    args = parser.parse_args()
    try:
        check_bpm(args.path, args.member, args.bpm)
        ticks = timeline(read_chart(args.path, args.member), args.bpm)
        report = review(
            ticks, args.start, args.end, args.window, args.gap_ms, args.examples, args.pair_ms
        )
        print(json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2))
    except (OSError, KeyError, ValueError, TypeError, OverflowError, AttributeError, BadZipFile) as exc:
        parser.error(str(exc))
