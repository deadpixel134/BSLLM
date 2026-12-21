"""Local timing regression tests using generated sound and a tiny blank picture."""
import importlib
import importlib.util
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


class English(Timing, unittest.TestCase):
    lang = "en"


class Korean(Timing, unittest.TestCase):
    lang = "ko"
