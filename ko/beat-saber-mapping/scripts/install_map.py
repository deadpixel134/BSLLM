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
        raise ValueError(f"허용되지 않는 파일 또는 폴더 이름 {name!r}")
    return name


def child(parent, name):
    """The library itself may be a junction. Never traverse one below it."""
    dest = parent / component(name)
    if dest.resolve() != dest or dest.is_symlink() or dest.is_junction():
        raise ValueError(f"연결된 경로는 변경할 수 없습니다. {dest}")
    return dest


def digest(stream):
    return hashlib.file_digest(stream, "sha256").hexdigest()


def files(folder):
    result = {}
    for f in folder.iterdir():
        if not child(folder, f.name).is_file():
            raise ValueError(f"하위 폴더나 특수 파일을 확인하세요. {f}")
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
            raise ValueError(f"ZIP에 필수 파일이 없습니다. {name}")
        return actual

    def read_data(name):
        obj = json.loads(z.read(require(name)).decode("utf-8-sig"))
        if not isinstance(obj, dict) or not obj:
            raise ValueError(f"비어 있거나 잘못된 맵 데이터입니다. {name}")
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
        raise ValueError("난이도 파일이 없습니다.")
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
        raise RuntimeError("실행 중인 게임을 확인할 수 없습니다.")
    return bool(names & {"beat saber.exe", "beatsaber.exe"})


class GameRunning(RuntimeError):
    """The game stayed open for the whole wait."""


def wait_until_closed(minutes):
    if running():
        print(f"Beat Saber가 종료되면 설치를 계속합니다. 최대 {minutes:g}분 기다립니다.", file=sys.stderr, flush=True)
        until = time.monotonic() + minutes * 60
        while running():
            if time.monotonic() >= until:
                raise GameRunning("게임이 켜져 있습니다.")
            time.sleep(min(5, max(.1, until - time.monotonic())))


def library(game):
    if os.name != "nt":
        raise OSError("Map installation requires Windows.")
    game = game.resolve(strict=True)
    if not (game / "Beat Saber.exe").is_file():
        raise ValueError(f"Beat Saber 설치 경로가 아닙니다. {game}")
    visible = game / "Beat Saber_Data/CustomLevels"
    levels = visible.resolve(strict=True)
    if not levels.is_dir() or levels.name.lower() != "customlevels":
        raise ValueError(f"CustomLevels 경로를 확인하세요. {levels}")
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
        raise ValueError("이전 설치 기록의 대상 폴더가 다릅니다.")
    return {name: value.lower() for name, value in evidence["files"].items()}


def verify(views, dest, expected):
    for view in views:
        actual = view / dest.name
        if actual.resolve(strict=True) != dest or files(dest) != expected:
            raise RuntimeError(f"설치 경로 또는 SHA-256이 다릅니다. {actual}")


