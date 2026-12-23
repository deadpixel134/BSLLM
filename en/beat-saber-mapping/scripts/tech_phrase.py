"""Compare the same v3 rhythm across two-sided Tech contexts. No chart writes or scoring."""
import argparse
import json
import math
import sys
from bisect import bisect_left, bisect_right
from collections import defaultdict
from pathlib import Path
from zipfile import BadZipFile

if __package__:
    from .bar_review import ARROWS, read_chart, check_bpm
    from .flow_review import cut_vector, decode, finite, pair_path
else:
    from bar_review import ARROWS, read_chart, check_bpm
    from flow_review import cut_vector, decode, finite, pair_path


def clock(bpm, events):
    """Integrate tempo on both sides of each transition. Only differences are used."""
    changes = {}
    for e in events:
        changes[finite(e.get("b", 0))] = finite(e["m"])
    if min([finite(bpm), *changes.values()]) <= 0:
        raise ValueError("BPM must be positive.")
    edges = sorted(changes)
    rates = [60000 / bpm] + [60000 / changes[b] for b in edges]
    offsets = [0.]
    for j, b in enumerate(edges):
        offsets.append(offsets[-1] + b * (rates[j] - rates[j + 1]))

    def ms(b):
        i = bisect_right(edges, b)
        return offsets[i] + b * rates[i]
    return ms


def manual_reasons(notes, linked):
    """Break the model at an ambiguous group, without dropping its position."""
    reasons = {"multi_block"} if len(notes) != 1 else set()
    for n in notes:
        if n.direction == 8:
            reasons.add("dot")
        if n.offset:
            reasons.add("offset")
        if not n.on_grid() or n.custom:
            reasons.add("coordinates")
        if n.transform:
            reasons.add("transform")
        reasons.update(linked.get((n.hand, n.beat), ()))
    return sorted(reasons)


def simple(notes, linked):
    return not manual_reasons(notes, linked)


def variant(groups, spec, start, end, linked, locks):
    result = groups.copy()
    changed = set()
    if not spec.split():
        raise ValueError("Empty option.")
    for item in spec.split():
        parts = item.split(":")
        if len(parts) not in (3, 5) or parts[0] not in ("L", "R"):
            raise ValueError("Use L:beat:direction or R:beat:direction:x:y.")
        hand, beat = "LR".index(parts[0]), finite(float(parts[1]))
        key = hand, beat
        notes = groups.get(key)
        if (not start <= beat < end or key in locks or key in changed or
                not notes or not simple(notes, linked)):
            raise ValueError(f"{item} is missing, outside the range, locked, duplicated or requires manual review.")
        n = notes[0]
        x, y = map(int, parts[3:]) if len(parts) == 5 else (n.x, n.y)
        n = n._replace(direction=int(parts[2]), x=x, y=y)
        if not n.on_grid() or n.direction not in range(8):
            raise ValueError("Use x=0..3, y=0..2 and direction=0..7 for ordinary notes.")
        result[key] = [n]
        changed.add(key)
    return result


def edge(prev, note, gap_ms):
    """Return evidence for both possible incoming parities, never a wrist angle."""
    angle = (note.heading() - prev.heading()) % 360 - 180
    a, b = cut_vector(prev), cut_vector(note)
    dx, dy = note.x-prev.x, note.y-prev.y
    # Two hypothetical follow-through and preparation lengths in chart cells.
    gaps = [round(math.hypot(dx-r*(a[0]+b[0]), dy-r*(a[1]+b[1])), 3) for r in (.5, 1.)]
    result = {"from": prev.beat, "to": note.beat, "ms": round(gap_ms, 3),
              "turn": angle if abs(angle) != 180 else [-180, 180],
              "centers": round(math.hypot(dx, dy), 3), "transfer": gaps}
    if 0 < abs(angle) < 180:
        fh_positive = (angle > 0) == (prev.hand == 0)
        result["curve_if_prev_FH_BH"] = ["+", "-"] if fh_positive else ["-", "+"]
    return result


def simultaneous(left, right, linked):
    flags = {}
    if any((a.x, a.y) == (b.x, b.y) for a in left for b in right):
        flags["same_cell"] = True
    if not simple(left, linked) or not simple(right, linked):
        flags["manual"] = True
    else:
        pre, phase, gap = pair_path(left[0], right[0])
        flags.update(precut=pre, close_phase=phase, min_gap=round(gap, 3))
    return flags


def trace(groups, start, end, context, ms, linked):
    beats = [sorted(b for c,b in groups if c == h) for h in (0,1)]
    result = {}
    visible = set()
    for h, name in enumerate("LR"):
        own, other = beats[h], beats[1-h]
        i, j = bisect_left(own, start), bisect_left(own, end)
        seq = own[max(0,i-context):j+context]
        visible.update(seq)
        rows = []
        prev = None
        for b in seq:
            notes = groups[h,b]
            phase = "before" if b < start else ("after" if b >= end else "inside")
            row = {"b": b, "phase": phase,
                   "blocks": [[n.x, n.y, ARROWS[n.direction], n.offset] for n in notes]}
            n = notes[0] if simple(notes, linked) else None
            if n is None:
                row["manual"] = manual_reasons(notes, linked)
            if rows:
                a = rows[-1]["b"]
                gap = ms(b)-ms(a)
                row["gap_ms"] = round(gap, 3)
                row["other_between"] = other[bisect_right(other,a):bisect_left(other,b)]
                if prev is not None and n is not None:
                    row["edge"] = edge(prev, n, gap)
            rows.append(row)
            prev = n
        result[name] = {"before": min(i, context), "inside": j-i,
                        "after": min(len(own)-j, context), "path": rows}
    result["doubles"] = [
        {"b": b, **simultaneous(groups[0,b], groups[1,b], linked)}
        for b in sorted(visible) if (0,b) in groups and (1,b) in groups
    ]
    return result


