"""Compare planned musical cues with packaged events. Geometry matches are review prompts."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
import unicodedata
from pathlib import Path
from zipfile import BadZipFile, ZipFile

if __package__:
    from . import chart_checks
    from .request_scope import filled, fingerprint, parse, prose, require
else:
    import chart_checks
    from request_scope import filled, fingerprint, parse, prose, require


def number(v):
    return type(v) in (float, int) and math.isfinite(v)


def valid_target(value, text=False):
    if value == "cinema":
        return True
    kind, sep, tag = str(value).partition(":")
    return sep and filled(tag) and (kind in ("track", "asset") or
                                   (not text and kind in ("light", "group") and tag.isdecimal()))


def lyric_reference(phrases):
    """One (map beat, full phrase) per vocal occurrence, including reprises. Keep no text."""
    lines = []
    for beat, text in phrases:
        require(number(beat) and beat >= 0 and (not lines or beat >= lines[-1][0]) and filled(text),
                "Use the complete vocal lines in map order")
        # Line wraps, spacing, case and punctuation can change with typography.
        words = "".join(c for c in unicodedata.normalize("NFC", text).casefold()
                        if not c.isspace() and not unicodedata.category(c).startswith("P"))
        require(words, "Missing lyric text at a vocal cue")
        lines.append([float(beat), words])
    require(lines, "Include the first through last sung lines, with every return")
    return dict(lines=len(lines), source=fingerprint(lines), beats=fingerprint([b for b, _ in lines]))


def lyric_output(placements):
    """Read (map beat, displayed phrase, target) from final placement data or verified video."""
    cues = []
    lines = []
    for beat, text, target in placements:
        require(valid_target(target, True), "Bind each displayed phrase to lettering or Cinema")
        cues.append([beat, target])
        lines.append((beat, text))
    return dict(shown=lyric_reference(lines)["source"], cues=cues)


def check_coverage(voice, complete):
    coverage = voice.get("coverage")
    if voice["mode"] not in ("stage", "video"):
        require("coverage" not in voice, "Remove obsolete lyric coverage for a text-free stage")
        return
    # An initial concept can precede typesetting. Older approved packages retain their own proof.
    if "coverage" not in voice and not complete:
        return
    require(isinstance(coverage, dict), "Set lyrics.coverage from lyric_reference and lyric_output")
    n, source = coverage.get("lines"), coverage.get("source")
    require(type(n) is int and n > 0 and filled(source) and len(source) == 64
            and all(c in "0123456789abcdef" for c in source), "Use lyric_reference on the full vocal sequence")
    if not complete and "shown" not in coverage and "cues" not in coverage:
        return
    cues = coverage.get("cues")
    require(isinstance(cues, list) and len(cues) == n and coverage.get("shown") == source,
            "Compare complete phrases in order at every vocal cue. Check for keywords or missed repeats")
    last = -1
    for cue in cues:
        require(isinstance(cue, list) and len(cue) == 2 and number(cue[0]) and cue[0] >= last
                and valid_target(cue[1], True), "Use ordered [beat, words target] lyric cues")
        last = cue[0]
    require(fingerprint([float(b) for b, _ in cues]) == coverage.get("beats"),
            "Lyric targets must follow every original vocal cue")
    require((voice["mode"] == "stage") == any(target != "cinema" for _, target in cues),
            "Use stage for original lettering including mixed playback, video for Cinema alone")


def plan(row, *, complete=False):
    voice = row.get("lyrics")
    require(isinstance(voice, dict) and voice.get("mode") in
            ("stage", "video", "omit", "instrumental", "uncertain") and prose(voice.get("reason")),
            "Record lyrics.mode and lyrics.reason for this recording. See references/stage-review.md")
    check_coverage(voice, complete)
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
    covered = voice.get("coverage", {}).get("cues", [])
    if covered:
        require(row.get("decision") == "use" or all(t != "cinema" for _, t in covered),
                "A Cinema lyric cue needs direct playback")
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
    # A mixed stage may use Cinema for the representative line and lettering later.
    require((mode == "stage" and words and (covered or any(t != "cinema" for t in words))) or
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
            evidence = [(cue["beat"], cue[key]) for cue in row["scenes"]
                        for key in ("target", "words") if key in cue]
            evidence.extend(row.get("lyrics", {}).get("coverage", {}).get("cues", ()))
            for beat, target in evidence:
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
    # Musical reprises and reflections are valid. Verify a supplied note without requiring one.
    if any(findings.values()) and "repetition" in row:
        check = row["repetition"]
        require(isinstance(check, dict) and check.get("sha256") == digest(path)
                and prose(check.get("comparison")),
                "Update the optional repetition.comparison and repetition.sha256 for this ZIP "
                "or remove the obsolete repetition entry.")
    return findings


def motion_windows(*sources):
    """Find sequences of ensemble movements despite different scenery and track names."""
    groups = defaultdict(dict)
    for chart in sources:
        custom = chart.get("customData") or chart.get("_customData") or {}
        for event in custom.get("customEvents", custom.get("_customEvents", [])):
            if event.get("t", event.get("_type")) != "AnimateTrack":
                continue
            data = event.get("d") or event.get("_data") or {}
            start = event.get("b", event.get("_time"))
            span = data.get("duration", data.get("_duration"))
            tags = names(data.get("track", data.get("_track")))
            if len(tags) != 1 or not number(start) or not number(span) or span <= 0:
                continue
            for name in ("position", "offsetPosition", "_position"):
                line = data.get(name)
                if not isinstance(line, list) or len(line) < 3:
                    continue
                if not all(isinstance(k, list) and len(k) >= 4 and all(map(number, k[:4])) for k in line):
                    continue
                groups[round(start+span, 3), name.lstrip("_"), len(line)][tags[0]] = (start, line)

    streams = defaultdict(list)
    for (_, prop, count), group in sorted(groups.items()):
        if len(group) < 3:
            continue
        start = min(t for t, _ in group.values())
        for axis in range(3):
            centers = [sum(line[j][axis] for _, line in group.values())/len(group) for j in range(count)]
            steps = [b-a for a, b in zip(centers, centers[1:])]
            peak = max(map(abs, steps))
            if peak < .25:
                continue
            # Normalise distance and horizontal reflections. Keep the changes of direction and depth.
            sign = -1 if axis == 0 and max(steps, key=abs) < 0 else 1
            profile = tuple(round(8*sign*(x/peak)) for x in steps)
            if sum(bool(v) for v in profile) >= 2:
                streams[prop, "xyz"[axis]].append((start, profile))

    for kind, chain in streams.items():
        chain.sort()
        for i in range(len(chain)-5):
            block = chain[i:i+6]
            pattern = tuple(line for _, line in block)
            if len(set(pattern)) > 1 and len({t for t, _ in block}) == len(block):
                yield (kind, pattern), [t for t, _ in block]


def shared_motion(entries):
    """Return representative common runs across recordings. Nothing here assigns an artistic grade."""
    coverage, matches, tracks = {}, defaultdict(dict), {}
    for label, recording, path in entries:
        require(label not in coverage, f"Duplicate comparison input {label}")
        coverage[label] = {}
        tracks[label] = recording
        cache = {}
        with ZipFile(path) as z:
            files = chart_checks.map_files(z)
            info = parse(z.read(files["info.dat"]), "Info.dat")
            for _, _, _, name, entry in chart_checks.bindings(info):
                data = [parse(z.read(files[name.casefold()]), name)]
                light = entry.get("lightshowDataFilename")
                if light:
                    data.append(parse(z.read(files[light.casefold()]), light))
                events = [q.get("customData") or q.get("_customData") or {} for q in data]
                stamp = hashlib.sha256(json.dumps(events, separators=(",", ":")).encode()).digest()
                if stamp not in cache:
                    cache[stamp] = list(motion_windows(*data))
                coverage[label][name] = len(cache[stamp])
                for key, beats in cache[stamp]:
                    found = matches[key].setdefault(label, dict(song=label, chart=name, beats=beats, occurrences=0))
                    if found["chart"] == name:
                        found["occurrences"] += 1

    # Prefer the most widespread runs. Show the first time of each movement for listening.
    def breadth(pair):
        return len({tracks[k] for k in pair[1]})

    seen, samples = set(), []
    for (kind, pattern), group in sorted(matches.items(), key=breadth, reverse=True):
        if len({tracks[k] for k in group}) < 2 or all((kind, k) in seen for k in group):
            continue
        seen.update((kind, k) for k in group)
        samples.append(dict(property=kind[0], axis=kind[1], steps=pattern, examples=list(group.values())))
    return dict(windows=coverage, shared=samples,
                scope="Review matching movement in context. Position keys only. Zero windows give no evidence.")


def main():
    p = argparse.ArgumentParser(description="Inspect supported animated outlines in a finished ZIP")
    p.add_argument("zip", type=Path)
    p.add_argument("--compare", nargs="+", type=Path, help="Compare ensemble motion before approval")
    args = p.parse_args()
    try:
        if args.compare:
            items = []
            for path in [args.zip, *args.compare]:
                with ZipFile(path) as z:
                    files = chart_checks.map_files(z)
                    info = parse(z.read(files["info.dat"]), "Info.dat")
                    audio = info.get("_songFilename") or (info.get("audio") or {}).get("songFilename")
                    require(filled(audio), "Missing song audio")
                    with z.open(files[audio.casefold()]) as stream:
                        items.append((str(path), hashlib.file_digest(stream, "sha256").hexdigest(), path))
            print(json.dumps(shared_motion(items), ensure_ascii=False, indent=2))
            return
        with ZipFile(args.zip) as z:
            files = chart_checks.map_files(z)
            info = parse(z.read(files["info.dat"]), "Info.dat")
            print(json.dumps(dict(sha256=digest(args.zip), candidates=examine(z, files, info)),
                             ensure_ascii=False, indent=2))
    except (ValueError, KeyError, OSError, TypeError, OverflowError, BadZipFile) as error:
        p.error(str(error))


if __name__ == "__main__":
    main()
