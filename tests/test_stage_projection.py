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
        if importlib.util.find_spec("scipy"):
            importlib.import_module("scipy.ndimage")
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

    def test_occlusion_samples_do_not_count_slider_endpoints(self):
        m = importlib.import_module("stage_notes")
        info = {"_beatsPerMinute": 120}
        entry = {"_noteJumpMovementSpeed": 16}
        one = dict(c=1, x=1, y=1, d=0, b=4)
        chart = dict(version="3.2.0", colorNotes=[one], bpmEvents=[dict(b=2, m=240)],
                     sliders=[dict(b=3.5, x=1, y=1, tb=4, tx=1, ty=1)])
        def report(**changes):
            return m.measure(info, entry, {**chart, **changes})
        self.assertFalse(report()["inspect"])
        # Same time, two columns. Neither is in front.
        self.assertFalse(report(colorNotes=[one, dict(one, x=2, c=0)])["inspect"])
        item, = report(bombNotes=[dict(x=1, y=1, b=3.5)])["inspect"]
        self.assertEqual(item["blockedBy"], "bombNotes[0]")
        self.assertEqual(item["hit"], 1.5)
        self.assertLess(item["lastCover"], item["clearFrom"])
        self.assertLess(item["finalMs"], 130)
        self.assertGreater(item["finalMs"], 105)
        self.assertGreater(item["centreCovers"], 0)
        self.assertEqual(item["clearSamples"]+item["tipOnly"]+item["centreCovers"], item["samples"])
        row, = report(colorNotes=[dict(one, d=8, b=3.5), one])["inspect"]
        self.assertEqual(row["note"], 1)
        self.assertEqual(row["blockedBy"], "colorNotes[0]")
        self.assertEqual(row["longestClearWindow"][0], row["clearFrom"])
        self.assertEqual(row["earlierClearWindow"], [])
        for bad in (dict(rotationEvents=[{}]), dict(colorNotes=[dict(one, customData={"track":"a"})])):
            with self.assertRaises(ValueError):
                report(**bad)

    def test_a_middle_note_hides_the_next_one_in_its_lane_and_the_lane_outside(self):
        m = importlib.import_module("stage_notes")
        info, entry = {"_beatsPerMinute": 120}, {"_noteJumpMovementSpeed": 16}

        def late(first, then, gap=.25, **more):
            """Notes hidden until shortly before their hit. Lanes and rows count from 1, a quarter beat is an eighth of a second."""
            notes = [dict(c=1, x=x-1, y=y-1, d=1, b=b) for b, (x, y) in ((4, first), (4+gap, then))]
            notes[0].update(more)
            return m.overtaken(info, entry, dict(version="3.2.0", colorNotes=notes))

        for first, then in (((3, 2), (3, 1)), ((3, 2), (4, 1)), ((2, 2), (2, 1)), ((2, 2), (1, 1)), ((3, 2), (3, 3))):
            (row,), moving = late(first, then)
            self.assertEqual((row["by"]["b"], row["note"]["b"], moving), (4, 4.25, 0))
            self.assertAlmostEqual(row["left"], .125, delta=.03)
        for first, then in (((4, 2), (3, 1)), ((1, 2), (2, 1)), ((3, 3), (3, 1)), ((3, 1), (3, 2)), ((3, 2), (3, 2)), ((3, 2), (2, 1))):
            self.assertEqual(late(first, then), ([], 0), (first, then))
        self.assertEqual(late((3, 2), (3, 1), gap=1), ([], 0))   # half a second is enough to read it
        self.assertEqual(late((3, 2), (3, 1), customData=dict(coordinates=[0, 1])), ([], 1))

    def test_tip_and_centre_on_different_frames(self):
        m = importlib.import_module("stage_notes")
        # The rightward arrow enters the foreground box a frame before the centre does.
        t = m.np.array([10, 10, 11, 11])
        xyz = m.np.array([[.28, 0, 2], [0, 0, 4], [0, 0, 2], [0, 0, 4]])
        ids = m.np.array([-1, 0, -1, 0])
        src, _, part = m.occlusions(t, xyz, ids, m.np.array([[.15, 0]]), [(0, 0)])
        self.assertEqual(src.tolist(), [-1, 0, -1, 2])
        self.assertEqual(part[[1, 3]].tolist(), [1, 0])
        src, _, part = m.occlusions(t, xyz, ids, m.np.array([[-.15, 0]]), [(0, 0)])
        self.assertEqual(src.tolist(), [-1, -1, -1, 2])

    def test_rendered_returns_include_mirror_and_the_original_times(self):
        m = importlib.import_module("stage_returns")
        frames = []
        for i in range(6):
            image = m.Image.new("RGB", (160, 96), "#161620")
            d = m.ImageDraw.Draw(image)
            x = (7, 40, 65, 23, 3, 37)[i]
            d.rectangle((x, 19, x+18, 57+i*3), fill="#56e8aa")
            frames.append(image)
        flip = [v.transpose(m.Image.Transpose.FLIP_LEFT_RIGHT) for v in frames]
        source = m.profile((i+.125, img) for i, img in enumerate(frames+flip))
        result = m.compare(source)
        reflected = [v for v in result if v["reflected"]]
        self.assertEqual(len(reflected), 2)
        for row in reflected:
            self.assertEqual(row["songSeconds"], [.125, 6.125])
            self.assertAlmostEqual(row["motionCosine"], 1, places=5)
        self.assertTrue(all(q["reflected"] for q in result))
        self.assertEqual(m.sheet(source, None, result).size, (1232, 364))
        other = m.profile((i+20.5, img) for i, img in enumerate(frames))
        self.assertEqual(m.compare(source, other)[0]["songSeconds"], [.125, 20.5])
        # Different songs may share a clock. Within a single song exclude overlapping spans.
        self.assertFalse(m.compare(other))
        self.assertTrue(m.compare(other, other))

    def test_rendered_returns_skip_gaps_blanks_and_motionless_changes(self):
        m = importlib.import_module("stage_returns")
        blank = m.Image.new("RGB", (160, 96), "navy")
        fixed = blank.copy()
        m.ImageDraw.Draw(fixed).rectangle((20, 30, 50, 80), fill="white")
        self.assertFalse(m.compare(m.profile((i, blank) for i in range(20))))
        self.assertFalse(m.compare(m.profile((i*2, fixed) for i in range(20))))
        result = m.compare(m.profile((i, fixed) for i in range(12)))
        self.assertEqual([v["reason"] for v in result], ["shape"])
        self.assertTrue(all(v["motionCosine"] is None for v in result))
        for times in ([], [0, 0], [1, 0], [float("nan")]):
            with self.assertRaises(ValueError):
                m.profile((t, fixed) for t in times)

    def test_samples_reveal_narrow_passage_without_a_verdict(self):
        s = importlib.import_module("stage_span")
        wide = s.Image.new("RGB", (160, 90), "#111119")
        narrow = wide.copy()
        for y in range(5, 89, 6):
            s.ImageDraw.Draw(wide).line((0, y, 158, y), fill="#dca914", width=2)
        s.ImageDraw.Draw(narrow).line((0, 18, 158, 18), fill="white", width=2)
        audio = s.np.full(32*8000, .05)
        audio[8*8000:16*8000] = .85
        audio[24*8000:] = 0
        def render():
            for i in range(32):
                yield i+.5, narrow if 8 <= i < 16 else wide
        rows, pictures = s.measure(audio, render())
        result = s.portions(rows, 8)
        self.assertEqual(result["narrow"]["first"], 8)
        self.assertEqual(result["loudest"]["last"], 15)
        self.assertLess(result["narrow"]["spread"], .05)
        self.assertGreater(rows[1]["spread"], .7)
        self.assertEqual(len(pictures), 32)
        self.assertNotIn("verdict", result)
        self.assertFalse(s.portions(s.measure(0*audio, render())[0], 8))

    def test_held_layout_under_changes_in_light(self):
        s = importlib.import_module("stage_span")
        def shot(x, shade):
            im = s.Image.new("RGB", (160, 90), "black")
            s.ImageDraw.Draw(im).rectangle((x, 15, x+12, 70), fill=(shade, shade, shade))
            return im

        track = s.np.ones(32*8000)
        track[:8*8000] = .02
        # Quiet hold, a moving panel, a loud fixed panel changing brightness, motion.
        fixed = [shot(96, 20*(i+1)) for i in range(8)]
        move = [shot(x*8, 112) for x in range(8)]
        frames = [shot(12, 50)]*8+move+fixed+move
        shapes = []
        rows, _ = s.measure(track, enumerate(frames), layouts=shapes)
        picks = s.portions(rows, 4, shapes)
        self.assertLess(picks["still"]["first"], 5)
        self.assertEqual(picks["heldLayout"]["first"], 16)
        self.assertLess(picks["heldLayout"]["layoutVariance"], .00001)
        self.assertGreater(picks["heldLayout"]["motion"], 0)
        with self.assertRaises(ValueError):
            s.portions(rows, 4, shapes[:-1])
        self.assertNotIn("heldLayout", s.portions(rows[:7], 4, shapes[:7]))
        rows[21]["motion"] = None
        self.assertNotEqual(s.portions(rows, 4, shapes)["heldLayout"]["first"], 16)
        flat = []
        rows, _ = s.measure(track, enumerate([shot(0, 0)]*16), layouts=flat)
        self.assertEqual(s.portions(rows, 4, flat)["heldLayout"]["layoutVariance"], 0)

    def test_gap_and_short_render(self):
        s = importlib.import_module("stage_span")
        a = s.np.ones(24*8000)
        image = s.Image.new("RGB", (160, 90), "black")
        rows, pics = s.measure(a, [(t, image) for t in (0, 1, 2, 9, 10, 11, 12)])
        self.assertIsNone(rows[3]["motion"])
        self.assertEqual(s.portions(rows, 6), {})
        self.assertEqual(s.sheet(pics, rows, {}).width, 1232)
        for times in ([], [-1], [4, 4], [3, 2], [float("nan")], [32]):
            with self.assertRaises(ValueError):
                s.measure(a, [(t, image) for t in times])
        with self.assertRaises(ValueError):
            s.portions(rows, 0)

    def test_unranked_timeline_keeps_tail_and_gap(self):
        s = importlib.import_module("stage_span")
        images = [self.p.Image.new("RGB", (96, 32), (255, i, 0)) for i in range(129)]
        data = [dict(time=i+.02+(2 if i>=64 else 0), motion=None if i in (0,64) else 2,
                     db=-12) for i in range(129)]
        self.out.mkdir()
        pages = s.timeline(images, data, self.out)
        self.assertEqual([(v["first"], v["last"]) for v in pages], [(0,63),(64,127),(128,128)])
        self.assertAlmostEqual(pages[1]["start"], 66.02)
        self.assertAlmostEqual(pages[-1]["stop"], 130.02)
        for page in pages:
            self.assertEqual(page["sha256"], s.digest(self.out/page["file"]))
        self.assertEqual(images[0].size, (96, 32))
        with self.assertRaises(ValueError):
            s.timeline(images, data, self.out)
        with self.assertRaises(ValueError):
            s.timeline(images, data[:-1], self.out)

    def test_change_map_preserves_framing_timing_and_global_tint(self):
        s = importlib.import_module("stage_span")
        photos = [s.Image.new("RGB", (120, 90), (v, v, v)) for v in (21, 65, 30, 42, 24)]
        for i in (1, 2, 3):
            photos[i].paste((250, 250, 250), (15, 15, 30, 30))
        photos[3].paste((240, 250, 240), (95, 65, 110, 80))
        ref, heat = s.change_map(photos)
        self.assertEqual(ref.size, (144, 108))
        self.assertEqual(ref.getpixel((72, 42)), (30, 30, 30))
        self.assertLess(max(heat.getpixel((72, 42))), 8)
        self.assertGreater(min(heat.getpixel((24, 24))), 200)
        self.assertGreater(heat.getpixel((121, 86))[0], heat.getpixel((121, 86))[2]+100)
        _, reverse = s.change_map(photos[::-1])
        self.assertGreater(reverse.getpixel((121, 86))[2], reverse.getpixel((121, 86))[0]+100)
        self.assertEqual(photos[2].size, (120, 90))
        with self.assertRaises(ValueError):
            s.change_map(photos[:1])
        with self.assertRaises(ValueError):
            s.change_map([photos[0], s.Image.new("RGB", (59, 13))])

    def test_activity_includes_tail_but_never_crosses_a_gap(self):
        s = importlib.import_module("stage_span")
        im = s.Image.new("RGB", (160, 90))
        samples = [(i, im) for i in range(45) if i not in (3, 4, 24, 25)]
        data, photos = s.measure(s.np.ones(46*8000), samples)
        self.out.mkdir()
        pages = s.activity(photos, data, self.out, 2)
        self.assertEqual(len(pages), 2)
        intervals = []
        for page in pages:
            self.assertEqual(page["sha256"], s.digest(self.out/page["file"]))
            for g in page["groups"]:
                intervals.extend(range(g["first"]+1, g["last"]+1))
                self.assertIn(g["reference"], range(g["first"], g["last"]+1))
        self.assertEqual(intervals, [i for i, row in enumerate(data) if row["motion"] is not None])
        self.assertEqual(s.activity(photos[:1], data[:1], self.out), [])
        with self.assertRaises(FileExistsError):
            s.activity(photos, data, self.out)
        with self.assertRaises(ValueError):
            s.activity(photos, data[:-1], self.out)

    def test_render_sampling_and_offsets(self):
        s = importlib.import_module("stage_span")
        ff = self.p.binary("ffmpeg")
        if not ff:
            self.skipTest("FFmpeg not found")
        subprocess.run([ff, "-hide_banner", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
                        "testsrc2=s=288x120:r=10:d=5", "-f", "lavfi", "-i", "sine=d=5",
                        "-c:v", "ffv1", "-c:a", "pcm_s16le", str(self.clip)], check=True)
        got = s.inspect(self.clip, s.render(self.clip, .24), self.out, seconds=3)
        self.assertAlmostEqual(got["samples"][0]["time"], .06)
        self.assertAlmostEqual(got["samples"][-1]["time"], 4.06)
        self.assertFalse(got["gaps"])
        self.assertEqual(got["sheet"], s.digest(self.out/"passages.jpg"))
        self.assertEqual(got["timeline"][0]["sha256"], s.digest(self.out/"timeline-001.jpg"))
        self.assertEqual(got["timeline"][0]["last"], len(got["samples"])-1)
        self.assertEqual(got["activity"][0]["sha256"], s.digest(self.out/"activity-001.jpg"))
        self.assertEqual(got, json.loads((self.out/"spans.json").read_text(encoding="utf-8")))
        cropped = list(s.render(self.clip, -1.2))
        self.assertAlmostEqual(cropped[0][0], 1.2)
        self.assertAlmostEqual(cropped[1][0], 2.0)
        with self.assertRaises(ValueError):
            s.inspect(self.clip, [], self.out)
        with self.assertRaises(ValueError):
            list(s.render(self.clip, float("nan")))

    def test_separate_light_and_matching_colour_near_projected_note(self):
        c = importlib.import_module('stage_contrast')
        image = self.p.Image.new("RGB", (320, 240))
        light = self.p.Image.new("RGB", image.size, "white")
        red = self.p.Image.new("RGB", image.size, "#ff5670")
        palette = [[255, 86, 112], [71, 188, 255]]
        full = self.p.camera(list(image.size), 90, 1.6)
        info, entry = dict(_beatsPerMinute=120), dict(_noteJumpMovementSpeed=16)
        # Three attacks one fourth of a second after the frame, several seconds apart.
        chart = dict(version="3.3.0", colorNotes=[dict(b=b, x=1, y=1, d=0, c=0) for b in (2.5,6.5,10.5)])
        # A real edge crosses the third silhouette. A flat black sample would tie the solid red.
        image.paste("white", (0, 0, 153, image.height))
        frames = [(1., red), (3., light), (5., image)]
        def review(view, samples):
            return c.assess(samples, view, info, {"a": ("", entry)}, {"a":chart}, palette)["charts"]["a"]
        hit = review(full, frames)
        self.assertEqual(hit["sampled"], 3)
        self.assertEqual([x["note"] for x in hit["inspect"]], [1, 2, 0])
        self.assertEqual(hit["inspect"][2]["distance"], 0)
        cropped = self.p.camera(list(image.size), 90, 1.6, [0, 0, 32, 32])
        missed = review(cropped, frames)
        self.assertEqual((missed["sampled"], missed["inspect"]), (0, []))
        with self.assertRaises(ValueError):
            review(full, frames[::-1])

    def test_letters_that_sink_into_what_lies_behind_them(self):
        """Ten signs of 30 pixels with strokes of 5, as in a picture of 1280x720, over different backgrounds."""
        if not importlib.util.find_spec("scipy"):
            self.skipTest("Install SciPy to test captions")
        import numpy as np
        from PIL import Image, ImageDraw
        c = importlib.import_module("stage_contrast")

        def four(back, letter="white", outline=None, size=1, stroke=5, hidden=False):
            """The picture, the same without letters, the letters over black and over white."""
            behind = Image.new("RGB", (1280, 720), back) if isinstance(back, str) else back
            views = [behind.copy(), behind, Image.new("RGB", behind.size), Image.new("RGB", behind.size, "white")]
            for view in (views[2:] if hidden else (views[0], *views[2:])):
                pen = ImageDraw.Draw(view)
                for x in range(400, 850, 45):
                    for box in ((x, 300, x+stroke, 330), (x, 300, x+25, 300+stroke)):
                        if outline:
                            pen.rectangle((box[0]-1, box[1]-1, box[2]+1, box[3]+1), fill=outline)
                        pen.rectangle(box, fill=letter)
            return [np.asarray(v.resize((1280//size, 720//size), Image.BOX)) for v in views]

        moon = Image.new("RGB", (1280, 720))
        ImageDraw.Draw(moon).ellipse((620, 120, 1020, 520), fill="#fff3c0")
        for size in (1, 2):
            for good in (four("black", size=size), four("#203060", size=size), four("#f0f0f0", "#202020", size=size),
                         four("black", stroke=24, size=size)):
                self.assertEqual(c.sunken(*good), dict(share=0, boxes=[]))
            # White on a pale plate. A hairline outline is there, but not to be seen in passing.
            for bad in (four("#f0f0f0", size=size), four("#f0f0f0", outline="#303030", size=size), four("#ff9aa8", "#ff7a88", size=size),
                        four("black", hidden=True, size=size)):
                found = c.sunken(*bad)
                self.assertGreater(found["share"], .95)
                self.assertEqual(len(found["boxes"]), 1)
                left, top, right, bottom = (v*size for v in found["boxes"][0])
                self.assertTrue(370 < left <= 402 and 270 < top <= 302 and 825 <= right < 870 and 328 <= bottom < 360, found)
            half = c.sunken(*four(moon, size=size))   # The last five of the ten lie on the moon.
            self.assertTrue(.3 < half["share"] < .6 and len(half["boxes"]) == 1, half)
            self.assertTrue(600 < half["boxes"][0][0]*size < 680, half)
        dark, light = np.zeros((720, 1280, 3), np.uint8), np.full((720, 1280, 3), 255, np.uint8)
        self.assertIsNone(c.sunken(dark, dark, dark, light))

    def test_cut_symbols_follow_the_grid_and_offset(self):
        from PIL import Image, ImageDraw
        c = importlib.import_module('stage_contrast')
        for d, a, target, angle in [(0, 0, (32, 20), 90), (1, 0, (32, 44), 270),
                                    (3, 90, (32, 20), 90), (5, 0, (40, 24), 45),
                                    (4, 0, (24, 24), 135), (8, 0, (32, 32), None)]:
            im = Image.new("RGB", (64, 64), "black")
            result = c.marker(ImageDraw.Draw(im), 32, 32, 24, "#ff5670", dict(d=d, a=a))
            self.assertEqual(result, angle)
            self.assertEqual(im.getpixel(target), (21, 27, 41))
            if angle is not None:
                self.assertEqual(im.getpixel((64-target[0], 64-target[1])), (255, 86, 112))

    def test_contrast_seeks_the_decoded_frame(self):
        ff = self.p.binary("ffmpeg")
        if not ff:
            self.skipTest("FFmpeg not found")
        build(self.z, edit=charts)
        subprocess.run([ff, "-hide_banner", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
                        "testsrc2=s=288x120:r=24:d=2", "-c:v", "ffv1", str(self.clip)], check=True)
        result = self.p.project(self.z, self.clip, self.out, [1.01], self.view, .2,
                                ["chart-1.dat"], contrast=True)
        values = result["contrast"]
        self.assertEqual(len(result["frames"]), 1 + len({v["second"] for v in values["charts"]["chart-1.dat"]["inspect"]}))
        self.assertEqual(list(values["charts"]), ["chart-1.dat"])
        self.assertGreater(values["frames"], 10)
        self.assertTrue(any("cutDegrees" in p for row in result["frames"] for p in row["points"]))
        frames = {row["file"]: row for row in result["frames"]}
        for pick in values["charts"]["chart-1.dat"]["inspect"]:
            self.assertAlmostEqual(frames[pick["file"]]["noteSeconds"], pick["second"], places=3)
        self.assertFalse(list(self.out.glob("*.rgb")))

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
