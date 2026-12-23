"""Read-only v3 comparison of a hand arrangement, a second take and optional musical cues."""
import argparse
import json
import sys
from collections import defaultdict
from itertools import groupby
from pathlib import Path
from zipfile import BadZipFile

if __package__:
    from .bar_review import read_chart, check_bpm
    from .flow_review import finite
    from .tech_phrase import clock, compare
else:
    from bar_review import read_chart, check_bpm
    from flow_review import finite
    from tech_phrase import clock, compare


def offset(beat):
    # Match exported decimal beat positions, never snap them to a musical grid.
    return round(finite(beat), 6)


def validate_plan(plan, span):
    if not isinstance(plan, list) or not plan:
        raise ValueError("Expected a nonempty array of sound assignments.")
    for i, cue in enumerate(plan, 1):
        if not isinstance(cue, dict) or set(cue) - {"sound", "hand", "beats", "columns"}:
            raise ValueError(f"Check keys in plan item {i}.")
        hand, beats, sound = (cue.get(k) for k in ("hand", "beats", "sound"))
        if not isinstance(sound, str) or not sound.strip() or hand not in ("L", "R", "B", "-"):
            raise ValueError(f"Provide sound and hand (L/R/B/-) for item {i}.")
        if (not isinstance(beats, list) or not beats
                or any(not 0 <= offset(b) < span for b in beats)
                or len({offset(b) for b in beats}) != len(beats)):
            raise ValueError(f"Check relative beats in item {i} for range errors and duplicates.")
        if "columns" in cue:
            cols = cue["columns"]
            if (hand not in ("L", "R") or not isinstance(cols, list) or len(cols) != len(beats)
                    or any(type(x) is not int or not 1 <= x <= 4 for x in cols)):
                raise ValueError("Use one column from 1 to 4 per hit by the assigned hand.")


def column(row):
    # Keep the time and hand of ambiguous groups, but do not infer an animated path.
    if set(row.get("manual", ())) - {"dot", "offset"}:
        return None
    return int(row["blocks"][0][0]) + 1


def check_cue(cue, hits):
    hand = cue["hand"]
    required = set("LR" if hand == "B" else hand)
    result = {"sound": cue["sound"], "hand": hand, "checked": len(cue["beats"])}
    if hand in ("L", "R"):
        result["played_columns"] = [
            column(played[hand]) if hand in played else None
            for played in (hits.get(offset(b), {}) for b in cue["beats"])
        ]
    matched = 0
    for i, b in enumerate(cue["beats"]):
        played = hits.get(offset(b), {})
        if hand == "-":
            if played:
                result.setdefault("unexpected", []).append(b)
            else:
                matched += 1
            continue
        if not played:
            result.setdefault("missing", []).append(b)
        elif not required.issubset(played):
            result.setdefault("wrong_hand", []).append({"at": b, "actual": "".join(sorted(played))})
        else:
            matched += 1
            if hand != "B" and len(played) > 1:
                result.setdefault("also_other_hand", []).append(b)
            if "columns" in cue:
                x, want = column(played[hand]), cue["columns"][i]
                if x is None:
                    result.setdefault("manual_column", []).append(b)
                elif x != want:
                    result.setdefault("changed_column", []).append({"at": b, "expected": want, "actual": x})
    result["timing_and_hand_matches"] = matched
    return result


def bar_path(pairs, base):
    return {"at": [offset(b - base) for b, _ in pairs],
            "columns": [column(r) for _, r in pairs],
            "rows": [r["blocks"][0][1] if column(r) is not None else None for _, r in pairs],
            "arrows": "".join(r["blocks"][0][2] if column(r) is not None else "?" for _, r in pairs)}


def find_runs(bars, hand, length):
    """Only consecutive full bars. Empty, partial and ambiguous bars break a run."""
    def key(bar, kind):
        path = bar[hand]
        cols = path["columns"]
        if not cols or None in cols or hand in bar["manual"] or bar["length"] != length:
            return None
        if kind == "fixed_column":
            return cols[0] if len(cols) >= 2 and len(set(cols)) == 1 else None
        return path

    runs = []
    for kind in ("fixed_column", "identical_bar"):
        for value, group in groupby(bars, lambda bar: key(bar, kind)):
            rows = list(group)
            if value is not None and len(rows) >= 2:
                run = {"kind": kind, "from": rows[0]["b"], "bars": len(rows)}
                if kind == "fixed_column":
                    run["column"] = value
                runs.append(run)
    return runs


def motion(path):
    """Report what the arrows actually do, with coverage for ordinary transitions."""
    rows = [r for r in path if r["phase"] == "inside"]
    turns = []
    flips = 0
    for prev, row in zip(rows, rows[1:]):
        if "edge" not in row:
            continue
        turn = row["edge"]["turn"]
        turns.append(180 if isinstance(turn, list) else abs(turn))
        a, b = (r["blocks"][0][2] for r in (prev, row))
        flips += (a in "↑↖↗" and b in "↓↙↘") or (a in "↓↙↘" and b in "↑↖↗")
    after = next((r for r in path if r["phase"] == "after"), None)
    return {"groups": len(rows),
            "entry_gap_ms": rows[0].get("gap_ms") if rows else None,
            "min_inside_gap_ms": min((r["gap_ms"] for r in rows[1:]), default=None),
            "exit_gap_ms": after.get("gap_ms") if rows and after else None,
            "ordinary_links": len(turns), "up_down_alternations": flips,
            "max_return_degrees": max(turns, default=None)}


