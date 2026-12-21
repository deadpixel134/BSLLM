"""Check stage decisions against the original song list and, with --final, the map ZIPs."""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path, PureWindowsPath
from zipfile import BadZipFile, ZipFile

SOURCES = "stage-sources.json"
REVIEW = "stage-review.json"
CONFIG = "cinema-video.json"
OUTCOMES = ("use", "reference", "skip", "na", "defer")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    obj = {}
    for key, value in pairs:
        require(key not in obj, f"Duplicate key {key!r}")
        obj[key] = value
    return obj


def parse(data, name):
    try:
        obj = json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique)
        require(isinstance(obj, dict), "Expected a JSON object")
        return obj
    except ValueError as err:
        raise ValueError(f"{name}: {err}") from err


def read(folder, name):
    path = folder / name
    require(path.is_file() and not path.is_symlink(),
            f"Missing regular {name}. See references/stage-review.md")
    return parse(path.read_bytes(), name)


def fingerprint(data):
    payload = json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def filled(value):
    return isinstance(value, str) and bool(value.strip())


def filename(name):
    return (filled(name) and name[-1] not in ". " and not PureWindowsPath(name).is_reserved()
            and not any(ord(c) < 32 or c in '<>:"/\\|?*' for c in name))


def roster(folder):
    sources = read(folder, SOURCES)
    active, names = {}, set()
    for key, row in sources.items():
        require(filled(key) and key == key.strip() and isinstance(row, dict), f"Invalid song {key!r}")
        if "exclude" in row:
            require(set(row) == {"exclude"} and filled(row["exclude"]), f"{key}: invalid exclusion")
            continue
        kind, name = row.get("kind"), row.get("zip")
        require(filled(row.get("audio")) and kind in ("audio", "mv", "lyrics", "visualizer", "live", "other"),
                f"{key}: identify the audio and source kind")
        require("video" in row and (row["video"] is None if kind == "audio" else filled(row["video"])),
                f"{key}: keep the video source separate from the map audio, use null for audio only")
        require(type(row.get("required", False)) is bool, f"{key}: required must be boolean")
        require(filename(name) and name.lower().endswith(".zip") and name.casefold() not in names,
                f"{key}: expected a unique ZIP filename")
        names.add(name.casefold())
        active[key] = row
    require(active, "No active songs in stage-sources.json")
    # Bind each decision to its own inputs and the initial set of IDs, including exclusions.
    ids = [sorted(sources), sorted(active)]
    return active, {k: fingerprint([ids, k, v]) for k, v in active.items()}


def seconds(n):
    return type(n) in (int, float) and n >= 0 and math.isfinite(n)


def check_row(source, row, stamp):
    require(isinstance(row, dict) and row.get("source") == stamp, "Source or roster changed. Review again")
    choice = row.get("decision")
    require(choice in OUTCOMES, "Unreviewed song. Choose use, reference, skip, na or defer")
    require((choice == "na") == (source["kind"] == "audio"), "Use na only for audio-only sources")
    require(not source.get("required") or choice == "use", "Requested video playback remains unresolved")
    for field in ("stage", "reason"):
        require(filled(row.get(field)), f"Missing {field}")
    if choice == "defer":
        require(filled(row.get("blocker")) and filled(row.get("fallback")), "Document the blocker and fallback")
    if choice in ("use", "reference", "skip"):
        require(seconds(row.get("at")) and filled(row.get("scene")), "Missing timed observation")
        require(row.get("edit") in ("same", "different", "excerpt"), "Compare the audio and video edits")
        require(filled(row.get("comparison")), "Compare playback and a stage without video for the same cue")
    if choice != "use":
        return
    require(row["edit"] != "different", "Resolve edit differences before selecting playback")
    require(filled(row.get("fallback")), "Describe the stage without video")
    if row["edit"] == "excerpt":
        require(filled(row.get("coverage")), "Document the matched excerpt and its boundaries")
    offset, sync = row.get("offsetMs"), row.get("sync")
    require(type(offset) is int and isinstance(sync, list) and len(sync) >= 3,
            "Provide offsetMs and start, middle and end sync pairs")
    prev = (-1, -1)
    for pair in sync:
        require(isinstance(pair, list) and len(pair) == 2 and all(seconds(t) for t in pair)
                and pair[0] > prev[0] and pair[1] > prev[1], "Expected increasing [map, video] seconds")
        # Catch a wrong sign or an edit jump. This is not a perceptual sync certification.
        require(abs((pair[1] - pair[0]) * 1000 - offset) <= 100, "Sync pair differs from offsetMs by over 100 ms")
        prev = pair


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


