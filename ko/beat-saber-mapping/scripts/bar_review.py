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
                raise ValueError("ZIP 내부에서 지정한 난이도 파일 하나를 찾을 수 없습니다.")
            raw = archive.read(member)
    else:
        if path.suffix.lower() == ".zip":
            raise ValueError("ZIP은 --member로 난이도 파일명을 지정해 주세요.")
        raw = path.read_bytes()
    return json.loads(raw.decode("utf-8-sig"))


def read_chart(path, member):
    chart = read_data(path, member)
    if not (isinstance(chart, dict) and str(chart.get("version", "")).startswith("3.")
            and isinstance(chart.get("colorNotes"), list)):
        raise ValueError("colorNotes가 있는 v3 난이도 데이터만 지원합니다.")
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
        print("BPM을 대조하지 못함. 이 난이도가 적힌 Info.dat가 옆에 없음", file=sys.stderr)
    elif not math.isclose(actual, bpm, rel_tol=1e-4):
        raise ValueError(f"--bpm {bpm:g}가 {path.name}의 Info.dat 기본 BPM {actual:g}와 다릅니다. {actual:.10g}을 쓰세요. "
                         "변속은 도구가 bpmEvents에서 읽습니다.")


def attacks(chart):
    result = defaultdict(lambda: defaultdict(list))
    for note in chart["colorNotes"]:
        if not isinstance(note, dict):
            raise ValueError("노트가 객체 형식이어야 합니다.")
        beat = Decimal(str(note.get("b", 0)))
        hand, direction = note.get("c", 0), note.get("d", 0)
        if not beat.is_finite() or hand not in (0, 1) or direction not in range(9):
            raise ValueError("잘못된 박, 손 또는 화살표가 있습니다.")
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
    parser.add_argument("--member", help="ZIP 내부의 난이도 파일명")
    parser.add_argument("--start", required=True, help="확인한 첫 마디 시작 박")
    parser.add_argument("--end", required=True, help="끝 박, 미포함")
    parser.add_argument("--bar", default="4", help="맵 박 단위의 마디 길이")
    args = parser.parse_args()
    try:
        start, end, bar = map(Decimal, (args.start, args.end, args.bar))
        if not all(t.is_finite() for t in (start, end, bar)) or end <= start or bar <= 0 or start + bar <= start:
            raise ValueError("시작 박보다 큰 끝 박과 양수 마디 길이를 지정해 주세요.")
        chart = read_chart(args.path, args.member)
        print("시작박", "끝박", "타격시점", "왼손", "오른손", "진입간격", "간격변화수", "간격(박)", "상대박과손", sep="\t")
        for row in review(chart, start, end, bar):
            print(*row, sep="\t")
    except (OSError, BadZipFile, InvalidOperation, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    main()
