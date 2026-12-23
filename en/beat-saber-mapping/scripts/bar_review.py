"""Read a Beat Saber v3 difficulty, print per-bar attacks and hand groups as TSV."""
import argparse
import json
import math
import sys
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path
from zipfile import BadZipFile, ZipFile

ARROWS = "↑↓←→↖↗↙↘•"


def read_data(path, member):
    """Read one difficulty from disk or a ZIP. Callers check the supported version."""
    if member:
        with ZipFile(path) as archive:
            if archive.namelist().count(member) != 1:
                raise ValueError("Expected exactly one matching difficulty file inside the ZIP.")
            raw = archive.read(member)
    else:
        if path.suffix.lower() == ".zip":
            raise ValueError("Specify the difficulty file in the ZIP with --member.")
        raw = path.read_bytes()
    return json.loads(raw.decode("utf-8-sig"))


def read_chart(path, member):
    chart = read_data(path, member)
    if not (isinstance(chart, dict) and str(chart.get("version", "")).startswith("3.")
            and isinstance(chart.get("colorNotes"), list)):
        raise ValueError("Expected a v3 difficulty containing colorNotes.")
    return chart


def check_bpm(path, member, bpm):
    """Stop on a tempo that differs from the map's own Info.dat. Every time in ms depends on it."""
    raw = None
    try:
        if member:
            with ZipFile(path) as archive:
                inside = [n for n in archive.namelist() if n.casefold() == "info.dat"]
                raw = archive.read(inside[0]) if inside else None
        elif (path.parent / "Info.dat").is_file():
            raw = (path.parent / "Info.dat").read_bytes()
        info = json.loads(raw.decode("utf-8-sig")) if raw else {}
        charts = [d["_beatmapFilename"] for g in info.get("_difficultyBeatmapSets", []) for d in g["_difficultyBeatmaps"]]
        charts += [d["beatmapDataFilename"] for d in info.get("difficultyBeatmaps", [])]
        name = (member or path.name).casefold()
        actual = info.get("_beatsPerMinute") or (info.get("audio") or {}).get("bpm")
        known = name in {c.casefold() for c in charts} and type(actual) in (int, float)
    except (ValueError, KeyError, TypeError, AttributeError):
        known = False
    if not known:
        print("BPM not compared. No neighbouring Info.dat lists this difficulty", file=sys.stderr)
    elif not math.isclose(actual, bpm, rel_tol=1e-4):
        raise ValueError(f"--bpm {bpm:g} differs from the base BPM {actual:g} in Info.dat of {path.name}. Use {actual:.10g}. "
                         "Tempo changes are read from bpmEvents.")


def attacks(chart):
    result = defaultdict(lambda: defaultdict(list))
    for note in chart["colorNotes"]:
        if not isinstance(note, dict):
            raise ValueError("Every note must be an object.")
        beat = Decimal(str(note.get("b", 0)))
        hand, direction = note.get("c", 0), note.get("d", 0)
        if not beat.is_finite() or hand not in (0, 1) or direction not in range(9):
            raise ValueError("Check beat, color type and cut direction.")
        result[beat][int(hand)].append(ARROWS[int(direction)])
    return result


def number(value):
    return format(value.normalize(), "f") if value else "0"


def symbol(group):
    parts = []
    for h in sorted(group):
        dirs = group[h]
        cuts = dirs[0] + "×" + str(len(dirs)) if len(set(dirs)) == 1 and len(dirs) > 1 else "".join(dirs)
        parts.append("LR"[h] + cuts)
    return "+".join(parts)


def review(chart, start, end, bar):
    data = attacks(chart)
    times = sorted(t for t in data if t < end)
    index = 0
    while index < len(times) and times[index] < start:
        index += 1
    while start < end:
        stop = min(start + bar, end)
        first = index
        while index < len(times) and times[index] < stop:
            index += 1
        section = times[first:index]
        gaps = [b-a for a, b in zip(section, section[1:])]
        changes = sum(a != b for a, b in zip(gaps, gaps[1:]))
        incoming = number(section[0]-times[first-1]) if first and section else "-"
        counts = [sum(h in data[t] for t in section) for h in (0, 1)]
        rhythm = " ".join(number(t-start) + symbol(data[t]) for t in section)
        yield (number(start), number(stop), len(section), *counts, incoming,
               changes, " ".join(map(number, gaps)) or "-", rhythm or "-")
        start = stop


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--member", help="Difficulty filename inside the ZIP")
    parser.add_argument("--start", required=True, help="Beat at the start of the first bar")
    parser.add_argument("--end", required=True, help="Exclusive end beat")
    parser.add_argument("--bar", default="4", help="Bar length in map beats")
    args = parser.parse_args()
    try:
        start, end, bar = map(Decimal, (args.start, args.end, args.bar))
        if not all(t.is_finite() for t in (start, end, bar)) or end <= start or bar <= 0 or start + bar <= start:
            raise ValueError("Use a positive bar length and an end beat after the start.")
        chart = read_chart(args.path, args.member)
        print("Start", "End", "Onsets", "Left", "Right", "EntryGap", "GapChanges", "GapsInBeats", "RelativeBeatsAndHands", sep="\t")
        for row in review(chart, start, end, bar):
            print(*row, sep="\t")
    except (OSError, BadZipFile, InvalidOperation, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    main()
