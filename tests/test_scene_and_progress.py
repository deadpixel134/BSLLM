"""Exercise real review gates and interruptions without network, game or user data."""
import importlib
import json
from example_review import judge
from pathlib import Path
import unittest
from unittest.mock import patch

from test_request_scope import Fixture, build, save, digest


def movement(info, entries, files, *, part=0, repeats=1, unbound=False):
    name = f"chart-{part}.dat"
    data = json.loads(files[name])
    events = []
    env = [{"track": f"glyph-{i}"} for i in range(4)]
    for j in range(repeats):
        for i, x in enumerate((1, 2, 3, 6)):
            pos = [x * (-1)**j * (j+1), 7, 40]
            events.append(dict(b=2+4*j, t="AnimateTrack",
                               d=dict(track=f"glyph-{i}", duration=1, position=pos)))
    data["customData"] = dict(customEvents=events, environment=[] if unbound else env)
    files[name] = json.dumps(data).encode()


class Cases(Fixture):
    def setUp(self):
        super().setUp()
        self.prog = importlib.import_module("edition.mapping_progress")
        self.a = self.work / "brief.json"
        self.b = self.work / "chart.dat"
        self.c = self.work / "stage.dat"
        for p in (self.a, self.b, self.c):
            p.write_text(p.name, encoding="utf-8")

    def progress(self, key="1"):
        return self.prog.Progress(self.root, key)

    def test_only_factual_lyric_decisions(self):
        rows = self.start()
        first = rows["1"]
        for invalid in (dict(scenes=[]), dict(lyrics=None), dict(development=""),
                        dict(lyrics=dict(mode="stage", reason="Answer")), dict(scenes=[dict(beat=False)])):
            save(self.review, {**rows, "1": {**first, **invalid}})
            self.cli(ok=False)
        first["scenes"][0]["words"] = "cinema"
        first["lyrics"] = dict(mode="video", reason="Printed in the video")
        save(self.review, rows)
        self.cli(ok=False)
        first["scenes"][0]["words"] = "light:2"
        first["lyrics"]["mode"] = "stage"
        save(self.review, rows)
        self.cli(ok=False)

    def test_actual_words_track_and_time_in_every_variant(self):
        rows = self.start()
        row = rows["1"]
        row.update(lyrics=dict(mode="stage", reason="Question meets the reply", beat=2.5,
                               withWords="The door spells the reply", withoutWords="The hinge opens silently"),
                   scenes=[dict(beat=2.5, sound="Question", change="Frame opens",
                                target="track:glyph-1", words="track:glyph-0")])
        save(self.review, rows)
        self.cli()
        build(self.root / "7.zip")
        def edit(info, entries, files, bad=False):
            for i in range(3):
                movement(info, entries, files, part=i, unbound=(i == 2 and bad))
        build(self.root / "1.zip", edit=lambda *args: edit(*args, bad=True))
        self.assertIn("chart-2.dat", self.cli("--final", ok=False))
        build(self.root / "1.zip", edit=edit)
        judge(self)
        self.cli("--final")
        row["lyrics"]["beat"] = row["scenes"][0]["beat"] = 4
        save(self.review, rows)
        self.assertIn("missing scene evidence", self.cli("--final", ok=False))

    def test_mirror_scale_recurrence_requires_review_bound_to_package(self):
        rows = self.start()
        package = self.root / "1.zip"
        build(self.root / "7.zip")
        build(package, edit=lambda *args: movement(*args, repeats=7))
        self.assertIn("repetition.comparison", self.cli("--final", ok=False))
        rows["1"]["repetition"] = dict(sha256=digest(package.read_bytes()),
                                      comparison="The response switches sides when the second singer enters.")
        save(self.review, rows)
        judge(self)
        finding = self.cli("--final")["variants"]["1"][0]["repeatCandidates"][0]
        self.assertEqual((finding["returns"], finding["opposite"]), (7, 6))
        build(package, notes=51, edit=lambda *args: movement(*args, repeats=7))
        self.cli("--final", ok=False)

    def test_static_positions_with_scale_pulses(self):
        env = [{"track": f"p{i}", "position": [x, 8, 27], "localRotation": [0, 0, 90]}
               for i, x in enumerate([1, 2, 5])]
        events = [dict(b=j*2, t="AnimateTrack", d=dict(track=f"p{i}", duration=1,
                       scale=[[0, 0, 0, 0], [1, 1, 1, .5], [0, 0, 0, 1]]))
                  for i in range(3) for j in range(4)]
        chart = dict(customData=dict(environment=env, customEvents=events))
        self.assertEqual(self.sr.scene_review.timeline(chart)[1][0]["returns"], 4)

    def test_resume_a_single_worker_and_recheck_dependents(self):
        rows = self.start()
        job = self.progress()
        job.save("brief", "ready", "Assign both roles", [self.a])
        job.save("chart", "working", "Verse 2", [self.b], agent="one")
        job.save("stage", "ready", "Inspect chorus", [self.c], agent="two")
        job = self.progress()
        job.save("chart", "blocked", "Quota exhausted after bar 33")
        self.assertIn(str(self.b), self.progress().status()["chart"]["files"])
        self.assertEqual(self.progress().status()["stage"]["state"], "ready")
        with self.assertRaises(ValueError):
            self.progress().save("package", "ready", "Deliver")
        self.progress().save("chart", "ready", "Done", [self.b])
        self.assertEqual(self.progress().status()["chart"]["agent"], "one")
        z = self.root / "1.zip"
        build(z)
        judge(self, ["1"], existing=True)
        self.progress().save("package", "ready", "ZIP sent")
        self.assertEqual(self.progress().status()["package"]["state"], "ready")
        changed = json.loads(json.dumps(rows))
        changed["1"]["development"] = "Another contrast"
        save(self.review, changed)
        self.assertEqual(self.progress().status()["package"]["state"], "stale")
        save(self.review, rows)
        self.b.write_text("Changed", encoding="utf-8")
        states = self.progress().status()
        self.assertEqual([states[r]["state"] for r in ("brief", "chart", "stage", "package")],
                         ["ready", "stale", "ready", "stale"])
        self.assertNotIn("install", states)
        self.assertEqual(self.progress("7").status()["chart"]["state"], "missing")
        self.a.write_text("Updated source", encoding="utf-8")
        self.assertTrue(all(s["state"] == "stale" for s in self.progress().status().values()))

    def test_stage_resume_follows_lyrics_but_not_later_ratings(self):
        rows = self.start()
        job = self.progress()
        job.save("brief", "ready", "Start", [self.a])
        job.save("chart", "ready", "Compare the first chorus", [self.b])
        rows["1"].pop("lyrics")
        save(self.review, rows)
        with self.assertRaises(ValueError):
            self.progress().save("stage", "ready", "Inspect text", [self.c])
        rows["1"]["lyrics"] = dict(mode="instrumental", reason="Only strings")
        save(self.review, rows)
        self.progress().save("stage", "ready", "Inspect strings", [self.c])
        rows["1"].update(ratings={}, repetition={"comparison": "Updated during the merge"})
        save(self.review, rows)
        self.assertEqual(self.progress().status()["stage"]["state"], "ready")
        rows["1"]["lyrics"]["reason"] = "Vocal in the bridge"
        save(self.review, rows)
        states = self.progress().status()
        self.assertEqual(states["chart"]["state"], "ready")
        self.assertEqual(states["stage"]["state"], "stale")

    def test_atomic_interruption_and_scope(self):
        self.intent["task"] = "stage-only"
        self.start()
        job = self.progress()
        job.save("brief", "ready", "Review only the stage", [self.a], roles=["stage"])
        job.save("stage", "working", "Bar 4", [self.c])
        with patch.object(Path, "replace", side_effect=OSError("stopped")):
            with self.assertRaises(OSError):
                job.save("stage", "ready", "Done", [self.c])
        self.assertEqual(self.progress().status()["stage"]["next"], "Bar 4")
        with self.assertRaises(ValueError):
            job.save("chart", "working", "Extra role")
        with self.assertRaises(ValueError):
            job.save("brief", "ready", "Accidental reset", [self.a])
        with self.assertRaises(ValueError):
            self.progress("14")
        self.assertFalse(any(job.root.glob("*.tmp")))

    def test_install_checkpoint_needs_exact_files(self):
        self.intent.update(delivery="install", task="stage-only")
        self.start()
        job = self.progress()
        job.save("brief", "ready", "Stage", [self.a], roles=["stage"])
        job.save("stage", "ready", "Finish", [self.c], agent="artist")
        z = self.root / "1.zip"
        folder = self.work / "installed"
        folder.mkdir()
        generated = build(z)
        for k, data in generated.items():
            (folder/k).write_bytes(data)
        judge(self, ["1"], existing=True)
        job = self.progress()
        job.save("package", "ready", "Verify")
        with self.assertRaises(ValueError):
            self.progress().save("install", "ready", "Complete")
        save(self.root / "1.zip.installed.json", dict(folder=str(folder), zipSHA256=digest(z.read_bytes()),
                                                     files={k: digest(v) for k, v in generated.items()}))
        self.progress().save("install", "ready", "Complete")
        self.assertEqual(self.progress().status()["install"]["state"], "ready")
        (folder/"chart-0.dat").write_bytes(b"manual edit")
        self.assertEqual(self.progress().status()["install"]["state"], "stale")


class English(Cases, unittest.TestCase):
    lang = "en"


class Korean(Cases, unittest.TestCase):
    lang = "ko"


if __name__ == "__main__":
    unittest.main()
