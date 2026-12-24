"""Reconcile the original request, each video observation and the delivered maps."""
import argparse
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import BadZipFile, ZipFile

if __package__:
    from . import (chart_checks, map_loudness, pattern_review, quality_review, request_scope as request, scene_review,
                   stage_environment, stage_media)
    from .vivify_review import OBJECTS, VIVIFY, mods_used
    from .request_scope import REVIEW, SCOPE, SOURCES, filename, filled, fingerprint, parse, read, require
else:
    import chart_checks
    import map_loudness
    import pattern_review
    import quality_review
    import request_scope as request
    import scene_review
    import stage_environment
    import stage_media
    from vivify_review import OBJECTS, VIVIFY, mods_used
    from request_scope import REVIEW, SCOPE, SOURCES, filename, filled, fingerprint, parse, read, require

CONFIG = "cinema-video.json"
OUTCOMES = ("use", "reference", "skip", "na", "defer")
# Written into every new stage row. It refuses --recheck, and from CURRENT on the lyrics need their source as well.
# Without it the other checks still apply.
NEW, CURRENT = "newStage", 2
ROUNDING = 1  # Seconds. People write whole seconds, and encoders pad the end a little.
OLD_STANDARD = "checked under the earlier standard, later checks were not run"


def seconds(n):
    return type(n) in (int, float) and n >= 0 and math.isfinite(n)


def validate_source(row, stamp, automatic):
    require(isinstance(row, dict) and row.get("unattended") is automatic,
            "Wrong preparation mode. Compare the request before refreshing")
    require(row.get("source") == stamp, "Source, request or roster changed. Review again")


