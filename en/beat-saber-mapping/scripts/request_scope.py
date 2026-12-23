"""Record a request independently of the working roster. No media access."""
import hashlib
import json
import os
import re
from pathlib import Path, PureWindowsPath

if __package__:
    from . import stage_media
else:
    import stage_media

SCOPE = "request-scope.json"
SOURCES = "stage-sources.json"
REVIEW = "stage-review.json"
# still: one unmoving picture under the song. The stage starts from the album art instead.
KINDS = ("audio", "mv", "lyrics", "visualizer", "live", "still", "other")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"Duplicate key {key!r}")
        result[key] = value
    return result


def invalid_number(value):
    raise ValueError(f"Nonfinite number {value}")


def parse(data, name):
    try:
        obj = json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique, parse_constant=invalid_number)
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


def prose(value):
    """Catch empty approvals and draft prompts. Editorial quality still needs a reviewer."""
    if not filled(value):
        return False
    key = "".join(c for c in value.casefold() if c.isalnum())
    return bool(key) and key not in {
        "yes", "no", "true", "pass", "approved", "done", "good", "ok", "fine", "na", "tbd", "todo", "none",
        "nice", "looksok", "looksgood", "same", "asabove", "확인", "확인완료", "완료", "검토완료", "양호",
        "검토", "적합", "합격", "이상없음", "문제없음", "좋음", "곡에잘맞음", "생략", "없음", "해당없음", "동일"
    }


def filename(name):
    return (filled(name) and name[-1] not in ". " and not PureWindowsPath(name).is_reserved()
            and not any(ord(c) < 32 or c in '<>:"/\\|?*' for c in name))


def strings(values):
    return (isinstance(values, list) and all(filled(v) and v == v.strip() for v in values)
            and len(set(values)) == len(values))


def label_key(name):
    require(filled(name), "Missing difficulty name")
    key = name.strip().casefold()
    return "expert+" if key == "expertplus" else key


def roles(scope):
    return {"chart": ["chart"], "stage-only": ["stage"]}.get(scope.get("task"), ["chart", "stage"])


def validate(scope):
    allowed = {"mode", "items", "exclude", "delivery", "task", "variants", "requirements",
               "downloads", "delegated", "listSHA256", "audio", "videos", "playback", "forecasts", "omitLyrics",
               "playerHeight", "separateWorkers"}
    require(not scope.keys() - allowed, f"Unknown request fields: {sorted(scope.keys() - allowed)}")
    require(scope.get("mode") in ("unattended", "interactive"), "Set request mode: unattended or interactive")
    require(scope.get("delivery") in ("zip", "install"), "Set delivery: zip or install")
    require(scope.get("task", "stage") in ("stage", "stage-only", "chart"), "Set task: stage, stage-only or chart")
    require(scope.get("downloads", "default") in ("default", "forbid"), "Use downloads: forbid or omit it")
    items = scope.get("items")
    require(isinstance(items, dict) and items, "Record the original numbered items before mapping")
    for key, links in items.items():
        require(filled(key) and key == key.strip() and strings(links), f"Invalid original item {key!r}")
    exclude = scope.get("exclude", [])
    require(strings(exclude) and set(exclude) < items.keys(), "Invalid exclusions or no active items")
    active = items.keys() - set(exclude)
    require(all(items[k] for k in active), "Every active item needs at least one assigned source")
    playback = scope.get("playback", [])
    require(strings(playback) and set(playback) <= active and
            (not playback or scope.get("task") != "chart"), "Invalid required playback IDs")
    silent = scope.get("omitLyrics", [])
    require(strings(silent) and set(silent) <= active and (not silent or scope.get("task") != "chart"),
            "omitLyrics lists only the active IDs whose lyrics the user asked to leave out")
    height = scope.get("playerHeight", {})
    require(isinstance(height, dict) and height.keys() <= active and (not height or scope.get("task") != "chart")
            and all(isinstance(spans, list) and spans and all(
                isinstance(s, list) and len(s) == 2 and all(type(v) in (int, float) for v in s)
                and 0 <= s[0] < s[1] < float("inf") for s in spans) for spans in height.values()),
            "playerHeight maps an active ID to the [start, end] map seconds where the user asked to move up or down")
    require(scope.get("separateWorkers", True) is True and ("separateWorkers" not in scope or len(roles(scope)) == 2),
            "Set separateWorkers to true only when the user asked for different chart and stage workers")
    require(strings(scope.get("delegated", [])), "Record delegated decisions as a list of names")
    audio = scope.get("audio", {})
    require(isinstance(audio, dict) and audio.keys() <= active and all(filled(x) for x in audio.values()),
            "audio maps active IDs to explicitly assigned map recordings")
    videos = scope.get("videos", {})
    require(isinstance(videos, dict) and videos.keys() <= active and all(map(strings, videos.values())),
            "videos maps active IDs to the assigned references, including shared audio/video links")
    variants = scope.get("variants", [])
    require(strings(variants) and len({label_key(v) for v in variants}) == len(variants),
            "List each requested variant once")
    limits = scope.get("requirements", {})
    require(isinstance(limits, dict) and limits.keys() <= set(variants),
            "Requirements must refer to requested variant names")
    for name, spec in limits.items():
        require(isinstance(spec, dict) and spec and spec.keys() <= {"minNps", "stars"},
                f"{name}: use minNps or stars")
        if "minNps" in spec:
            require(positive(spec["minNps"]), f"{name}: minNps must be positive")
        if "stars" in spec:
            interval(spec["stars"], name)
    forecasts = scope.get("forecasts", {})
    require(isinstance(forecasts, dict) and forecasts.keys() <= active, "Forecasts need active song IDs")
    for key, charts in forecasts.items():
        require(isinstance(charts, dict) and charts and charts.keys() <= set(variants),
                f"{key}: forecasts need requested variants")
        for name, bounds in charts.items():
            require(isinstance(bounds, dict) and bounds and bounds.keys() <= {"average", "peak", "stars"},
                    f"{key}/{name}: use average, peak or stars in forecasts")
            for metric, limits in bounds.items():
                interval(limits, f"{key}/{name}/{metric}")
    return active


