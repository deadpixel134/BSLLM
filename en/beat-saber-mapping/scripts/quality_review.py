"""Tie a coordinator's observations to a real build. Never auto-approve artistic judgements."""
from pathlib import Path

if __package__:
    from .preview_media import SUFFIXES, visual
    from . import chart_checks, request_scope as req, scene_review, stage_media
    from .request_scope import fingerprint, prose, require
else:
    from preview_media import SUFFIXES, visual
    import chart_checks
    import request_scope as req
    import scene_review
    import stage_media
    from request_scope import fingerprint, prose, require


def directory(folder, name):
    root = folder.resolve()
    dest = root / "review" / name[:-4]
    require(dest.resolve() == dest and not dest.is_symlink(), "Keep private review files in the project")
    return dest


def proof_files(folder, name):
    place = directory(folder, name)
    yield place / "review.json"
    if place.is_dir():
        for p in sorted(place.iterdir()):
            if p.name == "review.json":
                continue
            require(p.resolve() == p and not p.is_symlink() and p.is_file(), f"Unexpected evidence path {p}")
            if p.suffix.casefold() in SUFFIXES:
                require(visual(p), f"Unreadable preview {p.name}. Re-render the frame or contact sheet")
                yield p


def stage_id(data):
    keys = ("_events", "_customData", "basicBeatmapEvents", "customData", "colorBoostBeatmapEvents",
            "lightColorEventBoxGroups", "lightRotationEventBoxGroups", "lightTranslationEventBoxGroups",
            "vfxEventBoxGroups", "basicEvents", "basicEventsData", "colorBoostEvents",
            "lightColorEvents", "lightRotationEvents", "lightTranslationEvents", "eventBoxGroups",
            "lightColorEventBoxes", "lightRotationEventBoxes", "lightTranslationEventBoxes", "indexFilters")
    return fingerprint({k: data[k] for k in keys if data.get(k)})


def windows_entries(archive, members, info, inputs, hashes):
    """Compare a local v2 Windows bundle with the worker's Unity load report."""
    key = "bundlewindows2021.vivify"
    if "_difficultyBeatmapSets" not in info:
        return None
    custom = info.get("_customData") or {}
    require(isinstance(custom, dict), "Check Info.dat custom data")
    bindings = custom.get("_assetBundle") or {}
    require(isinstance(bindings, dict), "Check Info.dat bundle bindings")
    if key not in members and "_windows2021" not in bindings:
        return None
    candidates = [p for p in inputs if p.name.casefold() == key]
    logs = [p for p in inputs if p.name.casefold() == "bundle-check.json"]
    require(key in members and len(candidates) == 1 and len(logs) == 1,
            "Package bundleWindows2021.vivify and hand it off with a private bundle-check.json")
    proof = req.parse(logs[0].read_bytes(), logs[0].name)
    with archive.open(members[key]) as stream:
        require(stream.read(8) == b"UnityFS\0", "Expected a UnityFS Windows AssetBundle")
    require(isinstance(proof.get("sha256"), str)
            and proof["sha256"].lower() == hashes[str(candidates[0])], "Stale Unity bundle load report")
    crc = proof.get("crc")
    require(type(crc) is int and 0 < crc < 2**32 and type(bindings.get("_windows2021")) is int
            and crc == bindings["_windows2021"], "Info.dat does not match the Unity bundle CRC")
    entries = proof.get("entries")
    require(isinstance(entries, list) and entries and all(map(req.filled, entries)),
            "Record the entries obtained from the loaded Unity bundle")
    return set(entries)


def check_entries(chart, data, entries):
    """Check direct paths only. Generated runtime objects are not bundle entries."""
    for event in (data.get("customData") or {}).get("customEvents") or []:
        payload = event.get("d")
        if isinstance(payload, dict):
            asset = payload.get("asset")
            if isinstance(asset, str) and asset.casefold().startswith("assets/"):
                require(asset in entries, f"{chart}: missing Unity bundle entry {asset}")


