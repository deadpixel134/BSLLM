"""Compare planned musical cues with packaged events. Geometry matches are review prompts."""
import argparse
from collections import Counter, defaultdict
from functools import lru_cache
import hashlib
from itertools import groupby
import json
import math
import re
import sys
import unicodedata
from pathlib import Path
from zipfile import BadZipFile, ZipFile

if __package__:
    from . import chart_checks
    from .request_scope import filled, fingerprint, parse, prose, require
    from .stage_cues import Clock
    from .stage_focus import direction
else:
    import chart_checks
    from request_scope import filled, fingerprint, parse, prose, require
    from stage_cues import Clock
    from stage_focus import direction


def number(v):
    return type(v) in (float, int) and math.isfinite(v)


STEADY = Clock(60)  # Without tempo changes an event ends at its beat plus its duration.


def tempo(info, chart):
    """The clock that tells on which beat an event ends. The game keeps the tempo of its start."""
    try:
        return Clock(info.get("_beatsPerMinute") or (info.get("audio") or {}).get("bpm"), chart["bpmEvents"])
    except (KeyError, TypeError, ValueError):  # No v3 tempo changes, or a list that the chart checks cannot read either.
        return STEADY


def valid_target(value, text=False):
    if value == "cinema":
        return True
    kind, sep, tag = str(value).partition(":")
    return sep and filled(tag) and (kind in ("track", "asset") or
                                   (not text and kind in ("light", "group") and tag.isdecimal()))


def letters(text):
    """Line wraps, spacing, case and punctuation can change with typography."""
    return "".join(c for c in unicodedata.normalize("NFC", text).casefold()
                   if not c.isspace() and not unicodedata.category(c).startswith("P"))


LYRICS = "lyrics"
REACH = 4  # Beats between a vocal and its lettering. Entrances rarely land on the syllable itself.
JOIN = 4   # One sung line may be split over this many captions, or the other way round.
SPAN = 8   # Every piece of a joined line starts within two 4/4 bars. Longer lines need their own sung entries.
FAINT, CLEAR = .2, .5  # Share of a source line's words found together. Below the first it is missing, up to the second it differs.
# Spacing differs between writers of Korean, Japanese, Chinese or Thai, so those are compared letter by letter.
UNSPACED = r"\u0e00-\u0eff\u1100-\u11ff\u1780-\u17ff\u2e80-\ud7ff\uf900-\ufaff\U00020000-\U0003ffff"
WORD = re.compile(rf"(?=[^\W_])(?:[{UNSPACED}]|[^\W_{UNSPACED}]+)")
# Time stamps, [section names] and repeat counts such as (x4) are written beside the lyrics, not sung.
UNSUNG = re.compile(r"\[[^\]]*\]|<[^>]*>|\u3010[^\u3011]*\u3011|\(?\s*(?:[x\u00d7*]\s*\d+|\d+\s*[x\u00d7])\s*\)?\s*$", re.I)


def lyric_lines(folder, name, kind, empty=False):
    """Read private lyric text from the work folder. Callers only get text for matching, never for records."""
    path = folder / LYRICS / f"{name[:-4]}.{kind}.json"
    label = f"{LYRICS}/{path.name}"
    purpose = ("every line sung in the map recording, returns included" if kind == "sung"
               else "every line read back from the finished stage")
    if empty:
        purpose = "no lines and the checked range where no vocals were found"
    require(path.is_file() and not path.is_symlink(),
            f"Missing {label}. List {purpose}. See references/stage-review.md")
    data = parse(path.read_bytes(), path.name)
    entries, sizes = data.get("lines"), (2,) if kind == "sung" else (3, 4, 5)
    require(isinstance(entries, list) and (entries or empty), f"{label}: list {purpose}")
    lines, last = [], 0
    for i, entry in enumerate(entries, 1):
        require(isinstance(entry, list) and len(entry) in sizes and number(entry[0]) and entry[0] >= last
                and (entry[1] is None or filled(entry[1]) and letters(entry[1])),
                f"{label} line {i}: use [map beat, full phrase or null"
                + ("]" if kind == "sung" else ", target, beat it leaves, beat its last word is in (the last two optional)]")
                + " in map order")
        require(kind == "sung" or valid_target(entry[2], True), f"{label} line {i}: bind it to lettering or Cinema")
        require(all(number(q) and q > entry[0] for q in entry[3:4]), f"{label} line {i}: a line leaves after the beat it starts on")
        require(all(number(q) and entry[0] <= q < entry[3] for q in entry[4:]),
                f"{label} line {i}: the beat its last word is in comes after the line starts and before it leaves")
        last = entry[0]
        lines.append((last, None if entry[1] is None else letters(entry[1]), *entry[2:3]))
    return data, lines, digest(path)


def align(sung, shown):
    """Pair both lists in order. Return the sung lines not displayed, stray captions and unread lines."""
    n, m = len(sung), len(shown)
    best = [[0]*(m+1) for _ in range(n+1)]
    move = [[None]*(m+1) for _ in range(n+1)]

    def joined(lines):
        return None if any(q[1] is None for q in lines) else "".join(q[1] for q in lines)

    def together(i, a, j, b):
        """Every piece belongs to this phrase in time, not only the first one."""
        start, shown_at = sung[i][0], shown[j][0]
        following = next((q[0] for q in sung[i+a:] if q[0] > sung[i+a-1][0]), math.inf)
        return (sung[i+a-1][0] <= shown_at+SPAN and
                all(q[0] <= start+SPAN and q[0] < following for q in shown[j+1:j+b]))

    for i in range(n, -1, -1):
        for j in range(m, -1, -1):
            options = []
            if i < n:
                options.append((best[i+1][j], (1, 0)))
            if j < m:
                options.append((best[i][j+1], (0, 1)))
            if i < n and j < m and abs(sung[i][0]-shown[j][0]) <= REACH:
                if sung[i][1] is None or shown[j][1] is None:
                    options.append((best[i+1][j+1]+3, (1, 1)))
                for a, b in [(k, 1) for k in range(1, JOIN+1)]+[(1, k) for k in range(2, JOIN+1)]:
                    if i+a <= n and j+b <= m:
                        text = joined(sung[i:i+a])
                        if text is not None and text == joined(shown[j:j+b]) and together(i, a, j, b):
                            options.append((best[i+a][j+b]+2*(a+b), (a, b)))
            if options:
                best[i][j], move[i][j] = max(options, key=lambda x: x[0])
    missing, stray, unread = [], [], []
    i = j = 0
    while move[i][j]:
        a, b = move[i][j]
        if not b:
            (unread if sung[i][1] is None else missing).append(i)
        elif not a:
            stray.append(j)
        elif sung[i][1] is None or shown[j][1] is None:
            unread.append(i)
        i, j = i+a, j+b
    return missing, stray, unread


