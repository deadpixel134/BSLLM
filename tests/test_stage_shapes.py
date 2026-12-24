"""The occlusion check reads the shapes it can and lists the rest as unverified. Synthetic charts only."""
import copy
import importlib
import importlib.util
import json
import math
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

CUBE = {"type": "Cube", "material": "standard"}


class Shapes:
    def setUp(self):
        if not importlib.util.find_spec("numpy"):
            self.skipTest("Install NumPy to run geometry screening")
        import numpy  # Keep the native module across fixture imports.
        self.scripts = Path(__file__).resolve().parents[1] / self.lang / "beat-saber-mapping/scripts"
        self.enterContext(patch.object(sys, "path", [str(self.scripts), *sys.path]))
        self.enterContext(patch.dict(sys.modules))
        for name in list(sys.modules):
            if name.startswith(("stage_", "scene_review")):
                sys.modules.pop(name)
        self.sight, self.shapes, self.demo = map(importlib.import_module, ("stage_sight", "stage_shapes", "stage_demo"))

    def project(self, bpm=(), notes=((8, 1, 1),), **custom):
        """A chart at 120 BPM and NJS 14 with a note at 4 s, before and after the stage was added."""
        info, before = self.demo.source()
        before["bpmEvents"] = [dict(b=b, m=m) for b, m in bpm]
        before["colorNotes"] = [dict(b=b, x=x, y=y, c=0, d=1, a=0) for b, x, y in notes]
        after = copy.deepcopy(before)
        after["customData"] = custom
        return before, after, info, copy.deepcopy(info), self.demo.FILE

    def judge(self, span=(3, 4), **options):
        chart = {k: options.pop(k) for k in list(options) if k in (
            "bpm", "notes", "environment", "customEvents", "fakeObstacles", "pointDefinitions", "fakeColorNotes")}
        return self.sight.measure(*self.project(**chart), list(span), **dict(dict(near=.65, fps=60), **options))

    def kinds(self, result):
        return {row["track"]: set(row["intersections"]) for row in result["findings"]}

    def follow(self, t, name="shape", **custom):
        """Where one shape is at the given seconds: visible frames, centres, half axes."""
        import numpy as np
        before, after, info, _, file = self.project(**custom)
        from stage_cues import Clock
        from stage_motion import map_jump
        difficulty = info["_difficultyBeatmapSets"][0]["_difficultyBeatmaps"][0]
        t = np.asarray(t, dtype=float)
        scene = self.shapes.Scene(after, Clock(120, before["bpmEvents"]), map_jump(info, difficulty, before),
                                  120, 0, [0, 60], t)
        self.assertEqual(scene.missed, [])
        found = [s for s in scene.shapes if s.name == name]
        self.assertEqual(len(found), 1)
        return found[0].pose(t, np.arange(len(t)))

    def test_what_is_drawn_has_its_place_and_colour(self):
        """120 BPM, one row for each shape in sight at each second."""
        import numpy as np
        ball = dict(geometry=dict(type="Sphere", material="glass"), track="other", position=[0, 5, 20], scale=[2, 2, 2])
        lit = dict(geometry=dict(type="Quad", material=dict(shader="Standard", color=[.5, .5, .5, .2])), position=[3, 5, 20])
        glow = dict(geometry=dict(type="Cube", material=dict(shader="Glowing", color=[0, 1, 0, 0])), position=[6, 5, 20])
        wall = dict(b=4, d=4, x=0, y=0, w=1, h=1, customData=dict(track="wall", size=[1, 1, 1], animation=dict(definitePosition=[[0, 0, 20, 0]])))
        _, chart, info, _, _ = self.project(
            environment=[ball, lit, glow], materials=dict(glass=dict(shader="TransparentLight", color=[1, 0, 0, .5], track="ball")), fakeObstacles=[wall],
            customEvents=[dict(b=6, t="AnimateTrack", d=dict(track="ball", color=[0, 0, 1, .8])),
                          dict(b=6, t="AnimateTrack", d=dict(track="wall", dissolve=[.5]))])
        chart["obstacles"] = [dict(b=30, d=1, x=0, y=0, w=1, h=5, customData=dict(color=[.2, .4, .6]))]
        from stage_cues import Clock
        from stage_motion import map_jump
        entry = info["_difficultyBeatmapSets"][0]["_difficultyBeatmaps"][0]
        t = np.array([2.5, 3.5, 12, 15.])
        rows, scene = self.shapes.pictured(chart, Clock(120, []), map_jump(info, entry, chart), 120, 0, t, (.9, .1, .1, 1))
        self.assertEqual(scene.unread(), [])
        kinds = list(self.shapes.MESH)

        def seen(x, kind):
            found = sorted((r for r in rows if r[17] == kind and abs(r[1]-x) < 1.5), key=lambda r: r[0])
            return [int(r[0]) for r in found], [r[13:17].round(4).tolist() for r in found]
        self.assertEqual(seen(0, kinds.index("Sphere")), ([0, 1, 2, 3], [[1, 0, 0, .5]]+[[0, 0, 1, .8]]*3))
        self.assertEqual(seen(3, 10+kinds.index("Quad")), ([0, 1, 2, 3], [[.5, .5, .5, 1]]*4))
        self.assertEqual(seen(6, kinds.index("Cube")), ([0, 1, 2, 3], [[0, 1, 0, 1]]*4))   # Here the fourth number is glow, not opacity.
        self.assertEqual(seen(-.9, kinds.index("Cube")), ([0, 1, 3], [[.9, .1, .1, 1], [.9, .1, .1, .5], [.2, .4, .6, 1]]))

    def test_shapes_without_a_track_are_checked(self):
        near = dict(geometry=CUBE, position=[-.3, 1.4, 5], scale=[.4, .4, .1])
        far = dict(near, position=[-.3, 1.4, 90], scale=[9, 9, .1])
        result = self.judge(environment=[near, far])
        self.assertEqual((result["judged"], result["unread"], result["shapesRead"]), ("all", [], 2))
        self.assertIn("noteOcclusion", self.kinds(result)["environment[0]"])
        self.assertNotIn("environment[1]", self.kinds(result))
        self.assertTrue(result["needsReview"] and result["frames"]["noteBehind"])
        self.assertFalse(self.judge(environment=[far])["needsReview"])

    def test_backdrop_is_listed_after_what_covers_a_note_in_its_jump(self):
        backdrop = dict(geometry=CUBE, track="a.sky", position=[0, 5, 40], scale=[90, 60, .1])
        near = dict(geometry=CUBE, track="b.near", position=[-.3, 1.4, 5], scale=[.4, .4, .1])
        off = dict(near, track="c.off", active=False)
        result = self.judge(span=(2.4, 4), environment=[backdrop, near, off])
        self.assertEqual([r["track"] for r in result["findings"]], ["b.near", "a.sky"])
        early = result["findings"][1]["intersections"]
        self.assertEqual(early["noteOcclusion"], early["preJumpOcclusion"])
        self.assertEqual(result["shapesRead"], 2)

    def test_wall_in_front_of_a_note(self):
        wall = dict(b=8, x=0, y=0, d=1, w=1, h=1, customData=dict(
            coordinates=[-1, 1], size=[1, 2, .1], animation=dict(definitePosition=[0, 0, 6])))
        result = self.judge(fakeObstacles=[wall])
        self.assertIn("noteOcclusion", self.kinds(result)["fakeObstacles[0]"])
        hidden = copy.deepcopy(wall)
        hidden["customData"]["animation"]["dissolve"] = [0]
        self.assertEqual(self.judge(fakeObstacles=[hidden])["frames"]["note"], 0)

    def test_wall_outside_the_interval_is_left_alone(self):
        wall = dict(b=90, x=0, y=0, d=1, w=1, h=1, customData=dict(animation=dict(dissolve=["baseCombo", 0])))
        result = self.judge(fakeObstacles=[wall])
        self.assertEqual((result["judged"], result["shapesRead"], result["unread"]), ("all", 0, []))
        late = self.judge(span=(44, 46), fakeObstacles=[wall, dict(b=90, x=0, y=0, d=1, w=1, h=1)])
        self.assertEqual((late["judged"], late["unread"][0]["count"]), ("part", 1))

    def test_position_of_a_moving_wall(self):
        import numpy as np
        # The wall arrives at 5 s and is 1 s long. Half the jump comes from NJS 14 at 120 BPM.
        wall = dict(b=10, x=1, y=0, d=2, w=2, h=3, customData=dict(track="shape"))
        info, chart = self.demo.source()
        half = self.sight.map_jump(info, info["_difficultyBeatmapSets"][0]["_difficultyBeatmaps"][0], chart)["halfSeconds"]
        t = [5-half-.25, 5-half, 5, 5.5]
        use, mid, axes = self.follow(t, fakeObstacles=[wall])
        self.assertEqual(use.tolist(), [0, 1, 2, 3])
        front = mid[:, 2]-7
        np.testing.assert_allclose(front, [.65+14*half+50, .65+14*half, .65, .65-7], atol=1e-6)
        np.testing.assert_allclose(mid[:, :2], [[0, 1.]]*4, atol=1e-9)
        np.testing.assert_allclose(axes[0], np.diag([.6, .9, 7]), atol=1e-9)

    def test_parent_carries_its_children(self):
        import numpy as np
        custom = dict(environment=[dict(geometry=CUBE, track="shape", localPosition=[1, 0, 0], scale=[2, 4, 6])],
                      customEvents=[dict(b=0, t="AssignTrackParent", d=dict(childrenTracks=["shape"], parentTrack="hand")),
                                    dict(b=4, t="AnimateTrack", d=dict(track="hand", duration=4, localPosition=[[0, 0, 0, 0], [0, 0, 8, 1]],
                                                                       localRotation=[[0, 0, 0, 0], [0, 90, 0, 1]], scale=[2, 2, 2]))])
        use, mid, axes = self.follow([1, 2, 3, 4, 9], **custom)
        np.testing.assert_allclose(mid[0], [1, 0, 0], atol=1e-9)
        turn = math.sqrt(2)
        np.testing.assert_allclose(mid[1:], [[2, 0, 0], [turn, 0, 4-turn], [0, 0, 6], [0, 0, 6]], atol=1e-9)
        # A quarter turn about the vertical axis points the depth of 6 to the right.
        np.testing.assert_allclose(axes[3], [[0, 0, 6], [0, 4, 0], [-2, 0, 0]], atol=1e-9)

    def test_a_track_below_another_belongs_to_it(self):
        import numpy as np
        links = [dict(b=0, t="AssignTrackParent", d=dict(childrenTracks=["a", "b"], parentTrack="line")),
                 dict(b=0, t="AssignTrackParent", d=dict(childrenTracks="line", parentTrack="stage")),
                 dict(b=0, t="AssignTrackParent", d=dict(childrenTracks=["x"], parentTrack="y")),
                 dict(b=0, t="AssignTrackParent", d=dict(childrenTracks=["y"], parentTrack="x"))]
        _, chart, _, _, _ = self.project(environment=[dict(geometry=CUBE, track=t) for t in "abc"], customEvents=links)
        from stage_cues import Clock
        rows, scene = self.shapes.pictured(chart, Clock(120, []), dict(njs=14, halfSeconds=1), 120, 0, np.array([1., 2.]))
        self.assertEqual([[scene.shapes[int(i)].source["track"] for i in rows[rows[:, 0] == k][:, 18]] for k in (0, 1)], [list("abc")]*2)
        self.assertEqual([scene.below(t, "line") for t in ("a", ["c", "b"], "c", "line", "stage", None)], [True, True, False, True, False, False])
        self.assertTrue(scene.below("a", "stage"))
        self.assertFalse(scene.below("x", "line"))   # Two that carry each other end the search.

    def test_events_follow_the_mod(self):
        import numpy as np
        def event(b, **d):
            return dict(b=b, t="AnimateTrack", d=dict(track="shape", **d))
        def heights(t, *events, **more):
            _, mid, _ = self.follow(t, environment=[dict(geometry=CUBE, track="shape", position=[0, 7, 0])],
                                    customEvents=list(events), **more)
            return mid[:, 1]
        rise = [[0, 0, 0, 0], [0, 8, 0, 1]]
        # The spawn value holds until the first event. The last value holds afterwards.
        np.testing.assert_allclose(heights([0, 1, 2, 3, 9], event(2, duration=4, position=rise)), [7, 0, 4, 8, 8])
        # A later event takes over at once, even while the earlier one is running.
        np.testing.assert_allclose(heights([1.5, 2, 9], event(2, duration=8, position=rise), event(4, position=[0, 1, 0])),
                                   [1, 1, 1])
        np.testing.assert_allclose(heights([1.5, 2.5, 3.5], event(2, duration=2, repeat=1, position="up"),
                                           pointDefinitions=dict(up=rise)), [4, 4, 8])
        # Easing of the whole event, then of one key.
        np.testing.assert_allclose(heights([2], event(2, duration=4, easing="easeInQuad", position=rise)), [2])
        np.testing.assert_allclose(heights([2], event(2, duration=4, position=[rise[0], [*rise[1], "easeInQuad"]])), [2])
        # The tempo at the start of an event sets its whole length: 4 beats at 120 stay 2 s.
        np.testing.assert_allclose(heights([1, 2, 3], event(2, duration=4, position=rise), bpm=[(4, 60)]), [0, 4, 8])

    def test_rotation_takes_the_short_way(self):
        import numpy as np
        _, _, axes = self.follow([1.5], environment=[dict(geometry=CUBE, track="shape")], customEvents=[
            dict(b=2, t="AnimateTrack", d=dict(track="shape", duration=2, rotation=[[0, 0, 350, 0], [0, 0, 10, 1]]))])
        np.testing.assert_allclose(axes[0], np.eye(3)/2, atol=1e-9)

    def test_outline_of_a_long_diagonal_line(self):
        import numpy as np
        # Its upright frame covers the note, the line itself passes beside or across it.
        def line(x):
            return dict(geometry=CUBE, track="line", position=[x, 1.4, 6], rotation=[0, 0, 45], scale=[.05, 1.6, .05])
        beside = self.judge(environment=[line(.4)], motion=True)
        self.assertGreater(beside["frames"]["note"], 0)
        self.assertEqual((beside["findings"], beside["needsReview"]), ([], False))
        self.assertIn("noteOcclusion", self.kinds(self.judge(environment=[line(-.3)]))["line"])
        # The separating-line test against dense sampling of random boxes.
        g = np.random.default_rng(5)
        n = 80
        middle = g.uniform([-3, -2, .5], [3, 4, 12], (n, 3))
        axes = self.shapes.matrix(self.shapes.euler(g.uniform(-180, 180, (n, 3))))*g.uniform(.02, 2.5, (n, 1, 3))
        low = g.uniform(-25, 15, (n, 2))
        target, eye, far = np.concatenate([low, low+g.uniform(2, 9, (n, 2))], axis=1), (0, 1.5), g.uniform(2, 14, n)
        found = self.sight.reaches(middle, axes, eye, target, far)
        grid = np.stack(np.meshgrid(*[np.linspace(-1, 1, 41)]*3), -1).reshape(-1, 3)
        for i in range(n):
            p = middle[i]+grid@axes[i].T-[0, 1.5, 0]
            p = p[(p[:, 2] > .05) & (p[:, 2] <= far[i])]
            a = np.degrees(np.arctan(p[:, :2]/p[:, 2:]))
            if ((a > target[i, :2]) & (a < target[i, 2:])).all(axis=1).any():
                self.assertTrue(found[i], i)
        self.assertTrue(5 < found.sum() < n-5)

    def test_floor_that_runs_past_the_player(self):
        floor = dict(geometry=CUBE, track="floor", position=[0, -1, 30], scale=[40, .1, 100])
        result = self.judge(environment=[floor])
        self.assertEqual((result["judged"], result["findings"]), ("all", []))
        self.assertGreater(result["frames"]["hudBehind"] + result["frames"]["noteBehind"], 0)

    def test_moving_edge_between_two_frames(self):
        sweep = dict(b=7, t="AnimateTrack", d=dict(track="bar", duration=.1, position=[[-9, 1.4, 4, 0], [9, 1.4, 4, 1]]))
        bar = dict(geometry=CUBE, track="bar", position=[-9, 1.4, 4], scale=[.02, 1, .02])
        distant = dict(b=5.2, t="AnimateTrack", d=dict(track="a.sky", duration=.4, position=[[-20, 1, 40, 0], [20, 1, 40, 1]]))
        sky = dict(geometry=CUBE, track="a.sky", position=[-20, 1, 40], scale=[1, 3, 1])
        result = self.judge(span=(2.5, 4), environment=[sky, bar], customEvents=[distant, sweep], motion=True)
        # One row per edge, not one per eye. What happens before the jump comes last.
        self.assertEqual([(r["track"], r["preJump"]) for r in result["edgePasses"]],
                         [("bar", False)]*2 + [("a.sky", True)]*2)
        self.assertEqual({r["edge"] for r in result["edgePasses"][:2]}, {"left", "right"})
        self.assertAlmostEqual(result["edgePasses"][0]["start"], 3.525, delta=.02)
        self.assertTrue(result["needsReview"])

    def test_the_rest_is_read_when_a_part_is_not(self):
        shape = dict(geometry=CUBE, track="near", position=[-.3, 1.4, 5], scale=[.4, .4, .1])
        prefab = dict(b=4, t="InstantiatePrefab", d=dict(asset="a.prefab", id="glow"))
        lost = dict(geometry=CUBE, track="lost", position=[0, 9, 40])
        events = [prefab, dict(b=0, t="AnimateTrack", d=dict(track="lost", position=["baseHeadPosition", 0]))]
        result = self.judge(environment=[shape, lost], customEvents=events)
        self.assertEqual(result["judged"], "part")
        self.assertEqual({r["names"][0]: r["count"] for r in result["unread"]}, {"glow": 1, "lost": 1})
        self.assertEqual(next(r["seconds"] for r in result["unread"] if r["names"] == ["glow"]), [3, 4])
        self.assertIn("noteOcclusion", self.kinds(result)["near"])
        gone = [*events, dict(b=5, t="DestroyObject", d=dict(id="glow"))]
        self.assertEqual([r["names"] for r in self.judge(environment=[shape, lost], customEvents=gone)["unread"]], [["lost"]])
        with self.assertRaises(self.sight.NotJudged):
            self.judge(environment=[lost], customEvents=events)

    def test_sections_and_inputs(self):
        shape = dict(geometry=CUBE, track="near", position=[-.3, 1.4, 5], scale=[.4, .4, .1])
        hide = dict(b=0, t="AnimateTrack", d=dict(track="near", scale=[0, 0, 0]))
        empty = self.judge(environment=[shape], customEvents=[hide])
        self.assertEqual((empty["judged"], empty["visibleFrames"], empty["needsReview"]), ("all", 0, False))
        before, after, info, _, name = self.project()
        with self.assertRaisesRegex(ValueError, "same thing"):
            self.sight.measure(before, before, info, info, name, [3, 4])
        with self.assertRaisesRegex(ValueError, "prefix"):
            self.judge(environment=[shape], prefix="other")
        changed = copy.deepcopy(after)
        changed["colorNotes"][0]["x"] = 2
        with self.assertRaises(ValueError):
            self.sight.measure(before, changed, info, info, name, [3, 4])

    def test_bundled_exercise(self):
        info, chart = self.demo.source()
        layer = self.demo.layer()
        after = copy.deepcopy(info)
        after["_difficultyBeatmapSets"][0]["_difficultyBeatmaps"][0]["_customData"] = {"_requirements": layer.requirements()}
        result = self.sight.measure(chart, layer.merge(chart), info, after, self.demo.FILE, [0, 16], near=.65, motion=True)
        self.assertEqual((result["judged"], result["needsReview"], result["findings"], result["edgePasses"]),
                         ("all", False, [], []))

    def run_tool(self, code, tool, *args, **folders):
        """Write map folders, run a tool on them and compare its exit code."""
        with TemporaryDirectory() as work:
            for folder, files in folders.items():
                Path(work, folder).mkdir()
                for name, data in files.items():
                    Path(work, folder, name).write_text(json.dumps(data), encoding="utf-8")
            done = subprocess.run([sys.executable, "-B", "-X", "utf8", self.scripts / tool, *args], cwd=work, text=True,
                                  encoding="utf-8", capture_output=True, timeout=60)
        self.assertEqual(done.returncode, code, done.stderr[-900:])
        self.assertNotIn("Traceback", done.stderr)
        return done

    def test_command_line(self):
        def run(code, *more, **custom):
            before, after, info, _, name = self.project(**custom)
            return self.run_tool(code, "stage_sight.py", f"before/{name}", f"after/{name}", "--span", "3", "4", "--near", ".65",
                                 "--strict", *more, before={"Info.dat": info, name: before}, after={"Info.dat": info, name: after})
        clear = dict(geometry=CUBE, track="far", position=[0, 1, 90])
        prefab = dict(b=4, t="InstantiatePrefab", d=dict(asset="a.prefab", id="glow"))
        self.assertEqual(run(0, environment=[clear]).stderr, "")
        part = run(0, environment=[clear], customEvents=[prefab])
        self.assertIn("Vivify", part.stderr)
        self.assertIn("stage_backdrop.py", part.stderr)   # The one that can look inside a bundle.
        self.assertEqual(json.loads(part.stdout)["judged"], "part")
        self.assertEqual(run(3, customEvents=[prefab]).stdout, "")
        near = [dict(geometry=CUBE, track=f"near{i}", position=[-.3, 1.4, 5], scale=[.4, .4, .1]) for i in range(20)]
        self.assertEqual(run(1, environment=near[:1]).stderr, "")
        # A long list is cut, and says so.
        short, full = run(1, environment=near), run(1, "--all", environment=near)
        cut, rows = json.loads(short.stdout), json.loads(full.stdout)
        self.assertEqual((len(cut["findings"]), cut["notShown"], len(rows["findings"])), (15, {"findings": 5}, 20))
        self.assertIn("--all", short.stderr)
        self.assertEqual((full.stderr, "notShown" in rows), ("", False))
        passes = dict(edgePasses=[dict(track=t, start=i) for i, t in enumerate("aababbbbcaaaaaaaa")], findings=[])
        self.assertEqual(self.sight.brief(passes)["edgePasses"], [passes["edgePasses"][i] for i in (0, 2, 8)])
        self.assertEqual(self.sight.brief(passes)["notShown"], {"edgePasses": 14})

    def test_one_unreadable_difficulty_does_not_stop_the_others(self):
        prefab = [dict(b=4, t="InstantiatePrefab", d=dict(asset="a.prefab", id="glow"))]
        before, shapes, info, _, name = self.project(environment=[
            dict(geometry=CUBE, track="near", position=[-.3, 1.4, 5], scale=[.4, .4, .1])])
        bundle = self.project(customEvents=prefab)[1]
        first = info["_difficultyBeatmapSets"][0]["_difficultyBeatmaps"]
        first.insert(0, dict(first[0], _difficulty="Hard", _difficultyRank=5, _beatmapFilename="Hard.dat"))
        def run(code, hard, expert):
            return self.run_tool(code, "stage_variants.py", "after", "--before", "before", "--span", "3", "4", "--strict",
                                 before={"Info.dat": info, "Hard.dat": before, name: before},
                                 after={"Info.dat": info, "Hard.dat": hard, name: expert})
        mixed = run(1, bundle, shapes)
        judged = {r["chart"]: r["review"]["judged"] for r in json.loads(mixed.stdout)["maps"][0]["charts"]}
        self.assertEqual(judged, {"Hard.dat": "none", name: "all"})
        self.assertIn("Hard.dat (none)", mixed.stderr)
        self.assertEqual(run(1, shapes, shapes).stderr, "")
        many = copy.deepcopy(shapes)
        many["customData"]["environment"] = [dict(shapes["customData"]["environment"][0], track=f"near{i}") for i in range(8)]
        long = run(1, shapes, many)
        reviews = [r["review"] for r in json.loads(long.stdout)["maps"][0]["charts"]]
        self.assertEqual([(len(r["findings"]), r.get("notShown")) for r in reviews], [(1, None), (5, {"findings": 3})])
        self.assertIn("--all", long.stderr)
        run(3, bundle, bundle)


class English(Shapes, unittest.TestCase):
    lang = "en"


class Korean(Shapes, unittest.TestCase):
    lang = "ko"


if __name__ == "__main__":
    unittest.main()