def describe(chart, start, span, length, bpm, plan=None):
    """Use the same swing grouping, context and exceptions as the Tech inspector."""
    start, span, length = map(offset, (start, span, length))
    end = offset(start + span)
    if min(length, span) <= 0 or span / length > 10000:
        raise ValueError("Use a positive interval and bar length. Split reviews longer than 10,000 bars.")
    if plan is not None:
        validate_plan(plan, span)
    ms = clock(bpm, chart.get("bpmEvents", []))
    inside = any(start <= finite(n.get("b", 0)) < end for n in chart["colorNotes"])
    trace = compare(chart, start, end, bpm) if inside else None
    hits = defaultdict(dict)
    context, manual, movement = {}, [], {}
    for h in "LR":
        path = trace["original"][h]["path"] if trace else []
        movement[h] = motion(path)
        context[h] = []
        for r in path:
            if r["phase"] != "inside":
                context[h].append({"b": r["b"], "phase": r["phase"], "column": column(r),
                                   "arrow": r["blocks"][0][2] if column(r) is not None else "?",
                                   "manual": r.get("manual", [])})
                continue
            t = offset(r["b"] - start)
            if h in hits[t] or t >= span:
                raise ValueError("Beats or an end boundary overlap at six decimal places.")
            hits[t][h] = r
            if r.get("manual"):
                manual.append({"at": t, "hand": h, "why": r["manual"]})

    # Build bars in integer microbeats to avoid off-by-one splits at decimal boundaries.
    unit, total = round(length * 1_000_000), round(span * 1_000_000)
    buckets = defaultdict(lambda: {"L": [], "R": []})
    for t, played in sorted(hits.items()):
        for h, row in played.items():
            buckets[round(t * 1_000_000) // unit][h].append((t, row))
    bars = []
    for i, tick in enumerate(range(0, total, unit)):
        base = tick / 1_000_000
        groups = buckets[i]
        bars.append({"b": offset(start + base), "length": min(unit, total-tick) / 1_000_000,
                     "manual": [h for h in "LR" if any(r.get("manual") for _, r in groups[h])],
                     **{h: bar_path(groups[h], base) for h in "LR"}})

    result = {"range": [start, end], "start_from_beat_zero_ms": round(ms(start) - ms(0), 4),
              "attack_count": len(hits),
              "motion": movement, "runs": {h: find_runs(bars, h, length) for h in "LR"},
              "bars": bars, "manual": manual, "context": context,
              "manual_context": trace["manual_context"] if trace else None}
    if plan is not None:
        result["cues"] = [check_cue(cue, hits) for cue in plan]
    timing = {}
    for b, played in hits.items():
        hands = {h: None if r.get("manual") else r["blocks"][0][:3] for h, r in played.items()}
        timing[b] = {"hands": hands, "ms": ms(start + b) - ms(start)}
    return result, timing


def differences(a, b):
    # Compare sound timings and hand ownership separately. Neither is a preference score.
    common = sorted(a.keys() & b.keys())
    hands, changes = [], defaultdict(list)
    for t in common:
        left, right = a[t]["hands"], b[t]["hands"]
        if left.keys() != right.keys():
            hands.append(t)
        for h in sorted(left.keys() & right.keys()):
            if left[h] is None or right[h] is None:
                changes["manual"].append([t, h])
                continue
            for field, x, y in zip(("column", "row", "arrow"), left[h], right[h]):
                if x != y:
                    changes[field].append([t, h])
    return {"only_primary": sorted(a.keys() - b.keys()),
            "only_comparison": sorted(b.keys() - a.keys()),
            "changed_hands": hands, "path": dict(changes),
            "max_elapsed_delta_ms": round(max(abs(a[t]["ms"] - b[t]["ms"]) for t in common), 4)
            if common else None}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("path", type=Path)
    p.add_argument("--member", help="v3 difficulty filename inside the ZIP")
    p.add_argument("--start", type=float, required=True, help="First beat of the bar, inclusive")
    p.add_argument("--end", type=float, required=True, help="End beat, exclusive")
    p.add_argument("--bpm", type=float, required=True, help="Starting BPM. The tool accounts for v3 BPM events.")
    p.add_argument("--bar", type=float, default=4, help="Bar length in beats")
    p.add_argument("--plan", type=Path, help="JSON plan of sounds and hands relative to the start")
    p.add_argument("--compare", type=Path, help="A second v3 difficulty file or ZIP")
    p.add_argument("--compare-member")
    p.add_argument("--compare-start", type=float, help="Start beat for the other section, including repeats in the same difficulty")
    p.add_argument("--compare-bpm", type=float, help="Starting BPM of the other file. Defaults to the first BPM.")
    args = p.parse_args()
    try:
        length, span = args.bar, offset(args.end) - offset(args.start)
        if args.compare is None and (args.compare_member or args.compare_bpm is not None):
            raise ValueError("Use --compare-member and --compare-bpm with --compare.")
        plan = None
        if args.plan is not None:
            plan = json.loads(args.plan.read_text(encoding="utf-8-sig"))
        chart = read_chart(args.path, args.member)
        check_bpm(args.path, args.member, args.bpm)
        primary, a = describe(chart, args.start, span, length, args.bpm, plan)
        result = {"primary": primary}
        if args.compare is not None or args.compare_start is not None:
            other = read_chart(args.compare, args.compare_member) if args.compare else chart
            start = args.start if args.compare_start is None else args.compare_start
            bpm = args.bpm if args.compare_bpm is None else args.compare_bpm
            if args.compare:
                check_bpm(args.compare, args.compare_member, bpm)
            comparison, b = describe(other, start, span, length, bpm, plan)
            result["comparison"] = comparison
            result["difference"] = differences(a, b)
            result["difference"]["start_delta_ms"] = round(
                comparison["start_from_beat_zero_ms"] - primary["start_from_beat_zero_ms"], 4)
        print(json.dumps(result, ensure_ascii=False, allow_nan=False))
    except (BadZipFile, OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    main()
