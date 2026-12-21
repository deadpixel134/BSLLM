"""Read actual Info.dat bindings and check any explicit per-variant requirements."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import shutil
import stat
from tempfile import TemporaryDirectory

if __package__:
    from . import difficulty_gap, stage_media
    from .stage_cues import Clock
    from .request_scope import filled, filename, fingerprint, interval, label_key, parse, positive, private_record, require
else:
    import difficulty_gap
    import stage_media
    from stage_cues import Clock
    from request_scope import filled, filename, fingerprint, interval, label_key, parse, positive, private_record, require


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


def playable_beats(data, name):
    return (b for b, _, _ in playable_notes(data, name))


def playable_count(data, name):
    return sum(1 for _ in playable_beats(data, name))


def audio_duration(archive, item):
    """Inspect the main track only when the request has an average NPS threshold."""
    probe = stage_media.binary("ffprobe")
    require(probe, "ffprobe is required to measure the packaged track for minNps")
    with TemporaryDirectory(prefix="mapping-audio-") as tmp:
        path = Path(tmp) / "track.ogg"
        with archive.open(item) as src, path.open("xb") as dst:
            shutil.copyfileobj(src, dst)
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


def estimate_for(label, spec, forecast, row, entry, chart_hash):
    estimate = None
    if "stars" in spec or "stars" in forecast:
        ratings = row.get("ratings", {})
        require(isinstance(ratings, dict), "ratings must be keyed by variant")
        rating = ratings.get(label)
        if rating is None and "stars" not in spec:
            return None
        njs = entry.get("_noteJumpMovementSpeed", entry.get("noteJumpMovementSpeed"))
        require(positive(njs) and isinstance(rating, dict) and rating.get("sha256") == chart_hash
                and rating.get("njs") == njs and filled(rating.get("basis")),
                f"{label}: missing or stale estimate. Record basis, estimate, njs={njs}, sha256={chart_hash}")
        estimate = rating.get("estimate")
        interval(estimate, label)
    return estimate


def requirements(label, spec, average, estimate):
    limits = difficulty_gap.requirement_status(
        average=average, minimum=Fraction(str(spec["minNps"])) if "minNps" in spec else None,
        stars=spec.get("stars"), estimate=estimate)
    require(all(v == "met" for v in limits.values()), f"{label}: unresolved required limits {limits}")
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


def verify(archive, files, info, scope, row, song):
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
        estimate = estimate_for(target, spec, forecast, row, entry, chart_hash)
        if spec:
            rec["requirements"] = requirements(target, spec, average, estimate)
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