def install(package, *, game, folder=None, previous=None, sha256=None, check=False,
            stage_review=False, existing_map=False, chart_review=None, wait=5):
    levels, views = library(game)
    package = package.resolve(strict=True)
    if package.is_relative_to(levels) or package.suffix.lower() != ".zip":
        raise ValueError("CustomLevels 밖에 있는 완성본 ZIP을 지정하세요.")
    receipt = child(package.parent, package.name + ".installed.json")
    prior = receipt.read_bytes() if receipt.exists() else None
    record = json.loads(prior) if prior else {}
    if prior is not None and record.get("format") != "beat-saber-mapping/1":
        raise ValueError(f"다른 파일과 설치 기록 경로가 겹칩니다. {receipt}")
    name = folder if folder is not None else (Path(record["folder"]).name if record else package.stem)
    dest = child(levels, name)
    if record and Path(record["folder"]) != dest:
        raise ValueError("이 ZIP의 설치 기록이 다른 폴더를 가리킵니다. 버전별 ZIP을 구분하세요.")
    with package.open("rb") as stream:
        checksum = digest(stream)
        if sha256 is not None and checksum != sha256.lower():
            raise ValueError("완성본 ZIP이 검증 후 변경되었습니다.")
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
                    raise ValueError("같은 이름의 맵이 있습니다. 이전 설치 기록이나 이전 ZIP과 대조하세요.")
                if old != baseline(previous or receipt, dest):
                    raise ValueError("설치본에 기록과 다른 파일이 있습니다. 기존 폴더를 보존했습니다.")
            if check:
                return dict(info, status="would_update" if old else "would_install")

            # Keep the candidate out of the song list until its full contents match.
            with tempfile.TemporaryDirectory(prefix=".map-stage-", dir=levels.parent) as tmp:
                stage = child(levels.parent, Path(tmp).name)
                if stage != Path(tmp).resolve(strict=True):
                    raise RuntimeError("임시 경로가 바뀌었습니다.")
                fresh = child(stage, "map")
                fresh.mkdir()
                for entry in z.infolist():
                    with z.open(entry) as src, child(fresh, entry.filename).open("xb") as dst:
                        shutil.copyfileobj(src, dst, 1024 * 1024)
                if files(fresh) != expected:
                    raise RuntimeError("임시 사본의 파일이 ZIP과 다릅니다.")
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
                            raise RuntimeError("대기 중 ZIP이 바뀌었습니다. 새 완성본을 검증하세요.")
                    if (library(game)[0] != levels or child(levels, name) != dest
                            or (files(dest) if dest.exists() else None) != old
                            or (receipt.read_bytes() if receipt.exists() else None) != prior):
                        raise RuntimeError("설치 준비 중 공유 경로나 기존 파일이 바뀌었습니다.")
                    if for_install(package, stage_review, **options) != review:
                        raise RuntimeError("설치 대기 중 무대 검토 기록이 바뀌었습니다. 검증을 다시 진행하세요.")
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
                        raise RuntimeError("백업을 대조하지 못했습니다.")
                    info.update(status="updated" if moved else "installed",
                                verified=datetime.now(timezone.utc).isoformat())
                    # Commit evidence only after the game-visible files have been verified.
                    part = child(package.parent, uuid4().hex + ".tmp")
                    try:
                        with part.open("x", encoding="utf-8") as f:
                            json.dump(info, f, ensure_ascii=False, indent=2)
                        if (receipt.read_bytes() if receipt.exists() else None) != prior:
                            raise RuntimeError("다른 작업이 설치 기록을 변경했습니다.")
                        part.replace(receipt)
                    finally:
                        part.unlink(missing_ok=True)
                except BaseException as failure:
                    if placed:
                        try:
                            wait_until_closed(wait)
                        except GameRunning:
                            raise RuntimeError(f"설치 검사에 실패했지만 게임이 켜져 있어 되돌리지 못했습니다. 게임을 끄고 {dest}를 확인하세요. "
                                               f"이전 파일은 {backup or '없음'}") from failure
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
                            print(f"변경된 사본을 보존했습니다. {saved}", file=sys.stderr)
                    if moved:
                        child(backups, backup.name).rename(dest)
                        if files(dest) != old:
                            raise RuntimeError("이전 설치본 복구를 확인할 수 없습니다.") from failure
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
    p.add_argument("package", type=Path, help="검증한 최종 맵 ZIP")
    p.add_argument("--folder", help="CustomLevels 바로 아래의 맵 폴더 이름. 기본은 기존 기록 또는 ZIP 이름")
    p.add_argument("--game-root", type=Path, required=True, help="대상 Beat Saber 설치 폴더")
    p.add_argument("--previous", type=Path, help="이전 설치 기록 JSON 또는 이전 버전 ZIP")
    p.add_argument("--sha256", help="검증 당시 완성본 ZIP의 SHA-256")
    p.add_argument("--check", action="store_true", help="실제 변경 없이 설치 상태와 패키지 대조")
    p.add_argument("--brief", action="store_true", help="파일별 해시와 난이도마다 되풀이되는 검토 문장을 빼고 출력")
    p.add_argument("--wait", type=float, default=5, metavar="MINUTES", help="게임이 켜져 있을 때 기다릴 시간. 기본 5분")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--stage-review", action="store_true", help="ZIP 옆의 원 요청과 곡 목록, 무대 검토를 확인")
    mode.add_argument("--chart-review", type=Path, metavar="DIR", help="채보 전용 작업의 별도 자료 폴더")
    mode.add_argument("--existing-map", action="store_true", help="검토 자료가 없는 기존 맵 가져오기와 부분 수정 전용")
    a = p.parse_args()
    if not 0 <= a.wait <= 1440:
        p.error("--wait는 0에서 1440분 사이로 지정하세요.")
    try:
        report = install(a.package, game=a.game_root, folder=a.folder, previous=a.previous,
                         sha256=a.sha256, check=a.check, stage_review=a.stage_review,
                         chart_review=a.chart_review, existing_map=a.existing_map, wait=a.wait)
        print(json.dumps(brief(report) if a.brief else report, ensure_ascii=False, indent=2))
    except GameRunning:
        # Nothing in the library has changed. The same command finishes the job later.
        print(json.dumps(dict(status="waiting_for_game", changed=False, package=str(a.package),
                              next="게임을 끈 뒤 같은 명령을 다시 실행"), ensure_ascii=False, indent=2))
        return 3
    except (BadZipFile, OSError, KeyError, ValueError, TypeError, AttributeError, RuntimeError,
            subprocess.SubprocessError) as error:
        p.error(str(error))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    sys.exit(main())
