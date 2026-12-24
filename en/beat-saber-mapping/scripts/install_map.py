"""Install a completed Beat Saber ZIP once, even with shared BSManager libraries."""
import argparse
import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path, PureWindowsPath
from uuid import uuid4
from zipfile import BadZipFile, ZipFile

if __package__:
    from .stage_review import for_install
    from .chart_checks import map_files
    from . import game_access
else:
    from stage_review import for_install
    from chart_checks import map_files
    import game_access


def component(name):
    """One literal Windows filename, never a path, stream, device or wildcard."""
    if (not isinstance(name, str) or not name or name[-1] in " ."
            or any(ord(ch) < 32 or ch in '<>:"/\\|?*' for ch in name)
            or PureWindowsPath(name).is_reserved()):
        raise ValueError(f"Invalid file or directory name {name!r}")
    return name


def child(parent, name):
    """The library itself may be a junction. Never traverse one below it."""
    dest = parent / component(name)
    if dest.resolve() != dest or dest.is_symlink() or dest.is_junction():
        raise ValueError(f"Refusing to modify a linked path. {dest}")
    return dest


def digest(stream):
    return hashlib.file_digest(stream, "sha256").hexdigest()


def files(folder):
    result = {}
    for f in folder.iterdir():
        if not child(folder, f.name).is_file():
            raise ValueError(f"Unexpected subdirectory or special file. {f}")
        with f.open("rb") as stream:
            result[f.name] = digest(stream)
    return result


def inspect_zip(z):
    """Read every member, including optional Cinema and Vivify assets."""
    names, hashes = {}, {}
    for key, item in map_files(z).items():
        name = component(item.orig_filename)
        names[key] = name
        with z.open(item) as stream:
            hashes[name] = digest(stream)

    def require(name):
        actual = names.get(component(name).casefold())
        if not actual:
            raise ValueError(f"Missing required file in ZIP. {name}")
        return actual

    def read_data(name):
        obj = json.loads(z.read(require(name)).decode("utf-8-sig"))
        if not isinstance(obj, dict) or not obj:
            raise ValueError(f"Empty or invalid map data. {name}")
        return obj

    info = read_data("Info.dat")
    if str(info.get("version", "")).startswith("4."):
        require(info["audio"]["songFilename"])
        require(info["coverImageFilename"])
        read_data(info["audio"]["audioDataFilename"])
        if info.get("songPreviewFilename"):
            require(info["songPreviewFilename"])
        charts = [d["beatmapDataFilename"] for d in info["difficultyBeatmaps"]]
        for light in {d["lightshowDataFilename"] for d in info["difficultyBeatmaps"]}:
            read_data(light)
    else:
        require(info["_songFilename"])
        require(info["_coverImageFilename"])
        charts = [d["_beatmapFilename"] for group in info["_difficultyBeatmapSets"]
                  for d in group["_difficultyBeatmaps"]]
    if not charts:
        raise ValueError("No difficulty files found.")
    for name in set(charts):
        read_data(name)
    return hashes


def level_hash(z):
    """The number playlists and scores know this level by, Info.dat and every difficulty in order. None for the newer Info format."""
    names = {n.casefold(): n for n in z.namelist()}
    raw = z.read(names["info.dat"])
    total = hashlib.sha1(raw, usedforsecurity=False)
    sets = json.loads(raw.decode("utf-8-sig")).get("_difficultyBeatmapSets")
    for row in (d for group in sets or () for d in group["_difficultyBeatmaps"]):
        total.update(z.read(names[row["_beatmapFilename"].casefold()]))
    return total.hexdigest().upper() if sets else None


def running():
    # Query image names only. No process is closed or modified.
    tasklist = Path(os.environ["SystemRoot"]) / "System32/tasklist.exe"
    data = subprocess.check_output([str(tasklist), "/FO", "CSV", "/NH"], timeout=20)
    names = {row[0].casefold() for row in csv.reader(data.decode("ascii", "replace").splitlines())
             if row and row[0].lower().endswith(".exe")}
    if not names:
        raise RuntimeError("Could not check whether the game is running.")
    return bool(names & {"beat saber.exe", "beatsaber.exe"})


class GameRunning(RuntimeError):
    """The game stayed open for the whole wait."""


def wait_until_closed(minutes):
    if running():
        print(f"Installation will resume when Beat Saber closes. Waiting up to {minutes:g} minutes.", file=sys.stderr, flush=True)
        until = time.monotonic() + minutes * 60
        while running():
            if time.monotonic() >= until:
                raise GameRunning("The game is running.")
            time.sleep(min(5, max(.1, until - time.monotonic())))