def merged_files(saved, roles, path):
    """A ready summary alone cannot stand in for the chart and stage data a worker reviewed."""
    from zipfile import ZipFile
    with ZipFile(path) as z:
        members = chart_checks.map_files(z)
        info = req.parse(z.read(members["info.dat"]), "Info.dat")
        for role in roles:
            inputs = [Path(f) for f in saved[role]["files"]]
            entries = (windows_entries(z, members, info, inputs, saved[role]["files"])
                       if role == "stage" else None)
            identity = chart_checks.pattern_id if role == "chart" else stage_id
            for _, _, _, chart, entry in chart_checks.bindings(info):
                name = entry.get("lightshowDataFilename", chart) if role == "stage" else chart
                options = [p for p in inputs if p.name.casefold() == name.casefold()]
                require(len(options) == 1, f"{role}: hand off exactly one {name} with --file")
                src = req.parse(options[0].read_bytes(), name)
                delivered = req.parse(z.read(members[name.casefold()]), name)
                if entries is not None:
                    check_entries(name, delivered, entries)
                require(identity(src) == identity(delivered),
                        f"{role}: merged {name} differs from the worker's reviewed output")
            if role == "stage":
                for f in inputs:
                    key = f.name.casefold()
                    if key == "cinema-video.json" or key.endswith(".vivify"):
                        require(key in members, f"Missing stage file {key}")
                        from hashlib import sha256
                        raw = z.read(members[key])
                        same = (req.parse(raw, key) == req.parse(f.read_bytes(), key) if key.endswith(".json")
                                else sha256(raw).hexdigest() == saved[role]["files"][str(f)])
                        require(same, f"The reviewed {key} changed during the merge")


def handoffs(folder, song, scope, path):
    if __package__:
        from .mapping_progress import Progress
    else:
        from mapping_progress import Progress
    saved = Progress(folder, song).status()
    roles = req.roles(scope)
    required = ["brief", *roles]
    for key in required:
        entry = saved.get(key, {})
        require(entry.get("state") == "ready" and entry.get("files"),
                f"{song}: finish or recheck {key} with mapping_progress.py")
    require(saved["brief"].get("roles") and set(saved["brief"]["roles"]) == set(roles),
            f"{song}: roles must match the original task")
    workers = set()
    for role in roles:
        who = saved[role].get("agent")
        require(req.filled(who), f"{song}: identify the {role} worker via --agent")
        workers.add(who.strip().casefold())
    require(len(workers) == len(roles), f"{song}: identify distinct chart and stage workers")
    if len(roles) == 2:
        a, b = (set(saved[k]["files"]) for k in roles)
        require(a - b and b - a, f"{song}: each worker must supply their own output")
    merged_files(saved, roles, path)
    return fingerprint({key: saved[key] for key in required})


def sides(folder, path, song, scope, row, records):
    roles = req.roles(scope)
    rid = handoffs(folder, song, scope, path)
    proof = list(proof_files(folder, path.name))
    images = {p.name: scene_review.digest(p) for p in proof[1:]}
    # Ratings and recurrence notes arrive after inspection. All artistic decisions are bound.
    plan = {k: v for k, v in row.items() if k not in ("ratings", "repetition")}
    template = dict(song=song, sha256=scene_review.digest(path), basis=fingerprint([plan, rid]),
                    previews=images, method="", decision="revise")
    if "chart" in roles:
        template["play"] = {q["file"]: dict(beat=None, finding="") for q in records}
    if "stage" in roles:
        selected = row["lyrics"].get("beat", row["scenes"][0]["beat"])
        template["stage"] = dict(beat=selected, observed="", fit="", readability="",
                                 comparison=dict(beat=None, alternative="", judgment=""))
        if row["lyrics"]["mode"] in ("stage", "video"):
            template["stage"]["words"] = ""
    return proof[0], template


