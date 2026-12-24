"""Optional integration test. Uses FFmpeg, ffprobe, NumPy, SciPy and yt-dlp on synthetic localhost media."""
from functools import partial
import hashlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import importlib
import json
from example_review import judge
import os
import subprocess
import sys
import threading
import unittest
from unittest.mock import patch

from test_request_scope import Fixture, build, digest, save, scene


class Pipeline(Fixture):
    def test_decode_local_previews_without_requiring_audio(self):
        exe = self.sr.stage_media.binary("ffmpeg")
        check = self.sr.quality_review.visual
        from unittest.mock import patch
        def make(name, *options):
            p = self.work / name
            subprocess.run([exe, "-nostdin", "-v", "error", "-y", "-f", "lavfi", *options, str(p)],
                           check=True, timeout=30)
            return p
        for name in ("silent.mp4", "motion.mov"):
            p = make(name, "-i", "testsrc2=size=128x72:rate=12:duration=1", "-an", "-c:v", "mpeg4")
            self.assertTrue(check(p))
            p.write_bytes(p.read_bytes()[:36])
            self.assertFalse(check(p))
        for name in ("view.png", "view.jpg"):
            p = make(name, "-i", "color=size=80x60", "-frames:v", "1")
            self.assertTrue(check(p))
            with patch.dict(sys.modules, {"PIL": None}):
                self.assertTrue(check(p))
            p.write_bytes(p.read_bytes()[:34])
            self.assertFalse(check(p))
        p = make("just-audio.mp4", "-i", "sine=frequency=440:duration=1", "-c:a", "aac")
        self.assertFalse(check(p))

    def test_download_repair_review_package_and_install(self):
        served = self.work / "served"
        served.mkdir()
        seen = []

        class Handler(SimpleHTTPRequestHandler):
            # Let the downloader close its own persistent loopback connection after a probe.
            protocol_version = "HTTP/1.1"

            def handle(self):
                try:
                    super().handle()
                except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError):
                    # An abandoned probe may close during the next read on Windows.
                    self.close_connection = True

            def log_message(self, *args):
                pass

            def do_GET(self):
                seen.append(self.path)
                super().do_GET()

        def make(name, *args):
            subprocess.run([self.sr.stage_media.binary("ffmpeg"), "-v", "error", "-nostdin", "-y",
                            *args, str(served / name)], check=True, timeout=30)

        def clip(name, duration, sound=True):
            music = ["-f", "lavfi", "-i", f"sine=frequency=330:duration={duration}"] if sound else ["-an"]
            make(name, "-f", "lavfi", "-i", f"testsrc2=size=128x72:rate=12:duration={duration}",
                 *music, "-c:v", "mpeg4")

        clip("primary.mp4", 4)
        clip("alternate.mp4", 3, sound=False)
        clip("lyric.mp4", 5)
        make("song.ogg", "-f", "lavfi", "-i", "sine=frequency=330:duration=10", "-c:a", "libvorbis")
        make("cover.png", "-f", "lavfi", "-i", "color=orange:size=256x256", "-frames:v", "1")
        self.enterContext(patch.dict(os.environ, {"NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"}))
        with ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(served))) as server:
            url = "http://127.0.0.1:" + str(server.server_port) + "/"
            listing = self.work / "input.tsv"
            listing.write_text(
                f"1\tFirst\t{url}song.ogg\t{url}primary.mp4\t{url}alternate.mp4\n"
                f"7\tSecond\t{url}song.ogg\t{url}lyric.mp4\n14\tOld\t{url}old.mp4\n",
                encoding="utf-8")
            self.cli("--capture", listing, "--mode", "unattended", "--delivery", "install",
                     "--exclude", "14", "--variants", "Expert+", "Expert++", "Tech")
            scope = json.loads(self.scope.read_text(encoding="utf8"))
            scope.update(delegated=["stage"], playback=["1"], requirements={"Expert++": {"minNps": 5, "stars": [7.4, 10]}})
            save(self.scope, scope)
            save(self.sources, {
                "1": dict(audio=url+"song.ogg", kind="mv", video=url+"primary.mp4",
                          videos=[url+"alternate.mp4"], zip="1.zip", required=True),
                "7": dict(audio=url+"song.ogg", kind="lyrics", video=url+"lyric.mp4", zip="7.zip"),
                "14": dict(exclude="Already mapped")})
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                self.assertIn("audio", self.cli("--init", "--unattended", ok=False))
                rows = json.loads(self.review.read_text(encoding="utf8"))
                self.assertNotIn("media", rows["1"])
                self.assertEqual(len(rows["7"]["media"]), 1)
                first_attempt = seen.copy()
                clip("alternate.mp4", 3)
                self.cli("--fetch")
                self.assertEqual(set(seen), {"/primary.mp4", "/alternate.mp4", "/lyric.mp4"})
                # The downloader may probe a URL before transferring the actual stream.
                self.assertEqual(set(seen[len(first_attempt):]), {"/alternate.mp4"})
            finally:
                server.shutdown()
                thread.join(timeout=5)

        with patch.object(self.sr.stage_media, "download", side_effect=AssertionError("cache miss")):
            self.cli("--fetch")
        self.cli(ok=False)
        rows = json.loads(self.review.read_text(encoding="utf8"))
        for key, row in rows.items():
            row.update(**scene(key), decision="reference", mvChanges="Bars keep moving", stage="Side lights follow the bass",
                       comparison="Preserve the color cue without a central screen", reason="Edited video")
            for note, receipt in zip(row["observations"], row["media"], strict=True):
                note.update(at=1, mapAt=1, edit="different", scene="Test bars move during the sustained tone")
                self.assertEqual(note["sha256"], receipt["sha256"])
            if key == "7":
                row["lyrics"] = dict(mode="uncertain", reason="The generated clip holds no readable line")
            if key == "1":
                row.update(decision="use", coverage="First four seconds", fallback="Colored side lights",
                           comparison="Motion is visible on the screen", stage="Cinema and optional Chroma",
                           reason="Aligned opening", sync=[[0, 0], [2, 2], [3.9, 3.9]], offsetMs=0)
                row["observations"][0]["edit"] = "excerpt"

            def edit(info, entries, files, track=key):
                info["_beatsPerMinute"] = 120
                files["song.ogg"] = (served / "song.ogg").read_bytes()
                files["cover.png"] = (served / "cover.png").read_bytes()
                if track == "1":
                    files["cinema-video.json"] = json.dumps(dict(videoUrl=url+"primary.mp4", offset=0)).encode()

            files = build(self.root / (key + ".zip"), edit=edit)
            row["ratings"] = {"Expert++": dict(estimate=[8, 9], basis="Synthetic test interval",
                                                sha256=digest(files["chart-1.dat"]), njs=16)}
        save(self.review, rows)
        self.assertEqual(self.cli()["counts"]["use"], 1)
        judge(self)
        target = self.work / "two-views"
        cmd = [sys.executable, "-B", self.scripts / "stage_compare.py", served / "song.ogg",
               served / "primary.mp4", served / "lyric.mp4", target, "--seconds", "1", "2",
               "--offset-a", "0", "--offset-b", "0.25"]
        subprocess.run(cmd, check=True, capture_output=True, timeout=45)
        proof = json.loads((target/"times.json").read_text(encoding="utf-8"))
        self.assertEqual(len(proof["frames"]), 4)
        self.assertEqual(proof["frames"][2]["video"], 1.25)
        self.assertIn("001-B.png", (target/"index.html").read_text(encoding="utf-8"))
        result = subprocess.run(cmd, capture_output=True, timeout=45)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"new comparison folder", result.stderr)
        final = self.cli("--final")
        self.assertEqual(final["variantCount"], 6)
        self.assertEqual(final["variants"]["1"][1]["averageNps"], 5)
        self.assertEqual(final["variants"]["7"][1]["audioSeconds"], 10)
        game = self.work / "sample-game"
        levels = game / "Beat Saber_Data" / "CustomLevels"
        levels.mkdir(parents=True)
        (game / "Beat Saber.exe").touch()
        installer = importlib.import_module("edition.install_map")
        package = self.root / "1.zip"
        options = dict(game=game, stage_review=True, sha256=digest(package.read_bytes()))
        with patch.object(installer, "running", return_value=False):
            self.assertEqual(installer.install(package, check=True, **options)["status"], "would_install")
            self.assertEqual(list(levels.iterdir()), [])
            receipt = installer.install(package, **options)
            self.assertEqual(receipt["status"], "installed")
            self.assertEqual(receipt["files"], installer.files(levels / "1"))
            info = json.loads((levels / "1" / "Info.dat").read_bytes())   # the hash a playlist entry needs
            charts = [d["_beatmapFilename"] for group in info["_difficultyBeatmapSets"] for d in group["_difficultyBeatmaps"]]
            raw = b"".join((levels / "1" / name).read_bytes() for name in ("Info.dat", *charts))
            self.assertEqual(receipt["levelHash"], hashlib.sha1(raw).hexdigest().upper())
            self.assertEqual(installer.brief(receipt)["levelHash"], receipt["levelHash"])
            self.assertEqual(installer.install(package, **options)["status"], "already_installed")
            (levels / "1" / "chart-0.dat").write_bytes(b"user edit")
            with self.assertRaises(ValueError):
                installer.install(package, **options)
            self.assertEqual((levels / "1" / "chart-0.dat").read_bytes(), b"user edit")


class English(Pipeline, unittest.TestCase):
    lang = "en"


class Korean(Pipeline, unittest.TestCase):
    lang = "ko"


if __name__ == "__main__":
    unittest.main()
