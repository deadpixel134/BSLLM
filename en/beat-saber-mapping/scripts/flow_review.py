"""Read-only Beat Saber v3 note triage. No VR simulation or ranking verdict."""
import argparse
import json
import math
import sys
from collections import Counter, defaultdict
from contextlib import nullcontext
from itertools import product
from pathlib import Path
from typing import NamedTuple
from zipfile import BadZipFile, ZipFile

if __package__:
    from . import pattern_review
    from .bar_review import read_chart
else:
    import pattern_review
    from bar_review import read_chart


ANGLES = (90, -90, 180, 0, 135, 45, -135, -45)
# Screen-space triage in grid units, not a game hitbox or controller radius.
REVIEW_GAP = 0.5


def finite(n):
    if type(n) not in (int, float) or not math.isfinite(n):
        raise ValueError("Note fields must be finite numbers.")
    return n


class Note(NamedTuple):
    beat: float
    hand: int
    x: float
    y: float
    direction: int
    offset: float
    custom: bool
    transform: bool

    def on_grid(self):
        return self.x in range(4) and self.y in range(3)

    def heading(self):
        if self.direction == 8:
            return None
        return (ANGLES[self.direction] + self.offset) % 360


def decode(obj):
    if not isinstance(obj, dict) or not isinstance(obj.get("customData", {}), dict):
        raise ValueError("Invalid note or customData object.")
    b, c, x, y, d, a = (finite(obj.get(k, 0)) for k in ("b", "c", "x", "y", "d", "a"))
    if c not in (0, 1) or d not in range(9):
        raise ValueError(f"Check the color or cut direction at beat {b}.")
    data = obj.get("customData", {})
    coords = data.get("coordinates", [])
    if not isinstance(coords, list) or len(coords) > 2:
        raise ValueError(f"Check coordinates at beat {b}.")
    # Noodle Extensions v3: leftmost column starts at -2. Null axes inherit base values.
    if coords and coords[0] is not None:
        x = finite(coords[0]) + 2
    if len(coords) == 2 and coords[1] is not None:
        y = finite(coords[1])
    transforms = ("animation", "track", "worldRotation", "localRotation", "flip", "scale")
    return Note(b, int(c), x, y, int(d), a, "coordinates" in data, any(k in data for k in transforms))


def adjacent(left, right):
    """Simple doubles sharing an edge or corner on the 4x3 grid."""
    return (left.on_grid() and right.on_grid()
            and max(abs(right.x - left.x), abs(right.y - left.y)) == 1)


def cut_vector(note):
    angle = math.radians(note.heading())
    return math.cos(angle), math.sin(angle)


def closest_pass(dx, dy, vx, vy, end):
    """Minimise |d + t*v| over the stroke from t=-1 to end. The cut is at t=0."""
    speed_sq = vx * vx + vy * vy
    if speed_sq < 1e-12:
        return 0, math.hypot(dx, dy)
    t = max(-1, min(end, -(dx * vx + dy * vy) / speed_sq))
    return t, math.hypot(dx + t * vx, dy + t * vy)


def pair_path(left, right):
    """Approximate two simultaneous cuts, keeping approach and exit distinct."""
    lx, ly = cut_vector(left)
    rx, ry = cut_vector(right)
    dx, dy = right.x - left.x, right.y - left.y
    # Only the approach can intercept the other still-uncut note on this tick.
    precut = []
    if closest_pass(-dx, -dy, lx, ly, 0)[1] < REVIEW_GAP:
        precut.append("L")
    if closest_pass(dx, dy, rx, ry, 0)[1] < REVIEW_GAP:
        precut.append("R")
    # Compare positions at the same phase, not infinite lines that cross at different times.
    t, gap = closest_pass(dx, dy, rx - lx, ry - ly, 1)
    phase = None
    if gap < REVIEW_GAP:
        phase = "pre_cut" if t < 0 else "follow_through"
    return precut, phase, gap


def converging(left, right):
    """Only a short inward double. Test projections, not actual controller positions."""
    dx, dy = right.x - left.x, right.y - left.y
    if not 0 < math.hypot(dx, dy) <= 2 or 8 in (left.direction, right.direction):
        return False
    def projection(note):
        vx, vy = cut_vector(note)
        return dx * vx + dy * vy
    return projection(left) > 1e-6 and projection(right) < -1e-6


