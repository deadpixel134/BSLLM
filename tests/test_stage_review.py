"""Exercise both shipped skills offline with synthetic map packages."""
import hashlib
import io
import json
from example_review import judge
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

from test_request_scope import scene


AUDIO = dict(**scene(), decision="na", reason="Only a static album cover is available.",
             stage="Chroma pulses trace the bass line.")
VIDEO = dict(decision="use", edit="same", at=5, scene="Orange sunrise behind the first verse",
             comparison="A light sweep alone loses the skyline that frames the first verse.",
             stage="Cinema carries the skyline while Chroma accents the drums.",
             reason="The skyline frames the lanes.", fallback="Amber light sweep on the first verse",
             sync=[[2, 0], [32, 30], [62, 60]], offsetMs=-2000)
REFERENCE = dict(decision="reference", mvChanges="The sky stays orange until the end card", edit="different", at=43, scene="편집본은 주황빛 하늘에서 엔딩으로 전환",
                 reason="The video omits the second verse.", stage="Chroma repeats the sunset palette.",
                 comparison="Playing the short video would leave the full-length outro dark.")
SKIP = dict(decision="skip", edit="same", at=23, scene="Large lyrics fill the screen",
            reason="The text competes with the notes.", stage="Chroma frames the outer lanes.",
            comparison="Side lighting preserves the rhythm without the central text.",
            lyrics=dict(mode="uncertain", reason="The voice is buried and no line could be read"))
DEFER = dict(decision="defer", blocker="permission", reason="Video access unavailable",
             stage="Chroma follows the chorus.", fallback="Amber sweep at the chorus entrance")
CONFIG = dict(videoID="DemoMovie01", offset=-2000)


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def package(path, cinema=None):
    info = {"_version": "2.1.0", "_songFilename": "song.egg", "_coverImageFilename": "cover.png",
            "_difficultyBeatmapSets": [{"_beatmapCharacteristicName": "Standard",
                                         "_difficultyBeatmaps": [{"_difficulty": "Expert",
                                                                 "_beatmapFilename": "Expert.dat",
                                                                 "_noteJumpMovementSpeed": 16}]}]}
    with ZipFile(path, "w") as z:
        z.writestr("Info.dat", json.dumps(info))
        z.writestr("song.egg", b"audio")
        z.writestr("cover.png", b"cover")
        z.writestr("Expert.dat", '{"version":"3.3.0","colorNotes":[{"b":1,"c":0}],"basicBeatmapEvents":[{"b":0,"et":2,"i":1}]}')
        if cinema is not None:
            z.writestr("cinema-video.json", json.dumps(cinema))


