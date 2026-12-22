"""Reconcile the original request, each video observation and the delivered maps."""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import BadZipFile, ZipFile

if __package__:
    from . import chart_checks, pattern_review, quality_review, request_scope as request, scene_review, stage_media
    from .request_scope import REVIEW, SCOPE, SOURCES, filename, filled, fingerprint, parse, read, require
else:
    import chart_checks
    import pattern_review
    import quality_review
    import request_scope as request
    import scene_review
    import stage_media
    from request_scope import REVIEW, SCOPE, SOURCES, filename, filled, fingerprint, parse, read, require

CONFIG = "cinema-video.json"
OUTCOMES = ("use", "reference", "skip", "na", "defer")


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
                       scenes=[], development="")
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


def fetch(folder, *, local_only=False):
    scope, active, stamps = request.roster(folder)
    require(scope["mode"] == "unattended" and local_only == (scope.get("downloads") == "forbid"),
            "Use --fetch only for unattended downloads")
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


def check_row(folder, source, row, stamp, scope, *, complete=False):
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
    for field in ("stage", "reason"):
        require(filled(row.get(field)), f"Missing {field}")
    if choice == "defer":
        require(filled(row.get("blocker")) and filled(row.get("fallback")), "Document the blocker and fallback")
    require(not limited or choice == "defer", "Record unavailable references as defer")
    if footage and (choice != "defer" or automatic):
        primary, duration = observe(footage, row, automatic)
        require(filled(row.get("comparison")), "Compare playback and a stage without video for the same cue")
    scene_review.plan(row, complete=complete)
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


def check_package(folder, source, row, scope, song, *, materials=None, draft=False):
    path = folder / source["zip"]
    require(path.is_file() and not path.is_symlink(), f"Missing regular ZIP {path.name}")
    with ZipFile(path) as archive:
        files = chart_checks.map_files(archive)
        info = parse(archive.read(files["info.dat"]), "Info.dat")
        if scope.get("task") != "chart":
            check_cinema(archive, files, info, source, row)
        records = chart_checks.verify(archive, files, info, scope, row, song)
        if scope.get("task") != "chart":
            findings = (scene_review.examine(archive, files, info, row) if draft else
                        scene_review.verify(path, archive, files, info, row))
            for rec in records:
                rec["sceneCues"] = len(row["scenes"])
                rec["repeatCandidates"] = findings[rec["file"]]
        patterns, attacks = pattern_review.inspect(archive, files, info)
        result = quality_review.assess(materials or folder, path, song, scope, row, records, attacks, draft=draft)
        if draft:
            return dict(**result, variants=records, movement=patterns)
        for rec in records:
            rec["reviewSHA256"] = result
        return records


def inspect_song(folder, song, packages=None):
    scope, active, stamps = request.roster(folder)
    require(song in active, "Unknown song or excluded ID")
    require((scope.get("task") == "chart") == (packages is not None),
            "Only chart-only builds use --packages")
    if packages is not None:
        require(packages.is_dir() and not folder.samefile(packages), "Keep chart-only ZIPs separate")
    row = read(folder, REVIEW)[song]
    check_row(folder, active[song], row, stamps[song], scope, complete=True)
    return check_package(packages or folder, active[song], row, scope, song, materials=folder, draft=True)


def comparison_source(src, path):
    """Two review folders can both name an unrelated local recording song.ogg."""
    name = src["audio"]
    if stage_media.url(name):
        return name
    with ZipFile(path) as z:
        files = chart_checks.map_files(z)
        info = parse(z.read(files["info.dat"]), "Info.dat")
        audio = info.get("_songFilename") or (info.get("audio") or {}).get("songFilename")
        require(filled(audio), "Missing song audio")
        with z.open(files[audio.casefold()]) as stream:
            return stage_media.key(name)+"-"+hashlib.file_digest(stream, "sha256").hexdigest()


