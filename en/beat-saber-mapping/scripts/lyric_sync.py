"""Turn local caption, LRC or ASR evidence into candidate map cues. No automatic approval."""
import argparse
from difflib import SequenceMatcher
from html import unescape
import json
import math
from pathlib import Path
import re
import sys
import unicodedata

if __package__:
    from .music_analysis import clock, clock_options
else:
    from music_analysis import clock, clock_options


STAMP = r"(?:\d+:)?\d+:\d{2}(?:[.,]\d+)?"


def seconds(stamp):
    result = 0
    for part in stamp.replace(",", ".").split(":"):
        result = 60 * result + float(part)
    return result


def lrc_seconds(stamp):
    # Three bare numbers are minutes, seconds and hundredths. With a fraction, the first is hours.
    parts = stamp.split(":")
    return seconds(":".join(parts[:2])+"."+parts[2] if len(parts) == 3 and parts[2].isdigit() else stamp)


def timed(path, words=False):
    data = path.read_text(encoding="utf-8-sig")
    kind = path.suffix.lower()
    if kind == ".lrc":
        offsets = re.findall(r"\[offset:\s*([+-]?\d+)\s*\]", data, re.I)
        # Standard positive LRC offset advances display.
        offset = int(offsets[-1])/1000 if offsets else 0
        for line in data.splitlines():
            stamps = list(re.finditer(r"\[(" + STAMP + r")\]", line))
            if stamps:
                text = re.sub(r"<" + STAMP + r">", "", line[stamps[-1].end():]).strip()
                if text:
                    for match in stamps:
                        yield lrc_seconds(match[1])-offset, None, text
    elif kind in (".vtt", ".srt"):
        for block in re.split(r"\n[ \t]*\n", data.strip()):
            lines = block.strip().splitlines()
            if not lines or lines[0] == "NOTE" or lines[0].startswith(("NOTE ", "STYLE", "REGION")):
                continue
            for i, line in enumerate(lines[:2]):
                match = re.match(r"(" + STAMP + r")\s+-->\s+(" + STAMP + r")", line.strip())
                if match:
                    text = unescape(re.sub("<[^>]*>", "", " ".join(lines[i+1:]))).strip()
                    if text:
                        yield seconds(match[1]), seconds(match[2]), text
                    break
                if "-->" in line:
                    raise ValueError("Unrecognized cue timing: " + line[:60])
    elif kind == ".json":
        for segment in json.loads(data)["segments"]:
            if words:
                for word in segment["words"]:
                    if isinstance(word, list):
                        text, start, end = word[:3]
                    else:
                        text, start, end = word["word"], word["start"], word["end"]
                    if text.strip():
                        yield float(start), float(end), text.strip()
            elif segment["text"].strip():
                yield float(segment["start"]), float(segment["end"]), segment["text"].strip()
    else:
        raise ValueError("Use UTF-8 LRC, VTT, SRT or ASR JSON with segments")


def normalized(text):
    return "".join(c for c in unicodedata.normalize("NFKC", text).casefold() if c.isalnum())


def align(lines, cues):
    """Monotone text matches only. Retain missing lines and the source indices for comparison."""
    source = []
    for index, (_, _, text) in enumerate(cues):
        source.extend((ch, index) for ch in normalized(text))
    target = [normalized(line) for line in lines]
    matcher = SequenceMatcher(None, "".join(target), "".join(ch for ch, _ in source), autojunk=False)
    hits = {a+i: source[b+i][1] for a, b, size in matcher.get_matching_blocks() for i in range(size)}
    pos = 0
    for line, key in zip(lines, target):
        indices = [hits.get(j) for j in range(pos, pos+len(key))]
        pos += len(key)
        matched = [i for i in indices if i is not None]
        # A matching suffix cannot locate the beginning of the line.
        first = indices[0] if indices else None
        last = indices[-1] if indices else None
        yield dict(text=line, matched=len(matched), characters=len(key),
                   cueRange=[matched[0], matched[-1]] if matched else None,
                   start=cues[first][0] if first is not None else None,
                   end=cues[last][1] if last is not None else None)


def convert(args):
    if args.words and args.source.suffix.lower() != ".json":
        raise ValueError("--words needs ASR JSON with word timestamps")
    cues = sorted(timed(args.source, args.words), key=lambda c: c[0])
    if not cues:
        raise ValueError("No timed text. Check encoding, format and word timestamps")
    for start, end, _ in cues:
        if not math.isfinite(start) or (end is not None and (not math.isfinite(end) or end < start)):
            raise ValueError("Invalid source cue")
    beat = clock(args)
    intervals = None
    if args.sync:
        sync = json.loads(args.sync.read_text(encoding="utf-8-sig"))
        intervals = sync["intervals"] if sync["state"] in ("single", "partial") else []
    elif not math.isfinite(args.shift):
        raise ValueError("Choose a finite shift")
    if args.text:
        lines = [s.strip() for s in args.text.read_text(encoding="utf-8-sig").splitlines() if s.strip()]
        if not lines:
            raise ValueError("Supply one phrase per sung occurrence")
        rows = list(align(lines, cues))
    else:
        rows = [dict(start=s, end=e, text=t) for s, e, t in cues]
    for row in rows:
        start, end = row["start"], row["end"]
        row["sec"] = row["beat"] = row["endSec"] = None
        if start is None:
            row["issue"] = "missing text onset"
            continue
        shift = args.shift
        if intervals is not None:
            matches = [i for i in intervals if i["video"][0] <= start < i["video"][1]
                       and (end is None or end <= i["video"][1])]
            if len(matches) != 1:
                row["issue"] = "outside one verified interval"
                continue
            shift = -matches[0]["videoMinusAudio"]
        t = start + shift
        if t < 0 or (args.sync and t >= sync["audioSeconds"]):
            row["issue"] = "outside map"
            continue
        row["sec"] = round(t, 6)
        if end is not None:
            row["endSec"] = round(end + shift, 6)
        if beat:
            b = float(beat(t))
            if math.isfinite(b) and b >= 0:
                row["beat"] = round(b, 6)
            else:
                row["issue"] = "outside grid"
    if args.seconds:
        lo, hi = args.seconds
        if not 0 <= lo < hi:
            raise ValueError("Choose a range in map seconds")
        visible = [row for row in rows if row["sec"] is not None and lo <= row["sec"] < hi]
    else:
        visible = rows
    return dict(evidence="estimated wording and timing, check the performed order and onset",
                sourceCues=len(cues), total=len(rows), unresolved=sum("issue" in r for r in rows),
                partialText=sum(r.get("matched") != r.get("characters") for r in rows), cues=visible)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--shift", type=float, help="Map seconds minus source seconds, 0 for map-clock ASR")
    group.add_argument("--sync", type=Path, help="stage_sync.py result for this video")
    clock_options(parser)
    parser.add_argument("--words", action="store_true", help="Use individual ASR words")
    parser.add_argument("--text", type=Path, help="Match performed lines to source cues in order")
    parser.add_argument("--seconds", type=float, nargs=2, help="Show starts in this map range only")
    args = parser.parse_args()
    try:
        print(json.dumps(convert(args), ensure_ascii=False, allow_nan=False, separators=(",", ":")))
    except (KeyError, IndexError, OSError, TypeError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    main()