def replace_review(folder, rows, original, stamps):
    payload = json.dumps(rows, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    with NamedTemporaryFile(dir=folder, mode="w", encoding="utf-8", delete=False) as out:
        temp = Path(out.name)
        out.write(payload)
    try:
        require((folder / REVIEW).read_bytes() == original and request.roster(folder)[2] == stamps,
                "Inputs or review changed. Preserved current edits, retry after checking them")
        temp.replace(folder / REVIEW)
    finally:
        temp.unlink(missing_ok=True)


def preserve_review(folder, original):
    old = parse(original, REVIEW)
    backup = folder / ("stage-review.previous-" + fingerprint(old)[:16] + ".json")
    if not backup.exists():
        with backup.open("xb") as stream:
            stream.write(original)
    require(not backup.is_symlink() and read(folder, backup.name) == old, "Check the review backup")


def initialize(folder, flag, refresh):
    scope, active, stamps = request.roster(folder)
    automatic = scope["mode"] == "unattended"
    download = request.downloadable(scope)
    require(download == flag, f"Mode mismatch with {SCOPE}. " +
            ("Include --unattended" if download else "Omit --unattended"))
    old = {}
    if refresh:
        original = (folder / REVIEW).read_bytes()
        old = read(folder, REVIEW)
        require(parse(original, REVIEW) == old, "Review changed while reading")
    rows = {}
    for key, source in active.items():
        previous = old.get(key)
        if isinstance(previous, dict) and previous.get("source") == stamps[key] and \
                previous.get("unattended") is automatic:
            rows[key] = previous
            continue
        audio = stage_media.key(source["audio"])
        row = dict(source=stamps[key], unattended=automatic, recording=audio)
        if scope.get("task") != "chart":
            row.update(decision="pending", stage="", reason="", lyrics={"mode": "", "reason": ""},
                       scenes=[], development="", **{NEW: CURRENT})
        footage = request.available(scope, source)
        if footage:
            row["observations"] = stage_media.observations(footage)
            # Fetch matches these candidates by video identity, file digest and duration.
            if (automatic and isinstance(previous, dict) and previous.get("unattended") is True
                    and previous.get("recording") == audio and isinstance(previous.get("observations"), list)):
                row["observations"] = previous["observations"]
        rows[key] = row
    if refresh:
        preserve_review(folder, original)
        replace_review(folder, rows, original, stamps)
    else:
        with (folder / REVIEW).open("x", encoding="utf-8") as stream:
            json.dump(rows, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
    if automatic:
        return fetch(folder, local_only=not download)
    return dict(mode=scope["mode"], songs=len(active), pending=list(rows))


def collect(folder, scope, active):
    """Interactive work downloads what the user agreed to. The review stays as it is, so print the paths and lengths to fill it in."""
    media, seconds, errors = {}, {}, []
    for key, source in active.items():
        if footage := request.available(scope, source):
            try:
                found = stage_media.acquire(folder, footage)
                media[key], seconds[key] = [item["path"] for item in found], [item["duration"] for item in found]
            except (OSError, ValueError) as err:
                errors.append(f"{key}: {err}")
    require(not errors, "\n".join(errors) + "\nFix the sources or tools and retry with --fetch")
    return dict(media=media, seconds=seconds)


def fetch(folder, *, local_only=False):
    scope, active, stamps = request.roster(folder)
    require(local_only == (scope.get("downloads") == "forbid"), "The request forbids downloads")
    if scope["mode"] == "interactive":
        return collect(folder, scope, active)
    original = (folder / REVIEW).read_bytes()
    rows = read(folder, REVIEW)
    require(rows.keys() == active.keys(), "Check the original roster before downloading")
    for key, row in rows.items():
        validate_source(row, stamps[key], True)
    errors, acquired = [], {}
    replaced = False
    for key, row in rows.items():
        source = request.available(scope, active[key])
        if not source:
            continue
        try:
            media = stage_media.acquire(folder, source)
            stage_media.verify(source, media)
            if row.get("media") != media:
                replaced |= "media" in row
                row["observations"] = stage_media.observations(source, media, row.get("observations") or [])
                if scope.get("task") != "chart":
                    row.update(decision="pending", lyrics={"mode": "", "reason": ""}, scenes=[], development="")
                    row.pop("repetition", None)
                    row.pop("mvChanges", None)
            row["media"] = media
            acquired[key] = [item["path"] for item in media]
        except (OSError, ValueError) as err:
            replaced |= "media" in row
            row.pop("media", None)
            if scope.get("task") != "chart":
                row["decision"] = "pending"
            errors.append(f"{key}: {err}")
    if replaced:
        preserve_review(folder, original)
    replace_review(folder, rows, original, stamps)
    retry = "--refresh" if local_only else "--fetch"
    require(not errors, "\n".join(errors) + f"\nFix the sources or tools and retry with {retry}")
    return dict(media=acquired, pending=[k for k, row in rows.items() if row.get("decision") == "pending"])


def editions(folder):
    """Match roles to the original request offline, without printing private links."""
    scope, active, stamps = request.roster(folder)
    rows = read(folder, REVIEW)
    require(rows.keys() == active.keys(), "Check review against original roster")
    automatic = scope["mode"] == "unattended"
    result = {}

    def label(ref):
        item = dict(source=stage_media.key(ref))
        address = stage_media.url(ref)
        if address:
            clip = address.removeprefix("https://www.youtube.com/watch?v=")
            if clip != address and len(clip) == 11 and stage_media.url(clip) == address:
                item["youtube"] = clip
        return item

    for key, original in active.items():
        row = rows[key]
        validate_source(row, stamps[key], automatic)
        audio = label(original["audio"])
        require(row.get("recording") == audio["source"], f"{key}: recording changed")
        video = []
        source = request.available(scope, original)
        if source:
            if automatic:
                stage_media.check_files(folder, source, row.get("media"))
            for i, ref in enumerate(stage_media.references(source)):
                entry = label(ref)
                if automatic:
                    receipt = row["media"][i]
                    entry.update(sha256=receipt["sha256"], duration=receipt["duration"])
                video.append(entry)
        result[key] = dict(recording=audio, videos=video)
    return result


def observe(source, row, automatic):
    refs = stage_media.references(source)
    entries = row.get("observations")
    require(isinstance(entries, list) and len(entries) == len(refs), "One observation per assigned video")
    for index, (entry, ref) in enumerate(zip(entries, refs, strict=True)):
        which = f"video {index + 1}"
        require(isinstance(entry, dict) and entry.get("source") == stage_media.key(ref),
                f"{which}: check observation identity and order")
        if automatic:
            receipt = row["media"][index]
            require(entry.get("sha256") == receipt["sha256"], f"{which}: observation is for another file")
            duration = receipt["duration"]
            require(entry.get("duration") == duration, f"{which}: video length changed. Run --fetch")
        else:
            duration = entry.get("duration")
        require(request.positive(duration) and seconds(entry.get("at")) and entry["at"] < duration
                and seconds(entry.get("mapAt")), f"{which}: check duration, video at and audio mapAt in seconds")
        require(filled(entry.get("scene")) and entry.get("edit") in ("same", "different", "excerpt"),
                f"{which}: describe the scene, music and edit")
    return entries[0], row["media"][0]["duration"] if automatic else entries[0]["duration"]


def playback_rate(settings):
    value = settings.get("playbackSpeed")
    if value is None:
        return 1
    require(request.positive(value), "Cinema playbackSpeed must be a positive number")
    return value


def screen_settings(settings, row):
    """A per-song false must not disappear into the player's default."""
    for name in ("colorBlending", "transparency"):
        actual = settings.get(name)
        expected = row.get(name)
        require(actual is None or type(actual) is bool, f"Use true, false or null for Cinema {name}")
        if expected is not None:
            require(type(expected) is bool and actual is expected,
                    f"Cinema {name} differs from the review")


def check_video_end(settings, row):
    end = settings.get("endVideoAt")
    if end is not None:
        cue = max(row["observations"][0]["at"], row["sync"][-1][1])
        require(request.positive(end) and end >= cue, "endVideoAt cuts off a reviewed video cue")
    if row.get("endVideoAt") is not None:
        require(end == row["endVideoAt"], "Cinema endVideoAt differs from the review")


def check_changes(row):
    """Only that each noted change has an answer. How many there are never decides anything."""
    found = row.get("mvChanges")
    if filled(found):
        return
    require(isinstance(found, list) and found,
            "mvChanges is missing. List the video's big changes of place, situation or mood, or write one sentence "
            "when it has none. Read references/stage-review.md#do-not-miss-the-big-changes-of-the-video. Do not add scenes to pass this")
    for item in found:
        require(isinstance(item, dict) and seconds(item.get("at")) and filled(item.get("change"))
                and filled(item.get("stage")) != filled(item.get("keep")),
                "Each mvChanges entry needs at (video seconds), change, and either stage (how it is carried over) "
                "or keep (why the stage stays)")


def check_row(folder, source, row, stamp, scope, *, complete=False, legacy=False):
    automatic = scope["mode"] == "unattended"
    validate_source(row, stamp, automatic)
    video = source["kind"] != "audio"
    footage = request.available(scope, source)
    limited = video and (not footage or len(stage_media.references(footage)) < len(stage_media.references(source)))
    if automatic and footage:
        stage_media.check_files(folder, footage, row.get("media"))
    if scope.get("task") == "chart":
        if footage:
            observe(footage, row, automatic)
        if limited:
            require(filled(row.get("blocker")), "Record which references could not be inspected")
        return "chart"
    choice = row.get("decision")
    require(choice in OUTCOMES, "Unreviewed song. Choose use, reference, skip, na or defer")
    require((choice == "na") == (not video), "Use na only for audio-only sources")
    require(not source.get("required") or choice == "use", "Requested video playback remains unresolved")
    require(legacy or choice != "use" or source.get("required"),
            "Play the video itself only for songs in the request's playback list. Use reference to follow its scenes")
    for field in ("stage", "reason"):
        require(filled(row.get(field)), f"Missing {field}")
    if choice == "defer":
        require(filled(row.get("blocker")) and filled(row.get("fallback")), "Document the blocker and fallback")
    require(not limited or choice == "defer", "Record unavailable references as defer")
    if footage and (choice != "defer" or automatic):
        primary, duration = observe(footage, row, automatic)
        require(not legacy or filled(row.get("comparison")),
                "Compare playback and a stage without video for the same cue")
    scene_review.plan(row, complete=complete, legacy=legacy)
    if not legacy:
        if choice == "reference" and source["kind"] != "still":
            check_changes(row)
        mode, silent = row["lyrics"]["mode"], source.get("omitLyrics", False)
        require(mode != "omit" or silent, "Leave lyrics out only for songs in the request's omitLyrics list")
        require(not silent or mode in ("omit", "instrumental"), "The request asks to leave this song's lyrics out")
        require(mode != "instrumental" or source["kind"] != "lyrics",
                "A lyric video means the song has vocals. Do not record it as instrumental")
        if complete and mode != "omit":
            scene_review.lyric_check(folder, source["zip"], mode, row.get(NEW) == CURRENT)
    if choice != "use":
        return choice
    require(primary["edit"] != "different", "Resolve edit differences before selecting playback")
    require(filled(row.get("fallback")), "Describe the stage without video")
    if primary["edit"] == "excerpt":
        require(filled(row.get("coverage")), "Document the matched excerpt and its boundaries")
    offset, sync = row.get("offsetMs"), row.get("sync")
    require(type(offset) is int and isinstance(sync, list) and len(sync) >= 3,
            "Provide offsetMs and start, middle and end sync pairs")
    speed = playback_rate(row)

    def aligned(song_at, video_at):
        return abs((video_at - song_at * speed) * 1000 - offset) <= 100 + 1e-6

    require(aligned(primary["mapAt"], primary["at"]), "Primary observation disagrees with Cinema timing")
    prev = (-1, -1)
    for pair in sync:
        require(isinstance(pair, list) and len(pair) == 2 and all(seconds(t) for t in pair)
                and pair[0] > prev[0] and pair[1] > prev[1] and pair[1] <= duration,
                "Expected increasing [map, video] seconds within the video")
        require(aligned(*pair), "Sync pair differs from Cinema timing by over 100 ms")
        prev = pair
    check_video_end(row, row)
    screen_settings(row, row)
    return choice


def requires_cinema(obj):
    if isinstance(obj, list):
        return any(map(requires_cinema, obj))
    if isinstance(obj, dict):
        for key, val in obj.items():
            if key in ("_requirements", "requirements") and isinstance(val, list):
                if any(str(mod).casefold() == "cinema" for mod in val):
                    return True
            if requires_cinema(val):
                return True
    return False


def check_cinema(archive, files, info, source, row):
    require(not requires_cinema(info), "Keep Cinema optional for players")
    require((CONFIG in files) == (row["decision"] == "use"), "Decision disagrees with cinema-video.json")
    if CONFIG not in files:
        return
    cfg = parse(archive.read(files[CONFIG]), CONFIG)
    remote = [k for k in ("videoID", "videoUrl") if cfg.get(k) is not None]
    if remote:
        field = remote[0]
        value = cfg[field]
        require(len(remote) == 1 and filled(value) and not cfg.get("videoFile"),
                "Set exactly one of videoID and videoUrl")
        address = stage_media.url(value)
        valid = address == "https://www.youtube.com/watch?v=" + value if field == "videoID" else "://" in value
        require(address and valid and stage_media.key(value) == stage_media.key(source["video"]),
                "Check the selected videoID (YouTube ID) or videoUrl (full URL)")
    else:
        name = cfg.get("videoFile")
        require(not stage_media.url(source["video"]) and filename(name)
                and name == Path(source["video"]).name and name.casefold() in files,
                "Missing or mismatched local video")
        if row.get("unattended"):
            with archive.open(files[name.casefold()]) as stream:
                require(hashlib.file_digest(stream, "sha256").hexdigest() == row["media"][0]["sha256"],
                        "Packaged video differs from the reviewed file")
    offset = cfg.get("offset", 0)
    require(type(offset) is int and offset == row["offsetMs"], "Cinema offset differs from offsetMs")
    require(math.isclose(playback_rate(cfg), playback_rate(row), rel_tol=1e-7),
            "Cinema playbackSpeed differs from the review")
    check_video_end(cfg, row)
    screen_settings(cfg, row)


def check_environment(archive, files, info, row):
    """Vivify scenes need a decision about the scenery they share space with. Structures listed as off must be off
    or hidden during every scene, and solid spinning rings need a reason to stay. Say which moved ones a file
    cannot settle, like an unseen view or height."""
    record = row.get("environment", {})
    require(isinstance(record, dict) and record.keys() <= {"off", "kept", "rings"},
            "environment uses off (names in the chart's environment ids), kept (what stays and why) and rings "
            "(why solid spinning rings stay on)")
    off = record.get("off", [])
    require(request.strings(off) and all(len(name) > 2 for name in off),
            "environment.off lists the names of disabled structures as they appear in the chart")
    used, doubts, standing, moving = False, [], {}, {}
    for mode, _, _, name, entry in chart_checks.bindings(info):
        chart = parse(archive.read(files[name.casefold()]), name)
        events = (chart.get("customData") or {}).get("customEvents") or ()
        if not any(e.get("t") in VIVIFY for e in events):
            continue
        clock = scene_review.tempo(info, chart)
        used, spans = True, scene_review.scene_spans(events, VIVIFY, clock)
        require(off or request.prose(record.get("kept")),
                f"{name}: Vivify needs an environment record. Turn off structures that overlap the scene and list "
                "them in environment.off, or explain in environment.kept why nothing overlaps")
        place = chart_checks.place_name(info, mode, entry)
        solid = {r["name"]: r["count"] for r in stage_environment.ring_sets(place) if r["solid"]}
        rings = stage_environment.ring_state(chart, place)
        left = {ring: count for ring, count in solid.items() if rings[ring] == "on"}
        require(not left or request.prose(record.get("rings")),
                f"{name}: solid spinning rings stand in the view during a Vivify scene ("
                + ", ".join(f"{ring}, {count} of them" for ring, count in left.items())
                + f"). Take the rules from stage_environment.py --environment {place} --group rings, or explain in "
                "environment.rings why they belong to the scene. Switching off only the manager leaves the rings standing")
        standing.update(left)
        moving.update({ring: count for ring, count in solid.items() if rings[ring] == "unknown"})
        for structure in off:
            left = scene_review.scenery(chart, structure, spans, clock)
            if left is None:
                continue
            seen = ", ".join(f"beat {a:g} " + (f"to {b:g}" if b < math.inf else "to the end") for a, b in left["seen"])
            require(not seen, f"{name}: {structure} is still on during a Vivify scene ({seen}). A small move, or one at "
                    "another time, does not remove it. Use active false, or hold scale [0,0,0] from InstantiatePrefab "
                    "to DestroyObject")
            for a, b in left["unknown"]:
                times = beat_clock(archive, files, info, name, [a] + ([b] if b < math.inf else []))
                doubts.append(f"{structure} {chart_checks.minute(times[0])}-" +
                              (chart_checks.minute(times[1]) if len(times) > 1 else "the end"))
    if not used:
        return "no Vivify scenes"
    if moving:
        doubts.append("spinning rings " + ", ".join(moving))
    return ("structures off: " + (", ".join(off) or "none") + (". Rings kept for a reason: " + ", ".join(standing) if standing else "") +
            ("" if not doubts else ". Environment unverified: " + ", ".join(dict.fromkeys(doubts)) + ". Files cannot show whether the moved place is out of view"))


def beat_clock(archive, files, info, name, beats):
    timing = (info.get("audio") or {}).get("audioDataFilename")
    timing = parse(archive.read(files[timing.casefold()]), timing) if timing else None
    return chart_checks.beat_times(beats, parse(archive.read(files[name.casefold()]), name), info, timing)


def check_no_vocals(length, checked):
    """The search must cover the packaged song from start to end. Notes may fill only part of it.
    Return False when the song's length cannot be read here."""
    first, last, _ = checked
    if length is None:
        return False
    require(first <= ROUNDING and abs(last-length) <= ROUNDING,
            f"The packaged song runs from 0 to {length:.1f} seconds, but the search for vocals covers {first:g} to "
            f"{last:g}. Check the rest of the recording before calling it instrumental")
    return True


def undeclared(chart, entry):
    """Mods this chart needs, and which of them its Info.dat entry leaves off."""
    custom = entry.get("customData") or entry.get("_customData") or {}
    needs = list(custom.get("requirements", custom.get("_requirements")) or [])
    offered = needs + list(custom.get("suggestions", custom.get("_suggestions")) or [])
    used = mods_used(chart)
    return used, [mod for mod in used if mod not in (offered if mod == "Chroma" else needs)], offered


def check_mods(archive, files, info, original=None):
    """Undeclared mods stay off in game. Chroma may be suggested, Noodle Extensions and Vivify must be required.
    See heck.aeroluna.dev/getting-started. Vivify objects also need their bundle."""
    seen, doubts = {}, []
    for mode, diff, _, name, entry in chart_checks.bindings(info):
        chart = parse(archive.read(files[name.casefold()]), name)
        used, missing, offered = undeclared(chart, entry)
        past, before = (original[1] if original else {}).get((mode, diff), ({}, {}))
        if missing and set(missing) <= set(undeclared(before, past)[1]):
            doubts.append(f"{name} never declared {', '.join(missing)}, not even in the original, so that effect stays hidden")
            missing = []
        require(not missing, f"{name}: uses {', '.join(missing)} without declaring it, so the game will not show it. "
                "Add it to _requirements of this difficulty in Info.dat. Was the original map like this? Hand its ZIP over "
                "with the brief")
        seen.update(dict.fromkeys(used))
        if not str(chart.get("version", "")).startswith("3.") and (chart.get("_customData") or chart.get("customData")):
            doubts.append(f"{name} is not v3, so declarations were not compared")
        colored = any((obj.get("customData") or {}).get("color") for key in OBJECTS for obj in chart.get(key) or ())
        if colored and "Chroma" not in offered:
            doubts.append(f"{name} has note or wall colours but no Chroma declaration, so default colours show")
        assets = any((e.get("d") or {}).get("asset") or e.get("t") == "AssignObjectPrefab"
                     for e in (chart.get("customData") or {}).get("customEvents") or () if e.get("t") in VIVIFY)
        if assets and not any(key.startswith("bundle") and key.endswith(".vivify") for key in files):
            stamps = ((info.get("_customData") or info.get("customData") or {}).get("_assetBundle") or
                      (info.get("customData") or {}).get("assetBundle"))
            require(stamps, f"{name}: Vivify uses assets, but the ZIP has no bundle such as bundleWindows2021.vivify. "
                    "Build and package it, or make the scene with Noodle Extensions and Chroma. See references/stage-tools.md")
            doubts.append("the ZIP has only a bundle checksum, so loading is unverified")
    return ("declared: " + ", ".join(seen) if seen else "no mods") + "".join(f". Unverified: {d}" for d in dict.fromkeys(doubts))


def check_height(archive, files, info, asked):
    """Fail readable height changes the user did not ask for. Name what a file cannot show."""
    allowed, doubts, bundles = [], set(), False
    for _, _, _, name, entry in chart_checks.bindings(info):
        data = [parse(archive.read(files[name.casefold()]), name)]
        light = entry.get("lightshowDataFilename")
        if light:
            data.append(parse(archive.read(files[light.casefold()]), light))
        bundles |= any(e.get("t") in VIVIFY for c in data for e in (c.get("customData") or {}).get("customEvents") or ())
        raised, unclear = scene_review.player_motion(*data, clock=scene_review.tempo(info, data[0]))
        for start, end in raised:
            where = f"beat {start:g} " + (f"to {end:g}" if end != math.inf else "with no return")
            require(asked and end != math.inf, f"{name}: the player's height changes at {where}. Keep the view level. "
                    "Only a span the user asked for belongs in the request's playerHeight")
            begin, finish = beat_clock(archive, files, info, name, [start, end])
            require(any(a-.05 <= begin and finish <= b+.05 for a, b in asked),
                    f"{name}: the player's height changes at {where}, outside the requested playerHeight spans")
            allowed.append(f"{int(begin//60)}:{int(begin%60):02d}-{int(finish//60)}:{int(finish%60):02d}")
        doubts.update(f"{beat:g}" for beat, _ in unclear)
    said = ("player height changes only in the requested spans (" + ", ".join(dict.fromkeys(allowed)) + ")" if allowed
            else "no player height change")
    unseen = ["floor and backdrop"] + (["motion inside the bundle"] if bundles else [])
    if doubts:
        unseen.insert(0, "player movement or rotation at beat " + ", ".join(sorted(doubts, key=lambda s: float(s))))
    return said + ". Unverified: " + "; ".join(unseen)


def song_item(files, info):
    name = info.get("_songFilename") or (info.get("audio") or {}).get("songFilename")
    require(filled(name) and name.casefold() in files, "Missing song audio")
    return files[name.casefold()]


def song_audio(archive, files, info):
    with archive.open(song_item(files, info)) as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check_recording(folder, song, archive, files, info):
    """The ZIP must hold the finished recording that every worker used, on the same clock.
    Return the hashes of this take. Level changes confirmed by comparison stay in one take."""
    record = quality_review.recording(folder, song)
    require(record, f"{song}: register the finished recording that the chart and stage were made from with "
            "mapping_progress.py --recording. See references/handoffs.md")
    require(song_audio(archive, files, info) == record["sha256"],
            f"{song}: the ZIP holds another recording than the registered one ({Path(record['file']).name}). Package that "
            "file, or register the new final file with mapping_progress.py --recording")
    offset = info.get("_songTimeOffset") or 0
    require(offset == record["offset"], f"{song}: Info.dat has _songTimeOffset {offset}, but the recording was "
            f"registered with offset {record['offset']}. Notes and scenes would not line up")
    return record["editions"]


def check_anchors(folder, song, archive, files, info):
    """Beat 0 is the start of the registered file, silence included. Each worker's own pair of second and beat shows
    whether they built on that clock."""
    said, silent = [], []
    lead = quality_review.recording(folder, song)["lead"]
    for _, _, _, name, _ in chart_checks.bindings(info):
        chart = parse(archive.read(files[name.casefold()]), name)
        beats = [q["b"] for q in chart.get("colorNotes") or () if type(q.get("b")) in (int, float)]
        if lead and beats and (first := cue_times(archive, files, info, [min(beats)], name)) and first[0] < lead-.05:
            silent.append(f"notes start within the {lead:g} s of leading silence ({name})")
    for role, saved in quality_review.checkpoints(folder, song).items():
        if role not in ("chart", "stage"):
            continue
        word = dict(chart="Chart", stage="Stage")[role]
        for sec, beat in saved.get("anchors", []):
            known = False
            for _, _, _, name, _ in chart_checks.bindings(info):
                actual = cue_times(archive, files, info, [beat], name)
                if actual is None:
                    silent.append(f"times cannot be computed from the tempo data of {name}")
                    continue
                known = True
                require(abs(actual[0]-sec) <= .06, f"{song}: the {role} worker put second {sec:g} of the recording on beat "
                        f"{beat:g}, but {name} plays beat {beat:g} at {actual[0]:.2f}. Beat 0 is the start of the registered "
                        "file, so added silence counts as beats. Move the notes, lyrics and scenes, or fix the BPM")
            if known:
                said.append(f"{word} {sec:g} s = beat {beat:g}")
        if not saved.get("anchors"):
            silent.append(word + " recorded no second and beat of a downbeat")
        if saved.get("unmoved"):
            silent.append(word + " files are unchanged since the recording changed")
    parts = ["matched: " + ", ".join(said)] if said else []
    return ". ".join(parts + (["unverified: " + ", ".join(dict.fromkeys(silent))] if silent else []))


def cue_times(archive, files, info, beats, name=None):
    """Map beats to clock times for the report. Unusual timing data leaves beats only."""
    try:
        name = name or next(chart_checks.bindings(info))[3]
        return beat_clock(archive, files, info, name, beats)
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


def approval(folder, source):
    """Which earlier record accepted exactly this ZIP. A changed ZIP has none."""
    path = folder / source["zip"]
    require(path.is_file() and not path.is_symlink(), f"Missing regular ZIP {path.name}")
    stamp = scene_review.digest(path)
    place = quality_review.directory(folder, path.name)
    if (place / "review.json").is_file():
        saved = read(place, "review.json")
        if saved.get("decision") == "accept" and saved.get("sha256") == stamp:
            return "review"
    receipt = path.name + ".installed.json"
    if (folder / receipt).is_file() and read(folder, receipt).get("zipSHA256") == stamp:
        return "receipt"
    return None


def settled(folder, active, rows):
    """True only when every song here is an unchanged, already approved package from before these checks."""
    return all(isinstance(rows.get(k), dict) and NEW not in rows[k] and approval(folder, src)
               for k, src in active.items())


def check_package(folder, source, row, scope, song, *, materials=None, draft=False, trial=False, legacy=False):
    path = folder / source["zip"]
    require(path.is_file() and not path.is_symlink(), f"Missing regular ZIP {path.name}")
    with ZipFile(path) as archive:
        files = chart_checks.map_files(archive)
        info = parse(archive.read(files["info.dat"]), "Info.dat")
        words = cues = length = kept = None
        if not legacy:
            editions = check_recording(materials or folder, song, archive, files, info)
            length = chart_checks.song_seconds(archive.read(song_item(files, info)))
            saved = quality_review.checkpoints(materials or folder, song)
            original = quality_review.original_map(saved, scope.get("task") == "stage-only")
            kept = {slot: entry for slot, (entry, _) in original[1].items()} if original else {}
            notes = dict(mods=check_mods(archive, files, info, original), listening=quality_review.listening(saved),
                         beatZero=check_anchors(materials or folder, song, archive, files, info))
            if scope.get("task") == "stage-only":
                notes["originalChart"] = quality_review.kept_chart(original, archive, files, info)
        if scope.get("task") != "chart":
            check_cinema(archive, files, info, source, row)
            if not legacy:
                scenery = check_environment(archive, files, info, row)
                height = check_height(archive, files, info, source.get("playerHeight"))
                mode, cues, measured, ending = row["lyrics"]["mode"], [], True, ""
                if mode != "omit":
                    words, cues, heard = scene_review.lyric_check(materials or folder, source["zip"], mode,
                                                                  row.get(NEW) == CURRENT)
                    require(heard in editions,
                            f"{song}: the sung lines were checked against another recording. Compare every line "
                            "with the packaged audio again, then update audio in the sung file")
                    parts = [saved[role] for role in ("chart", "stage") if role in saved]
                    claimed = (words["checked"][2] == "listened" if mode == "instrumental" else
                               "estimated" in words and len(words["estimated"]) < words["lines"])
                    require(not claimed or not parts or not all("analyzed" in q and "heard" not in q for q in parts),
                            f"{song}: the lyric record says someone listened, but every worker recorded only --analyzed. "
                            "Correct estimated or checked in the sung file, or the audio evidence")
                    if mode == "stage":
                        for _, _, _, name, entry in chart_checks.bindings(info):
                            data = [parse(archive.read(files[f.casefold()]), f)
                                    for f in (name, entry.get("lightshowDataFilename")) if f]
                            gap = scene_review.shapes_missing(materials or folder, source["zip"], *data)
                            require(not gap, gap and f"{name}: displayed line {gap[0]} at beat {gap[1]:g} has {gap[2]} letters, "
                                    f"but this difficulty holds only {gap[3]} shapes. Draw every letter, a panel is not lettering")
                    if mode == "instrumental":
                        measured = check_no_vocals(length, words["checked"])
                    if cues and (last := cue_times(archive, files, info, [cues[-1][0]])):
                        ending = (f". Last lyric {chart_checks.minute(last[0])}, recording " +
                                  (chart_checks.minute(length) if length else "length unverified"))
                times = cue_times(archive, files, info, [b for _, b in words["unread"]]) if words else None
                rough = [b for _, b in words.get("estimated", [])] if words else []
                spoken = scene_review.lyric_status(mode, words, times, measured, ending,
                                                   cue_times(archive, files, info, rough) if rough else None)
        late = [] if draft else None
        records = chart_checks.verify(archive, files, info, scope, row, song, strict=not legacy, length=length,
                                      kept=kept, late=late)
        if not legacy:
            for rec in records:
                rec.update(notes)
        if scope.get("task") != "chart":
            findings = (scene_review.examine(archive, files, info, row, cues) if draft else
                        scene_review.verify(path, archive, files, info, row, cues))
            for rec in records:
                rec["sceneCues"] = len(row["scenes"])
                rec["repeatCandidates"] = findings[rec["file"]]
                if not legacy:
                    rec["lyrics"], rec["height"], rec["environment"] = spoken, height, scenery
        patterns, attacks = pattern_review.inspect(archive, files, info)
        # An installation receipt can outlive the review notes. It proves the file, not a new judgement.
        result = (None if legacy and approval(folder, source) == "receipt" else
                  quality_review.assess(materials or folder, path, song, scope, row, records, attacks,
                                        draft=draft, lyrics=words))
        if draft:
            if late:
                # The estimate belongs to the file that is delivered. A trial only lists it, whoever is ready.
                require(trial or "waiting" in result, "\n".join(problem for _, problem in late))
                result.setdefault("waiting", {})["ratings"] = ("for the merged files, not for a trial: " +
                                                               ", ".join(label for label, _ in late))
            notes = {field: {q["file"]: q[field] for q in records if field in q} for field in ("coverage", "warnings")}
            return dict(**result, variants=records, movement=patterns, **({} if words is None else {"lyrics": spoken}),
                        **{field: found for field, found in notes.items() if found})
        for rec in records:
            rec["reviewSHA256"] = result
        return records


def inspect_song(folder, song, packages=None):
    """Every check on one build. Before all roles are ready it lists them under waiting and gives no review form.
    A trial ZIP in a folder of its own also lists a missing star estimate there."""
    scope, active, stamps = request.roster(folder)
    require(song in active, "Unknown song or excluded ID")
    require(packages is not None or scope.get("task") != "chart", "Chart-only builds need --packages")
    if packages is not None:
        require(packages.is_dir() and not folder.samefile(packages), "Keep trial and chart-only ZIPs in a separate folder")
    row = read(folder, REVIEW)[song]
    check_row(folder, active[song], row, stamps[song], scope, complete=True)
    return check_package(packages or folder, active[song], row, scope, song, materials=folder, draft=True,
                         trial=packages is not None and scope.get("task") != "chart")


def comparison_source(src, path):
    """Two review folders can both name an unrelated local recording song.ogg."""
    name = src["audio"]
    if stage_media.url(name):
        return name
    with ZipFile(path) as z:
        files = chart_checks.map_files(z)
        info = parse(z.read(files["info.dat"]), "Info.dat")
        return stage_media.key(name)+"-"+song_audio(z, files, info)


def compare_folders(folders):
    group, motion, older = [], [], []
    for directory in folders:
        scope, active, _ = request.roster(directory)
        require(scope.get("task") != "chart", "Use --compare on stage work")
        rows = read(directory, REVIEW)
        # A new map may be compared with an approved older one. This never completes either folder.
        if settled(directory, active, rows):
            older.append(str(directory))
            check(directory, recheck=True)
        else:
            require(not check(directory, final=True).get("blocked"), f"{directory}: finish the blocked songs before comparing")
        for k, src in active.items():
            place = quality_review.directory(directory, src["zip"])
            label = str(directory) + "/" + k
            source = comparison_source(src, directory / src["zip"])
            group.append((label, source, rows[k], read(place, "review.json") if (place / "review.json").is_file() else None))
            motion.append((label, stage_media.key(source), directory / src["zip"]))
    quality_review.compare(group)
    result = dict(folders=len(folders), songs=len(group), motion=scene_review.shared_motion(motion),
                  passages=pattern_review.shared_passages(motion))
    if older:
        result.update(standard=OLD_STANDARD, olderFolders=older)
    return result


def held(folder, song):
    """The recorded reason when a worker stopped on this song, or None."""
    try:
        saved = quality_review.checkpoints(folder, song)
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return next((q["next"] for q in saved.values() if "blocked" in (q["state"], q.get("recordedState"))), None)


def level_note(path):
    """Loudness for the report. The user may have asked for another level, so this never fails a map."""
    try:
        found = map_loudness.process(path, check=True)["input"]
    except (OSError, ValueError, TypeError, subprocess.SubprocessError):
        return "unverified: loudness could not be measured"
    said = f"{found['integrated_lufs']:g} LUFS, peak {found['true_peak_dbtp']:+g} dBTP"
    return said + ("" if found["status"] == "matched" else ". Below target because of peaks" if found["status"] == "peak_limited"
                   else f". Outside the default target ({map_loudness.Policy.target:g} LUFS). Adjust again unless the user chose or kept this level")


def video_note(source, row):
    """Say when a real video was assigned and then left aside."""
    if source["kind"] == "audio":
        return "no video"
    choice = row["decision"]
    if choice == "skip" and source["kind"] != "still":
        return "video not used: " + row["reason"].strip()
    if choice == "reference" and isinstance(row.get("mvChanges"), list):
        kept = [f"{q['at']:g}s ({q['keep'].strip()})" for q in row["mvChanges"] if filled(q.get("keep"))]
        return "follows the video scenes" + (". Big changes not carried over: " + ", ".join(kept) if kept else "")
    return dict(use="plays the video", reference="follows the video scenes", skip="still image, not followed").get(
        choice, "deferred: " + str(row.get("blocker", "")).strip())


def check(folder, *, final=False, package=None, packages=None, recheck=False):
    """New standards apply unless recheck is asked for. A recheck reads an approved ZIP and completes nothing."""
    scope, active, stamps = request.roster(folder)
    charts = scope.get("task") == "chart"
    if recheck:
        require(not charts, "Chart-only work has one standard. Use --final")
        final = True
    if final:
        require(charts == (packages is not None), "Only chart work requires a separate --packages folder")
        if charts:
            require(packages.is_dir() and not folder.samefile(packages), "Separate chart materials and map ZIPs")
    destination = packages if charts else folder
    if package is not None:
        require(final and scope["delivery"] == "install", "ZIP-only work is not a local installation")
    rows = read(folder, REVIEW)
    errors = [f"{k}: unexpected review" for k in rows if k not in active]
    decisions = {choice: [] for choice in (("chart",) if charts else OUTCOMES)}
    variants, comparisons, blocked = {}, [], {}
    for key, source in active.items():
        try:
            require(key in rows, "Missing decision")
            row = rows[key]
            if recheck:
                require(NEW not in row, "This stage was started with the current tools. Use --final")
                require(approval(folder, source), "No approval or installation record matches this ZIP. "
                        "It changed after approval or was never approved, so use --final")
            # A missing marker or lyric record never selects the older standard. Only --recheck does.
            complete = final and not charts
            if recheck:
                complete = isinstance(row.get("lyrics"), dict) and "coverage" in row["lyrics"]
            decision = check_row(folder, source, row, stamps[key], scope, complete=complete, legacy=recheck)
            if final:
                variants[key] = check_package(destination, source, row, scope, key, materials=folder, legacy=recheck)
            if not charts:
                proof = quality_review.directory(folder, source["zip"])
                judged = final and (not recheck or (proof / "review.json").is_file())
                comparisons.append((key, source["audio"], row, read(proof, "review.json") if judged else None))
            decisions[decision].append(key)
        except (OSError, ValueError, BadZipFile, RuntimeError, OverflowError, TypeError, KeyError) as err:
            reason = None if recheck else held(folder, key)
            if reason:
                blocked[key] = f"{reason} ({err})"
            else:
                errors.append(f"{key} ({source['zip']}): {err}")
    if final:
        planned = {src["zip"].casefold() for src in active.values()}
        for path in destination.iterdir():
            if path.suffix.lower() == ".zip" and path.name.casefold() not in planned:
                errors.append(f"Unlisted ZIP {path.name}")
    require(not errors, "\n".join(errors))
    quality_review.compare(comparisons)
    if package is not None:
        match = next((k for k, src in active.items() if (destination / src["zip"]).samefile(package)), None)
        require(match is not None, "Package missing from source list")
        require(match not in blocked, f"{match}: recorded as blocked. {blocked.get(match)}")
        return dict(song=match, decision=rows[match].get("decision", "chart"), reviewSHA256=fingerprint(rows),
                    requestSHA256=fingerprint(scope), variants=variants[match],
                    **(dict(standard=OLD_STANDARD) if recheck else {}))
    result = dict(phase="recheck" if recheck else "final" if final else "plan", mode=scope["mode"], delivery=scope["delivery"],
                  requested=len(scope["items"]), excluded=scope.get("exclude", []), songs=len(active),
                  byDecision=decisions, counts={k: len(ids) for k, ids in decisions.items()})
    if blocked:
        # The other songs can be delivered. The request as a whole stays unfinished.
        result.update(phase="partial" if final else "plan", completed=False, blocked=blocked,
                      finished=list(variants) if final else [k for k in active if k not in blocked])
    if recheck:
        result.update(standard=OLD_STANDARD, completed=False)
    elif final and not charts:
        for field in ("lyrics", "visibility", "height", "environment"):
            result[field] = {k: charts_[0][field] for k, charts_ in variants.items()}
        result["video"] = {k: video_note(active[k], rows[k]) for k in variants}
    if final and not recheck:
        for field in ("mods", "beatZero", "listening", "originalChart"):
            if notes := {k: charts_[0][field] for k, charts_ in variants.items() if field in charts_[0]}:
                result[field] = notes
        result["loudness"] = {k: level_note(destination / active[k]["zip"]) for k in variants}
    if final:
        for field in ("coverage", "warnings"):
            notes = {k: {q["file"]: q[field] for q in charts_ if field in q} for k, charts_ in variants.items()}
            if any(notes.values()):
                result[field] = {k: v for k, v in notes.items() if v}
        if alone := {k: charts_[0]["solo"] for k, charts_ in variants.items() if "solo" in charts_[0]}:
            result["solo"] = alone
        result.update(variantCount=sum(map(len, variants.values())), variants=variants)
        if len(variants) > 1:
            paths = [(k, stage_media.key(s["audio"]), destination / s["zip"]) for k, s in active.items() if k in variants]
            if not charts:
                result["motion"] = scene_review.shared_motion(paths)
            result["passages"] = pattern_review.shared_passages(paths)
    return result


def for_install(package, requested, *, existing_map=False, chart_review=None):
    folder = package.parent
    present = any((folder / f).exists() or (folder / f).is_symlink() for f in (SCOPE, SOURCES, REVIEW))
    if existing_map:
        require(not (requested or present or chart_review is not None),
                "Cannot bypass the existing review. Check the delivery folder")
        return None
    if chart_review is not None:
        require(not requested and not present, "Separate chart materials from map ZIPs")
        return check(chart_review, final=True, package=package, packages=folder)
    require(requested or present, "No request records. Use --existing-map only for an import or a limited existing-map edit")
    scope, active, _ = request.roster(folder)
    rows = read(folder, REVIEW)
    # Reinstalling the very ZIPs that were installed before keeps the standard they were approved under.
    again = (scope.get("task") != "chart" and settled(folder, active, rows) and
             all((folder / (src["zip"] + ".installed.json")).is_file() for src in active.values()))
    return check(folder, final=True, package=package, recheck=again)


def brief_result(result):
    """Condense completed checks for display only. Keep the editable form intact."""
    out = {k: v for k, v in result.items() if k not in ("variants", "movement", "motion", "passages")}
    if "review" in result or "waiting" in result:
        out["charts"] = []
        details = result["movement"]["files"]
        for item in result["variants"]:
            chart = {k: item[k] for k in ("file", "notes") if k in item}
            chart["repeatGroups"] = len(item.get("repeatCandidates", ()))
            flow = details.get(item["file"], {})
            chart.update({k: flow[k] for k in ("clock", "longest", "denseWindow") if k in flow})
            out["charts"].append(chart)
        out["comparisons"] = result["movement"]["comparisons"]
    elif "variants" in result:
        out["repeatGroups"] = {song: count for song, variants in result["variants"].items()
                               if (count := sum(len(v.get("repeatCandidates", ())) for v in variants))}
    for key in ("motion", "passages"):
        if key in result:
            groups = result[key]["shared"]
            out[key] = {"sampleGroups": len(groups), "first": groups[:1]}
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Directory for the request, roster and review")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--capture", type=Path, help="Record a numbered TSV or Markdown source list once")
    modes.add_argument("--init", action="store_true", help="Check the request and create a pending review")
    modes.add_argument("--refresh", action="store_true", help="Back up an old review and reconcile changed inputs")
    modes.add_argument("--editions", action="store_true", help="List recording and video identities offline")
    modes.add_argument("--inspect", metavar="SONG", help="Check a merged song and print a private review draft")
    modes.add_argument("--compare", type=Path, nargs="+", help="Also compare completed stage folders")
    modes.add_argument("--final", action="store_true", help="Compare every ZIP, chart and decision")
    modes.add_argument("--recheck", action="store_true",
                       help="Read-only look at an unchanged ZIP approved before the current checks. Never a completion")
    modes.add_argument("--fetch", action="store_true", help="Download the assigned videos, or retry an unattended batch")
    parser.add_argument("--unattended", action="store_true", help="Fetch all assigned footage at init or refresh")
    parser.add_argument("--packages", type=Path, help="Folder of a trial ZIP with --inspect, or of the final chart-only ZIPs")
    group = parser.add_argument_group("capture only")
    group.add_argument("--mode", choices=["interactive", "unattended"])
    group.add_argument("--delivery", choices=["install", "zip"])
    group.add_argument("--task", choices=["chart", "stage", "stage-only"])
    group.add_argument("--exclude", nargs="+")
    group.add_argument("--variants", nargs="+")
    group.add_argument("--forbid-downloads", action="store_true")
    parser.add_argument("--brief", action="store_true", help="Compact plan, inspection, comparison or final output")
    args = parser.parse_args()
    if args.brief and (args.capture or args.init or args.refresh or args.fetch or args.editions):
        parser.error("--brief supports the plan, --inspect, --compare, --recheck and --final")
    if args.unattended and not (args.init or args.refresh):
        parser.error("Use --unattended with --init or --refresh. Use --fetch to retry")
    if args.packages and not (args.final or args.inspect):
        parser.error("Use --packages with --inspect, or with --final for chart-only work")
    if not args.capture and any((args.mode, args.delivery, args.task, args.exclude, args.variants,
                                 args.forbid_downloads)):
        parser.error("Use request options with --capture")
    try:
        if args.capture:
            require(args.mode and args.delivery, "Capture requires --mode and --delivery")
            args.folder.mkdir(parents=True, exist_ok=True)
            result = request.capture(args.capture, args.folder, mode=args.mode, delivery=args.delivery,
                                     task=args.task or "stage", exclude=args.exclude or [],
                                     variants=args.variants or [], forbid=args.forbid_downloads)
        elif args.init or args.refresh:
            result = initialize(args.folder, args.unattended, args.refresh)
        elif args.fetch:
            result = fetch(args.folder)
        elif args.editions:
            result = editions(args.folder)
        elif args.inspect:
            result = inspect_song(args.folder, args.inspect, args.packages)
        elif args.compare:
            result = compare_folders([args.folder, *args.compare])
        else:
            result = check(args.folder, final=args.final, packages=args.packages, recheck=args.recheck)
        if args.brief:
            print(json.dumps(brief_result(result), ensure_ascii=False, separators=(",", ":")))
        else:
            print(json.dumps(result, indent=2, ensure_ascii=False))
        if result.get("blocked"):
            print("Not complete. Blocked songs: " + ", ".join(result["blocked"]), file=sys.stderr)
            sys.exit(3)
    except (OSError, ValueError, OverflowError, KeyError, TypeError, BadZipFile) as error:
        parser.exit(2, f"{parser.prog}: error: {error}\n")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    main()
