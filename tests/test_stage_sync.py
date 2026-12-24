"""Local timing regression tests using generated sound and a tiny blank picture."""
import importlib
import importlib.util
import io
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


class Timing:
    def setUp(self):
        if not all(importlib.util.find_spec(lib) for lib in ("numpy", "scipy")):
            self.skipTest("Install NumPy and SciPy for stage timing checks")
        # Preserve native extensions across language-specific module isolation.
        import numpy
        from scipy import signal, fft, ndimage
        scripts = Path(__file__).resolve().parents[1] / self.lang / "beat-saber-mapping/scripts"
        self.enterContext(patch.object(sys, "path", [str(scripts), *sys.path]))
        self.enterContext(patch.dict(sys.modules))
        for name in ("stage_sync", "stage_compare", "stage_media"):
            sys.modules.pop(name, None)
        self.compare = importlib.import_module("stage_compare")
        self.sync = self.compare.sync

    def test_sound_starts_after_picture(self):
        ff = self.sync.binary("ffmpeg")
        if not ff:
            self.skipTest("Install FFmpeg for media clock checks")
        root = Path(self.enterContext(TemporaryDirectory())).resolve()
        audio = root / "ref.wav"
        video = root / "lead.mkv"

        def run(*args):
            subprocess.run([ff, "-nostdin", "-v", "error", *args], check=True, timeout=25)

        run("-f", "lavfi", "-i", "anoisesrc=color=pink:sample_rate=22050:duration=16:seed=8192", str(audio))
        run("-f", "lavfi", "-i", "color=blue:s=32x32:r=10:d=17", "-itsoffset", "0.5", "-i", str(audio),
            "-map", "0:v", "-map", "1:a", "-c:a", "copy", "-c:v", "ffv1", str(video))
        ref = self.sync.fingerprint(audio)
        match = self.sync.match(ref, self.sync.fingerprint(video))
        self.assertEqual(match["state"], "single")
        self.assertAlmostEqual(match["videoMinusAudio"], .5, delta=.01)
        self.assertAlmostEqual(self.compare.offset_at(match, 8.0), 8.5, delta=.01)
        self.assertEqual(self.sync.match(ref, ref)["videoMinusAudio"], 0)

    def test_only_sample_inside_a_verified_interval(self):
        report = dict(state="single", videoMinusAudio=2, videoSeconds=102, audioSeconds=100,
                      intervals=[dict(audio=[3.0, 95.0], videoMinusAudio=2)])
        self.assertEqual(self.compare.offset_at(report, 3.0), 5.0)
        for t in (1.5, 95, 96.5):
            with self.subTest(t=t), self.assertRaises(ValueError):
                self.compare.offset_at(report, t)
        # Explicit offsets for silent previews have no inferred intervals.
        del report["intervals"]
        self.assertEqual(self.compare.offset_at(report, 1.5), 3.5)

    def test_drawn_pictures_stand_next_to_the_video(self):
        """The seconds come from the folder of stage_backdrop.py, and what the video cannot show is named."""
        if not importlib.util.find_spec("PIL"):
            self.skipTest("Install Pillow for the sheets")
        import numpy
        from PIL import Image
        root = Path(self.enterContext(TemporaryDirectory())).resolve()
        stage, song, clip = root/"look", root/"song.ogg", root/"mv.mp4"
        stage.mkdir()
        for path in (song, clip):
            path.write_bytes(path.name.encode())
        moments = [2.5, 5, 9, 14, 21, 28]
        for t in moments:
            Image.new("RGB", (128, 72), "red").save(stage/f"look-{t:07.2f}.jpg")
        (stage/"pictures.json").write_text(json.dumps(dict(state="pictures", moments=[
            dict(file=f"look-{t:07.2f}.jpg", second=t) for t in moments])), "utf-8")
        seen = []

        def still(video, t):
            seen.append((video.name, t))
            Image.new("RGB", (40, 30), "blue").save(kept := io.BytesIO(), "PNG")
            return kept.getvalue()

        match = dict(state="single", videoMinusAudio=1.5, videoSeconds=60, audioSeconds=30,
                     intervals=[dict(audio=[4, 30], videoMinusAudio=1.5)])
        self.enterContext(patch.object(self.compare, "still", still))
        self.enterContext(patch.object(self.sync, "fingerprint", lambda path: numpy.zeros((4, 3000))))
        self.enterContext(patch.object(self.sync, "match", lambda a, b: match))
        run = lambda name, *seconds, sides=(clip, stage), offsets=(None, None): self.compare.compare(song, sides, list(seconds), root/name, offsets)

        report = run("all")
        self.assertEqual([f["song"] for f in report["frames"]], moments[1:]*2)
        self.assertEqual(sorted(seen), [("mv.mp4", t+1.5) for t in moments[1:]])
        self.assertEqual([s["song"] for s in report["skipped"]], [2.5])
        self.assertEqual(report["sheets"], ["pairs-1.jpg", "pairs-2.jpg"])
        page = Image.open(root/"all/pairs-1.jpg")
        self.assertEqual(page.size, (1288, 4*384))
        for y in range(4):  # The narrower video keeps its shape, with nothing at its sides.
            colours = [tuple(round(c/255) for c in page.getpixel((x, y*384+200))) for x in (320, 968, 40)]
            self.assertEqual(colours, [(0, 0, 1), (1, 0, 0), (0, 0, 0)])
        self.assertEqual(Image.open(root/"all/pairs-2.jpg").size, (1288, 384))
        page = (root/"all/index.html").read_text("utf-8")
        self.assertTrue("000-A.png" in page and "000-B.jpg" in page)

        self.assertEqual([f["video"] for f in run("one", 9.02)["frames"]], [10.52, 9])
        with self.assertRaisesRegex(ValueError, "--look 12"):
            run("none", 12)
        with self.assertRaisesRegex(ValueError, "Unconfirmed"):
            run("early", 2.5)
        with self.assertRaisesRegex(ValueError, "leave out their offset"):
            run("shifted", offsets=(None, 1.))
        with self.assertRaisesRegex(ValueError, "--seconds"):
            run("unasked", sides=(clip, clip))
        with self.assertRaisesRegex(ValueError, "no picture folder"):
            run("folder", sides=(clip, root))
        self.assertEqual({p.name for p in root.iterdir() if p.is_dir()}, {"look", "all", "one"})

        both = run("drafts", sides=(stage, stage))
        self.assertEqual(len(both["frames"]), 12)
        self.assertNotIn("skipped", both)


class English(Timing, unittest.TestCase):
    lang = "en"


class Korean(Timing, unittest.TestCase):
    lang = "ko"