def check_package(folder, source, row):
    path = folder / source["zip"]
    require(path.is_file() and not path.is_symlink(), f"Missing regular ZIP {path.name}")
    with ZipFile(path) as archive:
        files = {}
        for item in archive.infolist():
            key = item.filename.casefold()
            require(filename(item.filename) and key not in files, f"Invalid or duplicate member {item.filename}")
            require(key not in (SOURCES, REVIEW), "Keep the private review outside the map ZIP")
            files[key] = item
        require("info.dat" in files, "Missing Info.dat")
        info = parse(archive.read(files["info.dat"]), "Info.dat")
        require(not requires_cinema(info), "Keep Cinema optional for players")
        require((CONFIG in files) == (row["decision"] == "use"), "Decision disagrees with cinema-video.json")
        if CONFIG not in files:
            return
        cfg = parse(archive.read(files[CONFIG]), CONFIG)
        remote = [cfg[k] for k in ("videoID", "videoUrl") if cfg.get(k)]
        if remote:
            require(remote == [source["video"]], "Check the selected video ID or URL")
        else:
            name = cfg.get("videoFile")
            require(filename(name) and name == source["video"] and name.casefold() in files
                    and files[name.casefold()].file_size, "Missing or mismatched local video")
        offset = cfg.get("offset", 0)
        require(type(offset) is int and offset == row["offsetMs"], "Cinema offset differs from offsetMs")


def check(folder, *, final=False, package=None):
    active, stamps = roster(folder)
    rows = read(folder, REVIEW)
    errors = [f"{k}: unexpected review" for k in rows if k not in active]
    decisions = {choice: [] for choice in OUTCOMES}
    for key, source in active.items():
        try:
            require(key in rows, "Missing decision")
            row = rows[key]
            check_row(source, row, stamps[key])
            if final:
                check_package(folder, source, row)
            decisions[row["decision"]].append(key)
        except (OSError, ValueError, BadZipFile, RuntimeError, OverflowError) as err:
            errors.append(f"{key} ({source['zip']}): {err}")
    if final:
        planned = {src["zip"].casefold() for src in active.values()}
        for path in folder.iterdir():
            if path.suffix.lower() == ".zip" and path.name.casefold() not in planned:
                errors.append(f"Unlisted ZIP {path.name}")
    require(not errors, "\n".join(errors))
    if package is not None:
        match = next((k for k, src in active.items() if (folder / src["zip"]).samefile(package)), None)
        require(match is not None, "Package missing from source list")
        return dict(song=match, decision=rows[match]["decision"], reviewSHA256=fingerprint(rows))
    return dict(phase="final" if final else "plan", songs=len(active), byDecision=decisions,
                counts={name: len(ids) for name, ids in decisions.items()})


def for_install(package, requested):
    folder = package.parent
    if requested or any((folder / name).exists() or (folder / name).is_symlink() for name in (SOURCES, REVIEW)):
        return check(folder, final=True, package=package)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Dedicated delivery folder with stage-sources.json")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--init", action="store_true", help="Create pending stage-review.json once")
    modes.add_argument("--final", action="store_true", help="Also compare every ZIP with its decision")
    args = parser.parse_args()
    try:
        if args.init:
            _, stamps = roster(args.folder)
            rows = {key: dict(source=stamp, decision="pending", stage="", reason="")
                    for key, stamp in stamps.items()}
            with (args.folder / REVIEW).open("x", encoding="utf-8") as out:
                json.dump(rows, out, indent=2, ensure_ascii=False)
                out.write("\n")
            result = dict(pending=list(rows))
        else:
            result = check(args.folder, final=args.final)
        print(json.dumps(result, indent=2, ensure_ascii=False))
    except (OSError, ValueError, OverflowError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
