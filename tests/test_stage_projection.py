"""Optional camera coverage checks on tiny, local, synthetic fixtures."""
import importlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from test_request_scope import build


def charts(info, rows, files):
    info["_beatsPerMinute"] = 120
    for i, r in enumerate(rows):
        key = r["_beatmapFilename"]
        data = json.loads(files[key])
        data["bombNotes"] = []
        r["_noteJumpMovementSpeed"] = 14+i
        files[key] = json.dumps(data).encode()


class Fixture:
    def setUp(self):
        if not all(importlib.util.find_spec(n) for n in ("numpy", "PIL")):
            self.skipTest("Install NumPy and Pillow to test camera projections")
        # Keep the native extension modules loaded across script-path isolation.
        import numpy
        from PIL import Image, ImageDraw
        Image.init()
        self.work = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.scripts = Path(__file__).resolve().parents[1]/self.lang/"beat-saber-mapping/scripts"
        self.enterContext(patch.object(sys, "path", [str(self.scripts), *sys.path]))
        self.enterContext(patch.dict(sys.modules))
        for n in list(sys.modules):
            if n.startswith("stage_") or n == "install_map":
                del sys.modules[n]
        self.p = importlib.import_module("stage_projection")
        self.z = self.work/"map.zip"
        self.clip = self.work/"stage.mkv"
        self.out = self.work/"review"
        self.view = self.p.camera([320, 240], 90, 1.6, [16, 100, 288, 120])

    def test_only_restore_native_pixels(self):
        self.assertAlmostEqual(self.view["focal"], 120)
        self.assertEqual(self.view["rect"], [16, 20, 288, 120])
        img = self.p.Image.new("RGB", (288, 120), "white")
        placed = self.p.restore(img, self.view)
        self.assertEqual(placed.size, (320, 240))
        self.assertEqual(placed.getpixel((16, 20)), (255, 255, 255))
        self.assertNotEqual(placed.getpixel((16, 19)), placed.getpixel((16, 20)))
        with self.assertRaises(ValueError):
            self.p.restore(img, self.p.camera([320, 240], 90, 1.6))
        for crop in ([0, 90, 320, 155], [-1, 0, 288, 120], [0, 0, 0, 20], [2, 0, 320, 240]):
            with self.assertRaises(ValueError):
                self.p.camera([320, 240], 90, 1.6, crop)
        for angle in (0, 180, float("nan")):
            with self.assertRaises(ValueError):
                self.p.camera([320, 240], angle, 1.6)

    def test_different_stages_and_unknown_names(self):
        def mixed(info, entries, files):
            charts(info, entries, files)
            data = json.loads(files["chart-1.dat"])
            data["basicBeatmapEvents"] = []
            files["chart-1.dat"] = json.dumps(data).encode()
        build(self.z, edit=mixed)
        for subset in (None, [], ["missing.dat"], ["chart-1.dat"]*2):
            with self.assertRaises(ValueError):
                self.p.project(self.z, self.clip, self.out, [1], self.view, 0, subset)
        self.assertFalse(self.out.exists())

    def test_frame_time_and_all_three_jumps(self):
        build(self.z, edit=charts)
        self.clip.write_bytes(b"test")
        image = self.p.Image.new("RGB", (288, 120), "white")
        with patch.object(self.p, "sample", return_value=(image, 1.375)):
            result = self.p.project(self.z, self.clip, self.out, [1.01], self.view, .25)
        self.assertEqual([r["jump"]["njs"] for r in result["frames"]], [14, 15, 16])
        for f in result["frames"]:
            self.assertAlmostEqual(f["noteSeconds"], 1.125)
            self.assertTrue(f["points"])
            self.assertTrue((self.out/f["file"]).is_file())
        self.assertEqual(result, json.loads((self.out/"projection.json").read_text(encoding="utf-8")))
        with self.assertRaises(ValueError):
            self.p.project(self.z, self.clip, self.out, [1], self.view, 0)

    def test_video_pts_crop_and_offset(self):
        ff = self.p.binary("ffmpeg")
        if not ff:
            self.skipTest("FFmpeg not found")
        build(self.z, edit=charts)
        subprocess.run([ff, "-hide_banner", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
                        "color=c=green:s=288x120:r=10:d=2", "-c:v", "ffv1", str(self.clip)], check=True)
        with self.assertRaises(ValueError):
            self.p.project(self.z, self.clip, self.out, [1.01], self.p.camera([320, 240], 90, 1.6), .2)
        self.assertFalse(self.out.exists())
        result = self.p.project(self.z, self.clip, self.out, [1.01], self.view, .2, ["chart-0.dat"])
        f, = result["frames"]
        self.assertAlmostEqual(f["clipSeconds"], 1.3)
        self.assertAlmostEqual(f["noteSeconds"], 1.1)


class English(Fixture, unittest.TestCase):
    lang = "en"


class Korean(Fixture, unittest.TestCase):
    lang = "ko"