def compare_folders(folders):
    group, motion = [], []
    for directory in folders:
        scope, active, _ = request.roster(directory)
        require(scope.get("task") != "chart", "Use --compare on stage work")
        check(directory, final=True)
        rows = read(directory, REVIEW)
        for k, src in active.items():
            place = quality_review.directory(directory, src["zip"])
            label = str(directory) + "/" + k
            source = comparison_source(src, directory / src["zip"])
            group.append((label, source, rows[k], read(place, "review.json")))
            motion.append((label, stage_media.key(source), directory / src["zip"]))
    quality_review.compare(group)
    return dict(folders=len(folders), songs=len(group), motion=scene_review.shared_motion(motion),
                passages=pattern_review.shared_passages(motion))


def check(folder, *, final=False, package=None, packages=None):
    scope, active, stamps = request.roster(folder)
    charts = scope.get("task") == "chart"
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
    variants, comparisons = {}, []
    for key, source in active.items():
        try:
            require(key in rows, "Missing decision")
            row = rows[key]
            # Existing approved packages remain verifiable. New stage saves and inspections
            # already require full evidence. Never accept a half-written coverage record.
            complete = final and not charts and isinstance(row.get("lyrics"), dict) and "coverage" in row["lyrics"]
            decision = check_row(folder, source, row, stamps[key], scope, complete=complete)
            if final:
                variants[key] = check_package(destination, source, row, scope, key, materials=folder)
            if not charts:
                proof = quality_review.directory(folder, source["zip"])
                comparisons.append((key, source["audio"], row, read(proof, "review.json") if final else None))
            decisions[decision].append(key)
        except (OSError, ValueError, BadZipFile, RuntimeError, OverflowError, TypeError, KeyError) as err:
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
        return dict(song=match, decision=rows[match].get("decision", "chart"), reviewSHA256=fingerprint(rows),
                    requestSHA256=fingerprint(scope), variants=variants[match])
    result = dict(phase="final" if final else "plan", mode=scope["mode"], delivery=scope["delivery"],
                  requested=len(scope["items"]), excluded=scope.get("exclude", []), songs=len(active),
                  byDecision=decisions, counts={k: len(ids) for k, ids in decisions.items()})
    if final:
        result.update(variantCount=sum(map(len, variants.values())), variants=variants)
        if len(active) > 1:
            paths = [(k, stage_media.key(s["audio"]), destination / s["zip"]) for k, s in active.items()]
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
    return check(folder, final=True, package=package)


def brief_result(result):
    """Condense completed checks for display only. Keep the editable form intact."""
    out = {k: v for k, v in result.items() if k not in ("variants", "movement", "motion", "passages")}
    if "review" in result:
        out["charts"] = []
        details = result["movement"]["files"]
        for item in result["variants"]:
            chart = {k: item[k] for k in ("file", "notes") if k in item}
            chart["repeatGroups"] = len(item.get("repeatCandidates", ()))
            flow = details.get(item["file"], {})
            chart.update({k: flow[k] for k in ("clock", "longest", "denseWindow") if k in flow})
            out["charts"].append(chart)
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
    modes.add_argument("--fetch", action="store_true", help="Retry acquisition in an unattended batch")
    parser.add_argument("--unattended", action="store_true", help="Fetch all assigned footage at init or refresh")
    parser.add_argument("--packages", type=Path, help="Chart-only final ZIP directory")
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
        parser.error("--brief supports the plan, --inspect, --compare and --final")
    if args.unattended and not (args.init or args.refresh):
        parser.error("Use --unattended with --init or --refresh. Use --fetch to retry")
    if args.packages and not (args.final or args.inspect):
        parser.error("Use --packages with --inspect or --final for chart-only work")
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
            result = check(args.folder, final=args.final, packages=args.packages)
        if args.brief:
            print(json.dumps(brief_result(result), ensure_ascii=False, separators=(",", ":")))
        else:
            print(json.dumps(result, indent=2, ensure_ascii=False))
    except (OSError, ValueError, OverflowError, KeyError, TypeError, BadZipFile) as error:
        parser.error(str(error))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