def tokens(text):
    return WORD.findall(unicodedata.normalize("NFKC", text).casefold().replace("'", "").replace("\u2019", ""))


def source_rows(text):
    """(row number, words) of every row with lyrics. Caption files add numbers and times between them."""
    rows = text.split("\n")
    first = next((i for i, row in enumerate(rows) if "-->" in row), 0) if rows[0].startswith("WEBVTT") else 0
    found = []
    for i, row in enumerate(rows):
        timing = "-->" in row or row.strip().isdecimal() and "-->" in "".join(rows[i+1:i+2])
        words = tokens(UNSUNG.sub("", unicodedata.normalize("NFKC", row)))
        if i >= first and not timing and words:
            found.append((i+1, words))
    return found


@lru_cache(maxsize=4)  # The record check and the package check ask for the same comparison.
def word_shares(source, sung):
    """For every source line, the share of its words that the sung list holds together in the same order, and the
    sung lines that hold them. A longest common subsequence in which going on from a match beats starting anew."""
    a = [(word, i) for i, line in enumerate(source) for word in line]
    b = [(word, j) for j, line in enumerate(sung) for word in line]
    n, m = len(a), len(b)
    below, moves = [0]*(m+1), [bytearray(m+1)]  # 0 leaves out a source word, 1 a sung word, 2 pairs them.
    for i in range(n-1, -1, -1):
        row, move, after, word = [0]*(m+1), bytearray(m+1), moves[-1], a[i][0]
        for j in range(m-1, -1, -1):
            row[j], move[j] = (below[j], 0) if below[j] >= row[j+1] else (row[j+1], 1)
            if word == b[j][0]:
                paired = below[j+1] + (4 if after[j+1] == 2 else 3)
                if paired >= row[j]:
                    row[j], move[j] = paired, 2
        below = row
        moves.append(move)
    moves.reverse()
    hits, i, j = [[] for _ in source], 0, 0
    while i < n and j < m:
        step = moves[i][j]
        if step == 2:
            hits[a[i][1]].append(j)
        i, j = i+(step != 1), j+(step != 0)
    shares = []
    for line, found in zip(source, hits):
        # Words picked up here and there do not count, only the densest stretch.
        near = max(([x for x in found if x0 <= x < x0+len(line)*1.5+2] for x0 in found), key=len, default=[])
        shares.append((len(near)/len(line), [b[x][1] for x in near]))
    return shares


def listed(numbers):
    """1-2, 5 for ordered row numbers."""
    runs = []
    for n in numbers:
        if runs and n == runs[-1][1]+1:
            runs[-1][1] = n
        else:
            runs.append([n, n])
    return ", ".join(f"{a}" if a == b else f"{a}-{b}" for a, b in runs)


def lyric_source(folder, name, data, required):
    """Compare the sung list with the text it was taken from. A line lost from both lyric files is still in there.
    Return a hash and row numbers, no text. Stages started before this rule may have no source."""
    label, record = f"{LYRICS}/{name[:-4]}", data.get("source")
    if record is None and not required:
        return None
    require(isinstance(record, dict) and record.keys() <= {"from", "leftOut", "searched"} and "from" in record
            and (filled(record["from"]) or record["from"] is None and prose(record.get("searched"))),
            f'{label}.sung.json: say in source where the words came from. {{"from": "site and page"}} with that text in '
            f'{label}.source.txt, or {{"from": null, "searched": "places you looked"}} when nobody published them')
    if record["from"] is None:
        return dict(searched=record["searched"].strip())
    path = folder / LYRICS / f"{name[:-4]}.source.txt"
    require(path.is_file() and not path.is_symlink(),
            f"Missing {label}.source.txt. Save the lyrics found at source.from in it as they are, one line per row")
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError(f"{label}.source.txt: save it as UTF-8") from None
    try:
        packed = isinstance(json.loads(text), (dict, list))
    except ValueError:
        packed = False
    require(not packed, f"{label}.source.txt: save the lyrics themselves with one line per row, not the JSON around them")
    left, last = record.get("leftOut", []), text.count("\n")+1
    require(isinstance(left, list) and all(
        isinstance(q, list) and len(q) == 3 and type(q[0]) is type(q[1]) is int and 0 < q[0] <= q[1] <= last and prose(q[2])
        for q in left), f"{label}.sung.json: source.leftOut lists [first row, last row, reason] of {label}.source.txt")
    rows = [(n, words) for n, words in source_rows(text) if not any(a <= n <= b for a, b, _ in left)]
    require(rows, f"{label}.source.txt: no lyrics to compare with")
    sung = data["lines"]
    shares = word_shares(tuple(tuple(words) for _, words in rows), tuple(tuple(tokens(said or "")) for _, said in sung))
    clear = [(k, held) for k, (share, held) in enumerate(shares) if share >= CLEAR]
    different, unread, lost = [], [], []
    for k, (share, _) in enumerate(shares):
        if FAINT <= share < CLEAR:
            different.append(rows[k][0])
        elif share < FAINT:
            before = max((held[-1] for q, held in clear if q < k), default=-1)
            after = min((held[0] for q, held in clear if q > k), default=len(sung))
            if any(said is None for _, said in sung[before+1:after]):
                unread.append(rows[k][0])
            else:
                lost.append((rows[k][0], before, after))
    parts = []
    for (before, after), group in groupby(lost, key=lambda q: q[1:]):
        around = ([f"after beat {sung[before][0]:g}"] if before >= 0 else []) + (
            [f"before beat {sung[after][0]:g}"] if after < len(sung) else [])
        parts.append(f"row {listed([q[0] for q in group])}" + (f" ({' and '.join(around)})" if around else ""))
    require(not lost, f"{label}.sung.json lacks lines of {label}.source.txt: " + "; ".join(parts) + ". Listen there again. "
            "Add what is sung to both lyric files, keep what you cannot make out as null, or list rows that this "
            "recording does not sing in source.leftOut as [first row, last row, reason]")
    return dict(rows=len(rows), text=digest(path), different=different, unread=unread, leftOut=left)


