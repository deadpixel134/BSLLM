"""Notes and pictures of the Vivify check. A stand-in for Unity answers every job, so no editor or game file is needed."""
import importlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from test_recent_tools import write_map

READY = os.name == "nt" and all(importlib.util.find_spec(n) for n in ("numpy", "scipy", "PIL"))
WORDS = ["Paper boats go down the river", "Lanterns", None, "Count the windows one by one"]
# It draws nothing. Every note farther than 6 m counts as covered, and the job is kept for a look at it.
EDITOR = r'''
import json, os, pathlib, sys
args = sys.argv[1:]
job = pathlib.Path(os.environ["BACKDROP_JOB"])
if args[args.index("-executeMethod")+1] == "Backdrop.Run":
    data = json.loads(job.read_text("utf-8"))
    pathlib.Path(os.environ["KEPT_JOB"]).write_text(json.dumps(data), "utf-8")
    out, rows = data["output"], []
    if data["look"]:
        from PIL import Image
        for frame in data["frames"]:
            Image.new("RGB", (data["width"], data["height"]), (40, 0, 60)).save(frame["file"])
    else:
        with open(out, "wb") as stream:
            stream.truncate(len(data["frames"])*data["width"]*data["height"]*12)
        for k, frame in enumerate(data["frames"]):
            for q, cast in enumerate(frame["casts"]):
                rows += [f"{k} {q} {i} 100 {0 if note['p'][2] > 6 else 100}" for i, note in enumerate(cast["notes"])]
    pathlib.Path(out+".seen").write_text("\n".join(rows), "utf-8")
    pathlib.Path(out+".notes").write_text(os.environ.get("EDITOR_SAYS", ""), "utf-8")
pathlib.Path(args[args.index("-logFile")+1]).write_text("BACKDROP OK", "utf-8")
'''


