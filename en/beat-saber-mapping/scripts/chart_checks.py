"""Read actual Info.dat bindings and check any explicit per-variant requirements."""
from collections import Counter
from difflib import get_close_matches
from fractions import Fraction
import hashlib
import io
import json
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
import wave

if __package__:
    from . import difficulty_gap, stage_media
    from .stage_cues import Clock
    from .request_scope import filled, filename, fingerprint, interval, label_key, parse, positive, private_record, require
else:
    import difficulty_gap
    import stage_media
    from stage_cues import Clock
    from request_scope import filled, filename, fingerprint, interval, label_key, parse, positive, private_record, require


# Seen in several public tools. New packs add names, so an unknown one is a question, not an error.
KNOWN = {name + "Environment" for name in (
    "BTS BigMirror Billie Britney Coldplay Collider CrabRave DaftPunk Default Dragons Dragons2 EDM FitBeat Gaga GlassDesert "
    "GreenDay GreenDayGrenade Grid Halloween Halloween2 HipHop Interscope KDA Kaleidoscope Lattice LinkinPark LinkinPark2 "
    "Lizzo Metallica Monstercat Monstercat2 Nice Origins Panic Panic2 Prodigy Pyro Queen RockMixtape Rocket Skrillex "
    "TheRollingStones TheSecond TheWeeknd Timbaland Triangle Weave").split()}


def setting_doubts(info, entry, name, kept=None):
    """A speed of 0 leaves the choice to the game. A misspelled environment shows another place."""
    pace = entry.get("_noteJumpMovementSpeed", entry.get("noteJumpMovementSpeed"))
    chosen = type(pace) in (int, float) and pace != 0
    require(chosen or kept is not None and pace == kept.get("_noteJumpMovementSpeed", kept.get("noteJumpMovementSpeed")),
            f"{name}: note jump speed is {pace!r} in Info.dat. Enter the tested speed")
    doubts = ["note jump speed is unset, so the game default applies"] if not chosen else ["note jump speed is negative"] if pace < 0 else []
    places = info.get("_environmentNames") or info.get("environmentNames") or []
    for place in dict.fromkeys(q for q in [info.get("_environmentName"), *places] if q):
        if place not in KNOWN:
            near = get_close_matches(str(place), KNOWN, 1, .8)
            doubts.append(f"unknown environment name: {place}" + (f". Check for a typo of {near[0]}" if near else ""))
    return doubts


def place_name(info, mode, entry):
    """The environment one difficulty is played in."""
    names = info.get("_environmentNames") or info.get("environmentNames") or []
    i = entry.get("_environmentNameIdx", entry.get("environmentNameIdx", 0))
    if names and type(i) is int and 0 <= i < len(names):
        return names[i]
    return info.get("_allDirectionsEnvironmentName" if mode in ("360Degree", "90Degree") else "_environmentName")


def map_files(archive):
    """Apply the same member rules to ZIP-only delivery and installation."""
    files = {}
    for item in archive.infolist():
        name = item.orig_filename
        key = name.casefold()
        require(filename(name) and key not in files and item.file_size and not stat.S_ISLNK(item.external_attr >> 16),
                f"Invalid, duplicate, linked or empty file: {name}")
        require(not private_record(key), "Keep private request and review records out of the ZIP")
        require(Path(name).suffix.lower() not in {".exe", ".dll", ".bat", ".cmd", ".ps1", ".lnk", ".zip"},
                f"Tool or nested archive in map: {name}")
        files[key] = item
    require("info.dat" in files, "Missing Info.dat")
    return files