def lyric_check(folder, name, mode, sourced=False):
    """Compare the recording's own lyric file with a separate reading of the finished stage, and with the text it was
    taken from. Return hashes and line numbers for the review, plus cues for the package check. No text."""
    data, sung, source = lyric_lines(folder, name, "sung", empty=mode == "instrumental")
    audio = data.get("audio")
    require(filled(audio) and len(audio) == 64 and all(c in "0123456789abcdef" for c in audio.lower()),
            f"{LYRICS}/{name[:-4]}.sung.json: set audio to the SHA-256 of the recording these lines were checked against")
    if mode == "instrumental":
        require(not sung, "A song with sung lines is not instrumental. Show them, or keep unread ones as null")
        proof = data.get("checked")
        require(isinstance(proof, dict) and proof.keys() == {"from", "to", "how", "finding"}
                and number(proof["from"]) and number(proof["to"]) and 0 <= proof["from"] < proof["to"]
                and proof["how"] in ("listened", "analyzed") and prose(proof["finding"]),
                f"{LYRICS}/{name[:-4]}.sung.json: show that the recording has no vocals. Use lines [] and checked with "
                "from and to in seconds of the packaged song, how (listened or analyzed) and the finding")
        return dict(lines=0, unread=[], sung=source, shown=None,
                    checked=[proof["from"], proof["to"], proof["how"]]), [], audio.lower()
    origin = lyric_source(folder, name, data, sourced)
    if mode == "uncertain":
        known = [f"line {i} (beat {q[0]:g})" for i, q in enumerate(sung, 1) if q[1] is not None]
        require(not known, "Show the lines you could identify instead of marking the song uncertain: " + ", ".join(known))
        shown, reading = [], None
    else:
        _, shown, reading = lyric_lines(folder, name, "shown")
        require((mode == "stage") == any(q[2] != "cinema" for q in shown),
                "Use stage for original lettering including mixed playback, video for Cinema alone")
    missing, stray, unread = align(sung, shown)
    if missing or stray:
        near = {i for i in missing if any(abs(sung[i][0]-shown[j][0]) <= REACH for j in stray)}
        parts = [f"sung line {i+1} at beat {sung[i][0]:g} " +
                 ("shows only part of the phrase or other words" if i in near else "is not displayed")
                 for i in missing]
        parts += [f"displayed line {j+1} at beat {shown[j][0]:g} is not in the sung list at that time" for j in stray
                  if not any(abs(sung[i][0]-shown[j][0]) <= REACH for i in near)]
        raise ValueError(f"Lyrics do not match in {LYRICS}/{name[:-4]}: " + "; ".join(parts) + ". Pieces of one line "
                         f"start within {SPAN} beats of it and before the next line. Split a longer line in both files")
    record = dict(lines=len(sung), unread=[[i+1, sung[i][0]] for i in unread], sung=source, shown=reading)
    if "estimated" in data:
        guessed = data["estimated"]
        require(guessed == "all" or isinstance(guessed, list) and len(set(map(str, guessed))) == len(guessed)
                and all(type(n) is int and 0 < n <= len(sung) for n in guessed),
                f"{LYRICS}/{name[:-4]}.sung.json: estimated is \"all\" or the numbers of the lines whose time was not "
                "fitted by ear, [] when every line was heard")
        record["estimated"] = [[i, q[0]] for i, q in enumerate(sung, 1) if guessed == "all" or i in guessed]
    if origin is not None:
        record["source"] = origin
    return record, [[q[0], q[2]] for q in shown], audio.lower()


def shapes_missing(folder, name, *sources):
    """Every letter needs at least one shape of its own. Return a line that cannot be spelled with everything this
    difficulty holds. Prefabs, copied scenery and Cinema can carry text that the file does not show."""
    count = 0
    for chart in sources:
        if not str(chart.get("version", "")).startswith("3."):
            return None
        custom = chart.get("customData") or {}
        if any(e.get("t") in ("InstantiatePrefab", "AssignObjectPrefab") for e in custom.get("customEvents") or ()):
            return None
        for item in custom.get("environment") or ():
            if "geometry" not in item and (item.get("duplicate") or item.get("track")):
                return None
            count += (item.get("duplicate") or 0) + 1 if "geometry" in item else 0
        count += sum(len(custom.get(key) or ()) for key in ("fakeObstacles", "fakeColorNotes", "fakeBombNotes", "fakeBurstSliders"))
        count += sum(len(chart.get(key) or ()) for key in ("obstacles", "bombNotes", "sliders", "burstSliders"))
        count += sum(bool((q.get("customData") or {}).keys() - {"track", "color"}) for q in chart.get("colorNotes") or ())
    _, shown, _ = lyric_lines(folder, name, "shown")
    return next(((i, q[0], len(q[1]), count) for i, q in enumerate(shown, 1)
                 if q[1] and q[2].startswith("track:") and len(q[1]) > count), None)


def lyric_status(mode, record, times=None, measured=True, ending="", guessed=None):
    """Words for the person who will play the map. Say what the two lists prove and what nobody checked by eye or ear."""
    if mode == "omit":
        return "lyrics omitted on request"
    if mode == "instrumental":
        first, last, how = record["checked"]
        span = f"{int(first//60)}:{int(first%60):02d}-{int(last//60)}:{int(last%60):02d}"
        if not measured:
            return f"instrumental not verified, recording length unreadable (recorded range {span})"
        return (f"recorded as instrumental, listened to {span}" if how == "listened" else
                f"estimated as instrumental, {span} analyzed with tools only")
    total, unread = record["lines"], record["unread"]
    rough = record.get("estimated")
    if rough is None:
        ending += ". Timing unverified: no note on whether it was matched by ear"
    elif rough:
        ending += f". Estimated timing on {len(rough)} lines" + ("" if len(rough) == total else ": " + ", ".join(
            chart_checks.minute(guessed[k]) if guessed else f"beat {beat:g}" for k, (_, beat) in enumerate(rough)))
    elif total:
        ending += ". All timing recorded as matched by ear"
    origin = record.get("source")
    if origin is None:
        ending += ". Source unverified: no note on where the words came from"
    elif "searched" in origin:
        ending += ". No published source found. Looked in: " + origin["searched"]
    else:
        notes = [f"{label} {listed(origin[key])}" for key, label in
                 (("different", "other words in rows"), ("unread", "at an unread place: rows")) if origin[key]]
        notes += [f"left out rows {listed(range(a, b+1))} ({reason.strip()})" for a, b, reason in origin["leftOut"]]
        ending += f". Compared with {origin['rows']} source lines: " + ("; ".join(notes) or "none missing")
    ending += ". Not checked by code: letter shapes, " + (
        "lines absent from the source, repeats it shortens" if "rows" in (origin or ()) else
        "lines absent from the reference lyrics")
    if not unread:
        return f"all {total} reference lines placed" + ending
    spots = []
    for k, (line, beat) in enumerate(unread):
        clock = f"{int(times[k]//60)}:{int(times[k]%60):02d}, " if times else ""
        spots.append(f"line {line} ({clock}beat {beat:g})")
    return f"partly unverified ({len(unread)} of {total} lines): " + ", ".join(spots) + ending


