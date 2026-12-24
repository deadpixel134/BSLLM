"""Notes and pictures of the Vivify check. A stand-in for Unity answers every job, so no editor or game file is needed."""
import importlib
import importlib.util
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from test_recent_tools import write_map

READY = os.name == "nt" and all(importlib.util.find_spec(n) for n in ("numpy", "scipy", "PIL"))
WORDS = ["Paper boats go down the river", "Lanterns", None, "Count the windows one by one"]
# It draws nothing. Every note farther than 6 m counts as covered, every lit tube and every building gets a patch of its
# own in the sky, and the job is kept for a look at it.
EDITOR = r'''
import json, os, pathlib, sys
args = sys.argv[1:]
job = pathlib.Path(os.environ["BACKDROP_JOB"])
if args[args.index("-executeMethod")+1] == "Backdrop.Run":
    data = json.loads(job.read_text("utf-8"))
    kept = pathlib.Path(os.environ["KEPT_JOB"])
    for name in (kept, kept.with_name(f"job{data['vfov']:g}.json")):
        name.write_text(json.dumps(data), "utf-8")
    out, rows = data["output"], []
    if data["look"]:
        from PIL import Image
        kept.with_name("shapes.bin").write_bytes(pathlib.Path(data["shapes"]).read_bytes())
        files = [pathlib.Path(frame["file"]) for frame in data["frames"]]
        Image.new("RGB", (data["width"], data["height"]) if len(files) < 50 else (64, 36), (40, 0, 60)).save(files[0])
        for file in files[1:]:
            file.write_bytes(files[0].read_bytes())
        for file, kind in json.loads(os.environ.get("LETTERS", "{}")).items():   # what the lines look like, four pictures each
            from PIL import ImageDraw
            file, back = pathlib.Path(files[0].parent/file), "#f0f0f0" if kind == "pale" else "black"
            for end, colour in (("", back), (".bare", back), (".dark", "black"), (".light", "white")):
                view = Image.new("RGB", (1280, 720), colour)
                for x in range(400, 850, 45) if end != ".bare" and kind != "gone" else ():
                    ImageDraw.Draw(view).rectangle((x, 300, x+5, 330), fill="white")
                view.save(f"{file}{end}", "JPEG", quality=95)
    else:
        with open(out, "wb") as stream:
            stream.truncate(len(data["frames"])*data["width"]*data["height"]*12)
        if data["tubes"] or data["solids"] or os.environ.get("OPEN"):
            import numpy
            size = data["height"], data["width"]
            shot = numpy.memmap(out, numpy.dtype([("show", "u1", size), ("ids", "<u2", size), ("bare", "<u2", size), ("far", "u1", size),
                                                  ("body", "<u2", size), ("alone", "u1", size), ("look", "u1", (*size, 3))]), "r+")
            for k, frame in enumerate(data["frames"]):
                for i in frame["lit"]:
                    shot["ids"][k, 200:210, 12*i:12*i+10] = i+1
                for i in range(len(data["solids"])):
                    shot["body"][k, 230:240, 12*i:12*i+10] = i+1
            if os.environ.get("OPEN"):   # a map that only shows words: the background is seen everywhere
                shot["show"][:] = shot["alone"][:] = 255
            shot.flush()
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

    def environment(self, tubes=(), meshes=(), rings=()):
        folder = self.work/"beat-saber-mapping/env"
        folder.mkdir(parents=True)
        (folder/"BigMirrorEnvironment.json").write_text(json.dumps(
            dict(format=4, environment="BigMirrorEnvironment", tubes=tubes, meshes=meshes,
                 paths=[p for x in (*tubes, *meshes) for p in (".".join(x["path"].split(".")[:3]), x["path"])],
                 rings=rings, groupedTubes=0, events={"2": 2, "3": 3} if tubes else {})), encoding="utf-8")

    def captions(self, rows):
        path = self.work/"song.shown.json"
        path.write_text(json.dumps(dict(lines=rows)), encoding="utf-8")
        return path

    def moments(self):
        return {m["file"]: m["second"] for m in self.report("pictures.json")["moments"]}

    def run_tool(self, *args, code=0, **env):
        done = subprocess.run([sys.executable, "-B", "-X", "utf8", self.scripts/"stage_backdrop.py", self.map, "--unity", self.editor,
                               "--out", self.out, *map(str, args)], text=True, encoding="utf-8", capture_output=True, timeout=60,
                              env={**os.environ, "LOCALAPPDATA": str(self.work), "KEPT_JOB": str(self.work/"job.json"), **env})
        self.assertEqual(done.returncode, code, done.stdout[-600:]+done.stderr[-900:])
        self.assertNotIn("Traceback", done.stderr)
        return done.stdout+done.stderr

    def job(self):
        return json.loads((self.work/"job.json").read_text(encoding="utf-8"))

    def drawn(self):
        """Walls and shapes in every picture: middle, three half axes, colour, type."""
        raw = (self.work/"shapes.bin").read_bytes()
        return [[struct.unpack_from("<17f", raw, 68*i) for i in range(f["first"], f["first"]+f["count"])] for f in self.job()["frames"]]

    def alike(self, found, wanted):
        self.assertEqual(len(found), len(wanted))
        for a, b in zip(found, wanted):
            self.assertAlmostEqual(a, b, 4, (found, wanted))

    def events(self, *rows, **more):
        """The same stage events in both difficulties."""
        for name in ("Expert.dat", "ExpertPlus.dat"):
            chart = self.read(name)
            chart["customData"] = dict(customEvents=[dict(b=b, t=t, d=d) for b, t, d in rows], **more)
            self.save(name, chart)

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

    def test_pictures_show_the_notes_in_every_view(self):
        self.run_tool("--look", 2, 3.5, "--vfov", 60, 100)
        for view in (60, 100):
            frames = json.loads((self.work/f"job{view}.json").read_text(encoding="utf-8"))["frames"]
            self.assertEqual([bool(f["casts"][0]["notes"]) for f in frames], [True, True], view)

    def test_an_open_background_is_no_fault(self):
        """A stage of words over the game's own environment ends with exit code 0 and nothing to fix."""
        self.environment()
        said = self.run_tool("--vfov", 60, "--at", 3, 4, OPEN="1")
        report = self.report()
        self.assertEqual(report["notCovered"], 1)
        self.assertEqual({g["name"] for g in report["candidates"]}-{"note"}, set())
        self.assertIn("100%", said)

    def test_rings_left_on_are_a_note_until_something_covers_them(self):
        ring = dict(manager="BigMirrorEnvironment.[0]Environment.[5]BigTrackLaneRings", active=True, nested=True, count=2, angle=45, turn=0, step=5,
                    matrix=[[1, 0, 0, 0], [0, 1, 0, 2], [0, 0, 1, 20], [0, 0, 0, 1]], parts=[dict(vertices=[-9, 0, 0, 9, 0, 0, 9, 1, 0], triangles=[0, 1, 2])])
        self.environment(rings=[ring])
        self.run_tool("--vfov", 60, "--at", 3, 4, OPEN="1")
        open_stage = self.report()
        self.run_tool("--vfov", 60, "--at", 3, 4, code=3)
        for report, kept, empty in ((open_stage, "around", "unknown"), (self.report(), "unknown", "around")):
            self.assertIn("BigTrackLaneRings", " ".join(report[kept]))
            self.assertEqual(report[empty], [])
        self.out = self.work/"pictures"
        self.assertIn("BigTrackLaneRings", self.run_tool("--look", 3))
        self.assertEqual(len(self.job()["solids"]), 1)

    def test_pictures_show_walls_shapes_and_what_is_left_of_the_game(self):
        """120 BPM. No bundle: a pink wall, a yellow ball, a pillar and two lasers of the game."""
        (self.map/"bundleWindows2021.vivify").unlink()
        pillar = dict(active=True, vertices=[-9, 0, 30, -8, 0, 30, -8, 9, 30], triangles=[0, 1, 2])
        self.environment([self.laser(0), self.laser(1, id=3)],
                         [dict(pillar, path=f"BigMirrorEnvironment.[0]Environment.[{i}]{n}.[0]Pillar") for i, n in enumerate(("PillarPair", "Gate"))])
        self.events(environment=[dict(geometry=dict(type="Sphere", material=dict(shader="Glowing", color=[1, .8, .2, 0])), position=[0, 8, 20], scale=[2, 2, 2]),
                                 dict(id=r"\]Gate$", lookupMethod="Regex", active=False)],
                    fakeObstacles=[dict(b=4, d=8, x=0, y=0, w=1, h=1, customData=dict(
                        coordinates=[-6, 2], size=[2, 4, .5], color=[1, 0, .5, 1], animation=dict(definitePosition=[[0, 0, 20, 0]])))])
        chart = self.read("ExpertPlus.dat")
        self.save("ExpertPlus.dat", dict(chart, basicBeatmapEvents=[
            dict(b=0, et=2, i=5, f=1), dict(b=8, et=3, i=1, f=.5, customData=dict(color=[0, 1, 0, 1]))]))
        self.assertIn("--look", self.run_tool())   # Nothing to check here, but there is something to look at.
        said = self.run_tool("--look", 3, 5, 14)
        self.assertEqual(self.report("pictures.json")["unknown"], [])
        job = self.job()
        self.assertEqual((job["bundle"], len(job["solids"])), ("", 1))
        wall, ball = [-3, 2.5, 12.15, .6, 0, 0, 0, 1.2, 0, 0, 0, .15, 1, 0, .5, 1, 0], [0, 8, 20, 1, 0, 0, 0, 1, 0, 0, 0, 1, 1, .8, .2, 1, 1]
        for found, wanted in zip(self.drawn(), ([ball, wall], [ball, wall], [ball])):
            self.assertEqual(len(found), len(wanted))
            for a, b in zip(sorted(found, key=lambda r: r[2], reverse=True), wanted):
                self.alike(a, b)
        self.assertEqual([f["lit"] for f in job["frames"]], [[0, 1]]*3)   # A short tube stays faint while another light is on.
        self.alike(job["frames"][0]["glow"], [.85, .085, .085, .12, .12, .12])
        self.alike(job["frames"][1]["glow"], [.85, .085, .085, 0, .5, 0])
        self.assertFalse({p.name for p in self.out.iterdir()} & {"shapes.bin", "job.json"})
        self.assertNotIn("stage_backdrop_env.py", said)

    def test_prefabs_follow_their_tracks(self):
        """120 BPM. One moves by itself, one hangs on a parent track, one comes later and stays where it was put."""
        self.environment()
        stage, child, late = (dict(id=n, asset=f"assets/{n}.prefab", track=n, position=p) for n, p in (("stage", [0, 0, 40]), ("child", [1, 0, 9]), ("late", [4, 5, 6])))
        self.events((0, "InstantiatePrefab", stage), (0, "InstantiatePrefab", child), (12, "InstantiatePrefab", late),
                    (0, "AssignTrackParent", dict(parentTrack="pair", childrenTracks=["child"])), (4, "AnimateTrack", dict(track="pair", localPosition=[0, 2, 0])),
                    (4, "AnimateTrack", dict(track="stage", duration=4, localPosition=[[0, 0, 40, 0], [10, 0, 40, 1]], scale=[[1, 1, 1, 0], [3, 1, -1, 1]])),
                    (9, "AnimateTrack", dict(track="stage", scale=[1, 1, 1], localRotation=[0, 90, 0])))
        turn = 2**-.5
        wanted = {1: {0: [0, 0, 40, 0, 0, 0, 1, 1, 1, 1], 1: [1, 0, 9, 0, 0, 0, 1, 1, 1, 1]},
                  3: {0: None, 1: [1, 2, 9, 0, 0, 0, 1, 1, 1, 1]},   # On the way through a depth of zero it is out of sight.
                  7: {0: [10, 0, 40, 0, turn, 0, turn, 1, 1, 1], 1: [1, 2, 9, 0, 0, 0, 1, 1, 1, 1]}}
        for mode in ("--at", "--look"):
            self.out = self.work/mode.strip("-")
            self.run_tool(mode, 1, 3, 7, "--vfov", 60)
            for frame in self.job()["frames"]:
                moves = {m["i"]: m["p"]+m["q"]+m["s"] for m in frame["moves"]}
                self.assertEqual(set(moves), set(wanted[frame["t"]]))
                self.assertEqual(frame["prefabs"], [0, 1, 2] if frame["t"] == 7 else [0, 1])
                for i, row in wanted[frame["t"]].items():
                    self.alike(moves[i], row) if row else self.assertEqual(moves[i][7:], [0, 0, 0])
        self.out = self.work/"head"
        self.events((0, "InstantiatePrefab", stage), (2, "AnimateTrack", dict(track="stage", position=["baseHeadPosition"])))
        self.assertIn("motion cannot be followed", self.run_tool("--look", 3, code=3))

    def test_material_changes_reach_the_picture_or_are_named(self):
        change = lambda *q: dict(asset="assets/word.mat", duration=0, properties=[dict(id=i, type=t, value=v) for i, t, v in q])
        self.events((0, "SetMaterialProperty", change(("_MainTex", "Texture", "assets/one.png"))), (8, "SetMaterialProperty", change(("_MainTex", "Texture", "assets/two.png"))))
        self.run_tool("--look", 3, 5)
        self.assertEqual([[(p["asset"], p["id"], p["name"]) for p in f["props"]] for f in self.job()["frames"]],
                         [[("assets/word.mat", "_MainTex", f"assets/{n}.png")] for n in ("one", "two")])
        self.out = self.work/"other"
        self.events((0, "SetMaterialProperty", change(("_Level", "Int", 2))))
        self.assertIn("Int", self.run_tool("--look", 3, code=3))

    def test_notes_stand_where_the_projection_tool_draws_them(self):
        self.run_tool("--look", 1.5, 3.1, "--chart", "ExpertPlus.dat")
        from PIL import Image
        importlib.import_module("numpy")   # Outside the patch, because one process cannot load it a second time.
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
        self.assertIn("stage_backdrop_env.py", said)   # How to get the game's own environment into them.
        self.assertFalse((self.out/"report.json").exists())
        self.run_tool("--look", 4, code=2)
        self.out = self.work/"other"
        said = self.run_tool("--look", 4, code=3, EDITOR_SAYS="animator not played assets/stage.prefab")
        self.assertIn("animator not played", said)
        self.run_tool("--look", 4, "--at", 3, code=2)

    def test_every_caption_line_gets_a_picture_and_no_word_is_printed(self):
        lines = self.captions([[b, w, "track:call"] for b, w in zip((4, 12, 14, 20), WORDS)])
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

    def test_lines_that_do_not_stand_out_are_named_to_look_at(self):
        """Two that read, one that sinks into a pale plate, one that is gone. Nothing is expected of an unknown line or of a film."""
        rows = [[4, "Paper boats", "track:a", 8], [10, "Lanterns", "track:a", 14], [16, "Windows", "track:a"], [40, None, "track:a", 44],
                [50, "River", "cinema", 54], [60, "Boats", "track:a"]]
        looks = {f"line-{i:03}.jpg": kind for i, kind in enumerate(("plain", "pale", "gone", "gone", "gone", "plain"), 1)}
        said = self.run_tool("--lines", self.captions(rows), LETTERS=json.dumps(looks))
        named = [line for line in said.splitlines() if "#" in line]
        self.assertEqual([re.findall(r"#\d+", line) for line in named], [["#2"], ["#3"], ["#6"]], said)   # The last one only has no end.
        self.assertIn("--look", named[1])
        found = [m["sunken"] for m in self.report("pictures.json")["moments"]]
        self.assertTrue(found[1] > .9, found)
        self.assertEqual(found[:1]+found[2:], [0, None, None, None, 0])
        self.assertEqual({p.suffix for p in self.out.iterdir()}, {".jpg", ".json", ".log"})
        from PIL import Image
        sheet = Image.open(self.out/"sheet-1.jpg").convert("RGB")
        red = [sum(r > 200 and g < 110 and b < 110 for r, g, b in sheet.crop((x, 100, x+640, 220)).getdata()) for x in (0, 640, 1280)]
        self.assertTrue(red[1] > 300 and not red[0]+red[2], red)
        self.assertTrue(all(f["words"] for f in self.job()["frames"]))
        self.out = self.work/"wide"
        said = self.run_tool("--lines", self.captions(rows), "--vfov", 100)   # Every letter is small there.
        self.assertFalse(any(f["words"] for f in self.job()["frames"]))
        self.assertIn("75", said)

    def test_the_letters_of_a_line_are_told_from_the_rest(self):
        """A material, a whole prefab, or the shapes, walls and prefabs of a track and of the tracks below it."""
        square = lambda track, x: dict(geometry=dict(type="Cube", material=dict(shader="Glowing", color=[1, 1, 1, 0])), track=track, position=[x, 5, 20])
        self.events((0, "InstantiatePrefab", dict(id="stage", asset="assets/stage.prefab")),
                    (0, "InstantiatePrefab", dict(id="word", asset="assets/Word.prefab", track="word")),
                    (0, "InstantiatePrefab", dict(id="tail", asset="assets/tail.prefab", track="tail")),
                    (0, "AssignTrackParent", dict(childrenTracks=["word", "stroke"], parentTrack="call")),
                    environment=[square("other.1.0", 1), square("stroke", 2), square("call.0.1", 3)],
                    fakeObstacles=[dict(b=4, d=90, x=0, y=0, w=1, h=1, customData=dict(track=["call"], animation=dict(definitePosition=[[0, 0, 20, 0]])))])
        rows = [[6, "One", "track:call", 9], [12, "Two", "track:other.0.0", 15], [18, "Three", "asset:assets/word.prefab", 21],
                [24, "Four", "asset:assets/letter.mat", 27], [30, "Five", "cinema", 33], [36, "Six", "track:nobody", 39]]
        self.run_tool("--lines", self.captions(rows))
        frames = self.job()["frames"]
        self.assertEqual([(f.get("own", []), f.get("inked", 0), f.get("ink", "")) for f in frames],
                         [([1], 3, ""), ([], 1, ""), ([1], 0, ""), ([], 0, "assets/letter.mat"), ([], 0, ""), ([], 0, "")])
        self.assertTrue(all(f["words"] and f["count"] == 4 for f in frames))
        self.assertEqual([sorted(round(r[0]) for r in drawn[:f["inked"]]) for f, drawn in zip(frames[:2], self.drawn())], [[-1, 2, 3], [1]])
        self.out = self.work/"look"
        self.run_tool("--look", 4)
        self.assertFalse(self.job()["frames"][0]["words"])

    def test_passages_become_moving_pictures(self):
        """With the sound of the map where there is some, a sheet of twelve moments each, and nothing else left behind."""
        sys.path.insert(0, str(self.scripts))
        self.addCleanup(sys.path.remove, str(self.scripts))
        self.enterContext(patch.dict(sys.modules))
        sys.modules.pop("stage_media", None)
        tool = importlib.import_module("stage_media").binary
        if not tool("ffmpeg") or not tool("ffprobe"):
            self.skipTest("Install FFmpeg for moving pictures")
        said = self.run_tool("--clip", 4, 6, "--clip", 9.5, 10, code=3)   # the song file is only a stand-in
        self.assertIn("FFmpeg", said)
        subprocess.run([tool("ffmpeg"), "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=440:duration=12", "-f", "ogg",
                        self.map/"song.egg"], check=True, timeout=30)
        self.out = self.work/"clips"
        said = self.run_tool("--clip", 4, 6, "--clip", 9.5, 10)
        for text in ("clip-1.mp4  0:04.00 ~ 0:06.00", "clip-2.mp4  0:09.50 ~ 0:10.00", "sheet-1.jpg, sheet-2.jpg"):
            self.assertIn(text, said)
        report = self.report("pictures.json")
        self.assertEqual(report["clips"], [dict(file="clip-1.mp4", start=4, end=6, sound=True), dict(file="clip-2.mp4", start=9.5, end=10, sound=True)])
        seconds = [m["second"] for m in report["moments"]]
        self.assertEqual((len(seconds), seconds[0], seconds[12], seconds[-1]), (24, 4, 9.5, round(9.5+11/24, 4)))
        self.assertEqual({p.name for p in self.out.glob("*.jpg")}, {m["file"] for m in report["moments"]} | {"sheet-1.jpg", "sheet-2.jpg"})
        self.assertTrue(all(f["casts"] for f in self.job()["frames"]))
        for name, frames in (("clip-1.mp4", 48), ("clip-2.mp4", 12)):
            seen = json.loads(subprocess.run([tool("ffprobe"), "-v", "error", "-count_frames", "-show_streams", "-of", "json", self.out/name],
                                             check=True, capture_output=True, timeout=30).stdout)["streams"]
            self.assertEqual([s["codec_type"] for s in seen], ["video", "audio"])
            self.assertEqual((int(seen[0]["nb_read_frames"]), seen[0]["r_frame_rate"]), (frames, "24/1"))
            self.assertAlmostEqual(float(seen[1]["duration"]), frames/24, delta=.05)
        (self.map/"song.egg").unlink()
        self.out = self.work/"silent"
        self.run_tool("--clip", 4, 4.5)
        self.assertFalse(self.report("pictures.json")["clips"][0]["sound"])
        for wrong in (("--clip", 6, 4), ("--clip", 0, 31), ("--clip", 4, 5, "--look", 4)):
            self.out = self.work/"wrong"
            self.run_tool(*wrong, code=2)
            self.assertFalse(self.out.exists())

    def test_a_song_with_hundreds_of_lines_needs_one_run(self):
        said = self.run_tool("--lines", self.captions([[4+i/20, f"La {i}", "track:call"] for i in range(410)]))
        self.assertEqual(list(self.moments()), [f"line-{i:03}.jpg" for i in range(1, 411)])
        self.assertEqual(len(self.report("pictures.json")["sheets"]), 35)
        self.assertIn("sheet-1.jpg ~ sheet-35.jpg", said)
        self.assertNotIn("sheet-17.jpg", said)
        self.out = self.work/"seconds"
        self.assertIn("400", self.run_tool("--look", *(i/50 for i in range(1, 402)), code=2))

    def test_lines_are_drawn_while_they_are_up_and_can_be_picked(self):
        """120 BPM. A shout that leaves after a quarter of a second, long before the next line, must not be missed."""
        rows = [[4, "Hey", "track:call", 4.5], [12, "Lanterns", "track:call"], [40, None, "track:call", 41], [60, "Hey", "track:call"]]
        said = self.run_tool("--lines", self.captions(rows))
        seconds = list(self.moments().values())
        self.assertTrue(2.05 < seconds[0] < 2.2 and 6.3 < seconds[1] < 20 and 20.2 < seconds[2] < 20.4, seconds)
        self.assertIn("#2, #4", said)   # Nobody wrote down when these two leave, and nothing follows them soon.
        self.assertNotIn("Lanterns", said)
        for picked, wanted in ((("3",), (3,)), (("4", "1-2"), (1, 2, 4))):
            self.out = self.work/f"picked{len(wanted)}"
            said = self.run_tool("--lines", self.work/"song.shown.json", *picked)
            self.assertEqual(self.moments(), {f"line-{i:03}.jpg": seconds[i-1] for i in wanted})
        self.out = self.work/"wrong"
        for wrong in ("0", "2-5", "Hey"):
            self.assertIn("from 1 to 4", self.run_tool("--lines", self.work/"song.shown.json", wrong, code=2))
        rows[0][3] = 4
        self.assertIn("line 1 leaves", self.run_tool("--lines", self.captions(rows), code=2))

    def test_a_line_that_comes_in_word_by_word_is_drawn_once_it_is_whole(self):
        """120 BPM. The first two are still coming in when the next line starts. The others stand there at once, one below the other."""
        rows = [[4, "Paper boats go", "track:a", 12, 9], [6, "Down the river", "track:a", 14, 11], [8, "Lanterns", "track:b", 28, 8],
                [9, "Lanterns", "track:b", 28, 9], [40, None, "track:a", 41, 40.8],
                [50, "Count the windows", "track:a", 56, 53.8], [54, "One by one", "track:a", 60, 57],
                [70, "Fold the letter", "track:a", 80, 75], [71, "Hey", "track:b", 72, 71.2]]
        said = self.run_tool("--lines", self.captions(rows))
        self.assertIn("#1, #2.", said.replace("complete: ", "").replace("줄 ", ""))   # No moment shows these two complete and alone.
        self.assertNotIn("#3", said)
        seconds = list(self.moments().values())
        for (*_, leaves, whole), second in zip(rows, seconds):
            self.assertTrue(whole/2 < second < leaves/2, seconds)
        self.assertTrue(seconds[0] < 4.6 and seconds[1] < 5.6, seconds)   # The later, the more the next line pushes them aside.
        self.assertLess(seconds[5], 27)   # A tenth of a second is left before the next line starts.
        self.assertNotIn("#8", said)   # The shout has come and gone before this line is complete.
        self.assertLess(seconds[2], 4.5)   # Before the same words come once more, or nobody could tell the two apart.
        self.assertLess(seconds[3], 5.5)   # A line that passes by is whole only for a while.
        self.out = self.work/"wrong"
        for wrong in (3, 12, 13):
            rows[0][4] = wrong
            self.assertIn("line 1 has its last word", self.run_tool("--lines", self.captions(rows), code=2))

    def test_overlapping_lines_are_drawn_in_the_order_of_the_song(self):
        self.run_tool("--lines", self.captions([[4, "One", "track:a", 20], [4.1, "Two", "track:b", 4.3], [4.2, "Three", "track:c", 30]]))
        drawn = [(Path(f["file"]).name, f["t"]) for f in self.job()["frames"]]
        self.assertEqual([name for name, _ in drawn], ["line-002.jpg", "line-001.jpg", "line-003.jpg"])
        self.assertEqual(dict(drawn), self.moments())
        for (name, second), (start, leaves) in zip(self.moments().items(), ((2, 10), (2.05, 2.15), (2.1, 15))):
            self.assertTrue(start+.05 < second < leaves, name)

    def laser(self, number, **other):
        name = "RotatingLasersPair"+(f" ({number})" if number else "")
        return {**dict(path=f"BigMirrorEnvironment.[0]Environment.[{30+number}]{name}.[0]BaseL.[0]Laser", active=True, id=2, width=.1, length=10,
                       center=.5, spin=None, matrix=[[1, 0, 0, 9], [0, 1, 0, 8], [0, 0, 1, 40], [0, 0, 0, 1]]), **other}

    def test_objects_that_share_a_name_are_listed_with_their_numbers(self):
        """The plain name switches off only the first of them, so the report must give every name that was seen."""
        pillar = dict(active=True, vertices=[-9, 0, 30, -8, 0, 30, -8, 9, 30], triangles=[0, 1, 2])
        lane = [[1, 0, 0, 0], [0, 0, -1, 1.5], [0, 1, 0, 12], [0, 0, 0, 1]]
        self.environment([self.laser(10), self.laser(0), self.laser(2, matrix=lane), self.laser(3, id=3, length=60)],   # The last one stays dark.
                         [dict(pillar, path=f"BigMirrorEnvironment.[0]Environment.[{i}]{n}.[0]Pillar") for i, n in
                          enumerate(("PillarPair (1)", "Gate", "PillarPair"))])
        for name in ("Expert.dat", "ExpertPlus.dat"):
            self.save(name, dict(self.read(name), basicBeatmapEvents=[dict(b=2, et=2, i=1, f=1)]))
        lasers = ["RotatingLasersPair", "RotatingLasersPair (2)", "RotatingLasersPair (10)"]

        def seen(kind="candidates"):
            return {g["name"].partition("(")[0].strip(): g["objects"] for g in self.report()[kind] if g["name"] not in ("gap", "note")}
        said = self.run_tool("--vfov", 60)
        self.assertEqual(seen(), {"RotatingLasersPair": lasers, "PillarPair": ["PillarPair", "PillarPair (1)"], "Gate": ["Gate"]})
        self.assertEqual(self.report()["lane"], lasers[1:2])
        self.assertIn(", ".join(lasers), said)
        self.assertNotIn("RotatingLasersPair (3)", said)
        done = subprocess.run([sys.executable, "-B", "-X", "utf8", self.scripts/"stage_environment.py", "--environment", "BigMirrorEnvironment",
                               *(x for name in lasers for x in ("--group", name))], text=True, encoding="utf-8", capture_output=True, timeout=60,
                              env={**os.environ, "LOCALAPPDATA": str(self.work)})
        self.assertEqual(done.stderr, "")
        found = json.loads(done.stdout)["matches"]   # One name is one object. Without its number the others would stay on.
        self.assertEqual({name: [p.rpartition("]")[2] for p in paths] for name, paths in found.items()}, {name: [name] for name in lasers})
        for given, wanted in ((lasers[1], lasers[1:2]), (lasers[0], lasers)):
            self.run_tool("--vfov", 60, "--intended", given+"@3-7=The beam opens the wave")
            self.assertEqual(seen("intended"), {"RotatingLasersPair": wanted})
            self.assertEqual(seen()["RotatingLasersPair"], lasers)   # Before and after that scene nothing is decided.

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
