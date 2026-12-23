"""Build explicit *synthetic* review fixtures in unit-test temporary directories only."""
import hashlib
import importlib
import json
from pathlib import Path
import sys
import types
from zipfile import ZipFile
from unittest.mock import patch


def song_bytes(package):
    with ZipFile(package) as z:
        name = next(n for n in z.namelist() if n.endswith((".ogg", ".egg")))
        return z.read(name)


def register(progress, folder, data):
    """The finished recording every worker shares. Same bytes as the song inside the ZIP."""
    if not progress.recording:
        path = folder / f"take-{hashlib.sha256(data).hexdigest()[:8]}.ogg"
        path.write_bytes(data)
        progress.register(path, 0)
    return progress


def lyric_files(folder, package, data, sung=(), shown=None, seconds=None, **extra):
    """Reference lines of the recording and the lines read back from the finished stage."""
    place = folder / "lyrics"
    place.mkdir(exist_ok=True)
    record = dict(audio=hashlib.sha256(data).hexdigest(), lines=[list(q) for q in sung], **extra)
    if sung:
        record.setdefault("source", {"from": None, "searched": "Synthetic tone, no published words"})
    else:
        record.setdefault("checked", dict(**{"from": 0, "to": seconds or 1}, how="analyzed", finding="No voice in the synthetic tone"))
    (place / (package[:-4] + ".sung.json")).write_text(json.dumps(record), encoding="utf-8")
    if shown is not None:
        (place / (package[:-4] + ".shown.json")).write_text(
            json.dumps(dict(lines=[list(q) for q in shown])), encoding="utf-8")


def enroll(case, flow, key, package, row):
    """Before any review: the shared recording, and the lyric record of a song without readable vocals."""
    data = song_bytes(package)
    shared = register(flow.Progress(case.root, key), case.root, data).recording
    mode = (row.get("lyrics") or {}).get("mode")
    if mode in ("instrumental", "uncertain"):
        lyric_files(case.root, package.name, data, [[0, None]] if mode == "uncertain" else (),
                    seconds=shared["seconds"])


def judge(case, keys=None, packages=None, existing=False):
    module = "fixture_" + case.lang
    package = types.ModuleType(module)
    package.__path__ = [str(case.scripts)]
    with patch.dict(sys.modules, {module: package}):
        sr = getattr(case, "sr", None) or importlib.import_module(module + ".stage_review")
        flow = importlib.import_module(sr.__package__ + ".mapping_progress" if sr.__package__ else "mapping_progress")
        scope, group, _ = sr.request.roster(case.root)
        for k in keys or group:
            p = flow.Progress(case.root, k)
            place = sr.quality_review.directory(case.root, group[k]["zip"])
            place.mkdir(parents=True, exist_ok=True)
            rows = json.loads((case.root / "stage-review.json").read_text(encoding="utf-8"))
            enroll(case, flow, k, (packages or case.root) / group[k]["zip"], rows[k])
            p = flow.Progress(case.root, k)
            if not existing and p.status()["brief"]["state"] != "ready":
                piece = case.root / ("brief-" + k + ".txt")
                piece.write_text("Test recording " + k, encoding="utf-8")
                p.save("brief", "ready", "Fixture inputs", [piece], agent="lead")
            for role in sr.request.roles(scope):
                pieces = [Path(s) for s in p.status()[role].get("files", {}) if case.root / "mock" not in Path(s).parents]
                work = case.root / "mock" / k / role
                work.mkdir(parents=True, exist_ok=True)
                with ZipFile((packages or case.root) / group[k]["zip"]) as z:
                    for filename in z.namelist():
                        if filename.endswith(".dat") and filename != "Info.dat":
                            piece = work / filename
                            piece.write_bytes(z.read(filename))
                            pieces.append(piece)
                p = flow.Progress(case.root, k)
                p.save(role, "ready", "Fixture result", pieces, reopen=True,
                       agent=p.status()[role].get("agent") or role + "-" + k,
                       analyzed="Synthetic tone, start to end")
            if scope.get("task") != "chart":
                (place/"test.svg").write_text(
                    f'<svg xmlns="http://www.w3.org/2000/svg"><rect width="{10+int(k)}" height="5"/></svg>',
                    encoding="utf-8")
            q = sr.inspect_song(case.root, k, packages)
            form = q["review"]
            form.update(method="Synthetic colour test", decision="accept")
            for i, (name, play) in enumerate(form.get("play", {}).items()):
                play.update(beat=q["movement"]["files"][name]["first"],
                            finding=f"Listen for the short left pickup in example {k}, part {i}")
            stage = form.get("stage")
            if stage:
                stage.update(observed=f"Side lights border the empty lanes in fixture {k}",
                             fit="Short rise meets the drum", readability="Lane remained open")
                if "words" in stage:
                    stage["words"] = "Letter settled before next word"
                stage["comparison"].update(beat=stage["beat"], alternative="Second flare",
                                           judgment="Extra flare covers the low row")
            Path(q["saveAs"]).write_text(json.dumps(form), encoding="utf-8")
