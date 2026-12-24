"""One bundle-check.json serves the handoff and stage_audit.py --proof. The example in the guide is what gets tested."""
import hashlib
import importlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import unittest
from zipfile import ZipFile

from test_request_scope import Fixture, save

GUIDE = {"ko": ("stage-build.md", "## Unity에서 Windows 번들 만들기"),
         "en": ("stage-tools.md", "## Build a Vivify bundle in linear color")}
HANDED = ("sha256", "crc", "entries", "colorSpace")  # All that the handoff itself needs.
BUNDLE = "bundleWindows2021.vivify"


class Report(Fixture):
    def setUp(self):
        super().setUp()
        name, heading = GUIDE[self.lang]
        text = (self.scripts.parent / "references" / name).read_text(encoding="utf-8")
        self.example = json.loads(re.search(r'```json\n(\{"sha256".*?)\n```', text[text.index(heading):], re.S)[1])
        self.materials = [e for e in self.example["entries"] if e.endswith(".mat")]

    def tool(self, name, *args, code=0):
        keep = {k: v for k, v in os.environ.items() if k not in ("PYTHONUTF8", "PYTHONIOENCODING")}
        done = subprocess.run([sys.executable, "-B", self.scripts / name, *map(str, args)], capture_output=True,
                              env=dict(keep, PYTHONUTF8="0", PYTHONIOENCODING="cp949"), timeout=60)
        out, err = done.stdout.decode("utf-8"), done.stderr.decode("utf-8")
        self.assertEqual(done.returncode, code, out[-300:] + err[-900:])
        self.assertNotIn("Traceback", err)
        return out if code == 0 else err

    def audit(self, controlled=None, code=0, proof=True, crc=None, drop=(), **report):
        """Build a small Vivify stage on a drawn chart, write the report beside it and run the audit."""
        cues = importlib.import_module("edition.stage_cues")
        stage = cues.Stage("lantern", cues.Clock(120))
        stage.prefab("scene", "assets/lantern/stage.prefab", 2, 20)
        for asset in self.materials if controlled is None else controlled:
            stage.surface(asset, 2, 20, {"_Clock": [(2, 0), (19.9, 17.9), (20, 0)],
                                         "_Presence": [(2, 0), (3, 1), (19, 1), (20, 0)]})
        chart = dict(version="3.3.0", colorNotes=[dict(b=4, x=1, y=0, c=0, d=1)])
        raw = b"UnityFS\x00drawn-bundle"
        kept = dict(self.example, **{"sha256": hashlib.sha256(raw).hexdigest(), **report})
        kept = {k: v for k, v in kept.items() if k not in drop}

        def info(**custom):
            row = dict(_difficulty="Expert", _beatmapFilename="Expert.dat", _noteJumpMovementSpeed=16, **custom)
            return dict(_version="2.1.0", _beatsPerMinute=120, _environmentName="DefaultEnvironment", _difficultyBeatmapSets=[
                dict(_beatmapCharacteristicName="Standard", _difficultyBeatmaps=[row])])

        before, after = self.work / "before", self.work / "after"
        for folder in (before, after):
            folder.mkdir(exist_ok=True)
        save(before / "Info.dat", info())
        save(before / "Expert.dat", chart)
        self.info = dict(info(_customData=dict(_requirements=stage.requirements())),
                         _customData=dict(_assetBundle=dict(_windows2021=crc or self.example["crc"])))
        save(after / "Info.dat", self.info)
        save(after / "Expert.dat", stage.merge(chart))
        (after / BUNDLE).write_bytes(raw)
        save(after / "bundle-check.json", kept)
        said = self.tool("stage_audit.py", before / "Expert.dat", after / "Expert.dat", "--end", 20,
                         *(["--proof", after / "bundle-check.json"] if proof else []), code=code)
        return json.loads(said) if code == 0 else said

    def test_the_example_of_the_guide_serves_the_audit_and_the_handoff(self):
        result = self.audit()
        self.assertEqual((result["prefabs"], result["requirements"], result["lastSec"]), (1, ["Vivify"], 20))
        files = [self.work / "after" / n for n in (BUNDLE, "bundle-check.json")]
        with ZipFile(self.work / "map.zip", "w") as z:
            z.write(files[0], BUNDLE)
        with ZipFile(self.work / "map.zip") as z:
            entries = self.sr.quality_review.windows_entries(
                z, {BUNDLE.casefold(): BUNDLE}, self.info, files, {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in files})
        self.assertEqual(entries, set(self.example["entries"]))

    def test_everything_missing_is_named_at_once_with_the_place_to_read(self):
        lacking = [k for k in self.example if k not in HANDED]
        self.assertEqual(len(lacking), 6)
        said = self.audit(code=1, drop=lacking)
        for name in lacking:
            self.assertIn(name, said)
        self.assertIn("bundle-check.json", self.tool("read_section.py", re.search(r"references/\S+", said)[0]))
        said = self.audit(code=1, resets=False)
        self.assertIn("lacks resets.", said)
        self.assertIn("platform", self.audit(code=1, platform="StandaloneOSX"))

    def test_no_report_and_the_report_of_another_build_are_told_apart(self):
        self.assertIn("needs --proof", self.audit(code=1, proof=False))
        self.assertIn("different bundle", self.audit(code=1, sha256="d"*64))
        said = self.audit(code=1, crc=77)
        self.assertTrue("CRC 77" in said and str(self.example["crc"]) in said, said)

    def test_the_folder_of_the_chart_worker_serves_as_the_baseline(self):
        """Made side by side, the chart's Info.dat still has a temporary environment. NJS must be compared all the same."""
        self.assertNotIn("infoChanges", self.audit())
        before, after = self.work / "before", self.work / "after"
        info = json.loads((before / "Info.dat").read_text(encoding="utf-8"))
        rest = ["--end", 20, "--proof", after / "bundle-check.json"]

        def run(*flags, name="stage_audit.py", code=0, njs=16, args=rest, **changes):
            made = json.loads(json.dumps(dict(info, **changes)))
            made["_difficultyBeatmapSets"][0]["_difficultyBeatmaps"][0]["_noteJumpMovementSpeed"] = njs
            save(before / "Info.dat", made)
            return self.tool(name, before / "Expert.dat", after / "Expert.dat", *args, *flags, code=code)

        draft = dict(_environmentName="TemporaryEnvironment", _previewStartTime=79)
        said = run(code=1, **draft)
        self.assertTrue("_environmentName" in said and "--draft-info" in said, said)
        said = run(code=1, _previewStartTime=79)
        self.assertTrue("Unrelated Info.dat changes: _previewStartTime" in said and "--draft-info" in said, said)
        found = json.loads(run("--draft-info", **draft))
        self.assertEqual(found["infoChanges"], ["_environmentName", "_previewStartTime"])
        for bad in (dict(njs=14), dict(_beatsPerMinute=121), dict(_songFilename="other.egg")):
            said = run("--draft-info", code=1, **{**draft, **bad})
            self.assertTrue("changed: " in said and "_environmentName" not in said, said)
        save(before / "Info.dat", dict(info, **draft))
        self.assertIn("--draft-info", self.tool("stage_variants.py", after, "--before", before, code=2))
        self.assertIn("jumpStartM", self.tool("stage_variants.py", after, "--before", before, "--draft-info"))
        if not importlib.util.find_spec("numpy"):
            self.skipTest("Install NumPy to test the projection as well")
        sight = dict(name="stage_sight.py", args=["--span", 2, 10], **draft)
        self.assertIn("--draft-info", run(code=2, **sight))
        said = run("--draft-info", code=3, **sight)   # A stage made only of bundles belongs to the other tool.
        self.assertTrue("not a pass" in said and "do not repeat" in said and "One run of stage_backdrop.py" in said, said)

    def test_a_stage_may_control_any_number_of_materials(self):
        prefab, more = "assets/lantern/stage.prefab", ["assets/lantern/water.mat", *self.materials]
        for materials in (more[:1], more):
            self.assertEqual(self.audit(materials, entries=[prefab, *materials])["prefabs"], 1)
        said = self.audit(self.materials, code=1, entries=[prefab, *more])
        self.assertTrue("lifecycle" in said and more[0] in said and self.materials[0] not in said, said)
        self.assertIn(more[0], self.audit(more, code=1))  # Controlled by the chart, unknown to the bundle.
        self.assertIn(prefab, self.audit(code=1, entries=self.materials))

    def test_reports_that_name_two_materials_still_pass(self):
        first, second = self.materials
        old = dict(prefab="assets/lantern/stage.prefab", material=first, motes=second)
        spare = [*self.example["entries"], "assets/lantern/spare.mat"]
        self.assertEqual(self.audit(entries=spare, **old)["prefabs"], 1)
        self.assertIn("prefab", self.audit(code=1, **dict(old, prefab="assets/lantern/other.prefab")))


class English(Report, unittest.TestCase):
    lang = "en"


class Korean(Report, unittest.TestCase):
    lang = "ko"


if __name__ == "__main__":
    unittest.main()