# Everything named coverage below belongs to packages approved before lyric files existed.
# Only stage_review.py --recheck reads it.
def lyric_reference(phrases):
    """One (map beat, full phrase) per vocal occurrence, including reprises. Keep no text."""
    lines = []
    for beat, text in phrases:
        require(number(beat) and beat >= 0 and (not lines or beat >= lines[-1][0]) and filled(text),
                "Use the complete vocal lines in map order")
        words = letters(text)
        require(words, "Missing lyric text at a vocal cue")
        lines.append([float(beat), words])
    require(lines, "Include the first through last sung lines, with every return")
    return dict(lines=len(lines), source=fingerprint(lines), beats=fingerprint([b for b, _ in lines]))


def lyric_output(placements):
    """Read (map beat, displayed phrase, target) from final placement data or verified video."""
    cues = []
    lines = []
    for beat, text, target in placements:
        require(valid_target(target, True), "Bind each displayed phrase to lettering or Cinema")
        cues.append([beat, target])
        lines.append((beat, text))
    return dict(shown=lyric_reference(lines)["source"], cues=cues)


def check_coverage(voice, complete):
    coverage = voice.get("coverage")
    if voice["mode"] not in ("stage", "video"):
        require("coverage" not in voice, "Remove obsolete lyric coverage for a text-free stage")
        return
    # An initial concept can precede typesetting. Older approved packages retain their own proof.
    if "coverage" not in voice and not complete:
        return
    require(isinstance(coverage, dict), "Set lyrics.coverage from lyric_reference and lyric_output")
    n, source = coverage.get("lines"), coverage.get("source")
    require(type(n) is int and n > 0 and filled(source) and len(source) == 64
            and all(c in "0123456789abcdef" for c in source), "Use lyric_reference on the full vocal sequence")
    if not complete and "shown" not in coverage and "cues" not in coverage:
        return
    cues = coverage.get("cues")
    require(isinstance(cues, list) and len(cues) == n and coverage.get("shown") == source,
            "Compare complete phrases in order at every vocal cue. Check for keywords or missed repeats")
    last = -1
    for cue in cues:
        require(isinstance(cue, list) and len(cue) == 2 and number(cue[0]) and cue[0] >= last
                and valid_target(cue[1], True), "Use ordered [beat, words target] lyric cues")
        last = cue[0]
    require(fingerprint([float(b) for b, _ in cues]) == coverage.get("beats"),
            "Lyric targets must follow every original vocal cue")
    require((voice["mode"] == "stage") == any(target != "cinema" for _, target in cues),
            "Use stage for original lettering including mixed playback, video for Cinema alone")


def plan(row, *, complete=False, legacy=False):
    voice = row.get("lyrics")
    require(isinstance(voice, dict) and voice.get("mode") in
            ("stage", "video", "omit", "instrumental", "uncertain") and prose(voice.get("reason")),
            "Record lyrics.mode and lyrics.reason for this recording. See references/stage-review.md")
    if legacy:
        check_coverage(voice, complete)
    cues = row.get("scenes")
    require(isinstance(cues, list) and cues and prose(row.get("development")),
            "Describe the scene cues and their development or intentional continuity")
    last, words = -1, []
    for i, cue in enumerate(cues, 1):
        require(isinstance(cue, dict), f"Scene {i} needs beat, sound, change and target")
        wrong = [key for key, good in (("beat", number(cue.get("beat")) and cue["beat"] >= max(0, last)),
                                       ("sound", prose(cue.get("sound"))), ("change", prose(cue.get("change"))),
                                       ("target", valid_target(cue.get("target")))) if not good]
        require(not wrong, f"Scene {i}: check {', '.join(wrong)}. Each scene needs beat, sound, change and target in order")
        last = cue["beat"]
        if "words" in cue:
            require(valid_target(cue["words"], True), "Bind words to a track, an asset or Cinema")
            words.append(cue["words"])
        if "cinema" in (cue["target"], cue.get("words")):
            require(row["decision"] == "use", "A Cinema cue needs direct playback")
    covered = voice.get("coverage", {}).get("cues", []) if legacy else []
    if covered:
        require(row.get("decision") == "use" or all(t != "cinema" for _, t in covered),
                "A Cinema lyric cue needs direct playback")
    mode = voice["mode"]
    if not legacy and mode in ("stage", "video"):
        plain, reaction = voice.get("wordsOnly"), voice.get("withReaction")
        require(prose(plain) and prose(reaction) and plain.strip().casefold() != reaction.strip().casefold(),
                "Compare the words alone with the words plus a background reaction at one vocal cue. "
                "Describe both in lyrics.wordsOnly and lyrics.withReaction, not in the same words. "
                "The words alone may be the better answer")
        sung = [c["beat"] for c in cues if "words" in c]
        require(sung, f"lyrics.mode is {mode}, but no scene names its lettering in words")
        require(voice.get("beat") in sung,
                f"lyrics.beat is {voice.get('beat')}. Use the beat of a scene with words, "
                f"where wordsOnly and withReaction are compared: {', '.join(map(str, sung))}")
    if legacy and mode != "instrumental":
        sample = voice.get("beat")
        with_text, without = voice.get("withWords"), voice.get("withoutWords")
        require(number(sample) and any(c["beat"] == sample and
                (mode not in ("stage", "video") or "words" in c) for c in cues)
                and prose(with_text) and prose(without)
                and with_text.strip().casefold() != without.strip().casefold(),
                "Compare words with an object and a text-free option at one vocal cue. "
                "Use lyrics.beat, withWords and withoutWords")
    # A mixed stage may use Cinema for the representative line and lettering later.
    require((mode == "stage" and words and (covered or any(t != "cinema" for t in words))) or
            (mode == "video" and words and all(t == "cinema" for t in words)) or
            (mode not in ("stage", "video") and not words), "Match the lyric decision to the words cues")


def xyz(values):
    """Use the first settled key, skipping the entrance when a path supplies one."""
    if not isinstance(values, list) or not values:
        return
    v = values[min(len(values)-1, 1)] if isinstance(values[0], list) else values
    if isinstance(v, list) and len(v) >= 3 and all(map(number, v[:3])):
        return v[:3]


