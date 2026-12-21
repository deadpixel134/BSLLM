"""Check same-eye intersections across caption transitions."""
import importlib
import importlib.util
import sys
from pathlib import Path
import unittest
from unittest.mock import patch


class Pairs:
    def setUp(self):
        if not importlib.util.find_spec("numpy"):
            self.skipTest("Install NumPy to run caption screening")
        import numpy  # Keep the native module across fixture imports.
        scripts = Path(__file__).resolve().parents[1] / self.lang / "beat-saber-mapping/scripts"
        self.enterContext(patch.object(sys, "path", [str(scripts), *sys.path]))
        self.enterContext(patch.dict(sys.modules))
        for name in list(sys.modules):
            if name.startswith("stage_"):
                sys.modules.pop(name)
        self.audit = importlib.import_module("stage_readability").audit

    @staticmethod
    def cue(key, times, where=0):
        start, _, _, end = times
        frames = []
        for i in range(round(start*10), round(end*10)+1):
            for eye in ("L", "R"):
                x = where(i, eye) if callable(where) else where
                frames.append(dict(t=i/10, eye=eye, inkHidden=0, backingHidden=0,
                                   bounds=[x, 0, x+4, 4]))
        return dict(id=key, times=times, frames=frames)

    def test_transition_only(self):
        a = self.cue(1, [0, 0, .6, 1.2])
        b = self.cue("next", [.7, 1.2, 1.7, 1.7],
                     lambda i, eye: 1 if eye=="R" and i in (8, 9) else 6)
        data = self.audit([b, a], hz=10)
        pair, = data["captionPairs"]
        self.assertEqual((pair["ids"], pair["eye"], pair["phases"]), ([1, "next"], "R", ["exit", "entry"]))
        self.assertEqual((pair["first"], pair["last"], pair["fractionOfSmallerBox"]), (.8, .9, .75))
        self.assertTrue(data["needsReview"])
        self.assertTrue(all("caption_overlap" in row["review"] for row in data["cues"]))

    def test_separate_views_and_times(self):
        a = self.cue("x", [0, 0, 1, 1], lambda i, e: 4 if e=="R" else 0)
        b = self.cue("y", [0, 0, 1, 1], lambda i, e: 4 if e=="L" else 0)
        c = self.cue("z", [1, 1, 2, 2], 1)
        d = self.audit([a, b, c], hz=10)
        self.assertEqual(d["captionPairs"], [])
        self.assertFalse(d["needsReview"])

    def test_clock_mismatch(self):
        a = self.cue(1, [0, 0, 1, 1])
        b = self.cue(2, [0, 0, 1, 1])
        b["frames"] = [f for f in b["frames"] if f["eye"]=="L" or f["t"] < 1]
        for f in b["frames"]:
            if f["eye"]=="R":
                f["t"] += .01
        d = self.audit([a, b], hz=10)
        self.assertEqual(d["captionPairs"][0]["unsampledEyes"], ["R"])
        self.assertIn("caption_unsampled", d["cues"][0]["review"])

    def test_concurrent_nonadjacent(self):
        a = self.cue(1, [0, 0, 1.3, 1.4], 1)
        b = self.cue(2, [.2, .2, .4, .4], 8)
        c = self.cue(3, [.5, .5, 1.3, 1.4], 0)
        self.assertEqual([x["ids"] for x in self.audit([a, b, c], hz=10)["captionPairs"]], [[1, 3]])


class English(Pairs, unittest.TestCase):
    lang = "en"


class Korean(Pairs, unittest.TestCase):
    lang = "ko"
