"""Adversarial omissions in real temporary packages. These use the same CLI checks as delivery."""
from copy import deepcopy
import importlib
import json
from unittest import TestCase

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
        self.cli(ok=False)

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


class English(Proof, TestCase):
    lang = "en"


class Korean(Proof, TestCase):
    lang = "ko"