def positive(value):
    return type(value) in (int, float) and 0 < value < float("inf")


def interval(values, name):
    require(isinstance(values, list) and len(values) == 2 and all(map(positive, values))
            and values[0] <= values[1], f"{name}: use a positive [low, high] interval")


def relocate(value, origin, folder):
    """Interpret table paths at the list, then record them relative to the review."""
    if stage_media.url(value):
        return value
    source = Path(value)
    if source.is_absolute():
        return value
    path = origin / source
    try:
        return Path(os.path.relpath(path, folder)).as_posix()
    except ValueError:  # Windows drives may differ.
        return os.path.abspath(path)


def capture(path, folder, *, mode, delivery, task, exclude, variants, forbid):
    """Read a numbered pipe/TSV list or Markdown table. Reject unparsed lines."""
    data = path.read_bytes()
    items = {}
    for number, raw in enumerate(data.decode("utf-8-sig").splitlines(), 1):
        line = raw.strip().strip("|").strip()
        if not line or re.fullmatch(r"[-:\s|]+", line):
            continue
        parts = [s.strip() for s in re.split(r"\t|\|", line)]
        if not items and parts[0].casefold() in ("#", "id", "번호", "no."):
            continue
        require(len(parts) >= 3 and parts[0].isdecimal() and parts[1],
                f"Line {number}: use ID | title | source | optional source, or record the request manually")
        key = parts[0]
        require(key not in items, f"Duplicate number {key}")
        # A Markdown row may include a description with a second URL.
        fields = parts[2:]
        links = re.findall(r"https?://[^\s<>|\])]+", " ".join(fields))
        if not links:
            links = [relocate(s, path.parent, folder) for s in fields if s]
        else:
            rest = re.sub(r"https?://[^\s<>|\])]+", "", " ".join(fields))
            require(not re.search(r"(?i)\.(mp4|mkv|wav|ogg|egg|mp3|m4a|webm|mov|flac|opus|avi|m4v|aac)\b", rest),
                    f"Line {number}: record mixed file paths and URLs in items manually")
        items[key] = list(dict.fromkeys(links))
    scope = dict(mode=mode, delivery=delivery, task=task, items=items, exclude=exclude,
                 variants=variants, listSHA256=hashlib.sha256(data).hexdigest())
    if forbid:
        scope["downloads"] = "forbid"
    active = validate(scope)
    with (folder / SCOPE).open("x", encoding="utf-8") as stream:
        json.dump(scope, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    return dict(requested=len(items), active=len(active), excluded=exclude,
                sources={key: len(values) for key, values in items.items()}, mode=mode, delivery=delivery)


def downloadable(scope):
    return scope["mode"] == "unattended" and scope.get("downloads") != "forbid"


def available(scope, source):
    """Keep supplied files in scope even when remote acquisition is prohibited."""
    if source["kind"] == "audio":
        return None
    if scope.get("downloads") != "forbid":
        return source
    local = [v for v in stage_media.references(source) if not stage_media.url(v)]
    return dict(video=local[0], videos=local[1:]) if local else None


def roster(folder):
    scope = read(folder, SCOPE)
    wanted = validate(scope)
    sources = read(folder, SOURCES)
    ids = scope["items"].keys()
    require(sources.keys() == ids, f"Request mismatch. Missing {sorted(ids - sources.keys())}, "
            f"unexpected {sorted(sources.keys() - ids)}")
    active, names, stamps = {}, set(), {}
    common = {k: v for k, v in scope.items() if k not in ("items", "audio", "videos", "listSHA256", "playback", "forecasts",
                                                       "omitLyrics", "playerHeight")}
    common["ids"] = sorted(ids)
    for key, row in sources.items():
        require(isinstance(row, dict), f"Invalid song {key!r}")
        if key not in wanted:
            require(set(row) == {"exclude"} and filled(row["exclude"]), f"{key}: keep the exclusion reason")
            continue
        require("exclude" not in row, f"{key}: not excluded by the request")
        kind, name = row.get("kind"), row.get("zip")
        require(filled(row.get("audio")) and kind in KINDS, f"{key}: identify map audio and source kind")
        require("video" in row and (row["video"] is None if kind == "audio" else filled(row["video"])),
                f"{key}: separate video from audio, use null for audio only")
        extra = row.get("videos", [])
        require(strings(extra) and not (kind == "audio" and extra), f"{key}: invalid additional videos")
        videos = [] if kind == "audio" else stage_media.references(row)
        require(len({stage_media.key(v) for v in videos}) == len(extra) + int(kind != "audio"),
                f"{key}: duplicate video identity")
        links = scope["items"][key]
        require({stage_media.key(v) for v in [row["audio"], *videos]} == {stage_media.key(v) for v in links},
                f"{key}: check every original source, including alternate edits")
        assigned = scope.get("audio", {}).get(key)
        require(not assigned or stage_media.key(row["audio"]) == stage_media.key(assigned),
                f"{key}: map recording differs from the request")
        footage = scope.get("videos", {}).get(key)
        if footage is not None:
            require({stage_media.key(v) for v in footage} == {stage_media.key(v) for v in videos},
                    f"{key}: assigned videos differ from the request")
        required = key in scope.get("playback", [])
        require(row.get("required", False) is required
                and not (row.get("required") and (kind == "audio" or scope.get("task") == "chart")),
                f"{key}: check required playback against the request")
        require("omitLyrics" not in row, f"{key}: record omitLyrics in {SCOPE}, not in {SOURCES}")
        require("playerHeight" not in row, f"{key}: record playerHeight in {SCOPE}, not in {SOURCES}")
        if key in scope.get("omitLyrics", []):
            row = dict(row, omitLyrics=True)
        if key in scope.get("playerHeight", {}):
            row = dict(row, playerHeight=scope["playerHeight"][key])
        require(filename(name) and name.lower().endswith(".zip") and name.casefold() not in names,
                f"{key}: expected a unique ZIP filename")
        names.add(name.casefold())
        active[key] = row
        stamps[key] = fingerprint([common, key, links, assigned, footage, required, row])
    return scope, active, stamps


def private_record(name):
    key = name.casefold()
    return key in (SCOPE, SOURCES, REVIEW) or key.startswith("stage-review.previous-") or key.endswith((
        ".installed.json", ".review.json", ".sung.json", ".shown.json")) or key == "review.json"
