"""Verify opening the fresh candidate as a normal player before touching any existing folder."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch
import importlib
import json
import os
import subprocess

from test_request_scope import Fixture, build
from example_review import judge


class Tests(Fixture):
    def module(self, name):
        return importlib.import_module("edition." + name)

    def test_staging_failure_precedes_replacement(self):
        self.intent["delivery"] = "install"
        self.start()
        for k in ("1", "7"):
            build(self.root / (k + ".zip"))
        judge(self)
        levels = self.work / "UserMaps"
        levels.mkdir()
        installer = self.module("install_map")
        package = self.root / "1.zip"
        with patch.object(installer, "running", return_value=False), \
                patch.object(installer, "library", return_value=(levels, [levels])), \
                patch.object(installer.game_access, "check", side_effect=PermissionError("candidate")) as access:
            with self.assertRaises(PermissionError):
                installer.install(package, game=self.work, stage_review=True)
            self.assertTrue(access.call_args.kwargs.get("candidate"))
        self.assertFalse(list(levels.iterdir()))
        self.assertFalse((self.root / "1.zip.installed.json").exists())

    @skipUnless(os.name == "nt", "Windows-specific game account check")
    def test_restricted_user_reads_real_candidate_without_changing_contents(self):
        access = self.module("game_access")
        with TemporaryDirectory(prefix=".map-stage-", dir=self.work) as top:
            p = Path(top) / "map"
            p.mkdir()
            info = dict(difficultyBeatmaps=[dict(beatmapDataFilename="chart.dat", lightshowDataFilename="빛.dat")])
            (p/"Info.dat").write_text(json.dumps(info), encoding="utf8")
            for name in ("chart.dat", "빛.dat", "audio.ogg"):
                (p/name).write_bytes(b"synthetic test bytes")
            before = {f.name: f.read_bytes() for f in p.iterdir()}
            self.assertIn(access.check(p, before, candidate=True), ("readable", "readable-after-staging-grant"))
            with patch.object(subprocess, "run", side_effect=AssertionError("existing file grant")):
                self.assertEqual(access.check(p, before), "readable")
            self.assertEqual({f.name: f.read_bytes() for f in p.iterdir()}, before)


class English(Tests, TestCase):
    lang = "en"


class Korean(Tests, TestCase):
    lang = "ko"
