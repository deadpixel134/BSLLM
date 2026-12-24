"""Adversarial omissions in real temporary packages. These use the same CLI checks as delivery."""
import contextlib
from copy import deepcopy
import importlib
import importlib.util
import io
import json
import subprocess
import sys
from unittest import TestCase, skipUnless
from unittest.mock import patch
from zipfile import ZipFile

from example_review import enroll, judge, lyric_files
from test_request_scope import Fixture, build, save


class Proof(Fixture):
    def setUp(self):
        super().setUp()
        self.intent["delivery"] = "install"
        self.progress = importlib.import_module("edition.mapping_progress").Progress
        self.rows = self.start()
        for k in ("1", "7"):
            build(self.root / (k+".zip"), edit=lambda info, *_: info.update(_beatsPerMinute=120))
        self.place = self.root / "review" / "1"
        self.path = self.place / "review.json"

    def data(self):
        return json.loads(self.path.read_text(encoding="utf-8"))

    def test_no_implicit_completion_via_zip_or_install(self):
        self.assertIn("Missing lyrics/1.sung.json", self.cli("--final", ok=False))
        for key in ("1", "7"):
            lyric_files(self.root, key + ".zip", b"music")
        self.assertIn("mapping_progress.py --recording", self.cli("--final", ok=False))
        flow = importlib.import_module("edition.mapping_progress")
        for key in ("1", "7"):
            enroll(self, flow, key, self.root / f"{key}.zip", self.rows[key])
        self.assertIn("recheck brief", self.cli("--final", ok=False))
        with self.assertRaises(ValueError):
            self.sr.for_install(self.root / "1.zip", True)
        judge(self)
        self.cli("--final")
        self.path.unlink()
        self.assertIn("review.json", self.cli("--final", ok=False))
        with self.assertRaises(ValueError):
            self.sr.for_install(self.root / "1.zip", True)

    def test_reject_blank_approvals_and_substitute_records(self):
        judge(self)
        actual = self.data()
        draft = self.cli("--inspect", "1")["review"]
        self.assertEqual(draft["decision"], "revise")
        self.assertEqual(actual, self.data())
        save(self.path, draft)
        self.cli("--final", ok=False)
        for field in ("method", "decision", "stage", "previews", "basis", "play", "sha256"):
            save(self.path, {k: v for k, v in actual.items() if k != field})
            self.cli("--final", ok=False)
        for field in ("fit", "readability", "observed"):
            doc = deepcopy(actual)
            doc["stage"][field] = "확인 완료"
            save(self.path, doc)
            self.cli("--final", ok=False)
        doc = deepcopy(actual)
        doc["stage"]["comparison"]["judgment"] = "Looks good"
        save(self.path, doc)
        self.cli("--final", ok=False)
        doc = deepcopy(actual)
        doc["stage"]["observed"] = self.rows["1"]["scenes"][0]["change"]
        save(self.path, doc)
        self.cli("--final", ok=False)
        doc = deepcopy(actual)
        doc["play"]["chart-2.dat"]["beat"] = 999
        save(self.path, doc)
        self.cli("--final", ok=False)

    def test_incomplete_visual_proof_must_be_fixed_before_review(self):
        judge(self)
        files = {
            "cut.jpg": b"\xff\xd8\xff",
            "cut.png": b"\x89PNG\r\n\x1a\nIHDR",
            "cut.webp": b"RIFF\x14\x00\x00\x00WEBP",
            "bad.svg": b"<svg><rect width='10'/>",
            "only-defs.svg": b"<svg><defs><rect width='10' height='2'/></defs></svg>",
            "poster.svg": b"<html><svg><path/></svg></html>",
            "end.mov": b"end"
        }
        for name, content in files.items():
            with self.subTest(name=name):
                p = self.place / name
                p.write_bytes(content)
                self.assertIn(name, self.cli("--inspect", "1", ok=False))
                self.assertIn(name, self.cli("--final", ok=False))
                p.unlink()
        self.cli("--final")

    def test_svg_namespaces_past_four_kilobytes(self):
        judge(self)
        sample = self.place / "timeline.SVG"
        sample.write_text('<s:svg xmlns:s="http://www.w3.org/2000/svg"><desc>' +
                          "x"*5000 + '</desc><s:g><s:ellipse rx="5" ry="4"/></s:g></s:svg>', encoding="utf-8")
        self.assertIn(sample.name, self.cli("--inspect", "1")["review"]["previews"])
        self.assertIn("changed previews", self.cli("--final", ok=False))

    def test_silent_video_needs_a_frame_beyond_the_container(self):
        from unittest.mock import patch
        media = self.sr.stage_media
        check = self.sr.quality_review.visual
        for name, sig in (("video.mp4", b"\x00\x00\x00\x10ftyp"), ("two.webm", b"\x1aE\xdf\xa3")):
            p = self.work / name
            p.write_bytes(sig)
            with patch.object(media, "binary", return_value="ffmpeg"), \
                    patch.object(media, "run", return_value="# stream metadata\n") as run:
                self.assertFalse(check(p))
                command = run.call_args.args[0]
                self.assertIn("0:V:0", command)
                self.assertIn("file,pipe", command)
                run.return_value += "0, 0, 0, 1, 960, 0xb08a1023\n"
                self.assertTrue(check(p))
                run.side_effect = ValueError("no video")
                self.assertFalse(check(p))

    def test_unavailable_preview_reader_explains_recovery(self):
        from unittest.mock import patch
        path = self.work / "local.mov"
        path.write_bytes(b"\0\0\0\x10ftyp")
        with patch.object(self.sr.stage_media, "binary", return_value=None):
            with self.assertRaisesRegex(ValueError, "FFmpeg.*local.mov.*SVG"):
                self.sr.quality_review.visual(path)

    def test_mutations_stale_only_affected_steps(self):
        judge(self)
        p = self.progress(self.root, "1")
        p.save("package", "ready", "Check user access")
        self.assertEqual(self.progress(self.root, "1").status()["package"]["state"], "ready")
        image = self.place / "test.svg"
        before = image.read_bytes()
        image.write_bytes(before + b"\n")
        self.assertIn("changed previews", self.cli("--final", ok=False))
        states = self.progress(self.root, "1").status()
        self.assertEqual([states[k]["state"] for k in ("chart", "stage", "package")], ["ready", "ready", "stale"])
        image.write_bytes(before)
        self.cli("--final")
        build(self.root / "1.zip", notes=51)
        self.assertIn("merged chart-0.dat differs", self.cli("--final", ok=False))

    def test_unreviewed_zip_and_changed_stage_content(self):
        judge(self)
        from zipfile import ZipFile
        with ZipFile(self.root / "1.zip", "a") as z:
            z.writestr("notes.txt", b"new unreviewed file")
        self.assertIn("changed sha256", self.cli("--final", ok=False))

        def new_light(info, entries, files):
            chart = json.loads(files["chart-2.dat"])
            chart["basicBeatmapEvents"].append(dict(b=4, et=4, i=1))
            files["chart-2.dat"] = json.dumps(chart).encode()

        build(self.root / "1.zip", edit=new_light)
        self.assertIn("stage: merged chart-2.dat", self.cli("--final", ok=False))

    def test_no_shadow_worker_or_single_role_bypass(self):
        judge(self)
        p = self.progress(self.root, "1")
        with self.assertRaisesRegex(ValueError, "different workers"):
            p.save("stage", "ready", "Revise", [self.root / "mock/1/stage/chart-0.dat"], agent="chart-1", reopen=True)
        # A checkpoint edited by hand is still caught in the final check.
        path = p.root / "stage.json"
        saved = json.loads(path.read_text(encoding="utf-8"))
        save(path, {**saved, "agent": "chart-1"})
        self.assertIn("distinct", self.cli("--final", ok=False))
        save(path, saved)
        with self.assertRaises(ValueError):
            p.save("brief", "ready", "Try to drop charting", [self.root / "brief-1.txt"],
                   roles=["stage"], reopen=True)

    def test_same_rationale_or_evidence_across_songs(self):
        judge(self)
        old = deepcopy(self.rows)
        self.rows["1"]["development"] = self.rows["7"]["development"]
        save(self.review, self.rows)
        self.assertIn("same cue rationale", self.cli(ok=False))
        save(self.review, old)
        doc = self.data()
        other = json.loads((self.root / "review/7/review.json").read_text(encoding="utf-8"))
        doc["stage"] = other["stage"]
        save(self.path, doc)
        self.assertIn("same viewing notes", self.cli("--final", ok=False))

    def test_vocals_without_a_phrase_or_alternative(self):
        cue = self.rows["1"]["lyrics"]
        cue.update(mode="omit", reason="The spoken line runs through the drum answer")
        save(self.review, self.rows)
        self.assertIn("omitLyrics", self.cli(ok=False))
        cue.update(mode="stage")
        self.rows["1"]["scenes"][0]["words"] = "track:glyph-0"
        save(self.review, self.rows)
        self.assertIn("wordsOnly", self.cli(ok=False))
        cue.update(beat=0, wordsOnly="First word stamped on a bell", withReaction="First word stamped on a bell")
        save(self.review, self.rows)
        self.assertIn("wordsOnly", self.cli(ok=False))
        cue.update(withReaction="Bell also rings on the vowel")
        save(self.review, self.rows)
        self.cli()
        cue.update(beat=999)
        save(self.review, self.rows)
        self.assertIn("lyrics.beat is 999", self.cli(ok=False))

    def test_recurring_prop_and_orphan_tracks(self):
        events = [dict(b=i*4, t="InstantiatePrefab", d=dict(asset="assets/lens.prefab")) for i in range(5)]
        events += [dict(b=1, t="AssignTrackParent", d=dict(parentTrack="ghost", childrenTracks=["orphan"])),
                   dict(b=2, t="AnimateTrack", d=dict(track="ghost", duration=1))]
        spans, motifs = self.sr.scene_review.timeline(dict(customData=dict(customEvents=events)))
        self.assertNotIn("track:ghost", spans)
        self.assertEqual(motifs[0]["returns"], 5)

    def test_same_cell_and_chart_timings_are_reported(self):
        judge(self)
        result = self.cli("--inspect", "1")["movement"]
        self.assertEqual(result["comparisons"][0]["attackCoverage"], [1., 1.])
        self.assertFalse(result["comparisons"][0]["sameCuts"])
        details, _, _ = self.sr.pattern_review.movements(
            dict(version="3.3.0", colorNotes=[dict(b=i*.5, x=0, y=1, c=0) for i in range(20)]),
            dict(_beatsPerMinute=150), None, "A")
        self.assertEqual(details["longest"]["notes"], 20)
        self.assertEqual(details["rapidSameCellFraction"], .95)
        brief = self.cli("--inspect", "1", "--brief")["comparisons"]
        self.assertEqual(brief, result["comparisons"])
        self.assertEqual(brief[0]["sameHands"], [1., 1.])
        self.assertEqual(len(brief[0]["longestSame"]), 1)

    def test_the_overlap_of_two_difficulties_names_its_place(self):
        flow = importlib.import_module("edition.flow_review")
        package, folder = self.work / "map.zip", self.work / "map"

        def edit(info, rows, files):
            """The second chart swaps hands from beat 5 to 10 and writes its beats with a tiny error. The third is a v2 file."""
            data = json.loads(files["chart-1.dat"])
            for n in data["colorNotes"]:
                n.update(b=n["b"]+1e-6, c=n["c"] ^ (5 <= n["b"] < 10))
            old = [dict(_time=n["b"], _type=n["c"], _lineIndex=0, _lineLayer=1, _cutDirection=0)
                   for n in json.loads(files["chart-2.dat"])["colorNotes"] if n["b"] < 6]
            files["chart-1.dat"] = json.dumps(data).encode()
            files["chart-2.dat"] = json.dumps(dict(_version="2.6.0", _notes=old)).encode()

        build(package, edit=edit)
        with ZipFile(package) as z:
            z.extractall(folder)
        first, second = found = flow.other_charts(folder / "chart-0.dat")
        self.assertEqual(found, flow.other_charts(package, "chart-0.dat"))
        self.assertEqual([(r["file"], r["label"]) for r in found], [("chart-1.dat", "Expert++"), ("chart-2.dat", "Tech")])
        self.assertEqual(first["sameHands"], .6)
        self.assertEqual(first["longestSame"], [dict(firstBeat=0, lastBeat=4.75, attacks=20),
                                                dict(firstBeat=10, lastBeat=12.25, attacks=10)])
        self.assertEqual(second["sameHands"], .48)   # 24 of these 50 hits. The other chart repeats all of its own.
        self.assertEqual(self.sr.pattern_review.repeated([(0, 0), (1, 1)], [(0, 0)])["sameHands"], [.5, 1.])
        phrase, _ = flow.other_charts(folder / "chart-0.dat", start=5, end=10)
        self.assertEqual((phrase["sameHands"], phrase["longestSame"]), (0, []))
        out = io.StringIO()
        with patch.object(sys, "argv", ["flow_review.py", str(folder / "chart-0.dat"), "--examples", "1"]), \
                contextlib.redirect_stdout(out):
            flow.main()
        shown = json.loads(out.getvalue())["otherCharts"]
        self.assertEqual([len(r["longestSame"]) for r in shown["charts"]], [1, 1])
        self.assertIn("sameHands", shown["scope"])
        (folder / "draft.dat").write_bytes((folder / "chart-0.dat").read_bytes())
        self.assertEqual(flow.other_charts(folder / "draft.dat"), [])
        (folder / "Info.dat").unlink()
        self.assertEqual(flow.other_charts(folder / "chart-0.dat"), [])

    def test_heights_show_a_flat_chart_a_jumpy_one_and_the_passage(self):
        flow = importlib.import_module("edition.flow_review")
        low = [dict(b=b, c=b % 2, x=1+b % 2, y=0, d=b//2 % 2) for b in range(32)]
        jumpy = [dict(b=32+b, c=b % 2, x=1+b % 2, y=2*(b//2 % 2), d=1-b//2 % 2) for b in range(8)]
        chart = dict(colorNotes=[*jumpy, *low, dict(b=60, c=0, x=0, y=1, d=8), dict(b=60, c=0, x=0, y=2, d=8),
                                 dict(b=61, c=1, x=5, y=0, d=1)])   # A stack is one hit. A note outside the grid has no row.
        found = flow.heights(chart)
        self.assertEqual(found["beats"], {"0-32": "100/0/0 (32)", "32-64": "40/10/50 (10)"})
        self.assertEqual((found["all"], found["upCuts"]), ("86/2/12 (42)", "80/0/20 (20)"))
        self.assertEqual(flow.heights(chart, 40, 60), {})
        self.assertEqual(flow.heights(chart, 24, 36), dict(all="83/0/17 (12)", upCuts="67/0/33 (6)", beats={"24-36": "83/0/17 (12)"}))
        path = self.work / "one.dat"
        path.write_text(json.dumps(dict(chart, version="3.3.0")), encoding="utf-8")
        out = io.StringIO()
        with patch.object(sys, "argv", ["flow_review.py", str(path)]), contextlib.redirect_stdout(out):
            flow.main()
        self.assertEqual({k: v for k, v in json.loads(out.getvalue())["rows"].items() if k != "scope"}, found)

    def test_widths_count_the_lanes_of_doubles_and_the_longest_stretch_outside(self):
        flow = importlib.import_module("edition.flow_review")

        def both(b, left, right):
            return [dict(b=b, c=c, x=lane-1, y=0, d=1) for c, lane in enumerate((left, right))]

        alone = [dict(b=20+i, c=0, x=0, y=0, d=i % 2) for i in range(9)]   # One hand on its own lane is no stretch.
        apart = [dict(b=9, c=0, x=0, y=0, d=0), dict(b=9.5, c=1, x=3, y=0, d=0)]
        chart = dict(colorNotes=[*both(0, 2, 3), *both(1, 1, 2), *both(2, 2, 4), *both(3, 1, 4), *both(8, 1, 4), *apart, *alone])
        self.assertEqual(flow.widths(chart), dict(doubles={"2": 2, "3": 1, "4": 2}, outside=dict(beats="8-9.5", notes=4)))
        self.assertEqual(flow.widths(chart, 0, 3), dict(doubles={"2": 2, "3": 1}, outside={}))

    def quick_check(self, *args):
        """Run as a command, as a chart worker does."""
        done = subprocess.run([sys.executable, "-B", "-X", "utf8", self.scripts/"flow_review.py", *map(str, args)],
                              capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return json.loads(done.stdout)

    def test_diagonals_that_stick_out_are_listed_and_linked_ones_are_not(self):
        package, folder = self.work/"map.zip", self.work/"map"
        up, down, left, right, upleft, upright, downleft, downright = range(8)

        def cuts(hand, start, step, *row):
            return [dict(b=start+i*step, c=hand, x=lane-1, y=0, d=d) for i, (lane, d) in enumerate(row)]

        notes = [*cuts(1, 8, 1, (3, down), (3, up), (3, downright), (3, up), (3, down)),       # One slant between vertical cuts.
                 *cuts(0, 20, .5, (2, upleft), (2, down), (2, up), (2, downright)),              # A short run slants at both ends.
                 *cuts(0, 40, 1, (1, upright)), *cuts(1, 44, 1, (4, upleft)),                    # Inward on the outer lanes.
                 *cuts(0, 60, 1, (2, down), (1, upleft), (2, downright), (1, upleft), (2, down)),  # Out and back on one slant.
                 *cuts(1, 70, 1, (3, down), (3, up), (4, downright), (4, up), (4, down)),       # A lone slant along the hand's way,
                 *cuts(1, 80, 1, (3, down), (3, up), (4, downleft), (4, up), (4, down)),        # and one against it.
                 *cuts(0, 90, 1, (1, downleft), (1, upright), (1, downleft))]                    # Inward, but linked on its slant.

        def edit(info, rows, files):
            info["_beatsPerMinute"] = 120
            files["chart-0.dat"] = json.dumps(dict(json.loads(files["chart-0.dat"]), colorNotes=sorted(notes, key=lambda n: n["b"]))).encode()

        build(package, edit=edit)
        with ZipFile(package) as z:
            z.extractall(folder)
        found = self.quick_check(folder/"chart-0.dat")["diagonals"]
        self.assertEqual(found, self.quick_check(package, "--member", "chart-0.dat")["diagonals"])
        found.pop("scope")
        self.assertEqual(found, dict(alone=dict(notes=2, R="10 82"), inward=dict(notes=2, L="40", R="44"),
                                     inRun=dict(notes=2, L="20 21.5")))
        self.assertEqual(self.quick_check(folder/"chart-0.dat", "--start", 41)["diagonals"]["inward"], dict(notes=1, R="44"))
        (folder/"Info.dat").unlink()
        self.assertIsInstance(self.quick_check(folder/"chart-0.dat")["diagonals"], str)

    @skipUnless(importlib.util.find_spec("numpy"), "Needs NumPy")
    def test_hidden_notes_are_listed_by_passage(self):
        """A bottom ↓, middle ↑, bottom ↓ on one lane hides its last cut."""
        package, folder = self.work/"map.zip", self.work/"map"

        def edit(info, rows, files):
            info["_beatsPerMinute"] = 120
            data = json.loads(files["chart-0.dat"])
            data["colorNotes"] = [dict(b=b+i/4, c=1, x=2, y=y, d=1-y) for b in (8, 9, 40) for i, y in enumerate((0, 1, 0))]
            data["colorNotes"].append(dict(b=60, c=0, x=1, y=0, d=1, customData=dict(track="turn")))
            files["chart-0.dat"] = json.dumps(data).encode()

        def hidden(*args):
            return self.quick_check(*args)["hidden"]

        build(package, edit=edit)
        with ZipFile(package) as z:
            z.extractall(folder)
        found = hidden(package, "--member", "chart-0.dat")
        self.assertEqual(found, hidden(folder/"chart-0.dat"))
        self.assertEqual((found["notes"], found["moving"], [p["beats"] for p in found["passages"]]), (3, 1, ["8.5-9.5", "40.5-40.5"]))
        cells = dict(en="lane 3 middle → lane 3 bottom", ko="3열 중단 → 3열 하단")[self.lang]
        self.assertEqual({p["cells"] for p in found["passages"]}, {cells})
        self.assertTrue(all(0 < p["left"] < .16 for p in found["passages"]), found)
        self.assertEqual([p["beats"] for p in hidden(folder/"chart-0.dat", "--start", 30)["passages"]], ["40.5-40.5"])
        (folder/"Info.dat").unlink()
        self.assertIsInstance(hidden(folder/"chart-0.dat"), str)


class English(Proof, TestCase):
    lang = "en"


class Korean(Proof, TestCase):
    lang = "ko"