def library(game):
    if os.name != "nt":
        raise OSError("Map installation requires Windows.")
    game = game.resolve(strict=True)
    if not (game / "Beat Saber.exe").is_file():
        raise ValueError(f"Expected the Beat Saber installation directory. {game}")
    visible = game / "Beat Saber_Data/CustomLevels"
    levels = visible.resolve(strict=True)
    if not levels.is_dir() or levels.name.lower() != "customlevels":
        raise ValueError(f"Check the CustomLevels path. {levels}")
    views = [visible]
    if game.parent.name.casefold() == "bsinstances":
        for base in game.parent.iterdir():
            other = base / "Beat Saber_Data/CustomLevels"
            if (other != visible and (base / "Beat Saber.exe").is_file()
                    and other.is_dir() and other.samefile(levels)):
                views.append(other)
    return levels, views


def baseline(source, dest):
    if source.suffix.lower() == ".zip":
        with ZipFile(source) as prior:
            return inspect_zip(prior)
    evidence = json.loads(source.read_text(encoding="utf-8-sig"))
    if Path(evidence["folder"]).resolve() != dest:
        raise ValueError("The previous receipt identifies another map directory.")
    return {name: value.lower() for name, value in evidence["files"].items()}


def verify(views, dest, expected):
    for view in views:
        actual = view / dest.name
        if actual.resolve(strict=True) != dest or files(dest) != expected:
            raise RuntimeError(f"Installation path or SHA-256 mismatch. {actual}")


def install(package, *, game, folder=None, previous=None, sha256=None, check=False,
            stage_review=False, existing_map=False, chart_review=None, wait=5):
    levels, views = library(game)
    package = package.resolve(strict=True)
    if package.is_relative_to(levels) or package.suffix.lower() != ".zip":
        raise ValueError("Select a verified ZIP outside CustomLevels.")
    receipt = child(package.parent, package.name + ".installed.json")
    prior = receipt.read_bytes() if receipt.exists() else None
    record = json.loads(prior) if prior else {}
    if prior is not None and record.get("format") != "beat-saber-mapping/1":
        raise ValueError(f"The receipt path conflicts with another file. {receipt}")
    name = folder if folder is not None else (Path(record["folder"]).name if record else package.stem)
    dest = child(levels, name)
    if record and Path(record["folder"]) != dest:
        raise ValueError("This receipt points to another directory. Use a separate ZIP per edition.")
    with package.open("rb") as stream:
        checksum = digest(stream)
        if sha256 is not None and checksum != sha256.lower():
            raise ValueError("The package changed after verification.")
        with ZipFile(stream) as z:
            expected = inspect_zip(z)
            old = files(dest) if dest.exists() else None
            info = {"format": "beat-saber-mapping/1", "zipSHA256": checksum,
                    "folder": str(dest), "visibleVia": [str(v / name) for v in views],
                    "files": expected, "backup": record.get("backup"), "levelHash": level_hash(z)}
            options = dict(existing_map=existing_map, chart_review=chart_review)
            review = for_install(package, stage_review, **options)
            if review is not None:
                info["stageReview"] = review
            if old == expected:
                verify(views, dest, expected)
                info["gameAccess"] = game_access.check(dest, expected)
                return dict(info, status="already_installed")
            if old is not None:
                if previous is None and prior is None:
                    raise ValueError("A map with this name already exists. Provide the previous receipt or ZIP.")
                if old != baseline(previous or receipt, dest):
                    raise ValueError("Installed files differ from the receipt. Kept the existing directory.")
            if check:
                return dict(info, status="would_update" if old else "would_install")

            # Keep the candidate out of the song list until its full contents match.
            with tempfile.TemporaryDirectory(prefix=".map-stage-", dir=levels.parent) as tmp:
                stage = child(levels.parent, Path(tmp).name)
                if stage != Path(tmp).resolve(strict=True):
                    raise RuntimeError("The temporary path changed.")
                fresh = child(stage, "map")
                fresh.mkdir()
                for entry in z.infolist():
                    with z.open(entry) as src, child(fresh, entry.filename).open("xb") as dst:
                        shutil.copyfileobj(src, dst, 1024 * 1024)
                if files(fresh) != expected:
                    raise RuntimeError("Staged files differ from the ZIP.")
                info["stageAccess"] = game_access.check(fresh, expected, candidate=True)
                backup = None
                if old is not None:
                    backups = child(levels.parent, "CodexMapBackups")
                    backups.mkdir(exist_ok=True)
                    backup = child(backups, uuid4().hex + " " + name)
                    info["backup"] = str(backup)
                while True:
                    wait_until_closed(wait)
                    with package.open("rb") as latest:
                        if digest(latest) != checksum:
                            raise RuntimeError("ZIP changed while waiting. Verify the new package.")
                    if (library(game)[0] != levels or child(levels, name) != dest
                            or (files(dest) if dest.exists() else None) != old
                            or (receipt.read_bytes() if receipt.exists() else None) != prior):
                        raise RuntimeError("The shared library or installed files changed during staging.")
                    if for_install(package, stage_review, **options) != review:
                        raise RuntimeError("Stage review changed while waiting. Verify the delivery again.")
                    if not running():
                        break
                moved = placed = False
                try:
                    if backup:
                        dest.rename(backup)
                        moved = True
                    fresh.rename(dest)
                    placed = True
                    verify(views, dest, expected)
                    info["gameAccess"] = game_access.check(dest, expected)
                    if backup and files(backup) != old:
                        raise RuntimeError("Could not verify the backup.")
                    info.update(status="updated" if moved else "installed",
                                verified=datetime.now(timezone.utc).isoformat())
                    # Commit evidence only after the game-visible files have been verified.
                    part = child(package.parent, uuid4().hex + ".tmp")
                    try:
                        with part.open("x", encoding="utf-8") as f:
                            json.dump(info, f, ensure_ascii=False, indent=2)
                        if (receipt.read_bytes() if receipt.exists() else None) != prior:
                            raise RuntimeError("Another process modified the receipt.")
                        part.replace(receipt)
                    finally:
                        part.unlink(missing_ok=True)
                except BaseException as failure:
                    if placed:
                        try:
                            wait_until_closed(wait)
                        except GameRunning:
                            raise RuntimeError(f"Verification failed and the running game prevented a rollback. Close it and check {dest}. "
                                               f"Previous files: {backup or 'none'}") from failure
                        live = child(levels, name)
                        # Keep unexpected data outside the library if a concurrent edit occurred.
                        try:
                            unchanged = files(live) == expected
                        except (ValueError, OSError):
                            unchanged = False
                        if unchanged:
                            live.rename(fresh)
                        else:
                            saved = child(levels.parent, "MapReview-" + uuid4().hex)
                            live.rename(saved)
                            print(f"Kept the modified copy at {saved}", file=sys.stderr)
                    if moved:
                        child(backups, backup.name).rename(dest)
                        if files(dest) != old:
                            raise RuntimeError("Could not confirm restoration of the previous installation.") from failure
                    raise
                return dict(info, receipt=str(receipt))