def probe_directions(groups, target, start, end, linked, locks, ms):
    """Explore one unlocked arrow from both ends; do not choose a winner."""
    h, b = target
    own = sorted(t for c, t in groups if c == h)
    i = bisect_left(own, b)
    if target not in groups or not (0 < i < len(own)-1):
        raise ValueError("The probe requires a hit and same-hand neighbors on both sides.")
    before, after = (groups[h, own[k]] for k in (i-1, i+1))
    if not all(simple(g, linked) for g in (before, after)):
        raise ValueError("Ambiguous neighboring swings. Check the groups and paths in the initial report.")
    prev, nxt = before[0], after[0]
    choices = []
    for direction in range(8):
        trial = variant(groups, f"{'LR'[h]}:{b}:{direction}", start, end, linked, locks)
        n = trial[target][0]
        row = {"d": direction, "arrow": ARROWS[direction],
               "original": n.direction == groups[target][0].direction,
               "in": edge(prev, n, ms(b)-ms(prev.beat)),
               "out": edge(n, nxt, ms(nxt.beat)-ms(b))}
        if (1-h,b) in groups:
            row["double"] = simultaneous(trial[0,b], trial[1,b], linked)
        choices.append(row)
    return {"hand": "LR"[h], "b": b, "next": nxt.beat, "directions": choices}


def compare(chart, start, end, bpm, options=(), context=2, locks=(), probe=None):
    if finite(start) >= finite(end) or not isinstance(context, int) or context < 2:
        raise ValueError("Start must precede end. Include at least two onsets per hand on each side.")
    if not str(chart.get("version", "")).startswith("3."):
        raise ValueError("Only v3 difficulties are supported.")
    ms = clock(bpm, chart.get("bpmEvents", []))
    groups = defaultdict(list)
    linked = defaultdict(set)
    for obj in chart["colorNotes"]:
        n = decode(obj)
        groups[n.hand,n.beat].append(n)
        if any(k in obj.get("customData", {}) for k in ("rotation","uninteractable","definitePosition")):
            linked[n.hand, n.beat].add("custom_data")
    if not any(start <= b < end for _,b in groups):
        raise ValueError("No color notes in the selected interval.")
    for kind in ("sliders", "burstSliders"):
        for s in chart.get(kind, []):
            for k in ("b", "tb"):
                linked[s.get("c", 0), finite(s.get(k, 0))].add(kind + ("_head" if k == "b" else "_tail"))
    if any(key not in groups for key in locks):
        raise ValueError("No matching locked hit.")
    original = trace(groups, start, end, context, ms, linked)
    selected = [row["b"] for name in "LR" for row in original[name]["path"]]
    lo, hi = min(selected), max(selected)
    manual = {}
    for kind in ("bombNotes", "obstacles", "sliders", "burstSliders", "rotationEvents"):
        for obj in chart.get(kind, []):
            b = finite(obj.get("b",0))
            finish = b+finite(obj.get("d",0)) if kind=="obstacles" else finite(obj.get("tb",b))
            if b <= hi and (finish >= lo or kind == "rotationEvents"):
                manual.setdefault(kind, []).append([b, finish])
    sweep = probe_directions(groups, probe, start, end, linked, locks, ms) if probe else None
    return {"range": [start,end], "initial_bpm": bpm, "manual_context": manual,
            "probe": sweep,
            "original": original, "options": [
                {"changes": spec, **trace(variant(groups, spec, start, end, linked, locks),
                                          start, end, context, ms, linked)} for spec in options]}


def lock(text):
    try:
        side, beat = text.split(":")
        if side not in ("L","R"):
            raise ValueError
        return "LR".index(side), finite(float(beat))
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Specify a hand and beat as L:beat or R:beat.") from exc


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("path", type=Path)
    p.add_argument("--member")
    for arg in ("start","end","bpm"):
        p.add_argument("--"+arg, type=float, required=True)
    p.add_argument("--context", type=int, default=2)
    p.add_argument("--option", action="append", default=[], help='Repeat per option, e.g. "L:8:2 R:9:1:3:0"')
    p.add_argument("--lock", action="append", type=lock, default=[], help="Protect a hit, e.g. R:8")
    p.add_argument("--probe", type=lock, help="Compare entries and exits for eight directions at one hit, e.g. L:8")
    args = p.parse_args()
    try:
        chart = read_chart(args.path, args.member)
        check_bpm(args.path, args.member, args.bpm)
        result = compare(chart, args.start, args.end, args.bpm, args.option, args.context, args.lock, args.probe)
        print(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2))
    except (BadZipFile, OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    main()
