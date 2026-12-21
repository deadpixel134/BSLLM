"""Exercise both shipped skills offline with synthetic map packages."""
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile


AUDIO = dict(decision="na", reason="Only a static album cover is available.",
             stage="Chroma pulses trace the bass line.")
VIDEO = dict(decision="use", edit="same", at=5, scene="Orange sunrise behind the first verse",
             comparison="A light sweep alone loses the skyline that frames the first verse.",
             stage="Cinema carries the skyline while Chroma accents the drums.",
             reason="The skyline frames the lanes.", fallback="Amber light sweep on the first verse",
             sync=[[2, 0], [32, 30], [62, 60]], offsetMs=-2000)
REFERENCE = dict(decision="reference", edit="different", at=43, scene="편집본은 주황빛 하늘에서 엔딩으로 전환",
                 reason="The video omits the second verse.", stage="Chroma repeats the sunset palette.",
                 comparison="Playing the short video would leave the full-length outro dark.")
SKIP = dict(decision="skip", edit="same", at=23, scene="Large lyrics fill the screen",
            reason="The text competes with the notes.", stage="Chroma frames the outer lanes.",
            comparison="Side lighting preserves the rhythm without the central text.")
DEFER = dict(decision="defer", blocker="permission", reason="Video access unavailable",
             stage="Chroma follows the chorus.", fallback="Amber sweep at the chorus entrance")
CONFIG = dict(videoID="abc", offset=-2000)


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def package(path, cinema=None):
    info = {"_version": "2.1.0", "_songFilename": "song.egg", "_coverImageFilename": "cover.png",
            "_difficultyBeatmapSets": [{"_difficultyBeatmaps": [{"_beatmapFilename": "Expert.dat"}]}]}
    with ZipFile(path, "w") as z:
        z.writestr("Info.dat", json.dumps(info))
        z.writestr("song.egg", b"audio")
        z.writestr("cover.png", b"cover")
        z.writestr("Expert.dat", '{"version":"3.3.0"}')
        if cinema is not None:
            z.writestr("cinema-video.json", json.dumps(cinema))