class ReviewCases:
    def setUp(self):
        self.scripts = Path(__file__).resolve().parents[1] / self.lang / "beat-saber-mapping/scripts"
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.scope = self.root / "request-scope.json"
        self.sources = self.root / "stage-sources.json"
        self.review = self.root / "stage-review.json"
        self.batch = {"1": dict(audio="a1", kind="audio", video=None, zip="01.zip"),
                      "11": dict(audio="a2", kind="mv", video="DemoMovie01", zip="11.zip"),
                      "14": dict(exclude="User requested omission of the existing map.")}

    def record_request(self, unattended=False):
        items = {}
        for key, source in self.batch.items():
            if "exclude" in source:
                items[key] = []
            else:
                links = [source["audio"], source["video"], *source.get("videos", [])]
                items[key] = list(dict.fromkeys(x for x in links if x))
        save(self.scope, dict(mode="unattended" if unattended else "interactive",
                              delivery="install", items=items, exclude=["14"],
                              playback=[k for k, v in self.batch.items() if v.get("required")]))

    @staticmethod
    def complete(row, decision):
        row.update(scene(row["source"]))
        row.update({k: v for k, v in decision.items() if k not in ("at", "scene", "edit")})
        for note in row.get("observations", []):
            if "at" in decision:
                note.update(at=decision["at"], mapAt=decision["at"] + 2,
                            scene=decision["scene"], edit=decision["edit"])
                if not row["unattended"]:
                    note["duration"] = 90

    def cli(self, *args, ok=True):
        result = subprocess.run([sys.executable, "-B", "-X", "utf8", self.scripts / "stage_review.py",
                                 self.root, *args], text=True, encoding="utf-8", capture_output=True, timeout=15)
        output = result.stdout + result.stderr
        self.assertNotIn("Traceback", output)
        self.assertEqual(result.returncode == 0, ok, output)

    def init(self, video=VIDEO, **extra):
        if video.get("decision") == "use":  # Playing the clip itself belongs to an explicit request.
            self.batch["11"]["required"] = True
        save(self.sources, self.batch)
        self.record_request()
        self.cli("--init")
        rows = json.loads(self.review.read_text(encoding="utf-8-sig"))
        self.assertEqual(rows.keys(), self.batch.keys() - {"14"})
        for key, decision in {"1": AUDIO, "11": video, **extra}.items():
            self.complete(rows[key], decision)
        save(self.review, rows)
        return rows

    def test_source_cannot_silently_drop_a_candidate(self):
        self.record_request()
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
        for key, field in [("1", "reason"), ("1", "stage"), ("11", "stage"),
                           ("11", "at"), ("11", "edit"), ("11", "scene")]:
            with self.subTest(song=key, field=field):
                altered = json.loads(json.dumps(rows))
                target = altered[key]
                if field in ("at", "edit", "scene"):
                    target = target["observations"][0]
                target[field] = " "
                save(self.review, altered)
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
        judge(self)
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

    def test_big_video_changes_need_an_answer_not_a_count(self):
        rows = self.init(REFERENCE)
        move = dict(at=41, change="Alley to rooftop", stage="Side walls clear")
        stay = dict(at=78, change="Turns monochrome", keep="Fast words would sink")
        for good in ("One room to the end", [move], [stay], [move, stay]):
            save(self.review, {**rows, "11": {**rows["11"], "mvChanges": good}})
            self.cli()
        for bad in (None, "", [], [dict(move, keep="Both")], [dict(at=41, change="No answer")],
                    [dict(move, at="0:41")], [dict(stay, change=" ")]):
            with self.subTest(bad=bad):
                save(self.review, {**rows, "11": {**rows["11"], "mvChanges": bad}})
                self.cli(ok=False)
        without = {k: v for k, v in rows["11"].items() if k != "mvChanges"}
        save(self.review, {**rows, "11": {**without, "decision": "skip"}})
        self.cli()
        sys.path.insert(0, str(self.scripts))
        self.addCleanup(sys.path.remove, str(self.scripts))
        import stage_review
        source = dict(kind="mv")
        self.assertIn("78", stage_review.video_note(source, dict(decision="reference", mvChanges=[move, stay])))
        self.assertEqual(stage_review.video_note(source, dict(decision="reference", mvChanges=[move])),
                         stage_review.video_note(source, dict(decision="reference")))

    def test_explicit_cinema_request(self):
        self.batch["11"]["required"] = True
        rows = self.init(SKIP)
        self.cli(ok=False)
        self.complete(rows["11"], VIDEO)
        save(self.review, rows)
        self.cli()

    def test_invalid_sync(self):
        rows = self.init()
        for change in [dict(sync=[[2, 0], [32, 30]]), dict(sync=[[2, 0], [32, 30], [62, 55]]),
                       dict(sync=[[2, 0], [2, 0], [62, 60]]), dict(sync=[[2, 0], [32, 30], [62, float("nan")]]),
                       dict(offsetMs=2000), dict(fallback=" ")]:
            with self.subTest(change=change):
                save(self.review, {**rows, "11": {**rows["11"], **change}})
                self.cli(ok=False)

    def test_cinema_clock_and_source_in_export(self):
        self.init()
        package(self.root / "01.zip")
        package(self.root / "11.zip", CONFIG)
        judge(self)
        url = "https://youtu.be/" + CONFIG["videoID"]
        for config, ok in [(CONFIG, True), (dict(videoUrl=url, offset=-2000), True),
                           (dict(CONFIG, videoID=url), False),
                           (dict(videoUrl=CONFIG["videoID"], offset=-2000), False),
                           (dict(CONFIG, videoUrl=""), False),
                           (dict(CONFIG, playbackSpeed=1.25), False),
                           (dict(CONFIG, playbackSpeed=True), False),
                           (dict(CONFIG, endVideoAt=44), False),
                           (dict(CONFIG, endVideoAt=False), False),
                           (dict(CONFIG, endVideoAt=62), True)]:
            with self.subTest(config=config):
                package(self.root / "11.zip", config)
                self.cli("--inspect", "11", ok=ok)

    def test_keep_reviewed_screen_blending(self):
        rows = self.init()
        film = rows["11"]
        # False means explicit opt-out. Null or absent preserves the user's setting.
        film.update(colorBlending=False, transparency=True)
        save(self.review, rows)
        self.cli()
        base = dict(CONFIG, colorBlending=False, transparency=True)
        package(self.root/"01.zip")
        package(self.root/"11.zip", base)
        judge(self)
        for fields, ok in [({}, True), ({"transparency": False}, False),
                           ({"colorBlending": None}, False), ({"colorBlending": True}, False),
                           ({"transparency": 1}, False), ({"colorBlending": "false"}, False)]:
            with self.subTest(change=fields):
                package(self.root/"11.zip", dict(base, **fields))
                self.cli("--inspect", "11", ok=ok)
        package(self.root/"11.zip", CONFIG)
        self.cli("--inspect", "11", ok=False)
        film["colorBlending"] = "false"
        save(self.review, rows)
        self.cli(ok=False)
        film.update(colorBlending=None, transparency=None)
        save(self.review, rows)
        self.cli()

    def test_non_default_rate_and_end_are_reviewed(self):
        rows = self.init()
        film = rows["11"]
        film.update(playbackSpeed=1.25, endVideoAt=61, sync=[[1.6, 0], [25.6, 30], [49.6, 60]])
        film["observations"][0].update(mapAt=5.6)
        save(self.review, rows)
        self.cli()
        package(self.root / "01.zip")
        config = dict(CONFIG, playbackSpeed=1.25, endVideoAt=61)
        package(self.root / "11.zip", config)
        judge(self)
        self.cli("--final")
        for wrong in [dict(config, endVideoAt=66), dict(config, playbackSpeed=1), CONFIG]:
            package(self.root / "11.zip", wrong)
            self.cli("--inspect", "11", ok=False)
        for fields in [dict(endVideoAt=59.9), dict(playbackSpeed=False), dict(playbackSpeed=0),
                       dict(playbackSpeed=1), dict(sync=[[1.6, 0], [25.6, 30.2], [49.6, 60]])]:
            save(self.review, {**rows, "11": {**film, **fields}})
            self.cli(ok=False)

    def test_final_checks_both_directions_in_every_zip(self):
        self.init()
        package(self.root / "01.zip")
        self.cli("--final", ok=False)
        for config in [None, dict(CONFIG, videoID="wrong"), dict(CONFIG, offset=2000), CONFIG]:
            with self.subTest(config=config):
                package(self.root / "11.zip", config)
                if config == CONFIG:
                    judge(self)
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
        rows["11"]["observations"][0]["edit"] = "excerpt"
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

        judge(self)

        def changed(*_):
            rows["11"]["reason"] = "Revised framing after the last shot."
            save(self.review, rows)

        with patch.object(installer, "running", return_value=False):
            with patch.object(installer, "wait_until_closed", side_effect=changed):
                with self.assertRaises((RuntimeError, ValueError)):
                    installer.install(audio, game=self.root, stage_review=True)
            self.assertEqual(list(levels.iterdir()), [])
            judge(self)
            receipt = installer.install(audio, game=self.root, stage_review=True)
            self.assertEqual(receipt["status"], "installed")
            saved = json.loads(Path(receipt["receipt"]).read_text(encoding="utf-8"))
            self.assertEqual(saved["stageReview"]["decision"], "na")
            self.assertEqual(set(saved["files"]), {"Info.dat", "song.egg", "cover.png", "Expert.dat"})

    def isolated_installer(self):
        self.enterContext(patch.dict(sys.modules))
        self.enterContext(patch.object(sys, "path", [str(self.scripts), *sys.path]))
        for name in ("install_map", "stage_review", "stage_media", "request_scope", "chart_checks", "difficulty_gap",
                     "mapping_progress", "quality_review", "scene_review", "pattern_review", "game_access"):
            sys.modules.pop(name, None)
        import install_map

        levels = self.root / "CustomLevels"
        levels.mkdir()
        self.enterContext(patch.object(install_map, "library", return_value=(levels, [levels])))
        return install_map, levels

    def mock_media(self):
        self.installer, _ = self.isolated_installer()
        import stage_media
        import stage_review

        self.sr = stage_review
        self.key = stage_media.key
        self.unavailable = set()
        self.attempts = []

        def fetch(folder, video):
            source = self.key(video)
            self.attempts.append(source)
            if source in self.unavailable:
                raise OSError("Reference unavailable")
            clip = self.root / (source + ".mp4")
            raw = video.encode("utf8")
            clip.write_bytes(raw)
            return dict(source=source, path=str(clip), sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw),
                        width=10, height=10, duration=12)

        self.enterContext(patch.object(stage_media, "fetch_one", side_effect=fetch))
        self.acquire = self.enterContext(patch.object(stage_media, "acquire", wraps=stage_media.acquire))

        def run(*args, ok=True):
            output = io.StringIO()
            with patch.object(sys, "argv", ["stage_review.py", str(self.root), *args]), \
                    patch.object(sys, "stdout", output), patch.object(sys, "stderr", output):
                try:
                    status = stage_review.main()
                except SystemExit as error:
                    status = error.code
            self.assertEqual(status in (None, 0), ok, output.getvalue())
            return output.getvalue()

        return run

    def assert_offline(self):
        self.acquire.assert_not_called()
        self.assertEqual(self.attempts, [])

    def test_unattended_failure_retry_and_offline_validation(self):
        run = self.mock_media()
        del self.batch["11"]
        primary, extra, later = "VideoTest01", "VideoTest02", "VideoTest03"
        self.batch["3"] = dict(audio=primary, kind="lyrics", video=primary, videos=[extra], zip="03.zip")
        self.batch["6"] = dict(audio=later, kind="visualizer", video=later, zip="06.zip")
        save(self.sources, self.batch)
        self.unavailable.add(self.key(extra))
        self.record_request(True)
        run("--init", "--unattended", ok=False)
        self.assertEqual(self.acquire.call_count, 2)
        self.assertCountEqual(self.attempts, map(self.key, (primary, extra, later)))
        rows = json.loads(self.review.read_text(encoding="utf-8-sig"))
        self.assertEqual(set(rows), {"1", "3", "6"})
        self.assertTrue(all(row["decision"] == "pending" for row in rows.values()))
        pending = rows["3"].copy()
        for song, decision in [("1", AUDIO), ("3", DEFER), ("6", dict(SKIP, at=4))]:
            self.complete(rows[song], decision)
            package(self.root / self.batch[song]["zip"])
        save(self.review, rows)
        audio = self.root / "01.zip"
        self.acquire.reset_mock()
        self.attempts.clear()
        run(ok=False)
        rows["3"] = {**pending, **REFERENCE, "at": 5}
        save(self.review, rows)
        run("--final", ok=False)
        with self.assertRaises(ValueError):
            self.installer.install(audio, game=self.root, check=True)
        self.assert_offline()

        self.unavailable.clear()
        run("--fetch")
        self.assertIn(self.key(extra), self.attempts)
        retried = json.loads(self.review.read_text(encoding="utf-8-sig"))
        self.assertEqual(retried["3"]["decision"], "pending")
        for song in ("1", "6"):
            for field in ("decision", "stage", "reason"):
                self.assertEqual(retried[song][field], rows[song][field])
        run(ok=False)
        self.complete(retried["3"], dict(REFERENCE, at=5, lyrics=SKIP["lyrics"]))
        save(self.review, retried)
        run("--fetch")
        unchanged = json.loads(self.review.read_text(encoding="utf-8-sig"))
        self.assertEqual(unchanged["3"]["decision"], "reference")
        self.acquire.reset_mock()
        self.attempts.clear()
        run()
        judge(self)
        run("--final")
        status = self.installer.install(audio, game=self.root, check=True)["status"]
        self.assertEqual(status, "would_install")
        self.assert_offline()

    def test_unattended_download_precedes_the_playback_decision(self):
        run = self.mock_media()
        video = "https://www.youtube.com/watch?v=VideoTest04"
        self.batch["11"]["video"] = video
        save(self.sources, self.batch)
        self.record_request(True)
        run("--init", "--unattended")
        self.assertEqual(self.attempts, [self.key(video)])
        rows = json.loads(self.review.read_text(encoding="utf-8-sig"))
        self.assertEqual(rows["11"]["decision"], "pending")
        rows["1"].update(AUDIO)
        save(self.review, {**rows, "11": {**rows["11"], **DEFER}})
        run(ok=False)
        self.complete(rows["11"], dict(SKIP, at=4))
        save(self.review, rows)
        self.acquire.reset_mock()
        self.attempts.clear()
        run()
        self.assert_offline()

    def test_edition_handoff_keeps_recording_and_footage_distinct(self):
        run = self.mock_media()
        primary = "https://youtu.be/VideoTest04"
        extra = "https://example.org/other-cut?token=private"
        self.batch["11"].update(audio="AudioTest03", video=primary, videos=[extra])
        save(self.sources, self.batch)
        self.record_request(True)
        run("--init", "--unattended")
        self.acquire.reset_mock()
        self.attempts.clear()
        before = self.review.read_bytes()
        report = json.loads(run("--editions"))
        self.assertEqual(set(report), {"1", "11"})
        self.assertEqual(report["1"]["videos"], [])
        self.assertEqual(report["11"]["recording"]["youtube"], "AudioTest03")
        film, other = report["11"]["videos"]
        self.assertEqual((film["youtube"], film["duration"]), ("VideoTest04", 12))
        self.assertEqual(film["sha256"], hashlib.sha256(primary.encode()).hexdigest())
        self.assertEqual(other["source"], self.key(extra))
        self.assertNotIn("private", json.dumps(report))
        self.assertEqual(before, self.review.read_bytes())
        rows = json.loads(before)
        rows["11"]["media"].reverse()
        save(self.review, rows)
        run("--editions", ok=False)
        self.review.write_bytes(before)
        Path(rows["11"]["media"][1]["path"]).write_bytes(b"substituted")
        run("--editions", ok=False)
        self.assert_offline()

    def test_edition_handoff_with_one_source_and_no_download(self):
        self.batch["11"].update(audio="VideoTest04", video="VideoTest04")
        rows = self.init()
        run = self.mock_media()
        role = json.loads(run("--editions"))["11"]
        self.assertEqual(role["videos"], [role["recording"]])
        self.assertNotIn("duration", role["videos"][0])
        rows["11"]["recording"] = "changed"
        save(self.review, rows)
        run("--editions", ok=False)
        self.assert_offline()

    def test_unattended_audio_only(self):
        run = self.mock_media()
        del self.batch["11"]
        save(self.sources, self.batch)
        self.record_request(True)
        run("--init", "--unattended")
        rows = json.loads(self.review.read_text(encoding="utf-8-sig"))
        rows["1"].update(AUDIO)
        save(self.review, rows)
        run()
        self.assert_offline()

    def test_shared_link_matches_cinema_id(self):
        self.batch["11"]["video"] = "https://youtu.be/VideoTest08?si=sample"
        self.init()
        package(self.root / "01.zip")
        package(self.root / "11.zip", dict(CONFIG, videoID="VideoTest08"))
        judge(self)
        self.cli("--final")
        package(self.root / "11.zip", dict(CONFIG, videoID="VideoTest09"))
        self.cli("--final", ok=False)

    def test_media_probe_rejects_audio_artwork_only(self):
        self.isolated_installer()
        import stage_media

        source = self.root / "recording.mp4"
        source.write_bytes(b"synthetic clip")
        sound = dict(codec_type="audio")
        image = dict(codec_type="video", width=160, height=90, disposition=dict(attached_pic=1))
        picture = dict(codec_type="video", width=160, height=90, nb_frames="20")
        with patch.object(stage_media, "binary", return_value="ffprobe"):
            for streams in ([sound], [image, sound], [picture], [dict(picture, nb_frames="1"), sound]):
                result = dict(streams=streams, format=dict(duration="2.5"))
                with patch.object(stage_media, "run", return_value=json.dumps(result)):
                    with self.assertRaises(ValueError):
                        stage_media.inspect(source, "VideoTest06")
            result = dict(streams=[picture, sound], format=dict(duration="2.5"))
            with patch.object(stage_media, "run", return_value=json.dumps(result)):
                info = stage_media.inspect(source, "VideoTest06")
            self.assertEqual((info["duration"], info["width"], info["height"]), (2.5, 160, 90))

    def test_manual_init_never_fetches(self):
        run = self.mock_media()
        self.batch["11"]["video"] = "VideoTest05"
        save(self.sources, self.batch)
        self.record_request()
        run("--init")
        rows = json.loads(self.review.read_text(encoding="utf-8-sig"))
        rows["1"].update(AUDIO)
        self.complete(rows["11"], REFERENCE)
        save(self.review, rows)
        run()
        self.assert_offline()

    def test_interactive_fetch_prints_the_files_and_leaves_the_review_alone(self):
        run = self.mock_media()
        save(self.sources, self.batch)
        self.record_request()
        run("--init")
        before = self.review.read_bytes()
        clip = self.batch["11"]["video"]
        shown = json.loads(run("--fetch"))
        self.assertEqual((self.attempts, shown["seconds"]), ([self.key(clip)], {"11": [12]}))
        self.assertTrue(Path(*shown["media"]["11"]).is_file())
        self.assertEqual(self.review.read_bytes(), before)
        self.unavailable.add(self.key(clip))
        self.assertIn("11: video 1: Reference unavailable", run("--fetch", ok=False))
        self.attempts.clear()
        save(self.scope, dict(json.loads(self.scope.read_text(encoding="utf-8")), downloads="forbid"))
        self.assertIn("forbids", run("--fetch", ok=False))
        self.assertEqual(self.attempts, [])

    def test_youtube_gets_a_javascript_runtime_that_is_installed(self):
        self.isolated_installer()
        import stage_media

        present, refused = {"yt-dlp"}, ValueError("yt-dlp exited 1. ERROR: unable to download video data: HTTP Error 403: Forbidden")
        calls = []

        def run(command, timeout, cwd=None):
            calls.append(command)
            if "--help" in command:
                return self.usage
            if cwd is None:
                raise refused
            (cwd/"video.mp4").write_bytes(b"clip")

        with patch.object(stage_media.shutil, "which", side_effect=lambda name: name if name in present else None), \
                patch.object(stage_media, "binary", return_value=None), patch.object(stage_media, "run", side_effect=run):
            for number, (usage, more, wanted) in enumerate((("--js-runtimes RUNTIME", [], []), ("--js-runtimes RUNTIME", ["node", "qjs"], ["node", "quickjs"]),
                                                            ("an older version", [], []))):
                self.usage = usage
                present.update(more)
                work = self.root/str(number)
                work.mkdir()
                stage_media.download("https://www.youtube.com/watch?v=VideoTest01", work)
                named = [word for flag, word in zip(calls[-1], calls[-1][1:]) if flag == "--js-runtimes"]
                self.assertEqual(named, wanted)
            with self.assertRaisesRegex(ValueError, "403.*Deno or Node"):
                stage_media.download("https://www.youtube.com/watch?v=VideoTest01", None)

    def test_install_check_requires_batch_review_before_writes(self):
        install_map, levels = self.isolated_installer()
        audio = self.root / "01.zip"
        package(audio)
        package(self.root / "11.zip", CONFIG)

        def check(**kwargs):
            return install_map.install(audio, game=self.root, check=True, **kwargs)["status"]

        with self.assertRaises(ValueError):
            check()
        self.assertEqual(check(existing_map=True), "would_install")
        with self.assertRaises(ValueError):
            check(stage_review=True)
        save(self.sources, self.batch)
        with self.assertRaises(ValueError):
            check()
        self.batch["11"]["required"] = True
        rows = self.init({})
        with self.assertRaises(ValueError):
            check()
        self.complete(rows["11"], VIDEO)
        save(self.review, rows)
        judge(self)
        self.assertEqual(check(stage_review=True), "would_install")
        self.assertEqual(check(), "would_install")
        self.assertEqual(list(levels.iterdir()), [])
        shown = {}
        for extra in ((), ("--brief",)):
            command = ["install_map.py", str(audio), "--game-root", str(self.root), "--stage-review", "--check", *extra]
            with patch.object(sys, "argv", command), patch("sys.stdout", io.StringIO()) as screen:
                install_map.main()
            shown[extra] = screen.getvalue()
        full, short = (json.loads(shown[k]) for k in ((), ("--brief",)))
        self.assertLess(len(shown["--brief",])*2, len(shown[()]))
        self.assertEqual(short["files"], len(full["files"]))
        self.assertEqual(short["stageReview"]["charts"], [row["file"] for row in full["stageReview"]["variants"]])
        self.assertEqual({k: full[k] for k in ("status", "folder", "zipSHA256")}, {k: short[k] for k in ("status", "folder", "zipSHA256")})
        self.sources.unlink()
        with self.assertRaises(ValueError):
            check()
        self.review.unlink()
        with self.assertRaises(ValueError):
            check(existing_map=True)
        self.scope.unlink()
        with patch.object(install_map, "running", return_value=False):
            self.assertEqual(install_map.install(audio, game=self.root, existing_map=True)["status"], "installed")
        self.assertEqual(check(existing_map=True), "already_installed")
        with patch.object(install_map.game_access, "check", side_effect=PermissionError("existing")) as denied:
            with self.assertRaises(PermissionError):
                check(existing_map=True)
            self.assertNotIn("candidate", denied.call_args.kwargs)


class English(ReviewCases, unittest.TestCase):
    lang = "en"


class Korean(ReviewCases, unittest.TestCase):
    lang = "ko"


if __name__ == "__main__":
    unittest.main()