def numeric(value, names=None):
    """Three plain numbers, or None when a base provider or unknown operation decides them in game."""
    if not isinstance(value, list) or len(value) < 3 or not all(map(number, value[:3])):
        return None
    result = [float(v) for v in value[:3]]
    for part in value[3:]:
        if isinstance(part, list):
            op, other = (part[-1] if part else None), numeric(part)
            if other is None or op not in ("opNone", "opAdd", "opSub", "opMul", "opDiv") or op == "opDiv" and 0 in other:
                return None
            result = [dict(opNone=lambda a, b: b, opAdd=lambda a, b: a+b, opSub=lambda a, b: a-b,
                           opMul=lambda a, b: a*b, opDiv=lambda a, b: a/b)[op](a, b) for a, b in zip(result, other)]
    return result


def keys(value, library):
    """Resolve inline or named point definitions to vectors. An unreadable key stays None."""
    if isinstance(value, str):
        value = library.get(value)
    if not isinstance(value, list) or not value:
        return [None]
    return [numeric(q) for q in value] if isinstance(value[0], list) else [numeric(value)]


def player_motion(*sources, clock=STEADY):
    """Read how the player's own track, and every track above it, changes the viewing height.
    Return raised beat intervals, plus beats whose effect on the view cannot be calculated."""
    events, library = [], {}
    for chart in sources:
        custom = chart.get("customData") or chart.get("_customData") or {}
        points = custom.get("pointDefinitions", custom.get("_pointDefinitions")) or {}
        if isinstance(points, list):  # v2 keeps a list of named entries.
            points = {p.get("_name", p.get("name")): p.get("_points", p.get("points")) for p in points}
        library.update(points)
        for e in custom.get("customEvents", custom.get("_customEvents")) or ():
            data = e.get("d") or e.get("_data") or {}
            events.append((e.get("b", e.get("_time", 0)), e.get("t", e.get("_type")),
                           {k.lstrip("_"): v for k, v in data.items()}))
    events.sort(key=lambda e: e[0])
    # Hand targets move sabers, not the view. Everything else can carry the head.
    view = {t for _, kind, d in events if kind == "AssignPlayerToTrack"
            and d.get("target") not in ("LeftHand", "RightHand") for t in names(d.get("track"))}
    links = [(set(names(d.get("parentTrack"))), set(names(d.get("childrenTracks"))))
             for _, kind, d in events if kind == "AssignTrackParent"]
    grown = True
    while grown:
        above = {p for parents, children in links if children & view for p in parents} - view
        view |= above
        grown = bool(above)
    raised, unclear = [], []
    for track in sorted(view):
        for prop, rest in (("position", 0), ("localPosition", 0), ("scale", 1)):
            since = None
            for beat, kind, d in events:
                if kind != "AnimateTrack" or prop not in d or track not in names(d.get("track")):
                    continue
                values = keys(d[prop], library) if d[prop] is not None else [[rest]*3]
                if None in values:
                    unclear.append((beat, prop))
                    continue
                span = d.get("duration") or 0
                end = clock.reach(beat, span*(1+(d.get("repeat") or 0)) if number(span) else 0)
                off = [abs(v[1]-rest) > .001 for v in values]
                if any(off) and since is None:
                    since = beat
                if since is not None and not off[-1]:
                    raised.append((since, end))
                    since = None
                if prop != "scale" and any(abs(v[k]) > .001 for v in values for k in (0, 2)):
                    unclear.append((beat, "sideways or forward"))
            if since is not None:
                raised.append((since, math.inf))
        for beat, kind, d in events:
            if kind == "AnimateTrack" and track in names(d.get("track")):
                for prop in ("rotation", "localRotation", "offsetPosition", "offsetWorldRotation"):
                    if prop in d and any(v is None or any(abs(x) > .001 for x in v) for v in keys(d[prop], library)):
                        unclear.append((beat, prop))
    return sorted(set(raised)), sorted(set(unclear))


CURVES = dict(Quad=lambda t: t**2, Cubic=lambda t: t**3, Quart=lambda t: t**4, Quint=lambda t: t**5,
              Sine=lambda t: 1-math.cos(t*math.pi/2), Circ=lambda t: 1-math.sqrt(1-t*t),
              Expo=lambda t: t and 2**(10*(t-1)), Back=lambda t: t**3-t*math.sin(t*math.pi),
              Elastic=lambda t: math.sin(6.5*math.pi*t)*2**(10*(t-1)),
              Bounce=lambda t: 1-next(121*(u-c)**2/16+d for u in [1-t] for c, d, end in (
                  (0, 0, 4/11), (6/11, 3/4, 8/11), (9/11, 15/16, 10/11), (21/22, 63/64, 2)) if u < end))
VIEW = math.tan(math.radians(60))  # Wider than a headset shows while facing the notes.
AHEAD = (0, 10, 40)  # Metres. Scenery that shared space with a scene stood somewhere in this stretch.


def eased(name, t):
    """Heck easing names. Everything else stays linear."""
    for prefix, curve in (("easeInOut", lambda f: f(2*t)/2 if t < .5 else 1-f(2-2*t)/2),
                          ("easeIn", lambda f: f(t)), ("easeOut", lambda f: 1-f(1-t))):
        if name.startswith(prefix) and name[len(prefix):] in CURVES:
            return curve(CURVES[name[len(prefix):]])
    return float(t >= 1) if name == "easeStep" else t


def sampled(value, library, u):
    """Read a point definition at normalized time u. None when the game decides a key."""
    if isinstance(value, str):
        value = library.get(value)
    if not isinstance(value, list) or not value:
        return None
    if not isinstance(value[0], list):
        return numeric(value)
    rows = [(next((q for q in key[3:] if number(q)), 0), numeric(key), [q for q in key[3:] if isinstance(q, str)])
            for key in value]
    after = next((i for i, row in enumerate(rows) if row[0] > u), len(rows))
    if after in (0, len(rows)):
        return rows[min(after, len(rows)-1)][1]
    (a, p, _), (b, q, marks) = rows[after-1:after+1]
    if p is None or q is None:
        return None
    t = eased(next((m for m in marks if m.startswith("ease")), "easeLinear"), (u-a)/(b-a))
    if "splineCatmullRom" not in marks:
        return [x+(y-x)*t for x, y in zip(p, q)]
    o, r = rows[max(after-2, 0)][1], rows[min(after+1, len(rows)-1)][1]
    return None if o is None or r is None else [
        (2*x+(y-w)*t+(2*w-5*x+4*y-z)*t*t+(3*x-w-3*y+z)*t**3)/2 for w, x, y, z in zip(o, p, q, r)]


def turned(point, angles):
    """Unity applies Euler rotations Z, X, Y."""
    x, y, z = point
    a, b, c = map(math.radians, angles)
    x, y = x*math.cos(c)-y*math.sin(c), x*math.sin(c)+y*math.cos(c)
    y, z = y*math.cos(a)-z*math.sin(a), y*math.sin(a)+z*math.cos(a)
    return x*math.cos(b)+z*math.sin(b), y, z*math.cos(b)-x*math.sin(b)


