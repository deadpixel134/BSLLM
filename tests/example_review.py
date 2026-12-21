"""Build explicit *synthetic* review fixtures in unit-test temporary directories only."""
import importlib
import json
from pathlib import Path
import sys
import types
from zipfile import ZipFile
from unittest.mock import patch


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
                       agent=p.status()[role].get("agent") or role + "-" + k)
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
