"""Compare two beat ranges in a single difficulty without changing the map."""
import argparse
import json
from pathlib import Path
import sys
from zipfile import BadZipFile

if __package__:
    from .bar_review import read_data, check_bpm
    from .outer_flow import finite, timeline
    from .tech_phrase import clock
else:
    from bar_review import read_data, check_bpm
    from outer_flow import finite, timeline
    from tech_phrase import clock


def rhythm_chart(chart):
    """Keep playable colour notes and timing. Legacy BPM extensions need separate review."""
    if not isinstance(chart, dict):
        raise ValueError("난이도 파일을 지정해 주세요.")
    if str(chart.get("version", "")).startswith("3.") and isinstance(chart.get("colorNotes"), list):
        return chart
    if not (str(chart.get("_version", "")).startswith("2.") and isinstance(chart.get("_notes"), list)):
        raise ValueError("v3 또는 고정 BPM의 v2 난이도가 필요합니다.")
    if (any(obj.get(k) for obj in (chart, chart.get("_customData", {}))
            for k in ("_BPMChanges", "_bpmChanges", "bpmEvents"))
            or any(e.get("_type") == 100 for e in chart.get("_events", []))):
        raise ValueError("v2 변속 채보는 별도 템포 지도를 확인하세요.")
    notes = [{"b": n["_time"], "c": n["_type"], "d": n["_cutDirection"],
              "x": n["_lineIndex"], "y": n["_lineLayer"], "customData": n.get("_customData", {})}
             for n in chart["_notes"] if n["_type"] in (0, 1)]
    return {"version": "3.0.0", "colorNotes": notes}


def subdivision(rows, step):
    """Find equal-beat runs, alternate single upstrokes and synchronous vertical doubles."""
    # Allow for exported beat rounding here only. Separate timestamps stay separate.
    tolerance = min(0.0001, step / 100)
    longest = run = 0
    accents, vertical = [], []
    down = ((0, 1), (1, 1))
    up = ((0, 0), (1, 0))
    left, right = ((0, 0),), ((1, 0),)
    signs = [tuple((hand, arrow) for hand, _, _, arrow in t.blocks) for t in rows]
    for i in range(1, len(rows)):
        if abs(rows[i].beat - rows[i-1].beat - step) > tolerance:
            run = 0
            continue
        run += 1
        longest = max(longest, run)
        # Report a continuous down/up passage once, including two-hit lead-ins.
        if (signs[i-1], signs[i]) in ((down, up), (up, down)):
            previous, current = rows[i-1], rows[i]
            gap = round(current.ms - previous.ms, 3)
            if vertical and vertical[-1]["last"] == previous.beat:
                group = vertical[-1]
                group["last"] = current.beat
                group["times"] += 1
                group["min_gap_ms"] = min(group["min_gap_ms"], gap)
                group["max_gap_ms"] = max(group["max_gap_ms"], gap)
            else:
                vertical.append({"start": previous.beat, "last": current.beat, "times": 2,
                                 "first": "down" if signs[i-1] == down else "up",
                                 "min_gap_ms": gap, "max_gap_ms": gap})
        if run >= 3 and signs[i-3] == signs[i-1] == down and (
                (signs[i-2], signs[i]) in ((left, right), (right, left))):
            accents.append({"start": rows[i-3].beat, "first_up": "L" if signs[i-2] == left else "R",
                            "down_to_down_ms": round(rows[i-1].ms - rows[i-3].ms, 3)})
    return {"step_beats": step, "longest_run_times": longest + 1 if longest else 0,
            "accent_candidates": accents, "vertical_double_runs": vertical}


def section(ticks, ms, bounds, step):
    start, end = map(finite, bounds)
    seconds = finite(ms(end) - ms(start)) / 1000
    if seconds <= 0 or end <= start:
        raise ValueError("각 구간의 끝 박은 시작 박보다 커야 합니다.")
    rows = [t for t in ticks if start <= t.beat < end]
    hands = [[b[0] for b in t.blocks] for t in rows]
    count = sum(map(len, hands))
    left_times, right_times = (sum(h in at for at in hands) for h in (0, 1))
    result = {
        "range": [start, end], "seconds": round(seconds, 6),
        "notes": count, "times": len(rows), "both": left_times + right_times - len(rows),
        "left": sum(h.count(0) for h in hands), "right": sum(h.count(1) for h in hands),
        "left_times": left_times, "right_times": right_times,
        "stack_times": sum(len(set(at)) < len(at) for at in hands),
        "nps": round(count / seconds, 4), "times_per_s": round(len(rows) / seconds, 4),
        "times_per_beat": round(len(rows) / (end - start), 4),
        "min_gap_ms": min((round(b.ms - a.ms, 3) for a, b in zip(rows, rows[1:])), default=None),
    }
    if step is not None:
        result.update(subdivision(rows, step))
    return result


def compare(chart, bpm, a, b, step=None):
    if step is not None and finite(step) <= 0:
        raise ValueError("분할 간격은 양수여야 합니다.")
    chart = rhythm_chart(chart)
    ms = clock(finite(bpm), chart.get("bpmEvents", []))
    # Only colour notes contribute. Do not expand lighting, decorative walls or slider tails.
    ticks = timeline({"version": chart["version"], "colorNotes": chart["colorNotes"]}, bpm, to_ms=ms)
    return {"a": section(ticks, ms, a, step), "b": section(ticks, ms, b, step)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--member", help="ZIP 내부 난이도 파일명")
    parser.add_argument("--bpm", type=float, required=True, help="Info.dat 기준 BPM")
    for arg in ("--a", "--b"):
        parser.add_argument(arg, required=True, type=float, nargs=2, metavar=("START", "END"),
                            help="비교 구간의 시작 박과 끝 박 (끝 제외)")
    parser.add_argument("--step", type=float, help="이어 치는 간격 (박 단위)")
    args = parser.parse_args()
    try:
        data = read_data(args.path, args.member)
        check_bpm(args.path, args.member, args.bpm)
        result = compare(data, args.bpm, args.a, args.b, args.step)
        print(json.dumps(result, allow_nan=False, indent=2))
    except (OSError, BadZipFile, ValueError, TypeError, KeyError, AttributeError, OverflowError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    main()