def scene_spans(events, kinds, clock=STEADY):
    """Beats in which Vivify objects exist, from creation to DestroyObject. An open end lasts to the end of the song.
    Time spent waiting invisibly inside a prefab counts, because the file cannot show it."""
    spans, events = [], [e for e in events if number(e.get("b"))]
    for e in events:
        d = e.get("d") or {}
        if e.get("t") == "InstantiatePrefab":
            ends = [q["b"] for q in events if q.get("t") == "DestroyObject" and q["b"] >= e["b"]
                    and d.get("id") in names((q.get("d") or {}).get("id"))]
            spans.append((e["b"], min(ends, default=math.inf)))
    if not spans:
        spans = [(e["b"], clock.reach(e["b"], e["d"]["duration"])) for e in events
                 if e.get("t") == "Blit" and (e.get("d") or {}).get("duration")]
    return spans or [(min((e["b"] for e in events if e.get("t") in kinds), default=0), math.inf)]


def scenery(chart, name, spans, clock=STEADY):
    """Where a named environment structure can still be seen while Vivify scenes run.
    Return None when it is off, else {"seen": beat ranges, "unknown": beat ranges}. A moved structure is never proven
    off: its mesh is not in the file. It is seen while the moved spot stays in the forward view, else unknown."""
    custom = chart.get("customData") or {}
    library = custom.get("pointDefinitions") or {}
    events = sorted((e for e in custom.get("customEvents") or () if number(e.get("b"))), key=lambda e: e["b"])
    lanes, links = defaultdict(list), defaultdict(list)
    for e in events:
        d = e.get("d") or {}
        if e.get("t") == "AnimateTrack":
            for track in names(d.get("track")):
                for prop in ("scale", "position", "localPosition", "rotation", "localRotation"):
                    if prop in d and not (isinstance(d[prop], str) and d[prop] not in library):
                        lanes[track, prop].append((e["b"], d, d[prop]))
        if e.get("t") == "AssignTrackParent":
            for track in names(d.get("childrenTracks")):
                links[track].append((e["b"], d.get("parentTrack")))

    def value(track, prop, beat):
        """False when never set, None when it cannot be read."""
        row = next((r for r in reversed(lanes[track, prop]) if r[0] <= beat), None)
        if row is None:
            return False
        start, d, points = row
        span, cycles = d.get("duration") or 0, 1+(d.get("repeat") or 0)
        u = 1 if not span or beat >= clock.reach(start, span*cycles) else clock.length(start, beat)/span % 1
        return sampled(points, library, eased(d.get("easing") or "easeLinear", u))

    def flat(size):
        return bool(size) and sum(abs(v) <= .001 for v in size) > 1

    def place(item, beat):
        """hidden, seen or unknown at one beat."""
        tracks, doubt = names(item.get("track")), False
        sizes = [v for t in tracks if (v := value(t, "scale", beat)) is not False]
        if any(map(flat, sizes)) or not sizes and flat(item.get("scale")):
            return "hidden"
        doubt = None in sizes
        spots = {p: [v for t in tracks if (v := value(t, p, beat)) is not False] for p in ("localPosition", "position")}
        own = next((v for v in spots.values() if v), None) or [
            v for p in ("localPosition", "position") if (v := numeric(item.get(p)))][:1]
        doubt |= None in own
        points = [[sum(v[i] for v in own if v)+(z if i == 2 else 0) for i in range(3)] for z in AHEAD]
        for track in tracks:
            done = {track}
            while up := next((p for b, p in reversed(links[track]) if b <= beat), None):
                size, move, turn = (next((v for p in props if (v := value(up, p, beat)) is not False), rest) for props, rest in (
                    (("scale",), (1, 1, 1)), (("localPosition", "position"), (0, 0, 0)), (("localRotation", "rotation"), (0, 0, 0))))
                if flat(size):
                    return "hidden"
                doubt |= None in (size, move, turn)
                if not doubt:
                    points = [[m+v for m, v in zip(move, turned([a*b for a, b in zip(p, size)], turn))] for p in points]
                if up in done:
                    break
                done.add(up)
                track = up
        ahead = any(p[2] > 0 and math.hypot(*direction(p)) <= VIEW for p in points)
        return "seen" if ahead and not doubt else "unknown"

    def off(item, beats):
        states = [(b, place(item, b)) for b in beats]
        return {k: [b for b, s in states if s == k] for k in ("seen", "unknown")}

    # Commands run in order. duplicate changes the copies only, and a longer path names a child.
    switched, movable = {}, []
    for item in custom.get("environment") or ():
        key = str(item.get("id") or "").replace("\\", "")
        if name not in key or ".[" in key.rpartition(name)[2]:
            continue
        if item.get("duplicate"):
            if item.get("active") is True:
                switched["copy"] = False
            continue
        if type(item.get("active")) is bool:
            switched[""] = not item["active"]
        if any(p in item for p in ("scale", "position", "localPosition")) or any(
                lanes[t, p] for t in names(item.get("track")) for p in ("scale", "position", "localPosition")) or any(
                links[t] for t in names(item.get("track"))):
            movable.append(item)
    if switched.get("") and switched.get("copy", True):
        return None
    if switched.get("copy") is False or not movable:
        return dict(seen=list(spans), unknown=[])
    chain = {t for item in movable for t in names(item.get("track"))}
    for _ in range(len(links)):
        chain |= {up for t in chain for _, up in links[t] if up}
    marks = {b for t in chain for b, _ in links[t]} | {s for span in spans for s in span if s < math.inf}
    for (track, _), rows in list(lanes.items()):
        for start, d, points in rows if track in chain else ():
            span, points = d.get("duration") or 0, library.get(points) if isinstance(points, str) else points
            steps = {i/16 for i in range(17)} | {q for key in points or () if isinstance(key, list) for q in key[3:4] if number(q)}
            marks |= {clock.reach(start, span*(i+u)) for i in range(min(1+(d.get("repeat") or 0), 64)) for u in steps}
    marks = sorted(marks)
    marks += [(a+b)/2 for a, b in zip(marks, marks[1:])] + [marks[-1]+1]
    result = dict(seen=[], unknown=[])
    for start, end in spans:
        beats = sorted({min(max(b, start+.01), end-.01) for b in marks if start-.01 <= b <= end+.01} |
                       {min(b+.01, end-.01) for b in marks if start <= b < end})
        for item in movable:
            for kind, found in off(item, beats).items():
                if found:
                    result[kind].append((start if found[0] <= beats[0] else found[0], end if found[-1] >= beats[-1] else found[-1]))
    return result if result["seen"] or result["unknown"] else None