def bindings(info):
    modern = str(info.get("version", "")).startswith("4.")
    groups = [info] if modern else info.get("_difficultyBeatmapSets")
    require(isinstance(groups, list) and groups, "Missing difficulty sets in Info.dat")
    slots, names = set(), set()
    for group in groups:
        require(isinstance(group, dict), "Invalid difficulty set")
        entries = group.get("difficultyBeatmaps" if modern else "_difficultyBeatmaps")
        require(isinstance(entries, list) and entries, "Expected at least one chart in each set")
        for entry in entries:
            require(isinstance(entry, dict), "Invalid chart binding")
            mode = entry.get("characteristic") if modern else group.get("_beatmapCharacteristicName")
            diff = entry.get("difficulty" if modern else "_difficulty")
            name = entry.get("beatmapDataFilename" if modern else "_beatmapFilename")
            custom = entry.get("customData" if modern else "_customData") or {}
            require(filled(mode) and filled(diff) and filename(name) and isinstance(custom, dict),
                    "Each chart needs a characteristic, difficulty and file")
            label = custom.get("difficultyLabel") or custom.get("_difficultyLabel") or diff
            require(filled(label), f"Bad difficulty label on {name}")
            slot = (mode.casefold(), label_key(diff))
            require(slot not in slots and name.casefold() not in names,
                    f"Duplicate slot or filename: {mode}/{diff} {name}")
            slots.add(slot)
            names.add(name.casefold())
            yield mode, diff, label, name, entry


def pattern_id(chart):
    """Lighting, formatting and display metadata cannot turn one chart into two."""
    objects = ("_notes", "_obstacles", "_sliders", "colorNotes", "colorNotesData", "bombNotes",
               "bombNotesData", "obstacles", "obstaclesData", "sliders", "burstSliders", "arcs",
               "arcsData", "chains", "chainsData", "bpmEvents", "rotationEvents", "njsEvents")
    return fingerprint({k: chart[k] for k in objects if chart.get(k)})


def gameplay_id(chart):
    """What the player hits and avoids. Track names and colours may be added by a stage."""
    def bare(item):
        custom = {k: v for k, v in (item.get("customData") or {}).items() if k not in ("track", "color")}
        return {**{k: v for k, v in item.items() if k != "customData"}, **({"customData": custom} if custom else {})}
    return pattern_id({k: [bare(q) if isinstance(q, dict) else q for q in v] if isinstance(v, list) else v
                       for k, v in chart.items()})


def playable_notes(data, name):
    legacy = str(data.get("_version", "")).startswith("2.")
    modern = str(data.get("version", "")).startswith("4.")
    require(legacy or modern or str(data.get("version", "")).startswith("3."),
            f"{name}: unrecognized chart version")
    notes = data.get("_notes" if legacy else "colorNotes")
    require(isinstance(notes, list), f"{name}: no chart note array")
    for note in notes:
        require(isinstance(note, dict), f"{name}: invalid note")
        if legacy and note.get("_type") == 3:
            continue
        detail = note
        if modern:
            index = note.get("i", 0)
            details = data.get("colorNotesData")
            require(type(index) is int and isinstance(details, list) and 0 <= index < len(details)
                    and isinstance(details[index], dict), f"{name}: unresolved v4 color note")
            detail = details[index]
        color = detail.get("_type") if legacy else detail.get("c", 0)
        beat = note.get("_time" if legacy else "b", 0)
        # Modern maps can omit scalar values that default to zero.
        require(type(color) is int and color in (0, 1) and type(beat) in (int, float)
                and 0 <= beat < float("inf"), f"{name}: invalid note color or beat")
        custom = note.get("_customData" if legacy else "customData") or {}
        require(isinstance(custom, dict), f"{name}: invalid note custom data")
        extra = (detail.get("customData") or {}) if modern else {}
        require(isinstance(extra, dict), f"{name}: invalid note data")
        if not any(x.get("_fake") or x.get("fake") or x.get("_interactable") is False
                   or x.get("interactable") is False for x in (custom, extra)):
            yield beat, color, detail


EXTENDED = "Mapping Extensions"
EDGE = .1   # Seconds. Decoders trim or pad the last few hundredths of a song.
QUIET = 8   # Seconds without a note before a stretch is listed for a look. Never a pass mark.


