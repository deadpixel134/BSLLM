"""Check depth classification on the bundled exercise without rendering or installing it."""
import copy
import importlib
import importlib.util
import sys
from pathlib import Path
import unittest
from unittest.mock import patch


class Camera:
    def setUp(self):
        if not importlib.util.find_spec("numpy"):
            self.skipTest("Install NumPy to run geometry screening")
        import numpy  # Keep the native module across fixture imports.
        scripts = Path(__file__).resolve().parents[1] / self.lang / "beat-saber-mapping/scripts"
        self.enterContext(patch.object(sys, "path", [str(scripts), *sys.path]))
        self.enterContext(patch.dict(sys.modules))
        for name in list(sys.modules):
            if name.startswith("stage_"):
                sys.modules.pop(name)
        self.sight = importlib.import_module("stage_sight")

    def test_court_behind_notes_and_hud(self):
        import numpy as np
        s = self.sight
        eye = [0., 1.6]
        # A very deep floor spans z=7..96. Its rear projects near a low note.
        c = np.array([[0, -6.3, 51.5], [0, .8, 51.5], [0, .8, 45.], [0, .8, 9.]])
        h = np.array([[76, .1, 44.5], [5, .4, 44.5], [.4, .1, 1], [.4, .1, .85]])
        original = c.copy(), h.copy()
        t = np.array([[0, .8, 10.]]*4)
        notes = s.box_angles(t, [.26]*3, eye)
        raw = s.overlaps(s.box_angles(c, h, eye), notes, 0)
        far = t[:,2]+.26
        self.assertTrue(raw[0])
        limited = s.front_overlap(c, h, eye, notes, far)
        self.assertEqual(limited.tolist(), [False, True, False, True])
        for overlay in (False, True):
            g = s.note_masks(raw, c[:,2]-h[:,2], far, overlay=overlay)
            s.split_contact(g, "noteOcclusion", "noteBehind", c, h, eye, notes, far)
            if overlay:
                self.assertEqual(g["noteOverlay"].tolist(), raw.tolist())
            else:
                self.assertEqual(g["noteOcclusion"].tolist(), limited.tolist())
                self.assertTrue(g["noteBehind"][0])
        panel = notes[None, :1, :]
        m = s.hud_masks(raw, c[:,2]-h[:,2], c[:,2]+h[:,2], 10)
        s.split_contact(m, "hudPlane", "hudBehind", c, h, eye, panel, 10.0065)
        self.assertEqual(m["hudPlane"].tolist(), [False, True, False, False])
        self.assertTrue(m["hudBehind"][0] and m["hudFront"][3])
        for a, b in zip(original, (c, h)):
            np.testing.assert_array_equal(a, b)

    def test_forward_contact_corners_and_equal_depth(self):
        import numpy as np
        s = self.sight
        g = np.random.default_rng(417)
        c = g.uniform([-2, -4, 4], [2, 6, 22], size=(200, 3))
        r = g.uniform([.1, .2, .05], [4, 2, 3.8], size=c.shape)
        limit = g.uniform(2,23,len(c))
        limit[:12] = (c[:,2]-r[:,2])[:12]
        eye = [.032, 1.55]
        b = s.box_angles(np.column_stack([g.uniform(-1,1,(len(c),2)), limit]), [.26]*3, eye)
        seen = s.front_overlap(c, r, eye, b, limit)
        for i, (center, half, far) in enumerate(zip(c,r,limit)):
            x, y, z = center-half
            X, Y, Z = center+half
            high = min(far, Z)
            pts = np.array([[a-eye[0], u-eye[1]] for a in (x,X) for u in (y,Y)])
            angles = np.rad2deg(np.arctan(np.concatenate([pts/z, pts/high])))
            expected = z<=far and (angles.min(axis=0)<b[i,2:]).all() and (angles.max(axis=0)>b[i,:2]).all()
            self.assertEqual(seen[i], expected)

    def test_extents_and_exact_planes(self):
        m = self.sight.clip_masks([.2, .3, 1, 3, 5, 6], [.7, 1, 5, 7, 5, 7], (1, 5))
        self.assertEqual({k: v.nonzero()[0].tolist() for k, v in m.items()},
                         dict(nearOutside=[0], nearCrossing=[1], farCrossing=[3], farOutside=[5]))
        both = self.sight.clip_masks([.4], [9], (1, 5))
        self.assertTrue(both["nearCrossing"][0] and both["farCrossing"][0])

    def test_bad_depths(self):
        for near, far, planes in [([1], [2], (0, 1)), ([1], [2], (3, 1)),
                                  ([1], [2], (.2, float("inf"))), ([1], [2], (False, 3)),
                                  ([2], [1], (.1, 2)), ([1], [], (.1, 2)),
                                  ([float("nan")], [2], (.1, 2))]:
            with self.assertRaises(ValueError):
                self.sight.clip_masks(near, far, planes)

    def test_distinct_from_note_scan(self):
        demo = importlib.import_module("stage_demo")
        info, ch = demo.source()
        layer = demo.layer()
        after = copy.deepcopy(info)
        after["_difficultyBeatmapSets"][0]["_difficultyBeatmaps"][0]["_customData"] = {
            "_requirements": layer.requirements()}
        args = (ch, layer.merge(ch), info, after, demo.FILE, [0, 16])
        unseen = self.sight.measure(*args, fps=30)
        high = self.sight.measure(*args, fps=30, camera_clip=[.01, 10000])
        low = self.sight.measure(*args, fps=30, camera_clip=[.01, .15])
        self.assertFalse(unseen["cameraDepth"]["checked"])
        self.assertTrue(high["cameraDepth"]["checked"])
        self.assertFalse(high["cameraDepth"]["findings"])
        self.assertEqual(unseen["cameraDepth"]["boundsM"], low["cameraDepth"]["boundsM"])
        self.assertEqual(high["depthsM"], low["depthsM"])
        self.assertEqual(high["frames"], low["frames"])
        self.assertTrue(low["needsReview"])
        lost = low["cameraDepth"]["findings"]
        self.assertTrue(lost and lost[0]["track"])
        self.assertIn("farOutside", lost[0]["events"])
        self.assertLess(lost[0]["events"]["farOutside"]["first"], 16)


class English(Camera, unittest.TestCase):
    lang = "en"


class Korean(Camera, unittest.TestCase):
    lang = "ko"