def recurring(groups):
    """Screen for ensembles returning with the same horizontal layout and stroke angles."""
    motifs = defaultdict(list)
    seen = defaultdict(list)
    for _, points in sorted(groups.items()):
        if len(points) < 3:
            continue
        xs = [p[0] for p in points]
        span = max(xs)-min(xs)
        if span < .001:
            continue
        center = (max(xs)+min(xs))/2
        # Ignore translation, horizontal reflection, uniform scale and palette. Keep tilt.
        def shape(side):
            return tuple(sorted((round(side*10*(x-center)/span), round(abs((r+90) % 180-90)/10))
                                for x, r, _ in points))
        front, back = shape(1), shape(-1)
        sig = min(front, back)
        if sig not in motifs:
            # Allow small articulated elements to change within the same larger silhouette.
            bucket = seen[len(sig)]
            counts = Counter(sig)
            for known, sample in bucket:
                if 10*sum((sample & counts).values()) >= 9*len(sig):
                    sig = known
                    break
            else:
                if len(bucket) < 64:
                    bucket.append((sig, counts))
        motifs[sig].append((min(p[2] for p in points), front > back, center))
    result = []
    for sig, items in motifs.items():
        if len(items) < 4:
            continue
        flips = sum(a[1] != b[1] or a[2]*b[2] < -.01 for a, b in zip(items, items[1:]))
        result.append(dict(parts=len(sig), returns=len(items), opposite=flips,
                           beats=[round(it[0], 4) for it in items[:3]+items[-1:]]))
    return sorted(result, key=lambda r: -r["returns"]*r["parts"])


def names(x):
    if isinstance(x, str):
        return (x,)
    return tuple(t for t in x if isinstance(t, str)) if isinstance(x, list) else ()


def timeline(*sources, clock=STEADY):
    spans, groups = defaultdict(list), defaultdict(list)
    bindings = set()
    fixed = defaultdict(list)
    repeats, parenting = defaultdict(dict), []
    for chart in sources:
        custom = chart.get("customData") or chart.get("_customData") or {}
        for field in ("environment", "_environment", "fakeObstacles", "fakeColorNotes",
                      "fakeBombNotes", "fakeBurstSliders"):
            for obj in custom.get(field, []):
                meta = obj.get("customData", obj.get("_customData", obj))
                tracks = names(meta.get("track", meta.get("_track")))
                bindings.update(tracks)
                if field in ("environment", "_environment"):
                    pos = xyz(meta.get("position", meta.get("_position")))
                    rot = xyz(meta.get("localRotation", meta.get("_localRotation", meta.get(
                        "rotation", meta.get("_rotation", [0, 0, 0])))))
                    if pos and rot:
                        for track in tracks:
                            fixed[track].append((pos[0], rot[2]))
        for field in ("obstacles", "_obstacles", "colorNotes", "_notes", "bombNotes"):
            for obj in chart.get(field, []):
                meta = obj.get("customData") or obj.get("_customData") or {}
                bindings.update(names(meta.get("track", meta.get("_track"))))
        for event in chart.get("basicBeatmapEvents", chart.get("_events", [])):
            t = event.get("b", event.get("_time", 0))
            spans["light:"+str(event.get("et", event.get("_type", 0)))].append((t, t))
        for field in ("lightColorEventBoxGroups", "lightRotationEventBoxGroups",
                      "lightTranslationEventBoxGroups", "vfxEventBoxGroups"):
            for event in chart.get(field, []):
                t = event.get("b", 0)
                spans["group:"+str(event.get("g", 0))].append((t, t))
        for e in custom.get("customEvents", custom.get("_customEvents", [])):
            t, kind = e.get("b", e.get("_time", 0)), e.get("t", e.get("_type"))
            d = e.get("d") or e.get("_data") or {}
            end = clock.reach(t, d.get("duration", d.get("_duration", 0)))
            tracks = names(d.get("track", d.get("_track")))
            if kind == "InstantiatePrefab":
                bindings.update(tracks)
                if filled(d.get("asset")):
                    repeats["asset:"+d["asset"]][t] = 0
            if kind == "AssignTrackParent":
                parenting.append((names(d.get("parentTrack", d.get("_parentTrack"))),
                                  names(d.get("childrenTracks", d.get("_childrenTracks")))))
            if kind in ("AnimateTrack", "AssignPathAnimation", "InstantiatePrefab"):
                for track in tracks:
                    spans["track:"+track].append((t, end))
            if filled(d.get("asset")):
                spans["asset:"+d["asset"]].append((t, end))
            if kind == "AnimateTrack" and tracks and end >= t:
                pos = xyz(d.get("position", d.get("_position")))
                rot = xyz(d.get("localRotation", d.get("_localRotation",
                          d.get("rotation", d.get("_rotation", [0, 0, 0])))))
                if pos and rot:
                    groups[round(end, 3)].append((pos[0], rot[2], t))
                elif any(k in d for k in ("scale", "_scale", "color", "_color", "localRotation", "rotation")):
                    for track in tracks:
                        for x, angle in fixed.get(track, ()):
                            groups[round(end, 3)].append((x, angle, t))
                for track in tracks:
                    repeats["track:"+track][t] = pos[0] if pos else 0
    # A parent without a bound child is not evidence of a rendered object.
    for _ in range(len(parenting)):
        before = len(bindings)
        for parent, children in parenting:
            if bindings.intersection(children):
                bindings.update(parent)
        if len(bindings) == before:
            break
    for target in list(spans):
        if target.startswith("track:") and target[6:] not in bindings:
            del spans[target]
    findings = recurring(groups)
    for name, visits in repeats.items():
        if name not in spans or len(visits) < 4:
            continue
        b = sorted(visits)
        flips = sum(visits[x]*visits[y] < -.01 for x, y in zip(b, b[1:]))
        findings.append(dict(parts=1, returns=len(b), opposite=flips, target=name, beats=b[:3]+b[-1:]))
    return spans, findings