def check_directions(data, name, requirements=()):
    """Arrows use 0 to 8 in every version. Only a declared Mapping Extensions chart has free angles from 1000."""
    custom = data.get("customData") or data.get("_customData") or {}
    free = EXTENDED in requirements
    fields = [("_notes", ("_cutDirection",)), ("_sliders", ("_headCutDirection", "_tailCutDirection")),
              ("colorNotes", ("d",)), ("colorNotesData", ("d",)), ("sliders", ("d", "tc")), ("burstSliders", ("d",))]
    groups = [(data.get(key), key, props) for key, props in fields]
    groups += [(custom.get(key), key, ("d",)) for key in ("fakeColorNotes", "fakeBurstSliders")]
    for items, key, props in groups:
        for i, item in enumerate(items or ()):
            if not isinstance(item, dict) or key == "_notes" and item.get("_type") not in (0, 1):
                continue  # A v2 bomb keeps an unused direction.
            for prop in props:
                value = item.get(prop, 0)
                require(type(value) is int and (0 <= value <= 8 or free and value >= 1000),
                        f"{name}: {key}[{i}] at beat {item.get('b', item.get('_time', '?'))} has cut direction {value!r}. "
                        f"Use 0 to 8. Free angles need {EXTENDED} in this chart's requirements")


def note_warnings(data, name, requirements=()):
    """Things worth a look that can still be valid. Stacks and quick repeats in one cell are normal."""
    def plain(value):
        return {k: v for k, v in value.items() if v not in (0, None, {}, [])}

    # A v4 note keeps its rotation lane, in degrees, outside the shared detail. Compare inside one lane at a time.
    # In v2 and v3 the lanes turn by beat, so notes on one beat always share a lane.
    lanes, seen, found = {0: data}, {}, Counter()
    if str(data.get("version", "")).startswith("4."):
        parts = {}
        for note in data.get("colorNotes", []):
            turn = note.get("r")
            parts.setdefault(turn % 360 if type(turn) in (int, float) else 0, []).append(note)
        lanes = {lane: dict(data, colorNotes=part) for lane, part in parts.items()}
    for lane, beat, color, detail in ((k, *note) for k, part in lanes.items() for note in playable_notes(part, name)):
        custom = detail.get("customData") or detail.get("_customData") or {}
        x = detail.get("_lineIndex", detail.get("x", 0))
        y = detail.get("_lineLayer", detail.get("y", 0))
        moved = any(k.lstrip("_") in ("coordinates", "position", "track", "animation", "rotation", "worldRotation")
                    for k in custom)
        where = f"beat {beat:g} " + (f"{lane:g} degree lane " if lane else "") + f"({x}, {y})"
        body = fingerprint({k: v for k, v in plain(detail).items() if k not in ("b", "_time")})
        for old, still in seen.get((lane, round(beat, 4), x, y), ()):
            if old == body:
                found[f"{where} holds identical notes"] += 1
                break
            if still and not moved:
                found[f"{where} holds different notes"] += 1
                break
        seen.setdefault((lane, round(beat, 4), x, y), []).append((body, not moved))
        if not moved and not {EXTENDED, "Noodle Extensions"}.intersection(requirements) and (
                x not in range(4) or y not in range(3)):
            found[f"beat {beat:g} note lies outside the 4x3 grid at ({x}, {y})"] += 1
    return list(found)


def playable_beats(data, name):
    return (b for b, _, _ in playable_notes(data, name))


def playable_count(data, name):
    return sum(1 for _ in playable_beats(data, name))


def audio_duration(archive, item):
    """Inspect the main track only when the request has an average NPS threshold."""
    require(stage_media.binary("ffprobe"), "ffprobe is required to measure the packaged track for minNps")
    return probe_seconds(archive.read(item))


def probe_seconds(data):
    probe = stage_media.binary("ffprobe")
    require(probe, "No ffprobe")
    with TemporaryDirectory(prefix="mapping-audio-") as tmp:
        path = Path(tmp) / "track.ogg"
        path.write_bytes(data)
        result = json.loads(stage_media.run(
            [probe, "-v", "error", "-protocol_whitelist", "file,pipe", "-select_streams", "a:0",
             "-show_entries", "stream=codec_type,duration:format=duration", "-of", "json", str(path)], 60))
    streams = result.get("streams")
    require(streams and streams[0].get("codec_type") == "audio", "No playable audio stream")
    length = streams[0].get("duration")
    if length in (None, "N/A"):
        length = result.get("format", {}).get("duration")
    seconds = Fraction(str(length))
    require(seconds > 0, "Missing track duration")
    return seconds