def norm(value):
    return "".join(c for c in value.casefold() if c.isalnum())


def distinct(*texts):
    return all(map(prose, texts)) and len({norm(t) for t in texts}) == len(texts)


def assess(folder, path, song, scope, row, records, attacks, *, draft=False):
    place, form = sides(folder, path, song, scope, row, records)
    if draft:
        return dict(saveAs=str(place), review=form)
    data = req.read(place.parent, place.name)
    for field in ("song", "sha256", "basis", "previews"):
        require(data.get(field) == form[field],
                f"{song}: changed {field}. Inspect the current build, do not transfer approval")
    require(data.get("decision") == "accept" and prose(data.get("method")),
            f"{song}: review the final build, record the method and fix any outstanding issues")
    if "play" in form:
        findings = data.get("play")
        require(isinstance(findings, dict) and findings.keys() == form["play"].keys(),
                "Review all playable files in the merged ZIP")
        for name, item in findings.items():
            require(isinstance(item, dict) and prose(item.get("finding")) and
                    scene_review.number(item.get("beat")) and item["beat"] in attacks[name],
                    f"{name}: describe a musical and hand-flow decision at an actual playable note")
        require(distinct(*(v["finding"] for v in findings.values())), "Compare the distinct roles of the charts")
    if "stage" in form:
        stage = data.get("stage")
        require(form["previews"], f"{song}: inspect a rendered preview or capture beside {place.name} in {place.parent}")
        require(isinstance(stage, dict) and scene_review.number(stage.get("beat")),
                "Inspect the scene at a planned beat")
        sample = [s for s in row["scenes"] if s["beat"] == stage["beat"]]
        require(sample and distinct(stage.get("observed"), stage.get("fit"), stage.get("readability")),
                "Review what was seen, its musical purpose and how the charts read together")
        require(all(norm(stage["observed"]) != norm(s["change"]) for s in sample),
                "Describe the preview instead of copying the planned change")
        if "words" in form["stage"]:
            words_beat = stage.get("wordsBeat", stage["beat"])
            require(scene_review.number(words_beat)
                    and any(s["beat"] == words_beat and "words" in s for s in row["scenes"])
                    and prose(stage.get("words")),
                    "Check the actual reading window and contrast at a words cue. "
                    "Set stage.wordsBeat separately if the main stage cue has no text.")
        else:
            require("wordsBeat" not in stage, "No words cue is planned in this arrangement")
        comp = stage.get("comparison")
        require(isinstance(comp, dict) and scene_review.number(comp.get("beat"))
                and (comp["beat"] in {s["beat"] for s in row["scenes"]}
                     or any(comp["beat"] in points for points in attacks.values())
                     or any(comp["beat"] in p["beats"] for q in records for p in q.get("repeatCandidates", [])))
                and distinct(comp.get("alternative"), comp.get("judgment")),
                "Compare the weakest or recurring passage with a more developed option at a real beat")
    return fingerprint(data)


def compare(rows):
    """Catch copied plans and pasted reviews across different recordings, never require different aesthetics."""
    plans, findings, views = {}, {}, {}
    for label, audio, row, data in rows:
        if not row.get("scenes"):
            continue
        key = stage_media.key(audio)
        cues = [(norm(c["sound"]), norm(c["change"])) for c in row["scenes"]]
        plan = fingerprint([cues, norm(row["development"])])
        checks = [(plans, plan, "the same cue rationale")]
        if data:
            stage = data["stage"]
            checks.extend([(findings, fingerprint([norm(stage[k]) for k in ("observed", "fit", "readability")]),
                            "the same viewing notes"),
                           (views, fingerprint(sorted(data["previews"].values())), "the same preview set")])
        for previous, marker, reason in checks:
            old = previous.setdefault(marker, (key, label))
            require(old[0] == key, f"{old[1]} and {label} use {reason}. Recheck each recording separately")
