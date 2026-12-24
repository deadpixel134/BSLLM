"""Acquire assigned references while the work is prepared. Checks and installation never download."""
import hashlib
import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import parse_qs, urlsplit


def url(video):
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", video):
        return "https://www.youtube.com/watch?v=" + video
    parts = urlsplit(video)
    if parts.scheme in ("http", "https") and parts.hostname and not parts.username and not parts.password:
        # A watch link and its video ID should reference the same file and Cinema setting.
        if parts.hostname in ("www.youtube.com", "youtube.com", "m.youtube.com", "music.youtube.com") and parts.path == "/watch":
            clip = parse_qs(parts.query).get("v", [""])[0]
        elif parts.hostname == "youtu.be":
            clip = parts.path.strip("/")
        else:
            clip = ""
        if re.fullmatch(r"[A-Za-z0-9_-]{11}", clip):
            return "https://www.youtube.com/watch?v=" + clip
        return video
    if "://" in video:
        raise ValueError("Use a video URL without credentials, a YouTube ID or a local file")
    return None


def key(video):
    identity = url(video) or os.path.normcase(os.path.normpath(video))
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()


def references(source):
    return list(dict.fromkeys([source["video"], *source.get("videos", [])]))


def binary(tool):
    explicit = os.getenv(tool.upper()) or shutil.which(tool)
    if explicit:
        return explicit
    if tool == "ffprobe" and os.getenv("FFMPEG"):
        return str(Path(os.environ["FFMPEG"]).with_name("ffprobe.exe" if os.name == "nt" else "ffprobe"))
    if os.name == "nt":
        conventional = Path("C:/ffmpeg/bin") / (tool + ".exe")
        if conventional.is_file():
            return str(conventional)
    return None


