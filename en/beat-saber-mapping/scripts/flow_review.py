"""Read-only Beat Saber v3 note triage. No VR simulation or ranking verdict."""
import argparse
import json
import math
import sys
from collections import defaultdict
from itertools import product
from pathlib import Path
from typing import NamedTuple
from zipfile import BadZipFile

if __package__:
    from .bar_review import read_chart
else:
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
        if args.cuts:
            result["cuts"] = cuts(chart, args.start, args.end)
        print(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2))
    except (BadZipFile, OSError, ValueError, TypeError, OverflowError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    main()