def brief(report):
    """For the screen only. stage_review.py --final has shown the sentences per chart, and the receipt keeps everything."""
    out = {k: v for k, v in report.items() if k not in ("format", "files", "stageReview")}
    out["files"] = len(report["files"])
    if review := report.get("stageReview"):
        out["stageReview"] = {k: review[k] for k in ("song", "decision", "standard") if k in review}
        out["stageReview"]["charts"] = [row["file"] for row in review["variants"]]
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("package", type=Path, help="Verified map ZIP")
    p.add_argument("--folder", help="Folder under CustomLevels. Defaults to the recorded directory or ZIP stem.")
    p.add_argument("--game-root", type=Path, required=True, help="Beat Saber installation directory")
    p.add_argument("--previous", type=Path, help="Previous JSON receipt or previous map ZIP")
    p.add_argument("--sha256", help="SHA-256 recorded when the map ZIP passed validation")
    p.add_argument("--check", action="store_true", help="Compare installed files with the package without writing")
    p.add_argument("--brief", action="store_true", help="Leave out file hashes and the review sentences repeated for each difficulty")
    p.add_argument("--wait", type=float, default=5, metavar="MINUTES", help="How long to wait for a running game. Default 5 minutes")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--stage-review", action="store_true", help="Require request, sources and stage review next to the ZIP")
    mode.add_argument("--chart-review", type=Path, metavar="DIR", help="Directory with separate chart-only review records")
    mode.add_argument("--existing-map", action="store_true", help="Existing map import or limited edit without review files")
    a = p.parse_args()
    if not 0 <= a.wait <= 1440:
        p.error("--wait takes 0 to 1440 minutes")
    try:
        report = install(a.package, game=a.game_root, folder=a.folder, previous=a.previous,
                         sha256=a.sha256, check=a.check, stage_review=a.stage_review,
                         chart_review=a.chart_review, existing_map=a.existing_map, wait=a.wait)
        print(json.dumps(brief(report) if a.brief else report, ensure_ascii=False, indent=2))
    except GameRunning:
        # Nothing in the library has changed. The same command finishes the job later.
        print(json.dumps(dict(status="waiting_for_game", changed=False, package=str(a.package),
                              next="close the game and run the same command again"), ensure_ascii=False, indent=2))
        return 3
    except (BadZipFile, OSError, KeyError, ValueError, TypeError, AttributeError, RuntimeError,
            subprocess.SubprocessError) as error:
        p.error(str(error))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    sys.exit(main())