def song_seconds(data):
    """Length of a song file. Without a working ffprobe, read an Ogg Vorbis or WAV file directly.
    None means that neither way could tell."""
    try:
        return float(probe_seconds(data))
    except (ValueError, OSError):
        pass
    if data[:4] == b"RIFF":
        try:
            with wave.open(io.BytesIO(data)) as sound:
                size = sound.getnchannels() * sound.getsampwidth()  # A streamed file can claim too many frames.
                return min(sound.getnframes(), len(data) // size) / sound.getframerate() or None
        except (wave.Error, EOFError, ZeroDivisionError):
            return None
    # Each Ogg page carries the sample count so far. Only the first page opens a stream, and it holds the sample rate.
    rate = int.from_bytes(data[40:44], "little") if data[28:35] == b"\x01vorbis" else 0
    at = samples = 0
    while rate and data[at:at+4] == b"OggS" and len(data) >= at+27 and bool(data[at+5] & 2) == (at == 0):
        samples = max(samples, int.from_bytes(data[at+6:at+14], "little", signed=True))
        sizes = data[at+27:at+27+data[at+26]]
        at += 27 + len(sizes) + sum(sizes)
    return samples / rate if samples and at >= len(data) else None  # A gap or a second stream has no clear end.


def estimate_for(label, spec, forecast, row, entry, chart_hash, late=None):
    """A star estimate belongs to one merged chart file. A trial build notes a missing one in late and goes on."""
    estimate = None
    if "stars" in spec or "stars" in forecast:
        ratings = row.get("ratings", {})
        require(isinstance(ratings, dict), "ratings must be keyed by variant")
        rating = ratings.get(label)
        if rating is None and "stars" not in spec:
            return None
        njs = entry.get("_noteJumpMovementSpeed", entry.get("noteJumpMovementSpeed"))
        fits = (positive(njs) and isinstance(rating, dict) and rating.get("sha256") == chart_hash
                and rating.get("njs") == njs and filled(rating.get("basis")))
        problem = f"{label}: missing or stale estimate. Record basis, estimate, njs={njs}, sha256={chart_hash}"
        if late is not None and not fits:
            late.append((label, problem))
            return None
        require(fits, problem)
        estimate = rating.get("estimate")
        interval(estimate, label)
    return estimate


def requirements(label, spec, average, estimate):
    limits = difficulty_gap.requirement_status(
        average=average, minimum=Fraction(str(spec["minNps"])) if "minNps" in spec else None,
        stars=spec.get("stars"), estimate=estimate)
    # An estimate that straddles the asked range is delivered and reported. A clear miss or no estimate still stops.
    require(all(v == "met" or (k, v) == ("stars", "uncertain") for k, v in limits.items()),
            f"{label}: unresolved required limits {limits}")
    return limits


def beat_times(beats, chart, info, timing):
    """Resolve sorted beat positions on the recording clock, including variable tempo."""
    if timing and timing.get("bpmData"):
        frequency = timing.get("songFrequency")
        regions = timing["bpmData"]
        require(positive(frequency) and isinstance(regions, list), "Check audio BPM data")
        times = []
        index = 0
        for beat in sorted(beats):
            while index < len(regions) and beat >= regions[index]["eb"]:
                index += 1
            require(index < len(regions), "Note outside the last BPM region")
            region = regions[index]
            sb, eb = region.get("sb", 0), region["eb"]
            si, ei = region.get("si", 0), region["ei"]
            require(sb <= beat < eb and 0 <= si < ei, "Unresolved BPM region")
            times.append((si + (ei - si) * (beat - sb) / (eb - sb)) / frequency)
    else:
        custom = chart.get("_customData") or {}
        require(isinstance(custom, dict) and not (custom.get("_BPMChanges") or custom.get("_bpmChanges")),
                "Resolve legacy tempo changes before evaluating a peak")
        bpm = info.get("_beatsPerMinute") or (info.get("audio") or {}).get("bpm")
        require(positive(bpm), "Need BPM or audio timing for a five-second peak")
        clock = Clock(bpm, chart.get("bpmEvents", []))
        offset = info.get("_songTimeOffset", 0)
        times = [clock.second(b) + offset for b in sorted(beats)]
    return times


def minute(seconds):
    return f"{int(seconds//60)}:{int(seconds%60):02d}"


def coverage(beats, chart, info, timing, length, name):
    """Every note to hit must fall inside the recording. The rest is a list for comparison with the bar table:
    code cannot tell an intended rest from a passage nobody mapped."""
    beats = sorted(beats)
    if not beats:
        return "no notes"
    regions = (timing or {}).get("bpmData")
    if regions and beats[-1] >= (last := regions[-1])["eb"]:
        # Read past the last tempo region at its own speed, so that late notes still get a time.
        start, first = last.get("sb", 0), last.get("si", 0)
        grown = (beats[-1]+1-start) / (last["eb"]-start)
        timing = dict(timing, bpmData=[*regions[:-1], dict(last, eb=beats[-1]+1, ei=first+(last["ei"]-first)*grown)])
    try:
        times = beat_times(beats, chart, info, timing)
    except ValueError:
        return "unverified: note times cannot be computed from this tempo data"
    outside = [q for q in zip(times, beats) if q[0] < -EDGE or length and q[0] > length+EDGE]
    if outside:
        span = f"0 to {length:.2f}" if length else "0"
        raise ValueError(f"{name}: {len(outside)} note(s) to hit fall outside the packaged song ({span} seconds), "
                         f"first at beat {outside[0][1]:g}, {outside[0][0]:.2f} seconds")
    marks = [(0, "the start"), *((t, f"beat {b:g}") for t, b in zip(times, beats)), *([(length, "the end")] if length else [])]
    gaps = [f"{minute(a)}-{minute(b)} ({x} to {y})" for (a, x), (b, y) in zip(marks, marks[1:]) if b-a > QUIET]
    return (f"first note {minute(times[0])}, last note {minute(times[-1])}, "
            + (f"recording {minute(length)}. " if length else "recording length unverified. ")
            + ("long spans without notes: " + ", ".join(gaps) if gaps else f"no gap over {QUIET} s"))


def peak_window(beats, chart, info, timing):
    times = beat_times(beats, chart, info, timing)
    start = count = left = 0
    for right, t in enumerate(times):
        while t - times[left] >= 5 - 1e-9:
            left += 1
        if right - left + 1 > count:
            start, count = times[left], right - left + 1
    return start, count


def compare_forecast(forecast, row, song, record, average, peak, stars):
    """A delegated recommendation does not approve a forecast gap."""
    actual = {"average": [average], "peak": [peak], "stars": stars}
    changes, metrics = {}, {}
    for name, limits in forecast.items():
        if not actual[name]:
            metrics[name] = dict(relation="unknown", confirmationRequired=False)
            continue
        low, high = (Fraction(str(v)) for v in limits)
        points = [Fraction(str(v)) for v in actual[name]]
        metric = difficulty_gap.describe_gap(low, high, points[0], points[-1])
        metrics[name] = metric
        if metric["confirmationRequired"]:
            changes[name] = [limits, list(map(str, points))]
    if changes:
        label = record["variant"]
        token = fingerprint([song, label, changes])
        decisions = row.get("approvedGaps", {})
        require(isinstance(decisions, dict), "approvedGaps must be keyed by variant")
        approval = decisions.get(label)
        require(isinstance(approval, dict) and approval.get("keep") == token and filled(approval.get("basis")),
                f"{label}: confirmation required for {changes}. Record keep={token} and basis only after approval")
        record["approvedGap"] = token
    record["forecast"] = metrics


def verify(archive, files, info, scope, row, song, *, strict=True, length=None, kept=None, late=None):
    def member(name):
        require(filename(name) and name.casefold() in files and files[name.casefold()].file_size,
                f"Missing or empty map file: {name}")
        return files[name.casefold()]

    audio = info.get("audio")
    modern = str(info.get("version", "")).startswith("4.")
    timing = None
    if modern:
        require(isinstance(audio, dict), "Expected v4 audio information")
        name = audio.get("audioDataFilename")
        timing = parse(archive.read(member(name)), name)
        require(timing, "Empty audio metadata")
        if info.get("songPreviewFilename"):
            member(info["songPreviewFilename"])
    track = member(audio.get("songFilename") if modern else info.get("_songFilename"))
    member(info.get("coverImageFilename") if modern else info.get("_coverImageFilename"))
    wanted = {label_key(v): v for v in scope.get("variants", [])}
    limits = scope.get("requirements", {})
    matched, contents, result = set(), set(), []
    holds = []
    duration = None
    for mode, diff, label, name, entry in bindings(info):
        if modern:
            light = entry.get("lightshowDataFilename")
            require(parse(archive.read(member(light)), light), f"Empty lightshow: {light}")
        data = archive.read(member(name))
        chart_hash = hashlib.sha256(data).hexdigest()
        chart = parse(data, name)
        custom = entry.get("customData") or entry.get("_customData") or {}
        needs = custom.get("requirements", custom.get("_requirements")) or []
        if strict:
            check_directions(chart, name, needs)
        beats = list(playable_beats(chart, name))
        count = len(beats)
        key = label_key(label)
        qualified = f"{mode.casefold()}/{key}"
        if qualified in wanted:
            key = qualified
        if wanted:
            require(key in wanted and key not in matched,
                    f"Unexpected or ambiguous chart {mode}/{label} ({diff}, {name})")
            require(count, f"{name}: requested chart has no playable notes")
            pattern = (mode.casefold(), pattern_id(chart))
            require(pattern not in contents, f"Repeated chart content for requested variant {label}")
            contents.add(pattern)
            matched.add(key)
        target = wanted.get(key, label)
        spec = limits.get(target, {})
        forecast = scope.get("forecasts", {}).get(song, {}).get(target, {})
        rec = dict(variant=target, characteristic=mode, difficulty=diff, file=name,
                   notes=count, sha256=chart_hash)
        if strict and (doubts := note_warnings(chart, name, needs) +
                       setting_doubts(info, entry, name, (kept or {}).get((mode, diff)))):
            rec["warnings"] = doubts
        if strict:
            rec["coverage"] = coverage(beats, chart, info, timing, length, name)
        average = peak = None
        if "minNps" in spec or "average" in forecast:
            if duration is None:
                duration = audio_duration(archive, track)
            average = Fraction(count) / duration
            rec.update(averageNps=float(average), audioSeconds=float(duration))
        if "peak" in forecast:
            start, number = peak_window(beats, chart, info, timing)
            peak = Fraction(number, 5)
            rec.update(peakNps=float(peak), peakStartSeconds=start)
        estimate = estimate_for(target, spec, forecast, row, entry, chart_hash, late)
        if late is not None and estimate is None:
            spec = {k: v for k, v in spec.items() if k != "stars"}
        if spec:
            rec["requirements"] = requirements(target, spec, average, estimate)
            if rec["requirements"].get("stars") == "uncertain":
                first, last, low, high = estimate[0], estimate[-1], *spec["stars"]
                rec.setdefault("warnings", []).append(
                    f"star estimate {first:g}-{last:g} straddles the requested {low:g}-{high:g}. Do not report it as met, tell the user")
        if forecast:
            try:
                compare_forecast(forecast, row, song, rec, average, peak, estimate)
            except ValueError as error:
                holds.append(str(error))
        result.append(rec)
    require(not holds, "\n".join(holds))
    require(matched == wanted.keys(), f"Missing variants: {sorted(wanted.keys() - matched)}")
    if duration is not None:
        for note in row.get("observations", []):
            if isinstance(note, dict) and note.get("mapAt") is not None:
                require(note["mapAt"] < duration, "Observation outside packaged audio")
        if row.get("decision") == "use":
            require(row["sync"][-1][0] <= duration, "Sync pair outside packaged audio")
    return result