def examine(archive, files, info, row=None, lyrics=None):
    """Check all bound difficulties, including v4's separate lightshows."""
    findings = {}
    for _, _, _, name, entry in chart_checks.bindings(info):
        data = [parse(archive.read(files[name.casefold()]), name)]
        light = entry.get("lightshowDataFilename")
        if light:
            data.append(parse(archive.read(files[light.casefold()]), light))
        spans, patterns = timeline(*data, clock=tempo(info, data[0]))
        if row:
            evidence = [(cue["beat"], cue[key]) for cue in row["scenes"]
                        for key in ("target", "words") if key in cue]
            evidence.extend(row.get("lyrics", {}).get("coverage", {}).get("cues", ()) if lyrics is None else lyrics)
            for beat, target in evidence:
                active = "cinema-video.json" in files if target == "cinema" else any(
                    a-.001 <= beat <= b+.001 for a, b in spans.get(target, ()))
                require(active, f"{name}: missing scene evidence {target} at beat {beat}. " + (
                    "A prefab counts only on the beat that creates it. Name the .mat whose value changes here, or track:name"
                    if str(target).endswith(".prefab") else "Name a target that an event moves on this beat"))
        findings[name] = patterns
    return findings


def digest(path):
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def verify(path, archive, files, info, row, lyrics=None):
    findings = examine(archive, files, info, row, lyrics)
    # Musical reprises and reflections are valid. Verify a supplied note without requiring one.
    if any(findings.values()) and "repetition" in row:
        check = row["repetition"]
        require(isinstance(check, dict) and check.get("sha256") == digest(path)
                and prose(check.get("comparison")),
                "Update the optional repetition.comparison and repetition.sha256 for this ZIP "
                "or remove the obsolete repetition entry.")
    return findings


def motion_windows(*sources, clock=STEADY):
    """Find sequences of ensemble movements despite different scenery and track names."""
    groups = defaultdict(dict)
    for chart in sources:
        custom = chart.get("customData") or chart.get("_customData") or {}
        for event in custom.get("customEvents", custom.get("_customEvents", [])):
            if event.get("t", event.get("_type")) != "AnimateTrack":
                continue
            data = event.get("d") or event.get("_data") or {}
            start = event.get("b", event.get("_time"))
            span = data.get("duration", data.get("_duration"))
            tags = names(data.get("track", data.get("_track")))
            if len(tags) != 1 or not number(start) or not number(span) or span <= 0:
                continue
            for name in ("position", "offsetPosition", "_position"):
                line = data.get(name)
                if not isinstance(line, list) or len(line) < 3:
                    continue
                if not all(isinstance(k, list) and len(k) >= 4 and all(map(number, k[:4])) for k in line):
                    continue
                groups[round(clock.reach(start, span), 3), name.lstrip("_"), len(line)][tags[0]] = (start, line)

    streams = defaultdict(list)
    for (_, prop, count), group in sorted(groups.items()):
        if len(group) < 3:
            continue
        start = min(t for t, _ in group.values())
        for axis in range(3):
            centers = [sum(line[j][axis] for _, line in group.values())/len(group) for j in range(count)]
            steps = [b-a for a, b in zip(centers, centers[1:])]
            peak = max(map(abs, steps))
            if peak < .25:
                continue
            # Normalise distance and horizontal reflections. Keep the changes of direction and depth.
            sign = -1 if axis == 0 and max(steps, key=abs) < 0 else 1
            profile = tuple(round(8*sign*(x/peak)) for x in steps)
            if sum(bool(v) for v in profile) >= 2:
                streams[prop, "xyz"[axis]].append((start, profile))

    for kind, chain in streams.items():
        chain.sort()
        for i in range(len(chain)-5):
            block = chain[i:i+6]
            pattern = tuple(line for _, line in block)
            if len(set(pattern)) > 1 and len({t for t, _ in block}) == len(block):
                yield (kind, pattern), [t for t, _ in block]


def shared_motion(entries):
    """Return representative common runs across recordings. Nothing here assigns an artistic grade."""
    coverage, matches, tracks = {}, defaultdict(dict), {}
    for label, recording, path in entries:
        require(label not in coverage, f"Duplicate comparison input {label}")
        coverage[label] = {}
        tracks[label] = recording
        cache = {}
        with ZipFile(path) as z:
            files = chart_checks.map_files(z)
            info = parse(z.read(files["info.dat"]), "Info.dat")
            for _, _, _, name, entry in chart_checks.bindings(info):
                data = [parse(z.read(files[name.casefold()]), name)]
                light = entry.get("lightshowDataFilename")
                if light:
                    data.append(parse(z.read(files[light.casefold()]), light))
                events = [q.get("customData") or q.get("_customData") or {} for q in data]
                events.append(data[0].get("bpmEvents"))
                stamp = hashlib.sha256(json.dumps(events, separators=(",", ":")).encode()).digest()
                if stamp not in cache:
                    cache[stamp] = list(motion_windows(*data, clock=tempo(info, data[0])))
                coverage[label][name] = len(cache[stamp])
                for key, beats in cache[stamp]:
                    found = matches[key].setdefault(label, dict(song=label, chart=name, beats=beats, occurrences=0))
                    if found["chart"] == name:
                        found["occurrences"] += 1

    # Prefer the most widespread runs. Show the first time of each movement for listening.
    def breadth(pair):
        return len({tracks[k] for k in pair[1]})

    seen, samples = set(), []
    for (kind, pattern), group in sorted(matches.items(), key=breadth, reverse=True):
        if len({tracks[k] for k in group}) < 2 or all((kind, k) in seen for k in group):
            continue
        seen.update((kind, k) for k in group)
        samples.append(dict(property=kind[0], axis=kind[1], steps=pattern, examples=list(group.values())))
    return dict(windows=coverage, shared=samples,
                scope="Review matching movement in context. Position keys only. Zero windows give no evidence.")


def main():
    p = argparse.ArgumentParser(description="Inspect supported animated outlines in a finished ZIP")
    p.add_argument("zip", type=Path)
    p.add_argument("--compare", nargs="+", type=Path, help="Compare ensemble motion before approval")
    args = p.parse_args()
    try:
        if args.compare:
            items = []
            for path in [args.zip, *args.compare]:
                with ZipFile(path) as z:
                    files = chart_checks.map_files(z)
                    info = parse(z.read(files["info.dat"]), "Info.dat")
                    audio = info.get("_songFilename") or (info.get("audio") or {}).get("songFilename")
                    require(filled(audio), "Missing song audio")
                    with z.open(files[audio.casefold()]) as stream:
                        items.append((str(path), hashlib.file_digest(stream, "sha256").hexdigest(), path))
            print(json.dumps(shared_motion(items), ensure_ascii=False, indent=2))
            return
        with ZipFile(args.zip) as z:
            files = chart_checks.map_files(z)
            info = parse(z.read(files["info.dat"]), "Info.dat")
            print(json.dumps(dict(sha256=digest(args.zip), candidates=examine(z, files, info)),
                             ensure_ascii=False, indent=2))
    except (ValueError, KeyError, OSError, TypeError, OverflowError, BadZipFile) as error:
        p.error(str(error))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    main()
