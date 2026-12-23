"""What the documented commands do on a Korean Windows console, and the messages that hid the cause."""
import importlib
import json
import os
import re
import subprocess
import sys
import unittest

from test_request_scope import Fixture


class Console(Fixture):
    def tool(self, name, *args, cwd=None):
        env = {k: v for k, v in os.environ.items() if k not in ("PYTHONUTF8", "PYTHONIOENCODING")}
        env.update(PYTHONUTF8="0", PYTHONIOENCODING="cp949")
        return subprocess.run([sys.executable, "-B", self.scripts / name, *map(str, args)], capture_output=True,
                              env=env, cwd=cwd, timeout=60)

    def test_every_command_line_tool_writes_utf8(self):
        for path in sorted(self.scripts.glob("*.py")):
            text = path.read_text(encoding="utf-8")
            if "argparse" in text:
                self.assertIn("reconfigure", text, path.name)

    def job(self):
        self.start()
        prog = importlib.import_module("edition.mapping_progress")
        notes = self.root / "brief.json"
        notes.write_text("{}", encoding="utf-8")
        return prog, notes

    def test_handoff_and_save_on_a_cp949_console(self):
        self.job()
        done = self.tool("mapping_progress.py", self.root, "--song", "1", "--handoff", "main")
        self.assertEqual(done.returncode, 0, done.stderr)
        packet = json.loads(done.stdout.decode("utf-8"))
        self.assertIn("\u2014", "".join(packet["guidance"]))
        done = self.tool("mapping_progress.py", self.root, "--song", "1", "--save", "brief", "--state", "working",
                         "--next", "\u99c6 \u2014 48")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout.decode("utf-8"))["1"]["brief"]["next"], "\u99c6 \u2014 48")

    def test_handoff_files_are_found_in_either_folder(self):
        self.job()
        def save(name, cwd):
            return self.tool("mapping_progress.py", self.root, "--song", "1", "--save", "brief", "--state", "working",
                             "--next", "Pause", "--file", name, cwd=cwd)
        done = save("chart/Expert.dat", self.work)
        self.assertEqual(done.returncode, 2)
        self.assertIn(b"No such file: chart", done.stderr)
        self.assertIn(self.root.name.encode(), done.stderr)
        (self.root / "chart").mkdir()
        (self.root / "chart" / "Expert.dat").write_text("{}", encoding="utf-8")
        for cwd in (self.scripts.parent, self.root):  # The documented examples start in the skill folder.
            done = save("chart/Expert.dat", cwd)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertIn("Expert.dat", json.dumps(json.loads(done.stdout.decode("utf-8"))["1"]["brief"]["read"]))
        (self.scripts.parent / "chart").exists() and self.fail("The example must not write into the skill")

    def test_the_lead_waits_for_the_merge_once_nothing_is_open(self):
        prog, notes = self.job()
        work = prog.Progress(self.root, "1")
        status = {r: {"state": "missing"} for r in ("chart", "stage", "package")}
        for text, row, waiting in (("합의 대기", "**2. ", ["agreement"]), ("Build", "**5. ", ["chart", "stage"])):
            step = work.step("main", dict(status, brief=dict(state="ready", next=text)))
            self.assertTrue(step["row"].startswith(row), step["row"])
            self.assertEqual(step["waitingFor"], waiting)

    def stage_audit(self):
        sys.path.insert(0, str(self.scripts))
        self.addCleanup(sys.path.remove, str(self.scripts))
        for name in ("stage_audit", "stage_cues"):
            sys.modules.pop(name, None)
        return importlib.import_module("stage_audit")

    def test_messages_name_the_cause(self):
        audit = self.stage_audit()
        row = dict(_difficulty="Expert", _beatmapFilename="Expert.dat", _noteJumpMovementSpeed=16)
        info = dict(_beatsPerMinute=120, _previewDuration=15, _environmentName="A", _difficultyBeatmapSets=[
            dict(_beatmapCharacteristicName="Standard", _difficultyBeatmaps=[row])])
        for change, name in ((dict(_previewDuration=14), "_previewDuration"), (dict(_environmentName="B"), "_environmentName")):
            with self.assertRaisesRegex(ValueError, name):
                audit.check_info(info, dict(info, **change), "Expert.dat")
        try:
            {}["track"]
        except KeyError as error:
            text = audit.plain(error)
        self.assertTrue(text.startswith("Unsupported"), text)
        self.assertIn("test_windows_console.py", text)
        self.assertEqual(audit.plain(ValueError("Source changed")), "Source changed")

    def test_chroma_may_stay_optional(self):
        audit = self.stage_audit()

        def info(**custom):
            row = dict(_difficulty="Expert", _beatmapFilename="Expert.dat", _noteJumpMovementSpeed=16)
            if custom:
                row["_customData"] = custom
            return dict(_beatsPerMinute=120, _difficultyBeatmapSets=[
                dict(_beatmapCharacteristicName="Standard", _difficultyBeatmaps=[row])])

        check = lambda a, b: audit.check_info(a, b, "Expert.dat")
        self.assertEqual(check(info(), info(_suggestions=["Chroma"])), {"Chroma"})
        self.assertEqual(check(info(_suggestions=["Chroma"]), info(_suggestions=["Chroma"])), {"Chroma"})
        self.assertEqual(check(info(_suggestions=["Chroma"]), info(_requirements=["Chroma"])), {"Chroma"})
        self.assertNotIn("Noodle Extensions", check(info(), info(_suggestions=["Noodle Extensions"])))
        with self.assertRaises(ValueError):
            check(info(_suggestions=["Chroma"]), info())
        with self.assertRaises(ValueError):
            check(info(), dict(info(), _songName="Renamed"))


class English(Console, unittest.TestCase):
    lang = "en"


class Korean(Console, unittest.TestCase):
    lang = "ko"


if __name__ == "__main__":
    unittest.main()