def run(command, timeout, cwd=None):
    try:
        proc = subprocess.run(command, capture_output=True, stdin=subprocess.DEVNULL,
                              cwd=cwd, timeout=timeout, encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired as error:
        raise ValueError(f"{Path(command[0]).name} timed out") from error
    if proc.returncode:
        detail = re.sub(r"https?://\S+", "[URL]", proc.stderr.strip().splitlines()[-1] if proc.stderr.strip() else "")
        raise ValueError(f"{Path(command[0]).name} exited {proc.returncode}. {detail[:300]}")
    return proc.stdout


def inspect(path, video):
    if path.is_symlink() or not path.is_file() or path.stat().st_size == 0:
        raise ValueError("Missing, linked or empty media file")
    probe = binary("ffprobe")
    if not probe:
        raise ValueError("Set FFPROBE or put ffprobe on PATH")
    data = json.loads(run([probe, "-v", "error", "-protocol_whitelist", "file,pipe",
                           "-show_entries", "stream=codec_type,width,height,nb_frames,duration:stream_disposition=attached_pic:format=duration",
                           "-of", "json", "-i", str(path.resolve())], 60))
    streams = data.get("streams", [])
    visual = next((s for s in streams if s.get("codec_type") == "video"
                   and not s.get("disposition", {}).get("attached_pic")
                   and s.get("nb_frames") != "1" and s.get("width") and s.get("height")), None)
    length = visual.get("duration") if visual else None
    if length in (None, "N/A"):
        length = data.get("format", {}).get("duration", 0)
    duration = float(length)
    if not visual or not any(s.get("codec_type") == "audio" for s in streams) or not math.isfinite(duration) or duration <= 0:
        raise ValueError("Expected a timed video stream and audio. Check the selected recording")
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return dict(source=key(video), path=str(path.resolve()), sha256=digest, bytes=path.stat().st_size,
                width=visual["width"], height=visual["height"], duration=duration)


def runtimes(cmd):
    """YouTube refuses the file unless yt-dlp can run JavaScript. By default it looks for Deno alone, so name what else is installed."""
    found = [name for name, exe in dict(node="node", quickjs="qjs", bun="bun").items() if shutil.which(exe)]
    if not found or "--js-runtimes" not in run([*cmd, "--ignore-config", "--help"], 60):
        return []
    return [word for name in found for word in ("--js-runtimes", name)]


def download(target, work):
    exe = shutil.which("yt-dlp")
    if exe:
        cmd = [exe]
    elif importlib.util.find_spec("yt_dlp") is not None:
        cmd = [sys.executable, "-B", "-m", "yt_dlp"]
    else:
        raise ValueError("yt-dlp executable or Python module unavailable")
    cmd.extend(runtimes(cmd))
    ffmpeg = binary("ffmpeg")
    if ffmpeg:
        cmd.extend(["--ffmpeg-location", ffmpeg])
    cmd.extend(["--ignore-config", "--no-playlist", "--playlist-end", "1", "--no-simulate",
                "--no-progress", "--no-overwrites", "--no-cache-dir", "--socket-timeout", "30",
                "--retries", "3", "--fragment-retries", "3", "--abort-on-unavailable-fragments",
                "-f", "bv*+ba/b" if ffmpeg else "b", "-o", "video.%(ext)s", "--", target])
    try:
        run(cmd, 1800, cwd=work)
    except ValueError as error:
        if "403" not in str(error):
            raise
        raise ValueError(f"{error} YouTube needs a current yt-dlp and Deno or Node on PATH") from error
    candidates = [f for f in work.iterdir() if re.fullmatch(r"video\.[A-Za-z0-9]+", f.name)]
    if len(candidates) != 1:
        raise ValueError("Expected one complete download")
    return candidates[0]


def fetch_one(folder, video):
    target = url(video)
    if not target:
        return inspect(folder / video, video)
    cache = folder.resolve().parent / "stage-media"
    cache.mkdir(exist_ok=True)
    if cache.resolve() != cache or cache.is_symlink():
        raise ValueError("Use a regular stage-media directory")
    token = key(video)[:24]
    for cached in cache.glob(token + ".*.*"):
        try:
            result = inspect(cached, video)
            if cached.stem == token + "." + result["sha256"]:
                return result
        except (ValueError, OSError):
            continue
    with tempfile.TemporaryDirectory(dir=cache, prefix="fetch-") as tmp:
        path = download(target, Path(tmp))
        result = inspect(path, video)
        dest = cache / (token + "." + result["sha256"] + path.suffix)
        if dest.exists() or dest.is_symlink():
            raise ValueError("A conflicting cache file exists. Keep it and inspect the conflict")
        path.rename(dest)
        result["path"] = str(dest)
        return result


def acquire(folder, source):
    receipts, errors = [], []
    for index, video in enumerate(references(source), 1):
        try:
            receipts.append(fetch_one(folder, video))
        except (ValueError, OSError) as error:
            errors.append(f"video {index}: {error}")
    if errors:
        raise ValueError(" / ".join(errors))
    return receipts


def verify(source, receipts):
    wanted = references(source)
    if not isinstance(receipts, list) or len(receipts) != len(wanted):
        raise ValueError("Unverified reference video. Run --fetch")
    for video, item in zip(wanted, receipts, strict=True):
        if (not isinstance(item, dict) or item.get("source") != key(video)
                or not isinstance(item.get("path"), str) or not item["path"]
                or not isinstance(item.get("sha256"), str) or not re.fullmatch("[0-9a-f]{64}", item["sha256"])
                or not all(type(item.get(n)) in (int, float) and math.isfinite(item[n]) and item[n] > 0
                           for n in ("bytes", "width", "height", "duration"))):
            raise ValueError("Invalid reference video record. Run --fetch")


def check_files(folder, source, receipts):
    """Check the files offline. Never download or execute an external probe here."""
    verify(source, receipts)
    for ref, item in zip(references(source), receipts, strict=True):
        path = Path(item["path"])
        if not url(ref):
            assigned = folder / ref
            if assigned.is_symlink() or assigned.resolve() != path.resolve():
                raise ValueError("Local reference path changed. Prepare the assigned file again")
        if not path.is_file() or path.is_symlink() or path.stat().st_size != item["bytes"]:
            raise ValueError("Missing or changed reference. Run --fetch and review again")
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != item["sha256"]:
                raise ValueError("Reference content changed. Run --fetch and review again")


def observations(source, media=None, previous=()):
    """Keep notes only for the same source and the same acquired file."""
    known = {(item.get("source"), item.get("sha256")): item for item in previous
             if isinstance(item, dict) and isinstance(item.get("source"), str)
             and isinstance(item.get("sha256"), str)}
    result = []
    for index, ref in enumerate(references(source)):
        identity = key(ref)
        digest = media[index]["sha256"] if media else None
        entry = dict(source=identity, at=None, mapAt=None, scene="", edit="")
        if digest:
            entry["sha256"] = digest
        entry["duration"] = media[index]["duration"] if digest else None
        prior = known.get((identity, digest))
        result.append(prior if prior and prior.get("duration") == entry["duration"] else entry)
    return result