def review(chart, start=-math.inf, end=math.inf, gimmicks=(), hjd=None, rotation=90, examples=3):
    if not start < end or examples < 0 or not 0 < rotation <= 180:
        raise ValueError("Check the review range, example count and rotation threshold.")
    if hjd is not None and not 0 < hjd < math.inf:
        raise ValueError("Half jump duration must be positive, in beats.")
    if any(not -math.inf < a < b < math.inf for a, b in gimmicks):
        raise ValueError("Enter each special movement as start:end.")
    groups = defaultdict(lambda: ([], []))
    for obj in chart["colorNotes"]:
        note = decode(obj)
        if note.beat < end:
            groups[note.beat][note.hand].append(note)
    keys = ("notes", "off_grid", "arrow_offset", "dots", "dot_offset", "coordinates",
            "transform_review", "face", "overlap", "rotation", "unresolved_heading", "converging",
            "adjacent_pairs", "adjacent_path_risk", "adjacent_path_review")
    if hjd is not None:
        keys += ("face_follow",)
    result = {label: {"counts": dict.fromkeys(keys, 0), "examples": {}}
              for label in ("regular", "gimmick")}
    previous = [None, None]
    last_face = [None, None]
    for beat in sorted(groups):
        hands = groups[beat]
        label = "gimmick" if any(a <= beat < b for a, b in gimmicks) else "regular"
        row = result[label]

        def add(key, note, **extra):
            if beat < start:
                return
            row["counts"][key] += 1
            if key in ("notes", "dots", "coordinates", "adjacent_pairs") or row["counts"][key] > examples:
                return
            row["examples"].setdefault(key, []).append({
                "b": beat, "hand": "LR"[note.hand], "xy": [note.x, note.y],
                "d": note.direction, "a": note.offset, **extra})

        seen = set()
        pending_faces = []
        for hand, notes in enumerate(hands):
            if not notes:
                continue
            for n in notes:
                add("notes", n)
                if not n.on_grid():
                    add("off_grid", n)
                if n.custom:
                    add("coordinates", n)
                if n.transform:
                    add("transform_review", n)
                if n.direction == 8:
                    add("dots", n)
                if n.offset:
                    add("dot_offset" if n.direction == 8 else "arrow_offset", n)
                if (n.x, n.y) in seen:
                    add("overlap", n)
                seen.add((n.x, n.y))
                side = int(n.x >= 1.5)
                front = last_face[side]
                if hjd is not None and front is not None and beat - front.beat < hjd:
                    add("face_follow", n, front=front.beat, front_hand="LR"[front.hand])
                if n.y == 1 and n.x in (1, 2):
                    add("face", n)
                    pending_faces.append((side, n))

            headings = {n.heading() for n in notes if n.direction != 8}
            if len(headings) != 1:
                add("unresolved_heading", notes[0])
                previous[hand] = None
                continue
            angle = headings.pop()
            if previous[hand] is not None:
                before, prev_angle = previous[hand]
                turn = abs((angle - prev_angle) % 360 - 180)
                if turn >= rotation:
                    arrow = next(n for n in notes if n.direction != 8)
                    add("rotation", arrow, prev=before, gap=round(beat-before, 7),
                        minimum_degrees=round(turn, 4))
            previous[hand] = (beat, angle)
        for side, n in pending_faces:
            last_face[side] = n
        # Only simple doubles. A stack can contain several blocks along one swing.
        if len(hands[0]) == len(hands[1]) == 1:
            left, right = hands[0][0], hands[1][0]
            if adjacent(left, right):
                add("adjacent_pairs", left)
                details = dict(right_xy=[right.x, right.y], right_d=right.direction,
                               right_a=right.offset)
                if any(n.direction == 8 or n.transform for n in (left, right)):
                    add("adjacent_path_review", left, **details)
                else:
                    precut, phase, gap = pair_path(left, right)
                    if precut or phase:
                        add("adjacent_path_risk", left, precut_hands=precut, close_phase=phase,
                            min_gap_cells=round(gap, 4), **details)
                    if phase == "follow_through":
                        add("converging", left, **details)
                # The legacy direction-only check can flag well-separated parallel paths.
                continue
        for left, right in product(*hands):
            if converging(left, right):
                add("converging", left, right_xy=[right.x, right.y], right_d=right.direction,
                    right_a=right.offset)
                break
    return result


def cuts(chart, start=-math.inf, end=math.inf):
    """Show the base arrow and angle separately. Static coordinates use unmirrored grid axes."""
    if not start < end:
        raise ValueError("Expected start beat before end beat")
    arrows = {0: "→", 45: "↗", 90: "↑", 135: "↖", 180: "←", 225: "↙", 270: "↓", 315: "↘"}
    result = []
    for raw in chart["colorNotes"]:
        note = decode(raw)
        if start <= note.beat < end:
            arrow = "·" if note.direction == 8 else arrows[ANGLES[note.direction] % 360]
            result.append(dict(beat=note.beat, color=int(note.hand), xy=[note.x, note.y],
                               d=int(note.direction), arrow=arrow, offset=note.offset,
                               heading=note.heading(), transform=note.transform))
    return sorted(result, key=lambda item: item["beat"])


