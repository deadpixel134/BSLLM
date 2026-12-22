"""Small local fixtures for both skill editions. No network or game files."""
import argparse
import importlib
import importlib.util
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


class MusicCases:
    def setUp(self):
        if not all(importlib.util.find_spec(lib) for lib in ("numpy", "scipy")):
            self.skipTest("Install NumPy and SciPy for signal analysis")
        import numpy as np
        from scipy import fft, ndimage, signal
        self.np = np
        self.root = Path(self.enterContext(TemporaryDirectory()))
        scripts = Path(__file__).resolve().parents[1] / self.lang / "beat-saber-mapping/scripts"
        self.enterContext(patch.object(sys, "path", [str(scripts), *sys.path]))
        self.enterContext(patch.dict(sys.modules))
        for name in ("music_analysis", "audio_features", "lyric_sync", "stage_media", "stage_cues"):
            sys.modules.pop(name, None)
        self.lyric = importlib.import_module("lyric_sync")
        self.music = importlib.import_module("music_analysis")

    def file(self, name, data):
        path = self.root / name
        path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
        return path

    def args(self, **kw):
        opts = dict(bpm=120, zero=None, events=None, grid=None, text=None, shift=0, sync=None,
                    words=False, seconds=None, span=4, origin=0, audio="mix", stem=[], bands=False, ffmpeg=None)
        return argparse.Namespace(**{**opts, **kw})

    def test_grid_and_v3_clock_agree_without_clamping(self):
        grid = self.file("anchors.json", [[.5, 0], [2.5, 4], [3.5, 8]])
        events = self.file("track.dat", dict(bpmEvents=[dict(b=4, m=240)]))
        a = self.music.clock(self.args(bpm=None, grid=grid))
        b = self.music.clock(self.args(zero=.5, events=events))
        for sec, beat in ((1, 1), (2.5, 4), (3.25, 7)):
            self.assertAlmostEqual(a(sec), beat)
            self.assertAlmostEqual(b(sec), beat)
        self.assertTrue(self.np.isnan(a(4)))
        with self.assertRaises(ValueError):
            self.music.clock(self.args(grid=self.file("bad.json", [[0, 0], [0, 1]]), bpm=None))

    def test_song_with_padding_dynamics_and_a_return(self):
        np = self.np
        sr = self.music.SR
        sound = np.zeros((2, sr*8), dtype="f")
        for i in range(4, 16):
            t = np.arange(6000)/sr
            hz = 90 if i < 8 or i >= 12 else 4000
            volume = .8 if hz == 90 else .08
            sound[:, i*sr//2:i*sr//2+len(t)] = volume*np.sin(2*np.pi*hz*t)*np.exp(-30*t)
        with patch.object(self.music, "decode", return_value=sound):
            out = self.music.analyze(self.args(seconds=(0, 8), stem=[("drums", "drums.wav")]))
        self.assertEqual(out["duration"], 8)
        self.assertEqual(out["dbOrder"][-1], "drums")
        rows = out["windows"]
        self.assertEqual(rows[0]["db"][0], -100)
        self.assertGreater(rows[1]["db"][1], rows[2]["db"][1])
        self.assertGreater(rows[2]["db"][3], rows[1]["db"][3])
        self.assertEqual(rows[3]["similar"][0], 2)
        self.assertTrue(any(abs(r.get("change", 0)-2) < .5 for r in rows))
        self.assertTrue(any(abs(x["bpm"]-120) < 1 for x in out["pulseCandidates"]))
        self.assertAlmostEqual(out["onsets"]["mix"][0][0], 2, delta=.04)
        self.assertAlmostEqual(out["onsets"]["drums"][0][1], 4, delta=.08)

    def test_no_spurious_pulse_and_bad_stem(self):
        silence = self.np.zeros((2, self.music.SR), dtype="f")
        with patch.object(self.music, "decode", return_value=silence):
            out = self.music.analyze(self.args(bpm=None))
            self.assertFalse(out["pulseCandidates"])
            self.assertNotIn("beat", out["windows"][0])
        with patch.object(self.music, "decode", side_effect=[silence, silence[:, :1000]]):
            with self.assertRaises(ValueError):
                self.music.analyze(self.args(stem=[("voice", "short.wav")]))

    def test_lrc_offset_and_multiple_returns(self):
        f = self.file("cue.lrc", "[offset:+200]\n[00:02.20][00:06.20]답\n[00:03.7]숨")
        rows = self.lyric.convert(self.args(source=f, shift=1))["cues"]
        self.assertEqual([(r["text"], r["beat"]) for r in rows], [("답", 6), ("숨", 9), ("답", 14)])

    def test_cuts_do_not_leak_into_unknown_spans(self):
        f = self.file("caption.vtt", "WEBVTT\n\n00:01.000 --> 00:01.900 align:start\n<i>A</i>\n\n"
                      "00:01.900 --> 00:03.100\nB\n\n00:03.000 --> 00:04.000\nC")
        sync = self.file("sync.json", dict(state="partial", audioSeconds=8, intervals=[
            dict(video=[0, 2], videoMinusAudio=-1), dict(video=[3, 5], videoMinusAudio=-.5)]))
        rows = self.lyric.convert(self.args(source=f, shift=None, sync=sync))["cues"]
        self.assertEqual(rows[0]["text"], "A")
        self.assertEqual([r["beat"] for r in rows], [4, None, 7])

    def test_words_match_performed_lines_preserving_missing_and_repeats(self):
        words = [dict(start=1, end=1.5, word="Hi"), ["yes", 2, 2.2, .8], ["Hi", 4, 4.5, .6]]
        f = self.file("asr.json", dict(segments=[dict(words=words)]))
        text = self.file("lines.txt", "HI!\nLost\nYes\nHi")
        out = self.lyric.convert(self.args(source=f, words=True, text=text))
        self.assertEqual([r["sec"] for r in out["cues"]], [1, None, 2, 4])
        self.assertEqual(out["unresolved"], 1)
        self.assertEqual(out["partialText"], 1)

    def test_srt_uses_map_time_for_zoom(self):
        f = self.file("caption.srt", "1\n00:00:01,100 --> 00:00:01,800\nA &amp; B")
        row, = self.lyric.convert(self.args(source=f, shift=2, seconds=[3, 4]))["cues"]
        self.assertEqual((row["text"], row["sec"], row["endSec"]), ("A & B", 3.1, 3.8))


class English(MusicCases, unittest.TestCase):
    lang = "en"


class Korean(MusicCases, unittest.TestCase):
    lang = "ko"
