"""Behaviour added after v2.4.0: tempo checks, short reports, game waiting and scenery names. Synthetic files only."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile


# These read Korean labels or lyrics on purpose.
KOREAN_INPUT = ("mapping_progress.py", "request_scope.py", "stage_demo.py")


def write_map(folder, notes=400, bpm=120):
    info = {"_version": "2.1.0", "_songName": "Synthetic", "_beatsPerMinute": bpm, "_songFilename": "song.egg",
            "_coverImageFilename": "cover.png", "_environmentName": "BigMirrorEnvironment",
            "_difficultyBeatmapSets": [{"_beatmapCharacteristicName": "Standard", "_difficultyBeatmaps": [
                {"_difficulty": "Expert", "_beatmapFilename": "Expert.dat", "_noteJumpMovementSpeed": 16}]}]}
    chart = dict(version="3.3.0", colorNotes=[dict(b=n / 2, x=1 + n % 2, y=0, c=n % 2, d=(n // 2) % 2)
                                              for n in range(notes)], basicBeatmapEvents=[dict(b=0, et=2, i=1)])
    folder.mkdir(exist_ok=True)
    for name, data in (("Info.dat", json.dumps(info)), ("Expert.dat", json.dumps(chart)), ("song.egg", "audio"),
                       ("cover.png", "cover")):
        (folder / name).write_text(data, encoding="utf-8")
    return folder / "Expert.dat"


class Cases:
    def setUp(self):
        self.scripts = Path(__file__).resolve().parents[1] / self.lang / "beat-saber-mapping/scripts"
        self.work = Path(self.enterContext(TemporaryDirectory())).resolve()

    def run_tool(self, name, *args, code=0, **env):
        done = subprocess.run([sys.executable, "-B", "-X", "utf8", self.scripts / name, *map(str, args)], text=True,
                              encoding="utf-8", capture_output=True, timeout=60, env={**os.environ, **env})
        self.assertEqual(done.returncode, code, done.stdout[-500:] + done.stderr[-900:])
        self.assertNotIn("Traceback", done.stderr)
        return done

    def test_wrong_tempo_stops_before_a_report(self):
        chart = write_map(self.work / "map")
        spans = {"swing_time.py": (), "outer_flow.py": (), "diagonal_context.py": (),
                 "phrase_review.py": ("--start", 0, "--end", 8), "tech_repeats.py": ("--start", 0, "--end", 8),
                 "tech_phrase.py": ("--start", 0, "--end", 8), "drop_review.py": ("--a", 0, 8, "--b", 8, 16)}
        for name, extra in spans.items():
            with self.subTest(tool=name):
                wrong = self.run_tool(name, chart, "--bpm", 128, *extra, code=2)
                self.assertIn("120", wrong.stderr)
                self.assertEqual(wrong.stdout, "")
                self.run_tool(name, chart, "--bpm", 120, *extra)
        alone = self.work / "Loose.dat"
        alone.write_bytes(chart.read_bytes())
        self.assertIn("BPM", self.run_tool("swing_time.py", alone, "--bpm", 128).stderr)

    def test_long_swing_report_is_shortened_until_all_is_asked(self):
        chart = write_map(self.work / "map")
        short = self.run_tool("swing_time.py", chart, "--bpm", 120).stdout
        full = self.run_tool("swing_time.py", chart, "--bpm", 120, "--all").stdout
        self.assertIn("--all", short)
        self.assertLess(len(short) * 10, len(full))

    @unittest.skipUnless(os.name == "nt", "Installation is Windows only")
    def test_running_game_leaves_the_library_alone(self):
        write_map(self.work / "map")
        package = self.work / "map.zip"
        with ZipFile(package, "w") as z:
            for path in (self.work / "map").iterdir():
                z.write(path, path.name)
        game = self.work / "game"
        levels = game / "Beat Saber_Data/CustomLevels"
        levels.mkdir(parents=True)
        (game / "Beat Saber.exe").touch()
        code = ("import sys; sys.path.insert(0, sys.argv.pop(1)); import install_map; "
                "install_map.running = lambda: True; sys.exit(install_map.main())")
        done = subprocess.run([sys.executable, "-B", "-X", "utf8", "-c", code, self.scripts, package, "--game-root", game,
                               "--existing-map", "--wait", "0"], text=True, encoding="utf-8", capture_output=True, timeout=60)
        self.assertEqual(done.returncode, 3, done.stderr)
        report = json.loads(done.stdout)
        self.assertEqual((report["status"], report["changed"]), ("waiting_for_game", False))
        self.assertEqual(list(levels.iterdir()), [])

    def test_cached_environments_without_unitypy(self):
        # Make the import fail even on a machine with the package installed.
        (self.work / "numpy.py").touch()
        (self.work / "UnityPy.py").write_text("raise ImportError(name='UnityPy')", encoding="utf-8")
        env = dict(LOCALAPPDATA=str(self.work), PYTHONPATH=str(self.work))
        name = "stage_backdrop_env.py"
        self.assertEqual(self.run_tool(name, self.work, "--list", **env).stdout, "")
        cache = self.work / "beat-saber-mapping/env"
        cache.mkdir(parents=True)
        for n, text in (("Zed", "[]"), ("Old", '{"format":1}'), ("Bad", "{"), ("Alpha", '{"format":4}')):
            (cache / (n + ".json")).write_text(text, encoding="utf-8")
        result = self.run_tool(name, self.work, "--list", **env)
        lines = result.stdout.splitlines()
        self.assertEqual([line.split()[-1] for line in lines], ["Alpha", "Bad", "Old", "Zed"])
        self.assertNotEqual(lines[0].split()[0], lines[2].split()[0])
        self.assertIn("UnityPy", result.stderr)
        self.assertIn("UnityPy", self.run_tool(name, self.work, "--all", code=1, **env).stderr)

    def test_light_audit_distinguishes_triggers_unknown_commands_and_conflicts(self):
        before, after = self.work / "before", self.work / "after"
        for folder in (before, after):
            write_map(folder)
            info = json.loads((folder / "Info.dat").read_text("utf-8"))
            info["_difficultyBeatmapSets"][0]["_difficultyBeatmaps"][0]["_customData"] = {"_requirements": ["Chroma"]}
            (folder / "Info.dat").write_text(json.dumps(info), encoding="utf-8")
        src, dst = before / "Expert.dat", after / "Expert.dat"
        chart = json.loads(src.read_text("utf-8"))

        def audit(*events, code=0, end=5):
            layer = chart["basicBeatmapEvents"] + list(events)
            dst.write_text(json.dumps(dict(chart, basicBeatmapEvents=layer)), encoding="utf-8")
            r = self.run_tool("stage_audit.py", src, dst, "--end", end, code=code)
            return r.stderr if code else json.loads(r.stdout)

        fade = dict(b=1, et=4, i=3, f=.6, customData=dict(color=[1, .2, .5, 1]))
        ring = dict(b=1, et=8, i=0, f=1)
        off = dict(b=3, et=4, i=0, f=1)
        unknown = dict(b=4, et=9, i=0, f=1)
        report = audit(fade, ring, dict(fade, b=2, i=4), off, unknown, dict(unknown, b=5, et=0, i=77))
        self.assertEqual(report["lightCommands"], dict(fade=1, transition=1, off=1, ringRotation=1))
        self.assertEqual(report["cleared"], [4])
        self.assertEqual(report["unverifiedLights"], [dict(b=4, et=9, i=0), dict(b=5, et=0, i=77)])
        self.assertEqual(report["lastSec"], 2.5)
        self.assertEqual(audit(ring)["cleared"], [])
        self.assertIn("crosses cut", audit(unknown, code=1, end=1))
        self.assertIn("left active", audit(fade, code=1))
        for pair in ((ring, ring), (unknown, unknown), (fade, fade), (dict(fade, et=2),)):
            self.assertIn("Conflicting", audit(*pair, code=1))
        for bad in (dict(fade, i=True), dict(fade, customData=dict(color=[1, 2])),
                    dict(ring, f=-1), dict(unknown, et=-1), dict(unknown, customData=[]),
                    dict(fade, et=12, i=1, customData=dict(direction=1, speed=5))):
            with self.subTest(bad=bad):
                self.assertIn("stage audit failed", audit(bad, dict(off, b=6), code=1))

    def test_scenery_names_come_from_the_local_game_file(self):
        def look(*args, code=0):
            return self.run_tool("stage_environment.py", "--environment", "SyntheticEnvironment", *args, code=code,
                                 LOCALAPPDATA=str(self.work), HOME=str(self.work), USERPROFILE=str(self.work))

        self.assertIn("stage_backdrop_env.py", look("--list", code=2).stderr)
        cache = self.work / "beat-saber-mapping/env"
        cache.mkdir(parents=True)
        root = "Synthetic.[0]Environment.[%d]%s"
        scene = dict(format=3, environment="SyntheticEnvironment", paths=[root % (0, "Tower"), root % (1, "Lamp")],
                     meshes=[dict(path=root % (0, "Tower") + ".[0]Body", active=True)],
                     tubes=[dict(path=root % (0, "Tower") + ".[1]Glow", active=True, id=3)])
        (cache / "SyntheticEnvironment.json").write_text(json.dumps(scene), encoding="utf-8")
        self.assertEqual(json.loads(look("--list").stdout)["structures"], {"Tower": 1})
        chosen = look("--group", "Lamp", code=2)
        self.assertIn("Lamp", chosen.stderr)

    def test_backdrop_check_never_passes_what_it_did_not_see(self):
        folder = self.work / "map"
        write_map(folder)
        out = self.work / "out"
        done = self.run_tool("stage_backdrop.py", folder, "--out", out)
        self.assertFalse(out.exists())
        info = json.loads((folder / "Info.dat").read_text(encoding="utf-8"))
        (folder / "Info.dat").write_text(json.dumps(dict(version="4.0.0")), encoding="utf-8")
        self.run_tool("stage_backdrop.py", folder, "--out", out, code=3)
        self.assertEqual(json.loads((out / "report.json").read_text(encoding="utf-8"))["state"], "not_judged")
        (folder / "Info.dat").write_text(json.dumps(info), encoding="utf-8")
        self.run_tool("stage_backdrop.py", folder, "--out", out, "--intended", "gap@9-3=reversed", code=2)

    def test_editions_share_their_code(self):
        """Only messages differ. A fix in one edition must reach the other."""
        import ast
        root = Path(__file__).resolve().parents[1]
        other = root / ("ko" if self.lang == "en" else "en") / "beat-saber-mapping/scripts"
        self.assertEqual({p.name for p in self.scripts.iterdir() if p.suffix in (".py", ".cs", ".shader")},
                         {p.name for p in other.iterdir() if p.suffix in (".py", ".cs", ".shader")})
        for path in self.scripts.glob("*.py"):
            names = []
            for source in (path, other / path.name):
                tree = ast.parse(source.read_text(encoding="utf-8"))
                names.append([n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.ClassDef))])
            self.assertEqual(*names, path.name)


class English(Cases, unittest.TestCase):
    lang = "en"

    def test_english_scripts_stay_english(self):
        for path in self.scripts.glob("*.py"):
            if path.name in KOREAN_INPUT:
                continue
            self.assertIsNone(re.search("[가-힣]", path.read_text(encoding="utf-8")), path.name)


class Korean(Cases, unittest.TestCase):
    lang = "ko"


if __name__ == "__main__":
    unittest.main()