class ReviewCases:
    def setUp(self):
        self.scripts = Path(__file__).resolve().parents[1] / self.lang / "beat-saber-mapping/scripts"
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.sources = self.root / "stage-sources.json"
        self.review = self.root / "stage-review.json"
        self.batch = {"1": dict(audio="a1", kind="audio", video=None, zip="01.zip"),
                      "11": dict(audio="a2", kind="mv", video="abc", zip="11.zip"),
                      "14": dict(exclude="User requested omission of the existing map.")}

    def cli(self, *args, ok=True):
        result = subprocess.run([sys.executable, "-B", "-X", "utf8", self.scripts / "stage_review.py",
                                 self.root, *args], text=True, encoding="utf-8", capture_output=True, timeout=15)
        output = result.stdout + result.stderr
        self.assertNotIn("Traceback", output)
        self.assertEqual(result.returncode == 0, ok, output)

    def init(self, video=VIDEO, **extra):
        save(self.sources, self.batch)
        self.cli("--init")
        rows = json.loads(self.review.read_text(encoding="utf-8-sig"))
        self.assertEqual(rows.keys(), self.batch.keys() - {"14"})
        for key, decision in {"1": AUDIO, "11": video, **extra}.items():
            rows[key].update(decision)
        save(self.review, rows)
        return rows

    def test_source_cannot_silently_drop_a_candidate(self):
        for change in (dict(video=None), dict(kind="audio"), dict(zip="01.zip")):
            with self.subTest(change=change):
                save(self.sources, {**self.batch, "11": {**self.batch["11"], **change}})
                self.cli("--init", ok=False)
                self.assertFalse(self.review.exists())

    def test_pending_and_reinitialization(self):
        self.init({})
        before = self.review.read_bytes()
        self.cli(ok=False)
        self.cli("--init", ok=False)
        self.assertEqual(self.review.read_bytes(), before)

    def test_exact_roster_and_source_identity(self):
        rows = self.init()
        self.cli()
        for altered in ({"1": rows["1"]}, {**rows, "14": rows["1"]}):
            save(self.review, altered)
            self.cli(ok=False)
        save(self.review, rows)
        for path in (self.sources, self.review):
            valid = path.read_text(encoding="utf-8")
            path.write_text('{"1":{},' + valid[1:], encoding="utf-8")
            self.cli(ok=False)
            path.write_text(valid, encoding="utf-8")
        # Dropping a song from both files must invalidate the remaining review.
        save(self.sources, {"1": self.batch["1"], "14": self.batch["14"]})
        save(self.review, {"1": rows["1"]})
        self.cli(ok=False)
        save(self.review, rows)
        self.batch["11"]["video"] = "replacement"
        save(self.sources, self.batch)
        self.cli(ok=False)

    def test_incomplete_analysis(self):
        rows = self.init(REFERENCE)
        self.cli()
        for key, field in [("1", "reason"), ("1", "stage"), ("11", "stage"), ("11", "comparison"),
                           ("11", "at"), ("11", "edit"), ("11", "scene")]:
            with self.subTest(song=key, field=field):
                save(self.review, {**rows, key: {**rows[key], field: " "}})
                self.cli(ok=False)
        for key, decision in [("1", SKIP), ("1", VIDEO), ("11", AUDIO)]:
            with self.subTest(song=key, decision=decision["decision"]):
                save(self.review, {**rows, key: {**rows[key], **decision}})
                self.cli(ok=False)

    def test_zero_cinema_is_valid_after_review(self):
        self.batch["3"] = dict(audio="a3", kind="lyrics", video="lyric", zip="03.zip")
        self.batch["6"] = dict(audio="a6", kind="visualizer", video="viz", zip="06.zip")
        rows = self.init(REFERENCE, **{"3": SKIP, "6": DEFER})
        for key in rows:
            package(self.root / self.batch[key]["zip"])
        self.cli("--final")
        for key in ("11", "3", "6"):
            with self.subTest(song=key):
                path = self.root / self.batch[key]["zip"]
                package(path, dict(videoID=self.batch[key]["video"], offset=0))
                self.cli("--final", ok=False)
                package(path)
        for field in ("blocker", "fallback"):
            save(self.review, {**rows, "6": {**rows["6"], field: ""}})
            self.cli(ok=False)

    def test_explicit_cinema_request(self):
        self.batch["11"]["required"] = True
        rows = self.init(SKIP)
        self.cli(ok=False)
        rows["11"].update(VIDEO)
        save(self.review, rows)
        self.cli()

    def test_invalid_sync(self):
        rows = self.init()
        for change in [dict(sync=[[2, 0], [32, 30]]), dict(sync=[[2, 0], [32, 30], [62, 55]]),
                       dict(sync=[[2, 0], [2, 0], [62, 60]]), dict(sync=[[2, 0], [32, 30], [62, float("nan")]]),
                       dict(offsetMs=2000), dict(fallback=" "), dict(comparison=" ")]:
            with self.subTest(change=change):
                save(self.review, {**rows, "11": {**rows["11"], **change}})
                self.cli(ok=False)

    def test_final_checks_both_directions_in_every_zip(self):
        self.init()
        package(self.root / "01.zip")
        self.cli("--final", ok=False)
        for config in [None, dict(CONFIG, videoID="wrong"), dict(CONFIG, offset=2000), CONFIG]:
            with self.subTest(config=config):
                package(self.root / "11.zip", config)
                self.cli("--final", ok=config == CONFIG)
        package(self.root / "01.zip", CONFIG)
        self.cli("--final", ok=False)

    def test_private_records_optional_cinema_and_zip_set(self):
        self.init()
        specific = self.root / "11.zip"
        package(specific, CONFIG)
        package(self.root / "01.zip")
        package(self.root / "extra.zip")
        self.cli("--final", ok=False)
        (self.root / "extra.zip").unlink()
        with ZipFile(specific, "a") as z:
            z.writestr("stage-review.json", "{}")
        self.cli("--final", ok=False)
        with ZipFile(specific, "w") as z:
            z.writestr("Info.dat", '{"_customData":{"_requirements":["Cinema"]}}')
            z.writestr("cinema-video.json", json.dumps(CONFIG))
        self.cli("--final", ok=False)

    def test_excerpt_must_explain_coverage(self):
        rows = self.init(dict(VIDEO, edit="different"))
        self.cli(ok=False)
        rows["11"]["edit"] = "excerpt"
        save(self.review, rows)
        self.cli(ok=False)
        rows["11"]["coverage"] = "Video ends at map 62s. Continue with amber lighting."
        save(self.review, rows)
        self.cli()

    def test_review_changes_during_staging(self):
        installer, levels = self.isolated_installer()
        rows = self.init()
        package(self.root / "11.zip", CONFIG)
        audio = self.root / "01.zip"
        package(audio)

        def changed():
            rows["11"]["reason"] = "Revised framing after the last shot."
            save(self.review, rows)

        with patch.object(installer, "running", return_value=False):
            with patch.object(installer, "wait_until_closed", side_effect=changed):
                with self.assertRaises(RuntimeError):
                    installer.install(audio, game=self.root, stage_review=True)
            self.assertEqual(list(levels.iterdir()), [])
            receipt = installer.install(audio, game=self.root, stage_review=True)
            self.assertEqual(receipt["status"], "installed")
            saved = json.loads(Path(receipt["receipt"]).read_text(encoding="utf-8"))
            self.assertEqual(saved["stageReview"]["decision"], "na")
            self.assertEqual(set(saved["files"]), {"Info.dat", "song.egg", "cover.png", "Expert.dat"})

    def isolated_installer(self):
        self.enterContext(patch.dict(sys.modules))
        self.enterContext(patch.object(sys, "path", [str(self.scripts), *sys.path]))
        for name in ("install_map", "stage_review"):
            sys.modules.pop(name, None)
        import install_map

        levels = self.root / "CustomLevels"
        levels.mkdir()
        self.enterContext(patch.object(install_map, "library", return_value=(levels, [levels])))
        return install_map, levels

    def test_install_check_requires_batch_review_before_writes(self):
        install_map, levels = self.isolated_installer()
        audio = self.root / "01.zip"
        package(audio)
        package(self.root / "11.zip", CONFIG)

        def check(**kwargs):
            return install_map.install(audio, game=self.root, check=True, **kwargs)["status"]

        self.assertEqual(check(), "would_install")
        with self.assertRaises(ValueError):
            check(stage_review=True)
        save(self.sources, self.batch)
        with self.assertRaises(ValueError):
            check()
        rows = self.init({})
        with self.assertRaises(ValueError):
            check()
        rows["11"].update(VIDEO)
        save(self.review, rows)
        self.assertEqual(check(stage_review=True), "would_install")
        self.assertEqual(check(), "would_install")
        self.assertEqual(list(levels.iterdir()), [])
        self.sources.unlink()
        with self.assertRaises(ValueError):
            check()
        self.review.unlink()
        with ZipFile(audio) as z:
            z.extractall(levels / audio.stem)
        self.assertEqual(check(), "already_installed")


class English(ReviewCases, unittest.TestCase):
    lang = "en"


class Korean(ReviewCases, unittest.TestCase):
    lang = "ko"


if __name__ == "__main__":
    unittest.main()
