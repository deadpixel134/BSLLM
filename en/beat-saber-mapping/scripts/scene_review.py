"""Compare planned musical cues with packaged events. Geometry matches are review prompts."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
from zipfile import BadZipFile, ZipFile

if __package__:
    from . import chart_checks
    from .request_scope import filled, parse, prose, require
else:
    import chart_checks
    from request_scope import filled, parse, prose, require


def number(v):
    return type(v) in (float, int) and math.isfinite(v)


def valid_target(value, text=False):
    if value == "cinema":
        return True
    kind, sep, tag = str(value).partition(":")
    return sep and filled(tag) and (kind in ("track", "asset") or
                                   (not text and kind in ("light", "group") and tag.isdecimal()))


def plan(row):
    voice = row.get("lyrics")
    require(isinstance(voice, dict) and voice.get("mode") in
            ("stage", "video", "omit", "instrumental", "uncertain") and prose(voice.get("reason")),
            "Record lyrics.mode and lyrics.reason for this recording. See references/stage-review.md")
    cues = row.get("scenes")
    require(isinstance(cues, list) and cues and prose(row.get("development")),
            "Describe the scene cues and their development or intentional continuity")
    last, words = -1, []
    for cue in cues:
        require(isinstance(cue, dict) and number(cue.get("beat")) and cue["beat"] >= max(0, last)
                and prose(cue.get("sound")) and prose(cue.get("change"))
                and valid_target(cue.get("target")), "Each scene needs beat, sound, change and target in order")
        last = cue["beat"]
        if "words" in cue:
            require(valid_target(cue["words"], True), "Bind words to a track, an asset or Cinema")
            words.append(cue["words"])
        if "cinema" in (cue["target"], cue.get("words")):
            require(row["decision"] == "use", "A Cinema cue needs direct playback")
    mode = voice["mode"]
    if mode != "instrumental":
        sample = voice.get("beat")
        with_text, without = voice.get("withWords"), voice.get("withoutWords")
        require(number(sample) and any(c["beat"] == sample and
                (mode not in ("stage", "video") or "words" in c) for c in cues)
                and prose(with_text) and prose(without)
                and with_text.strip().casefold() != without.strip().casefold(),
                "Compare words with an object and a text-free option at one vocal cue. "
                "Use lyrics.beat, withWords and withoutWords")
    require((mode == "stage" and any(t != "cinema" for t in words)) or
            (mode == "video" and words and all(t == "cinema" for t in words)) or
            (mode not in ("stage", "video") and not words), "Match the lyric decision to the words cues")


def xyz(values):
    """Use the first settled key, skipping the entrance when a path supplies one."""
    if not isinstance(values, list) or not values:
        return
    v = values[min(len(values)-1, 1)] if isinstance(values[0], list) else values
    if isinstance(v, list) and len(v) >= 3 and all(map(number, v[:3])):
        return v[:3]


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


def timeline(*sources):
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
            end = t+d.get("duration", d.get("_duration", 0))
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


def examine(archive, files, info, row=None):
    """Check all bound difficulties, including v4's separate lightshows."""
    findings = {}
    for _, _, _, name, entry in chart_checks.bindings(info):
        data = [parse(archive.read(files[name.casefold()]), name)]
        light = entry.get("lightshowDataFilename")
        if light:
            data.append(parse(archive.read(files[light.casefold()]), light))
        spans, patterns = timeline(*data)
        if row:
            for cue in row["scenes"]:
                beat = cue["beat"]
                for target in [cue["target"]] + ([cue["words"]] if "words" in cue else []):
                    active = "cinema-video.json" in files if target == "cinema" else any(
                        a-.001 <= beat <= b+.001 for a, b in spans.get(target, ()))
                    require(active, f"{name}: missing scene evidence {target} at beat {beat}")
        findings[name] = patterns
    return findings


def digest(path):
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def verify(path, archive, files, info, row):
    findings = examine(archive, files, info, row)
    if any(findings.values()):
        check = row.get("repetition")
        key = digest(path)
        example = next((name, patterns[0]) for name, patterns in findings.items() if patterns)
        require(isinstance(check, dict) and check.get("sha256") == key and prose(check.get("comparison")),
                f"Check possible repeated shapes {example}. Compare the passages, then record "
                f"repetition.comparison and repetition.sha256={key}. See scene_review.py ZIP")
    return findings


def main():
    p = argparse.ArgumentParser(description="Inspect supported animated outlines in a finished ZIP")
    p.add_argument("zip", type=Path)
    args = p.parse_args()
    try:
        with ZipFile(args.zip) as z:
            files = chart_checks.map_files(z)
            info = parse(z.read(files["info.dat"]), "Info.dat")
            print(json.dumps(dict(sha256=digest(args.zip), candidates=examine(z, files, info)),
                             ensure_ascii=False, indent=2))
    except (ValueError, KeyError, OSError, TypeError, OverflowError, BadZipFile) as error:
        p.error(str(error))


if __name__ == "__main__":
    main()