def heights(chart, start=-math.inf, end=math.inf, step=32):
    """Percent of the notes in the bottom, middle and top row, for the chart and every step beats. A guide for listening, no limit."""
    placed = sorted((n for n in map(decode, chart["colorNotes"]) if start <= n.beat < end and n.on_grid()),
                    key=lambda n: n.beat)

    def share(rows):
        return "/".join(f"{100*rows.count(row)/len(rows):.0f}" for row in range(3)) + f" ({len(rows)})"

    if not placed:
        return {}
    origin, parts = max(start, 0), defaultdict(list)
    for n in placed:
        parts[origin+(n.beat-origin)//step*step].append(n.y)
    kinds = dict(all=[n.y for n in placed], upCuts=[n.y for n in placed if n.direction in (0, 4, 5)])
    return dict({name: share(rows) for name, rows in kinds.items() if rows},
                beats={f"{b:g}-{min(b+step, end):g}": share(rows) for b, rows in parts.items()})


def widths(chart, start=-math.inf, end=math.inf, rest=4):
    """Lanes that both hands span when they hit together, and the longest stretch that never leaves lanes 1 and 4."""
    beats = defaultdict(list)
    for n in map(decode, chart["colorNotes"]):
        if start <= n.beat < end and n.on_grid():
            beats[n.beat].append(n)
    spans, run, longest = Counter(), [], []
    for beat, group in sorted(beats.items()):
        lanes = [n.x for n in group]
        if len({n.hand for n in group}) == 2:
            spans[int(max(lanes)-min(lanes)+1)] += 1
        outside = all(n.x == 3*n.hand for n in group)
        run = (run if run and beat-run[-1].beat <= rest else [])+group if outside else []
        if len(run) > len(longest) and len({n.hand for n in run}) == 2:
            longest = run
    return dict(doubles={str(k): spans[k] for k in sorted(spans)},
                outside=dict(beats=f"{longest[0].beat:g}-{longest[-1].beat:g}", notes=len(longest)) if longest else {})


def listed(path, member=None):
    """The Info.dat that goes with a chart and the row that names the chart."""
    from stage_variants import bindings, package
    with package(path if member else path.parent) as (info, _):
        return info, {name.casefold(): row for name, (_, row) in bindings(info).items()}[(member or path.name).casefold()]


def diagonals(path, chart, member=None, start=-math.inf, end=math.inf):
    """Slants that charts made by people hardly have. A lone one that follows the hand into another lane is common and stays out."""
    import diagonal_context as tilt
    ticks = tilt.timeline(chart, listed(path, member)[0]["_beatsPerMinute"])
    places = tilt.review(ticks, start, end, examples=0)["locations"]
    found = dict(alone=set(), inRun={tuple(place) for tag in ("stream_vertical_break_cell", "ends_4_cell", "ends_4_column", "ends_6_cell",
                                                              "ends_6_column") for place in places.get(tag, ())}, inward=set())
    for ctx in tilt.contexts(ticks):
        beat, (hand, lane, _, cut) = ticks[ctx.i].beat, ctx.note
        near = [side[at][1] if side and gap <= 700 else ()
                for side, at, gap in zip((ctx.left, ctx.right), (-1, 0), ctx.gaps)]   # None is a stack, () a rest.
        if not start <= beat < end or cut not in (4, 5, 6, 7) or None in near:
            continue
        if "isolated_five" in tilt.continuity(ctx):
            moves = [(lane-near[0][1])*tilt.DX[cut], (near[1][1]-lane)*tilt.DX[cut]]
            if (moves[0] or moves[1]) <= 0:
                found["alone"].add((beat, "LR"[hand]))
        if tilt.family(ctx.note) == "in_up" and all(n[3:] not in ((cut,), (cut ^ 3,)) for n in near):
            found["inward"].add((beat, "LR"[hand]))
    result = {}
    for kind, rows in found.items():
        hands = {hand: " ".join(f"{b:.7g}" for b, h in sorted(rows) if h == hand) for hand in "LR"}
        result[kind] = dict(notes=len(rows), **{hand: beats for hand, beats in hands.items() if beats})
    return result


def hidden(path, chart, member=None, start=-math.inf, end=math.inf, most=12):
    """Passages where a note of another row covers the next one until just before its hit. Info.dat gives the note speed."""
    import stage_notes
    info, entry = listed(path, member)
    rows = ("bottom", "middle", "top")

    def cell(n):
        return f"lane {n['x']+1} {rows[n['y']]}"

    found, moving = stage_notes.overtaken(info, entry, chart)
    passages = []
    for row in found:
        beat = row["note"]["b"]
        if start <= beat < end:
            if not passages or beat-passages[-1][-1]["note"]["b"] > 4:
                passages.append([])
            passages[-1].append(row)
    shown = [dict(beats=f"{p[0]['note']['b']:g}-{p[-1]['note']['b']:g}", notes=len(p), left=min(r["left"] for r in p),
                  cells=Counter(f"{cell(r['by'])} → {cell(r['note'])}" for r in p).most_common(1)[0][0])
             for p in sorted(passages, key=len, reverse=True)[:most]]
    return dict(notes=sum(map(len, passages)), passages=shown, **(dict(moving=moving) if moving else {}))


def other_charts(path, member=None, start=-math.inf, end=math.inf, most=3):
    """Compare with the other difficulties that the same Info.dat lists. Empty without one or for an unlisted draft."""
    own = (member or path.name).casefold()
    with ZipFile(path) if member else nullcontext() as z:
        files = {n.casefold(): n for n in (z.namelist() if member else (p.name for p in path.parent.iterdir()))}

        def load(name):
            name = files[name.casefold()]
            return pattern_review.parse(z.read(name) if member else (path.parent / name).read_bytes(), name)

        if "info.dat" not in files:
            return []
        listed = {name.casefold(): label for _, _, label, name, _ in pattern_review.charts.bindings(load("Info.dat"))}
        grids = {name: [n for n in pattern_review.notes(load(name), name) if start <= n[0] < end]
                 for name in listed if own in listed and name in files}
    found = []
    for name, grid in grids.items():
        if name != own and grid and grids[own]:
            same = pattern_review.repeated(grids[own], grid, most)
            found.append(dict(file=files[name], label=listed[name], **dict(same, sameHands=same["sameHands"][0])))
    return found


def interval(value):
    try:
        left, right = value.split(":")
        return float(left), float(right)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Expected start:end in beats.") from exc


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("path", type=Path)
    p.add_argument("--member", help="Difficulty filename inside the ZIP")
    p.add_argument("--start", type=float, default=-math.inf)
    p.add_argument("--end", type=float, default=math.inf, help="Exclusive end beat")
    p.add_argument("--gimmick", type=interval, action="append", default=[], help="Repeatable start:end range in beats")
    p.add_argument("--hjd", type=float, help="Actual half jump duration in beats for checking later notes on the same side")
    p.add_argument("--rotation", type=float, default=90, help="Minimum rotation to flag, in degrees")
    p.add_argument("--examples", type=int, default=3)
    p.add_argument("--cuts", action="store_true", help="Include beats, colors, grid positions, base arrows and offsets")
    args = p.parse_args()
    try:
        chart = read_chart(args.path, args.member)
        result = review(chart, args.start, args.end, args.gimmick, args.hjd, args.rotation, args.examples)
        if rows := heights(chart, args.start, args.end):
            result["rows"] = dict(scope="Percent in the bottom/middle/top row, upCuts for upward cuts alone, beats in steps of 32. "
                                        "No target and no pass mark.", **rows)
            result["width"] = dict(scope="doubles: how many lanes both hands span when they hit together, and how often. 4 means lanes 1 and 4. "
                                         "outside: the longest stretch with the left hand only on lane 1 and the right only on lane 4.",
                                   **widths(chart, args.start, args.end))
        for name, measure, scope in (
                ("diagonals", diagonals, "alone: a single slant between vertical cuts that stays in its lane or points against the hand's way. inRun: a run "
                                         "that stays in place and slants only in the middle or at both ends. inward: left ↗ on lane 1 and right ↖ on "
                                         "lane 4 without the same slant before or after. L and R give the beats per hand."),
                ("hidden", hidden, "Notes that an earlier note of another row covers until less than 0.35 seconds before their hit. "
                                   "left: seconds between showing and the hit. Runs on one and the same cell are not counted.")):
            try:
                result[name] = dict(scope=scope, **measure(args.path, chart, args.member, args.start, args.end))
            except (AttributeError, ImportError, KeyError, OSError, TypeError, ValueError) as exc:
                result[name] = "Not judged: "+f"{type(exc).__name__}: {exc}"
        if args.cuts:
            result["cuts"] = cuts(chart, args.start, args.end)
        try:
            others = other_charts(args.path, args.member, args.start, args.end, args.examples)
            if others:
                result["otherCharts"] = dict(scope="sameHands is the share of this chart's hits that the other one also plays "
                                                   "on the same beat with the same hand. No target and no pass mark.",
                                             charts=others)
        except (AttributeError, KeyError, OSError, TypeError, ValueError) as exc:
            print("Could not compare with the other difficulties:", exc, file=sys.stderr)
        print(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2))
    except (BadZipFile, OSError, ValueError, TypeError, OverflowError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    main()
