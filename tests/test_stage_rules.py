"""Rules added after the finished maps were reviewed: lyric source, spinning rings, trial builds and tempo changes."""
import importlib
import importlib.util
import json
import os
import subprocess
import sys
import unittest
from zipfile import ZipFile

from example_review import enroll, judge, lyric_files, register
from test_request_scope import Fixture, build, digest, save

MADE_UP = ["Paper boats go down the river", "Lanterns answer from the bridge", "Count the windows one by one",
           "Morning keeps a second key"]


class Rules(Fixture):
    def tool(self, name, *args, code=0, **env):
        """Run it as on a Korean console, where only a reconfigured stream writes UTF-8."""
        keep = {k: v for k, v in os.environ.items() if k not in ("PYTHONUTF8", "PYTHONIOENCODING")}
        keep.update(PYTHONUTF8="0", PYTHONIOENCODING="cp949", LOCALAPPDATA=str(self.work), HOME=str(self.work),
                    USERPROFILE=str(self.work), **env)
        done = subprocess.run([sys.executable, "-B", self.scripts / name, *map(str, args)], capture_output=True,
                              env=keep, timeout=60)
        out, err = done.stdout.decode("utf-8"), done.stderr.decode("utf-8")  # Any other encoding fails here.
        self.assertEqual(done.returncode, code, out[-500:] + err[-900:])
        self.assertNotIn("Traceback", err)
        return out, err

    def module(self, name):
        return importlib.import_module("edition." + name)

    # Lyrics against the text they were taken from

    def sung(self, lines, source="site 12", text=None, rows=MADE_UP, **extra):
        """Check one song. The published text has a heading and a repeat count that nobody sings."""
        text = "\n".join(["[Verse 1]", *rows, "", "(x2)"]) if text is None else text
        record = dict({"from": source}, **extra) if source is not False else None
        lyric_files(self.root, "1.zip", b"music", lines, [(b, t, "track:glyph-0") for b, t in lines if t], source=record)
        (self.root / "lyrics/1.source.txt").write_text(text, encoding="utf-8")
        return self.sr.scene_review.lyric_check(self.root, "1.zip", "stage", True)[0]["source"]

    def lines(self, *missing):
        return [(8*i+8, t) for i, t in enumerate(MADE_UP) if i not in missing]

    def test_a_line_lost_from_both_lyric_files_is_found_in_the_source(self):
        found = self.sung(self.lines())
        self.assertEqual((found["rows"], found["different"], found["unread"], found["leftOut"]), (4, [], [], []))
        with self.assertRaises(ValueError) as error:
            self.sung(self.lines(1, 2))
        said = str(error.exception)
        self.assertIn("row 3-4 (after beat 8 and before beat 32)", said)
        for words in (said, json.dumps(found)):  # Numbers only. Lyrics never reach a message or a record.
            self.assertFalse([w for line in MADE_UP for w in line.split() if len(w) > 4 and w.casefold() in words.casefold()])

    def test_rows_that_are_not_sung_or_not_understood_are_named(self):
        self.assertEqual(self.sung(self.lines(3), leftOut=[[5, 5, "This edit ends earlier"]])["leftOut"][0][:2], [5, 5])
        unread = [(b, None if b == 24 else t) for b, t in self.lines()]
        self.assertEqual(self.sung(unread)["unread"], [4])
        changed = [(b, "Count the lanterns two" if b == 24 else t) for b, t in self.lines()]
        self.assertEqual(self.sung(changed)["different"], [4])
        for wrong in ([[5, 9, "Too far"]], [[0, 1, "Counted from zero"]], [[5, 5, ""]], [5, 5, "Not in a list"]):
            with self.subTest(leftOut=wrong), self.assertRaisesRegex(ValueError, "leftOut"):
                self.sung(self.lines(3), leftOut=wrong)

    def test_the_source_needs_a_place_and_plain_text(self):
        for case, message in ((dict(source=False), "where the words came from"), (dict(source=None), "where the words came from"),
                              (dict(source=""), "where the words came from"),
                              (dict(text=json.dumps(dict(plainLyrics=MADE_UP))), "not the JSON"),
                              (dict(text="[Verse 1]\n\n(x2)"), "no lyrics")):
            with self.subTest(case=case), self.assertRaisesRegex(ValueError, message):
                self.sung(self.lines(), **case)
        self.assertEqual(self.sung(self.lines(), None, searched="Two lyric sites"), dict(searched="Two lyric sites"))
        (self.root / "lyrics/1.source.txt").unlink()
        lyric_files(self.root, "1.zip", b"music", self.lines(), [(8, "Paper", "track:a")], source={"from": "site 12"})
        with self.assertRaisesRegex(ValueError, "Missing lyrics/1.source.txt"):
            self.sr.scene_review.lyric_check(self.root, "1.zip", "stage", True)

    def test_repeats_and_unspaced_scripts_are_compared(self):
        review = self.sr.scene_review
        chant = ["하나 둘 셋 넷", "창문을 열어 둬", "하나 둘 셋 넷"]
        self.assertEqual(self.sung([(8, "하나둘 셋넷"), (16, "창문을 열어둬"), (24, "하나 둘셋넷")], rows=chant)["different"], [])
        with self.assertRaisesRegex(ValueError, "row 4"):  # Only the second call is gone.
            self.sung([(8, chant[0]), (16, chant[1])], rows=chant)
        captions = "WEBVTT\nKind: captions\n\n1\n00:01.000 --> 00:02.000\n<c>Paper boats</c>\n\n2\n00:03.000 --> 00:04.000\nLanterns"
        self.assertEqual([n for n, _ in review.source_rows(captions)], [6, 10])
        self.assertEqual(review.source_rows("[00:12.30] Paper boats (x4)")[0][1], ["paper", "boats"])

    def test_only_stages_started_under_this_rule_need_a_source(self):
        rows = self.start()
        self.assertEqual({row["newStage"] for row in rows.values()}, {2})
        rows["1"].update(lyrics=dict(mode="stage", reason="One question", beat=8, wordsOnly="Letters alone",
                                     withReaction="Letters strike the bell"),
                         scenes=[dict(beat=8, sound="Voice", change="Frame opens", target="track:glyph-1", words="track:glyph-0")])
        lines = self.lines()
        lyric_files(self.root, "1.zip", b"music", lines, [(b, t, "track:glyph-0") for b, t in lines], source=None)
        lyric_files(self.root, "7.zip", b"music")
        save(self.review, rows)
        prog = self.module("mapping_progress")
        piece = self.work / "stage.dat"
        piece.write_text("{}", encoding="utf-8")
        work = register(prog.Progress(self.root, "1"), self.root, b"music")
        work.save("brief", "ready", "Song checked", [piece], agent="lead")
        finish = lambda: work.save("stage", "ready", "Merge", [piece], agent="lights", analyzed="Take A 0-90")
        with self.assertRaisesRegex(ValueError, "where the words came from"):
            finish()
        rows["1"]["newStage"] = True  # Began before the rule.
        save(self.review, rows)
        finish()

    # Solid spinning rings in front of a Vivify scene

    def ringed(self, rules, kept=None, environment="DefaultEnvironment"):
        def edit(info, entries, files):
            info["_environmentName"] = environment
            for name in [n for n in files if n.startswith("chart-")]:
                chart = json.loads(files[name])
                chart["customData"] = dict(environment=rules, customEvents=[
                    dict(b=2, t="InstantiatePrefab", d=dict(asset="assets/street.prefab", id="street"))])
                files[name] = json.dumps(chart).encode()
        path = self.work / "rings.zip"
        build(path, edit=edit)
        record = dict(kept="The street stands beyond the track") if kept is None else dict(kept="Nothing overlaps", rings=kept)
        with ZipFile(path) as z:
            return self.sr.check_environment(z, {n.casefold(): n for n in z.namelist()}, json.loads(z.read("Info.dat")),
                                             dict(environment=record))

    def test_solid_rings_need_a_rule_or_a_reason(self):
        with self.assertRaisesRegex(ValueError, "solid spinning rings.*BigTrackLaneRings, 15.*SmallTrackLaneRings, 30") as error:
            self.ringed([])
        self.assertIn("--group rings", str(error.exception))
        self.assertIn("BigTrackLaneRings", self.ringed([], "The rings are the tunnel of the video"))
        rules = json.loads(self.tool("stage_environment.py", "--environment", "DefaultEnvironment", "--group", "rings")[0])["selectors"]
        self.assertNotIn("BigTrackLaneRings", self.ringed(rules))
        manager = [dict(id=r"\]BigTrackLaneRings$", lookupMethod="Regex", active=False),
                   dict(id=r"\]SmallTrackLaneRings$", lookupMethod="Regex", active=False)]
        with self.assertRaisesRegex(ValueError, "only the manager"):  # The spawned rings are not its children.
            self.ringed(manager)
        moved = self.ringed([dict(r, active=True, position=[0, -40, 0]) for r in rules])
        self.assertIn("BigTrackLaneRings", moved)
        self.ringed([], environment="OriginsEnvironment")  # Lit rings without a solid body do not hide a scene.

    def test_rings_and_single_lights_can_be_switched_off_by_name(self):
        listed = json.loads(self.tool("stage_environment.py", "--environment", "BigMirrorEnvironment", "--list")[0])
        self.assertEqual(listed["rings"]["BigTrackLaneRings"], dict(count=15, opaque=True, lights=60))
        light, = json.loads(self.tool("stage_environment.py", "--environment", "BigMirrorEnvironment", "--group", "FrontLights")[0])["selectors"]
        self.assertEqual((light["active"], "FrontLights" in light["id"]), (False, True))
        for name in ("PlayersPlace", "CoreLighting", "Ring", "Nothing"):
            self.assertIn(name, self.tool("stage_environment.py", "--environment", "BigMirrorEnvironment", "--group", name, code=2)[1])
        state = self.module("stage_environment").ring_state
        self.assertEqual(state(dict(customData=dict(environment=[dict(id="BigTrackLaneRing(Clone)", lookupMethod="Contains",
                                                                      active=False)])), "BigMirrorEnvironment"),
                         {"BigTrackLaneRings": "off"})
        self.assertEqual(state({}, "BigMirrorEnvironment"), {"BigTrackLaneRings": "on"})

    def test_data_read_from_the_game_before_the_rings_still_counts(self):
        env = self.module("stage_environment")
        env.CACHE = self.work
        for form, known in ((2, False), (3, True), (4, True), (5, False)):
            save(self.work / "SyntheticEnvironment.json", dict(format=form, environment="SyntheticEnvironment"))
            self.assertEqual(env.scene("SyntheticEnvironment") is not None, known, form)

    # A trial build before every role is ready

    def test_a_trial_build_is_inspected_while_the_stage_still_works(self):
        rows = self.start()
        for key in ("1", "7"):
            build(self.root / f"{key}.zip")
            enroll(self, self.module("mapping_progress"), key, self.root / f"{key}.zip", rows[key])
        trial = self.work / "trial"
        trial.mkdir()
        (self.root / "1.zip").rename(trial / "1.zip")
        early = self.cli("--inspect", "1", "--packages", trial)
        self.assertEqual(set(early["waiting"]), {"brief", "chart", "stage"})
        self.assertNotIn("review", early)
        self.assertEqual(len(early["variants"]), 3)
        self.assertEqual(len(self.cli("--inspect", "1", "--packages", trial, "--brief")["charts"]), 3)
        self.cli("--inspect", "1", "--packages", self.root, ok=False)
        self.assertIn("--packages", self.cli("--final", "--packages", trial, ok=False))
        (trial / "1.zip").rename(self.root / "1.zip")
        judge(self)
        done = self.cli("--inspect", "1")
        self.assertNotIn("waiting", done)
        self.assertIn("review", done)

    def test_a_trial_does_not_need_the_estimate_of_the_merged_file(self):
        self.intent["requirements"] = {"Expert++": {"stars": [7, 9]}}
        rows = self.start()
        for key in ("1", "7"):
            build(self.root / f"{key}.zip")
            enroll(self, self.module("mapping_progress"), key, self.root / f"{key}.zip", rows[key])
        waiting = self.cli("--inspect", "1")["waiting"]
        self.assertIn("Expert++", waiting["ratings"])
        self.assertNotIn("sha256", waiting["ratings"])  # Nothing for the stage worker to fill in.
        with self.assertRaisesRegex(ValueError, "Expert\\+\\+: missing or stale estimate.*sha256="):
            judge(self)  # Every role is ready now, so the lead has to record it.
        trial = self.work / "trial"  # The stage worker still checks a trial after both roles were saved.
        trial.mkdir()
        (self.root / "1.zip").rename(trial / "1.zip")
        late = self.cli("--inspect", "1", "--packages", trial)
        self.assertEqual((set(late["waiting"]), "review" in late), ({"ratings"}, True))
        self.assertIn("Expert++", late["waiting"]["ratings"])
        (trial / "1.zip").rename(self.root / "1.zip")
        self.assertIn("missing or stale estimate", self.cli("--inspect", "1", ok=False))
        self.assertIn("missing or stale estimate", self.cli("--final", ok=False))

    def test_a_scene_on_the_wrong_target_says_what_counts(self):
        review = self.sr.scene_review
        def edit(info, entries, files):
            chart = json.loads(files["chart-0.dat"])
            chart["customData"] = dict(customEvents=[dict(b=2, t="InstantiatePrefab", d=dict(asset="assets/a.prefab", id="a"))])
            files["chart-0.dat"] = json.dumps(chart).encode()
        build(self.work / "one.zip", ("Expert+",), edit=edit)
        with ZipFile(self.work / "one.zip") as z:
            info, files = json.loads(z.read("Info.dat")), {n.casefold(): n for n in z.namelist()}
            check = next(f for f in vars(review).values() if callable(f) and "missing scene evidence" in str(
                getattr(getattr(f, "__code__", None), "co_consts", ())))
            row = lambda target: dict(scenes=[dict(beat=6, target=target)])
            for target, hint in (("assets/a.prefab", "A prefab counts only on the beat that creates it"),
                                 ("track:frame", "Name a target that an event moves on this beat")):
                with self.subTest(target=target), self.assertRaisesRegex(ValueError, hint):
                    check(z, files, info, row(target))

    # Tempo changes

    def test_a_running_event_keeps_the_tempo_of_its_start(self):
        cues = self.module("stage_cues")
        clock = cues.Clock(120, [dict(b=24, m=90), dict(b=48, m=180)])
        rate = lambda beat: 2 if beat < 24 else 1.5 if beat < 48 else 3  # Beats per second, written out separately.
        for start, end in ((11, 16), (4, 8), (12.5, 20), (11.9, 29), (28.5, 30)):
            beat, length = clock.span(start, end)
            self.assertAlmostEqual(clock.second(beat)+length/rate(beat), end, 6)
            self.assertAlmostEqual(clock.second(beat), start, 6)
            self.assertAlmostEqual(clock.reach(beat, length), clock.beat(end), 6)
            middle = (start+end)/2
            (_, zero), (_, half), (_, one) = clock.keys(start, end, [(start, 0), (middle, 1), (end, 0)])
            self.assertEqual((zero, one), (0, 1))
            self.assertAlmostEqual(clock.second(beat)+half*length/rate(beat), middle, 6)
        self.assertEqual(clock.span(12, 14)[0], 24.01)  # On the change itself either tempo might count.
        steady = cues.Clock(120, [dict(b=0, m=120), dict(b=16, m=120)])
        self.assertEqual((steady.span(7, 10), steady.turns), ((14, 6), []))

    def test_a_layer_across_a_tempo_change_passes_its_audit(self):
        sys.path.insert(0, str(self.scripts))
        self.addCleanup(sys.path.remove, str(self.scripts))
        for name in ("stage_audit", "stage_cues"):
            sys.modules.pop(name, None)
        audit, cues = importlib.import_module("stage_audit"), importlib.import_module("stage_cues")
        changes = [dict(b=24, m=90)]
        stage = cues.Stage("lantern", cues.Clock(120, changes))
        stage.shape("frame", (0, 3, 14), (1, 1, .1), (1, .5, .2), [(11, 0), (11.4, 1), (15.5, 1), (16, 0)])
        stage.ribbon("wall", (2, 1, 14), (.2, 2, .2), (1, .5, .2), [(11.5, 0), (12, 1), (14, 1), (14.5, 0)])
        before = dict(version="3.3.0", bpmEvents=changes, colorNotes=[dict(b=4, x=1, y=0, c=0, d=1)])
        after = stage.merge(before)
        def info(**custom):
            return dict(_beatsPerMinute=120, _environmentName="DefaultEnvironment", _difficultyBeatmapSets=[dict(
                _beatmapCharacteristicName="Standard", _difficultyBeatmaps=[dict(
                    _difficulty="Expert", _beatmapFilename="Expert.dat", _noteJumpMovementSpeed=16, **custom)])])
        result = audit.audit(before, after, info(), info(_customData=dict(_requirements=stage.requirements())), "Expert.dat", end=16)
        self.assertEqual((result["lastSec"], result["fakes"]), (16, 1))
        wall, = after["customData"]["fakeObstacles"]  # The game moves walls by map beats, whatever the tempo.
        self.assertAlmostEqual(stage.clock.second(wall["b"]+wall["d"]), 14.5, 6)

    def test_only_opacity_is_held_between_zero_and_one(self):
        source = (self.scripts / "stage_audit.py").read_text(encoding="utf-8")
        self.assertIn('p["id"]=="_Presence"', source)
        sys.path.insert(0, str(self.scripts))
        self.addCleanup(sys.path.remove, str(self.scripts))
        sys.modules.pop("stage_audit", None)
        points = importlib.import_module("stage_audit").points
        points([[0, 0], [83.5, .5], [0, 1]], 1, True, False)
        with self.assertRaisesRegex(ValueError, "Opacity"):
            points([[0, 0], [83.5, .5], [0, 1]], 1, True, True)

    # Lyric times and messages

    def test_lrc_hundredths_are_not_hours(self):
        if not all(importlib.util.find_spec(name) for name in ("numpy", "scipy")):
            self.skipTest("The lyric time reader needs NumPy and SciPy")
        path = self.work / "a.lrc"
        path.write_text("[00:10:50] Paper boats\n[00:12.25][01:23:45] Lanterns\n[1:02:03.5] Late bell", encoding="utf-8")
        code = ("import json, pathlib, sys; sys.path.insert(0, sys.argv[1]); import lyric_sync; "
                "print(json.dumps([round(t, 2) for t, _, _ in lyric_sync.timed(pathlib.Path(sys.argv[2]))]))")
        done = subprocess.run([sys.executable, "-B", "-c", code, self.scripts, path], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout), [10.5, 12.25, 83.45, 3723.5])

    def test_error_messages_are_utf8_on_a_korean_console(self):
        _, said = self.tool("stage_environment.py", "--environment", "SyntheticEnvironment", "--group", "floor", code=2)
        self.assertIn("SyntheticEnvironment", said)
        self.assertEqual("구조를 모름" in said, self.lang == "ko")
        for path in sorted(self.scripts.glob("*.py")):
            text = path.read_text(encoding="utf-8")
            if "reconfigure" in text:
                self.assertIn("sys.stderr", text, path.name)


class English(Rules, unittest.TestCase):
    lang = "en"


class Korean(Rules, unittest.TestCase):
    lang = "ko"


if __name__ == "__main__":
    unittest.main()