@unittest.skipUnless(READY, "Needs Windows with NumPy, SciPy and Pillow")
class Cases:
    def setUp(self):
        self.scripts = Path(__file__).resolve().parents[1]/self.lang/"beat-saber-mapping/scripts"
        self.work = Path(self.enterContext(TemporaryDirectory())).resolve()
        (self.work/"editor.py").write_text(EDITOR, encoding="utf-8")
        self.editor = self.work/"Unity.cmd"
        self.editor.write_text(f'@"{sys.executable}" -B -X utf8 "{self.work/"editor.py"}" %*\n', encoding="utf-8")
        self.map, self.out = self.work/"map", self.work/"out"
        write_map(self.map, notes=24)
        (self.map/"bundleWindows2021.vivify").write_bytes(b"bundle")
        info = self.read("Info.dat")
        info["_difficultyBeatmapSets"][0]["_difficultyBeatmaps"].append(
            dict(_difficulty="ExpertPlus", _beatmapFilename="ExpertPlus.dat", _noteJumpMovementSpeed=20))
        chart = self.read("Expert.dat")
        chart["customData"] = dict(customEvents=[dict(b=0, t="InstantiatePrefab", d=dict(id="stage", asset="assets/stage.prefab"))])
        chart["colorNotes"][7].update(d=8)
        self.save("Info.dat", info)
        self.save("Expert.dat", chart)
        chart["bombNotes"] = [dict(b=7, x=0, y=2)]
        self.save("ExpertPlus.dat", chart)

    def read(self, name):
        return json.loads((self.map/name).read_text(encoding="utf-8"))

    def save(self, name, data):
        (self.map/name).write_text(json.dumps(data), encoding="utf-8")

    def environment(self):
        folder = self.work/"beat-saber-mapping/env"
        folder.mkdir(parents=True)
        (folder/"BigMirrorEnvironment.json").write_text(json.dumps(
            dict(format=4, environment="BigMirrorEnvironment", paths=[], tubes=[], meshes=[], rings=[], events={})), encoding="utf-8")

    def run_tool(self, *args, code=0, **env):
        done = subprocess.run([sys.executable, "-B", "-X", "utf8", self.scripts/"stage_backdrop.py", self.map, "--unity", self.editor,
                               "--out", self.out, *map(str, args)], text=True, encoding="utf-8", capture_output=True, timeout=60,
                              env={**os.environ, "LOCALAPPDATA": str(self.work), "KEPT_JOB": str(self.work/"job.json"), **env})
        self.assertEqual(done.returncode, code, done.stdout[-600:]+done.stderr[-900:])
        self.assertNotIn("Traceback", done.stderr)
        return done.stdout+done.stderr

    def job(self):
        return json.loads((self.work/"job.json").read_text(encoding="utf-8"))

    def report(self, name="report.json"):
        return json.loads((self.out/name).read_text(encoding="utf-8"))

    def test_notes_behind_the_scenery_are_candidates_in_every_difficulty(self):
        self.environment()
        said = self.run_tool("--vfov", 60)
        report = self.report()
        self.assertEqual({k: v["looked"] for k, v in report["notes"].items()}, {"Expert.dat": 22, "ExpertPlus.dat": 23})   # Two are gone before 0.5 s.
        self.assertTrue(all(0 < v["covered"] <= v["looked"] for v in report["notes"].values()), report["notes"])
        self.assertEqual({g["name"] for g in report["candidates"]}, {"note"})
        for group in report["candidates"]:
            first, last = group["secondsBeforeHit"]
            self.assertTrue((6-.65)/20-.01 <= last <= first <= 1.01, group)   # Nearer than 6 m nothing is covered.
            self.assertTrue(group["inFrontWhereNotesComeOut"])
        self.assertIn("ExpertPlus.dat", said)
        self.assertTrue((self.out/"candidates.png").is_file())
        self.assertEqual({p.name for p in self.out.iterdir()} & {"pixels.bin", "job.json", "pixels.bin.seen", "pixels.bin.notes"}, set())
        self.run_tool("--vfov", 60, "--intended", "note@3-7=The wave rolls over the lane")
        after = self.report()
        self.assertTrue(after["intended"] and all(g["name"] == "note" and 3 <= g["start"] and g["end"] <= 7 for g in after["intended"]))

    def test_both_views_look_at_the_notes_only_once(self):
        self.environment()
        self.run_tool("--at", 4, 6)
        self.assertEqual([bool(self.report(f"vfov{v}/report.json")["notes"]) for v in (60, 100)], [True, False])

    def test_notes_stand_where_the_projection_tool_draws_them(self):
        self.run_tool("--look", 1.5, 3.1, "--chart", "ExpertPlus.dat")
        from PIL import Image
        with patch.object(sys, "path", [str(self.scripts), *sys.path]), patch.dict(sys.modules):
            for name in list(sys.modules):
                if name.startswith("stage_") or name == "flow_review":
                    del sys.modules[name]
            tool = importlib.import_module("stage_projection")
            info, chart, job = self.read("Info.dat"), self.read("ExpertPlus.dat"), self.job()
            view = tool.camera((job["width"], job["height"]), job["vfov"], job["eye"][1])
            entry = info["_difficultyBeatmapSets"][0]["_difficultyBeatmaps"][1]
            for frame in job["frames"]:
                points = tool.overlay(Image.new("RGB", view["size"]), view, frame["t"], info, entry, chart)[1]["points"]
                notes = [n for n in frame["casts"][0]["notes"] if n["p"][2] > 2.7]   # The other tool stops there.
                self.assertGreater(len(notes), 1)
                for note in notes:
                    x, y, z = note["p"]
                    at = 640+x*view["focal"]/z, 360-(y-view["eye"])*view["focal"]/z
                    near = min(points, key=lambda p: abs(p["depth"]-z)+abs(p["xy"][0]-at[0])/100)
                    self.assertLess(abs(near["depth"]-z), .02)
                    self.assertLess(max(abs(a-b) for a, b in zip(at, near["xy"])), .2+30/z)
        kinds = {(n["kind"], n["turn"]) for f in job["frames"] for n in f["casts"][0]["notes"]}
        self.assertTrue(kinds <= {(0, 90), (0, 270), (1, 90), (1, 270), (1, 999), (2, 999)}, kinds)
        self.assertTrue({(1, 999), (2, 999)} <= kinds, kinds)

    def test_pictures_need_no_game_data_and_never_mix_with_older_ones(self):
        said = self.run_tool("--look", 2, 3.5)
        report = self.report("pictures.json")
        self.assertEqual([m["second"] for m in report["moments"]], [2, 3.5])
        self.assertTrue(all((self.out/m["file"]).is_file() for m in report["moments"]))
        self.assertEqual(report["sheets"], ["sheet-1.jpg"])
        self.assertIn("sheet-1.jpg", said)
        self.assertFalse((self.out/"report.json").exists())
        self.run_tool("--look", 4, code=2)
        self.out = self.work/"other"
        said = self.run_tool("--look", 4, code=3, EDITOR_SAYS="animator not played assets/stage.prefab")
        self.assertIn("animator not played", said)
        self.run_tool("--look", 4, "--at", 3, code=2)

    def test_every_caption_line_gets_a_picture_and_no_word_is_printed(self):
        lines = self.work/"song.shown.json"
        lines.write_text(json.dumps(dict(lines=[[b, w, "track:call"] for b, w in zip((4, 12, 14, 20), WORDS)])), encoding="utf-8")
        said = self.run_tool("--lines", lines)
        report = self.report("pictures.json")
        seconds = [m["second"] for m in report["moments"]]
        self.assertEqual(len(seconds), 4)
        for start, end, second in zip((2, 6, 7, 10), (6, 7, 10, 99), seconds):   # 120 BPM. In sight of its own line, not of the next.
            self.assertTrue(start+.3 < second < end-.2, seconds)
        self.assertTrue(all(not f["casts"] for f in self.job()["frames"]))
        written = said+json.dumps(report)
        self.assertFalse([w for line in WORDS if line for w in line.split() if len(w) > 4 and w in written])
        self.run_tool("--lines", self.map/"Expert.dat", code=2)

    def test_notes_with_their_own_motion_are_left_unverified(self):
        self.environment()
        chart = self.read("Expert.dat")
        chart["colorNotes"][5]["customData"] = dict(track="swarm")
        self.save("Expert.dat", chart)
        said = self.run_tool("--vfov", 60, "--at", 3, 4, code=3)
        self.assertIn("Expert.dat: 1 notes", said)
        chart["njsEvents"] = [dict(b=4, p=0, e=0, d=2)]
        self.save("Expert.dat", chart)
        self.assertIn("Expert.dat: Resolve changing NJS", self.run_tool("--vfov", 60, "--at", 3, 4, code=3))


class English(Cases, unittest.TestCase):
    lang = "en"


class Korean(Cases, unittest.TestCase):
    lang = "ko"


if __name__ == "__main__":
    unittest.main()
