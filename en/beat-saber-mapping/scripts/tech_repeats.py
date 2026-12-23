"""Find other passages with the same color-note timing in a v2/v3 chart. Read only."""
import argparse
import json
import sys
from bisect import bisect_left
from collections import defaultdict
from pathlib import Path
from zipfile import BadZipFile, ZipFile

if __package__:
    from .bar_review import ARROWS, check_bpm
    from .flow_review import decode, finite
    from .tech_phrase import clock
else:
    from bar_review import ARROWS, check_bpm
    from flow_review import decode, finite
    from tech_phrase import clock


def load(path, member=None):
    if member is not None:
        with ZipFile(path) as z:
            if z.namelist().count(member) != 1:
                raise ValueError("Specify exactly one difficulty in the ZIP.")
            buf = z.read(member)
    elif path.suffix.lower() == ".zip":
        raise ValueError("Use --member with the difficulty filename inside the ZIP.")
    else:
        buf = path.read_bytes()
    return json.loads(buf.decode("utf-8-sig"))


def collect(chart, bpm):
    """Keep exact beat groups, including dots, stacks and all near-simultaneous ticks."""
    manual = set()
    if str(chart.get("version", "")).startswith("3."):
        tempos = chart.get("bpmEvents", [])
        notes = chart["colorNotes"]
        for k in ("bombNotes", "sliders", "burstSliders", "rotationEvents", "obstacles",
                  "customData", "njsEvents"):
            if chart.get(k):
                manual.add(k)
    elif str(chart.get("_version", "")).startswith("2."):
        events = chart.get("_events", [])
        tempos = [{"b": e["_time"], "m": e["_floatValue"]}
                  for e in events if e["_type"] == 100]
        if any(e["_type"] in (14, 15) for e in events):
            manual.add("rotationEvents")
        for k in ("_obstacles", "_sliders", "_customData"):
            if chart.get(k):
                manual.add(k)
        notes = []
        for n in chart["_notes"]:
            if n["_type"] == 3:
                manual.add("bombNotes")
                continue
            notes.append(dict(b=n["_time"], x=n["_lineIndex"], y=n["_lineLayer"],
                              c=n["_type"], d=n["_cutDirection"],
                              customData=n.get("_customData", {})))
    else:
        raise ValueError("Only v2 and v3 difficulties are supported.")
    ms = clock(bpm, tempos)
    groups = defaultdict(list)
    for obj in notes:
        n = decode(obj)
        if obj.get("customData") or not n.on_grid():
            manual.add("custom_notes")
        groups[n.beat].append((n.hand, n.x, n.y, n.direction, n.offset))
    beats = sorted(groups)
    times = [finite(ms(b)) for b in beats]
    return beats, times, [sorted(groups[b]) for b in beats], sorted(manual), ms


def changes(a, b):
    """Compare each field independently. Preserve which arrow belongs to which cell."""
    if a == b:
        return []
    fields = []
    if {n[0] for n in a} != {n[0] for n in b}:
        fields.append("hands")
    if len(a) != len(b):
        fields.append("count")
    if sorted(n[1:3] for n in a) != sorted(n[1:3] for n in b):
        fields.append("cells")

    def cuts(notes):
        return sorted((d, 0 if d == 8 else offset) for _, _, _, d, offset in notes)

    def dots(notes):
        return sorted(n[4] for n in notes if n[3] == 8 and n[4])

    if cuts(a) != cuts(b):
        fields.append("cuts")
    if dots(a) != dots(b):
        fields.append("dot_rotation")
    return fields or ["assignment"]


def describe(row):
    return " ".join(f"{'LR'[c]}({x:g},{y:g}){ARROWS[d]}" + (f"[{a:+g}°]" if a else "")
                    for c, x, y, d, a in row)


def compare(chart, start, end, bpm, tolerance_ms=1.0, limit=5, target=None):
    if finite(start) >= finite(end) or finite(tolerance_ms) < 0 or type(limit) is not int or limit < 1:
        raise ValueError("Use start < end, tolerance >= 0 and at least one result.")
    beats, times, groups, manual, ms = collect(chart, bpm)
    first, stop = bisect_left(beats, start), bisect_left(beats, end)
    size = stop-first
    if size < 2:
        raise ValueError("Supply two or more color-note attack times to compare rhythms.")
    offsets = [t-times[first] for t in times[first:stop]]

    leading = times[first] - ms(start)
    duration = ms(end) - ms(start)

    def extra_ticks(i):
        """Report extra attacks in the leading/trailing rests of the aligned window."""
        left = times[i] - leading
        right = left + duration
        # Only compensate for floating point arithmetic. The end is exclusive.
        lo = bisect_left(times, left - 1e-7, 0, i)
        hi = bisect_left(times, right - 1e-7, i+size)
        return [[beats[j], describe(groups[j]), round(times[j]-times[i], 4)]
                for part in (range(lo, i), range(i+size, hi)) for j in part]

    def context(i):
        sides = {}
        for c, hand in enumerate("LR"):
            def adjacent(indices):
                result = []
                for j in indices:
                    row = [x for x in groups[j] if x[0] == c]
                    if row:
                        result.append([beats[j], describe(row)])
                        if len(result) == 2:
                            break
                return result
            sides[hand] = dict(before=adjacent(range(i-1, -1, -1))[::-1],
                               after=adjacent(range(i+size, len(beats))))
        return sides

    def phrase(i):
        return dict(beat=beats[i], seconds=round(times[i]/1000, 6),
                    path=[[beats[j], describe(groups[j])] for j in range(i, i+size)],
                    context=context(i))

    if target is not None:
        at = bisect_left(beats, finite(target))
        if at >= len(beats) or beats[at] != target or at+size > len(beats):
            raise ValueError("Set --target to an exact attack beat with enough following attacks.")
        if first-size < at < stop:
            raise ValueError("The two comparison windows must be disjoint.")
        starts = [at]
    else:
        starts = range(len(beats)-size+1)
    matches = []
    count = 0
    for i in starts:
        if first-size < i < stop:
            continue
        errors = [abs(times[i+j]-times[i]-dt) for j, dt in enumerate(offsets)]
        if max(errors) > tolerance_ms + 1e-7:
            continue
        count += 1
        if len(matches) >= limit:
            continue
        delta = {j+1: fields for j in range(size)
                 if (fields := changes(groups[first+j], groups[i+j]))}
        matches.append(dict(**phrase(i), max_error_ms=round(max(errors), 6),
                            first_change=next(iter(delta), None), changes=delta,
                            extra_ticks=extra_ticks(i)))
    return dict(source=phrase(first), relative_ms=[round(v, 4) for v in offsets],
                window_ms=round(duration, 4), leading_ms=round(leading, 4),
                tolerance_ms=tolerance_ms, count=count, matches=matches,
                chart_manual=manual)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("path", type=Path)
    p.add_argument("--member")
    for k in ("start", "end", "bpm"):
        p.add_argument("--"+k, type=float, required=True)
    p.add_argument("--target", type=float, help="First color-note beat in a specific comparison window")
    p.add_argument("--tolerance-ms", type=float, default=1)
    p.add_argument("--limit", type=int, default=5)
    args = p.parse_args()
    try:
        check_bpm(args.path, args.member, args.bpm)
        result = compare(load(args.path, args.member), args.start, args.end, args.bpm,
                         args.tolerance_ms, args.limit, args.target)
        print(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2))
    except (BadZipFile, OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    main()
