"""Offline scope, media and chart contracts in both packaged editions."""
import contextlib
import hashlib
import importlib
import io
import json
from example_review import enroll, judge
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import types
import unittest
from unittest.mock import patch
from zipfile import ZipFile


def save(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def source(key):
    return dict(kind="audio", audio=f"music-{key}.ogg", video=None, zip=f"{key}.zip")


def scene(take="A"):
    return dict(lyrics=dict(mode="instrumental", reason="Only a drum and bass line"),
                development=f"The pulse stays with the drum in take {take}.",
                scenes=[dict(beat=0, sound="First drum", change="Side lights come on", target="light:2")])


def build(path, labels=("Expert+", "Expert++", "Tech"), *, version=2, notes=50, edit=None):
    files = {"cover.png": b"cover", "song.ogg": b"music"}
    diffs = []
    for index, label in enumerate(labels):
        slot = ("Hard", "Expert", "ExpertPlus", "Normal")[index]
        filename = f"chart-{index}.dat"
        if version == 2:
            diffs.append(dict(_difficulty=slot, _beatmapFilename=filename, _noteJumpMovementSpeed=16,
                              _customData={"_difficultyLabel": label}))
        else:
            diffs.append(dict(difficulty=slot, beatmapDataFilename=filename, characteristic="Standard",
                              noteJumpMovementSpeed=16, lightshowDataFilename="lights.dat",
                              customData={"difficultyLabel": label}))
        chart = dict(version="3.3.0", colorNotes=[dict(b=n / 4, x=(n + index) % 4, y=0, c=n % 2, d=1)
                                                 for n in range(notes)], bombNotes=[{"b": 3}], basicBeatmapEvents=[dict(b=0, et=2, i=1)])
        files[filename] = json.dumps(chart).encode()
    if version == 2:
        info = dict(_version="2.1.0", _songFilename="song.ogg", _coverImageFilename="cover.png",
                    _difficultyBeatmapSets=[dict(_beatmapCharacteristicName="Standard",
                                                 _difficultyBeatmaps=diffs)])
    else:
        info = dict(version="4.0.0", difficultyBeatmaps=diffs, coverImageFilename="cover.png",
                    audio=dict(songFilename="song.ogg", audioDataFilename="audio.dat"))
        files.update({"lights.dat": b'{"version":"4.0.0"}', "audio.dat": b'{"version":"4.0.0"}'})
    if edit:
        edit(info, diffs, files)
    files["Info.dat"] = json.dumps(info).encode()
    with ZipFile(path, "w") as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return files


class Fixture:
    def setUp(self):
        self.work = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.root = self.work / "delivery"
        self.root.mkdir()
        self.scripts = Path(__file__).resolve().parents[1] / self.lang / "beat-saber-mapping/scripts"
        package = types.ModuleType("edition")
        package.__path__ = [str(self.scripts)]
        self.enterContext(patch.dict(sys.modules, {"edition": package}))
        self.sr = importlib.import_module("edition.stage_review")
        self.scope = self.root / "request-scope.json"
        self.sources = self.root / "stage-sources.json"
        self.review = self.root / "stage-review.json"
        self.tracks = {"1": source(1), "7": source(7), "14": {"exclude": "Already mapped"}}
        self.intent = dict(mode="unattended", delivery="zip", items={str(i): [f"music-{i}.ogg"]
                                                                    for i in (1, 7, 14)}, exclude=["14"],
                           variants=["Expert+", "Expert++", "Tech"])

    def cli(self, *args, ok=True):
        stream = io.StringIO()
        with patch.object(sys, "argv", ["stage_review.py", str(self.root), *map(str, args)]), \
                contextlib.redirect_stdout(stream), contextlib.redirect_stderr(stream):
            try:
                status = self.sr.main()
            except SystemExit as e:
                status = e.code
        self.assertEqual(status in (None, 0), ok, stream.getvalue())
        return json.loads(stream.getvalue()) if ok else stream.getvalue()

    def start(self):
        save(self.scope, self.intent)
        save(self.sources, self.tracks)
        self.cli("--init", "--unattended")
        rows = json.loads(self.review.read_text(encoding="utf-8"))
        for row in rows.values():
            row.update(**scene(row["source"]), decision="na", reason="Only music", stage="Pulse with drums")
        save(self.review, rows)
        return rows


class Workflow(Fixture):
    def test_first_omission_and_wrong_mode(self):
        save(self.scope, self.intent)
        save(self.sources, {"1": source(1), "14": self.tracks["14"]})
        self.cli("--init", "--unattended", ok=False)
        save(self.sources, self.tracks)
        self.cli("--init", ok=False)
        self.assertFalse(self.review.exists())
        self.start()
        save(self.scope, {**self.intent, "mode": "interactive"})
        self.cli(ok=False)
        self.scope.unlink()
        self.cli(ok=False)

    def test_per_video_coverage_and_bounds(self):
        self.tracks["1"].update(kind="mv", video="a.mp4", videos=["b.mp4"])
        self.intent["items"]["1"].extend(["a.mp4", "b.mp4"])
        for name in ("a.mp4", "b.mp4"):
            (self.root / name).write_bytes(name.encode())

        def inspect(path, name):
            data = path.read_bytes()
            return dict(source=self.sr.stage_media.key(name), path=str(path), sha256=digest(data),
                        width=64, height=64, bytes=len(data), duration=2.0)

        with patch.object(self.sr.stage_media, "inspect", side_effect=inspect):
            rows = self.start()
            first = rows["1"]
            first.update(decision="reference", mvChanges="No big change", comparison="The cut skips drums", edit="different",
                         scene="First only", at=0.5)
            save(self.review, rows)
            self.cli(ok=False)
            for obs in first["observations"]:
                obs.update(at=0.5, mapAt=1.0, scene="Amber on the downbeat", edit="different")
            save(self.review, rows)
            self.cli()
            a, b = first["observations"]
            for invalid in [[a], [a, a], [a, dict(b, at=80.25)], [a, dict(b, at=2.0)],
                            [dict(a, mapAt=-1), b], [a, dict(b, sha256="b"*64)]]:
                save(self.review, {**rows, "1": {**first, "observations": invalid}})
                self.cli(ok=False)
            save(self.review, rows)
            (self.root / "a.mp4").write_bytes(b"other")
            self.cli(ok=False)
            self.cli("--fetch")
            again = json.loads(self.review.read_text(encoding="utf-8"))
            backup, = self.root.glob("stage-review.previous-*.json")
            self.assertEqual(json.loads(backup.read_text(encoding="utf-8")), rows)
            self.assertEqual(again["1"]["decision"], "pending")
            self.assertNotEqual(again["1"]["observations"][0].get("scene"), a["scene"])
            self.assertEqual(again["1"]["observations"][1], b)
            self.assertEqual(again["7"], rows["7"])
            self.tracks["1"].update(video="b.mp4", videos=["a.mp4"])
            save(self.sources, self.tracks)
            self.cli("--refresh", "--unattended")
            reordered = json.loads(self.review.read_text(encoding="utf-8"))
            self.assertEqual(reordered["1"]["observations"][0], b)
            self.assertEqual(reordered["1"]["decision"], "pending")
            self.assertEqual(reordered["7"], rows["7"])
            self.tracks["1"].update(audio="new.ogg")
            self.intent["items"]["1"][0] = "new.ogg"
            save(self.scope, self.intent)
            save(self.sources, self.tracks)
            self.cli("--refresh", "--unattended")
            replaced = json.loads(self.review.read_text(encoding="utf-8"))
            self.assertFalse(replaced["1"]["observations"][0]["scene"])

    def test_missing_evidence_and_wrong_delivery(self):
        path = self.root / "1.zip"
        build(path)
        with self.assertRaises(ValueError):
            self.sr.for_install(path, False)
        self.assertIsNone(self.sr.for_install(path, False, existing_map=True))
        self.start()
        build(self.root / "7.zip")
        judge(self)
        self.cli("--final")
        with self.assertRaises(ValueError):
            self.sr.for_install(path, True)
        with self.assertRaises(ValueError):
            self.sr.for_install(path, False, existing_map=True)

    def test_capture_independent_numbered_list_and_22_packages(self):
        original = self.root / "request.txt"
        original.write_text("| # | Title | Link | Type |\n|---|---|---|---|\n" + "".join(
            f"| {i} | Track | music-{i}.ogg |  |\n" for i in range(1, 24)), encoding="utf-8")
        opts = ("--capture", original, "--mode", "unattended", "--delivery", "zip",
                "--exclude", "14", "--variants", "Expert+", "Expert++", "Tech")
        response = self.cli(*opts)
        self.assertEqual((response["requested"], response["active"]), (23, 22))
        self.cli(*opts, ok=False)
        tracks = {str(i): source(i) for i in range(1, 24)}
        tracks["14"] = self.tracks["14"]
        save(self.sources, {k: v for k, v in tracks.items() if k != "7"})
        self.cli("--init", "--unattended", ok=False)
        save(self.sources, tracks)
        self.cli("--init", "--unattended")
        rows = json.loads(self.review.read_text(encoding="utf-8"))
        for key, row in rows.items():
            row.update(**scene(row["source"]), decision="na", reason="Audio only", stage="Color change at chorus")
            build(self.root / tracks[key]["zip"])
        save(self.review, rows)
        judge(self)
        result = self.cli("--final")
        self.assertEqual((result["songs"], result["variantCount"], result["excluded"]), (22, 66, ["14"]))
        build(self.root / "14.zip")
        self.cli("--final", ok=False)

    def test_capture_edited_recording_and_link_alias(self):
        original = self.work / "songs.tsv"
        original.write_text("#\tSong\tLink\tType\n1\tA\t[video](https://youtu.be/VideoTest04)"
                            "\tshort · [full](https://www.youtube.com/watch?v=VideoTest01)\n",
                            encoding="utf-8")
        self.cli("--capture", original, "--mode", "interactive", "--delivery", "zip")
        track = dict(kind="mv", audio="VideoTest01", video="VideoTest04", zip="01.zip")
        save(self.sources, {"1": {**track, "kind": "audio", "video": None}})
        self.cli("--init", ok=False)
        scope = json.loads(self.scope.read_text(encoding="utf8"))
        save(self.scope, {**scope, "audio": {"1": "VideoTest01"}})
        save(self.sources, {"1": {**track, "audio": "VideoTest04", "video": "VideoTest01"}})
        self.cli("--init", ok=False)
        save(self.sources, {"1": track})
        self.cli("--init")

    def test_invalid_capture_creates_no_partial_record(self):
        for raw in ["1 | song | audio\n1 | duplicate | second\n",
                    "1 | song | audio\n2. unrecognized row\n", "", "1 | A |"]:
            original = self.work / "broken.txt"
            original.write_text(raw, encoding="utf-8")
            self.cli("--capture", original, "--mode", "interactive", "--delivery", "zip", ok=False)
            self.assertFalse(self.scope.exists())

    def test_explicit_prohibition_preserves_mode_and_skips_fetch(self):
        self.intent["downloads"] = "forbid"
        self.tracks["1"].update(kind="mv", video="VideoTest01")
        self.intent["items"]["1"].append("VideoTest01")
        save(self.scope, self.intent)
        save(self.sources, self.tracks)
        with patch.object(self.sr.stage_media, "acquire") as acquire:
            self.cli("--init", "--unattended", ok=False)
            self.cli("--init")
            self.cli("--fetch", ok=False)
            rows = json.loads(self.review.read_text(encoding="utf-8"))
            rows["1"].update(**scene("1"), decision="defer", reason="No playback", blocker="Downloads forbidden",
                             stage="Keep drum accents", fallback="Lights only")
            rows["7"].update(**scene("7"), decision="na", reason="Audio", stage="Light changes")
            save(self.review, rows)
            self.assertEqual(self.cli()["mode"], "unattended")
            acquire.assert_not_called()

    def test_refresh_retains_only_unchanged_inputs(self):
        before = self.start()
        self.tracks["7"]["audio"] = "replacement.ogg"
        self.intent["items"]["7"] = ["replacement.ogg"]
        save(self.scope, self.intent)
        save(self.sources, self.tracks)
        self.cli(ok=False)
        self.cli("--refresh", ok=False)
        self.cli("--refresh", "--unattended")
        after = json.loads(self.review.read_text(encoding="utf-8"))
        self.assertEqual(after["1"], before["1"])
        self.assertEqual(after["7"]["decision"], "pending")
        backup, = self.root.glob("stage-review.previous-*.json")
        self.assertEqual(json.loads(backup.read_text(encoding="utf-8")), before)
        self.cli(ok=False)

    def test_labels_slots_files_and_versions(self):
        self.start()
        path = self.root / "1.zip"
        build(self.root / "7.zip", version=4)
        build(path)
        judge(self)
        self.assertEqual(self.cli("--final")["variantCount"], 6)
        build(path, labels=("Tech", "Expert++"))
        self.cli("--final", ok=False)
        build(path, labels=("Tech", "Expert++", "Tech"))
        self.cli("--final", ok=False)
        for edit in [
            lambda _, d, f: d[1].update(_difficulty="Hard"),
            lambda _, d, f: d[2].update(_beatmapFilename="chart-1.dat"),
            lambda _, d, f: f.pop("chart-0.dat"),
            lambda _, d, f: f.update({"chart-0.dat": b"{}"}),
            lambda _, d, f: f.update({"request-scope.json": b"{}"}),
            lambda _, d, f: f.update({"stage-review.previous-old.json": b"{}"}),
            lambda _, d, f: f.update({"chart-1.dat": b'{"version":"3.0.0","colorNotes":[]}'}),
        ]:
            build(path, edit=edit)
            self.cli("--final", ok=False)

    def test_chart_only_uses_separate_packages_and_no_stage_decision(self):
        self.intent.update(task="chart", mode="interactive", delivery="install")
        self.intent["items"]["1"].append("a.mp4")
        self.tracks["1"].update(kind="mv", video="a.mp4")
        save(self.scope, self.intent)
        save(self.sources, self.tracks)
        self.cli("--init")
        rows = json.loads(self.review.read_text(encoding="utf8"))
        self.assertNotIn("decision", rows["1"])
        self.cli(ok=False)
        rows["1"]["observations"][0].update(at=0, mapAt=1, duration=2, scene="Downbeat", edit="different")
        save(self.review, rows)
        self.assertEqual(self.cli()["songs"], 2)
        delivery = self.work / "maps"
        delivery.mkdir()
        for name in ("1.zip", "7.zip"):
            build(delivery / name)
        self.cli("--final", ok=False)
        self.cli("--final", "--packages", self.root, ok=False)
        judge(self, packages=delivery)
        self.assertEqual(self.cli("--final", "--packages", delivery)["variantCount"], 6)
        self.assertEqual(self.sr.for_install(delivery / "1.zip", False,
                                             chart_review=self.root)["decision"], "chart")

    def test_actual_requirements_beyond_a_forecast(self):
        self.intent.update(requirements={"Expert++": {"minNps": 5, "stars": [7.4, 10]}})
        rows = self.start()
        for key in rows:
            files = build(self.root / f"{key}.zip")
            rows[key]["ratings"] = {"Expert++": dict(estimate=[7.4, 10], basis="Test estimate",
                                                     njs=16, sha256=digest(files["chart-1.dat"]))}
        with patch.object(self.sr.chart_checks, "audio_duration", return_value=10):
            save(self.review, rows)
            judge(self)
            self.assertEqual(self.cli("--final")["variantCount"], 6)
            old = rows["1"]["ratings"]["Expert++"]
            # A range that only touches the request passes with a warning for the user.
            rows["1"]["ratings"]["Expert++"] = {**old, "estimate": [6.2, 7.5]}
            save(self.review, rows)
            judge(self)
            self.assertTrue(any("7.4" in w for w in self.cli("--final")["variants"]["1"][1]["warnings"]))
            for change in [dict(estimate=[6.2, 7.3]), dict(estimate=[10.1, 11]), dict(estimate=None),
                           dict(estimate=[7.4, 7.2]), dict(njs=12), dict(sha256="0"*64), dict(basis="")]:
                rows["1"]["ratings"]["Expert++"] = {**old, **change}
                save(self.review, rows)
                self.cli("--final", ok=False)
            files = build(self.root / "1.zip", notes=49)
            rows["1"]["ratings"]["Expert++"] = {**old, "sha256": digest(files["chart-1.dat"])}
            save(self.review, rows)
            self.assertIn("missed", self.cli("--final", ok=False))

    def test_no_invented_assessment_or_rounded_confirmation(self):
        gap = self.sr.chart_checks.difficulty_gap

        def run(*args):
            stream = io.StringIO()
            with patch.object(sys, "argv", ["difficulty_gap.py", "--json", *args]), \
                    contextlib.redirect_stdout(stream):
                gap.main()
            return json.loads(stream.getvalue())

        for value, expected in [("4.5", True), ("4.5001", False), ("5.5", True), ("5.4999", False)]:
            result = run("--stars", "5", "5", "--estimate", value)
            self.assertEqual(result["confirmationRequired"], expected)
        missing = run("--required-stars", "7.4", "10", "--min-nps", "5")
        self.assertFalse(missing["requirementsMet"])
        self.assertEqual(missing["requirements"], {"stars": "unknown", "average": "unknown"})
        self.assertIn("--estimate", missing["note"])   # The target range alone compares nothing.
        self.assertNotIn("note", run("--stars", "5", "5", "--estimate", "5"))
        for nps, stars, value in [("499", "7.4", False), ("500", "7.4", True), ("510", "10.1", False)]:
            self.assertEqual(run("--required-stars", "7.4", "10", "--min-nps", "5", "--actual-average",
                                 nps, "100", "--estimate", stars)["requirementsMet"], value)

    def test_v2_v3_v4_exclude_nonplayable_notes(self):
        count = self.sr.chart_checks.playable_count
        self.assertEqual(count({"_version": "2.2.0", "_notes": [
            {"_type": 0}, {"_type": 3}, {"_type": 1, "_customData": {"_fake": True}}]}, "v2"), 1)
        self.assertEqual(count({"version": "3.3.0", "colorNotes": [
            {"c": 0}, {"c": 1, "customData": {"interactable": False}}], "bombNotes": [{}]}, "v3"), 1)
        self.assertEqual(count({"version": "4.0.0", "colorNotes": [{"b": 1}], "colorNotesData": [{}]},
                               "v4"), 1)
        with self.assertRaises(ValueError):
            count({"version": "4.0.0", "colorNotes": [{"i": 3}], "colorNotesData": [{}]}, "v4")

    def test_nested_capture_rebases_inputs_and_honors_explicit_roles(self):
        listing = self.work / "songs.txt"
        listing.write_text("1 | Track | audio mix.ogg | first.mp4\n7 | Shared | VideoTest01\n",
                           encoding="utf8")
        self.cli("--capture", listing, "--mode", "interactive", "--delivery", "zip")
        scope = json.loads(self.scope.read_text(encoding="utf-8"))
        self.assertEqual(scope["items"], {"1": ["../audio mix.ogg", "../first.mp4"], "7": ["VideoTest01"]})
        self.assertEqual(scope["listSHA256"], digest(listing.read_bytes()))
        scope["videos"] = {"7": ["VideoTest01"]}
        save(self.scope, scope)
        tracks = {"1": dict(audio="../audio mix.ogg", kind="mv", video="../first.mp4", zip="1.zip"),
                  "7": dict(audio="VideoTest01", kind="audio", video=None, zip="7.zip")}
        save(self.sources, tracks)
        self.cli("--init", ok=False)
        tracks["7"].update(video="https://youtu.be/VideoTest01", kind="other", required=True)
        save(self.sources, tracks)
        self.cli("--init", ok=False)
        tracks["7"].pop("required")
        save(self.sources, tracks)
        self.cli("--init")
        self.assertEqual(len(json.loads(self.review.read_text(encoding="utf8"))["7"]["observations"]), 1)

    def test_local_files_still_verified_with_explicit_ban(self):
        clip = self.work / "first.mp4"
        raw = b"synthetic"
        clip.write_bytes(raw)
        self.intent.update(downloads="forbid")
        self.tracks["1"].update(kind="mv", video="../first.mp4", required=True)
        self.intent.update(playback=["1"])
        self.intent["items"]["1"].append("../first.mp4")
        save(self.scope, self.intent)
        save(self.sources, self.tracks)
        receipt = dict(source=self.sr.stage_media.key("../first.mp4"), path=str(clip), sha256=digest(raw),
                       width=64, height=64, duration=2, bytes=len(raw))
        with patch.object(self.sr.stage_media, "download") as download, \
                patch.object(self.sr.stage_media, "inspect", return_value=receipt):
            self.cli("--init")
            rows = json.loads(self.review.read_text(encoding="utf-8"))
            self.assertTrue(rows["1"]["unattended"])
            self.assertEqual(rows["1"]["media"], [receipt])
            rows["1"].update(**scene("1"), decision="use", reason="Sync", stage="Cinema and light", comparison="Color cue",
                             fallback="Lights", offsetMs=0, sync=[[0, 0], [1, 1], [2, 2]])
            rows["7"].update(**scene("7"), decision="na", reason="Only music", stage="Pulse")
            save(self.review, rows)
            self.cli(ok=False)
            obs = rows["1"]["observations"][0]
            obs.update(scene="Cue", at=0.5, mapAt=0.5, edit="same")
            save(self.review, rows)
            self.cli()

            def add_video(value):
                config = json.dumps(dict(videoFile="first.mp4", offset=0)).encode()
                build(self.root / "1.zip", edit=lambda _, d, f: f.update(
                    {"cinema-video.json": config, "first.mp4": value}))

            build(self.root / "7.zip")
            add_video(b"wrong clip")
            self.cli("--final", ok=False)
            add_video(raw)
            judge(self)
            self.cli("--final")
            rows["1"]["media"][0]["duration"] = 90
            save(self.review, rows)
            self.cli(ok=False)
            self.cli("--refresh")
            self.cli(ok=False)
            download.assert_not_called()

    def test_review_upgrade_preserves_old_evidence_without_silent_pass(self):
        save(self.scope, self.intent)
        save(self.sources, self.tracks)
        prior = {"1": dict(decision="na", reason="Music", stage="Lights", source="legacy")}
        save(self.review, prior)
        self.cli(ok=False)
        self.cli("--refresh", "--unattended")
        saved, = self.root.glob("stage-review.previous-*.json")
        self.assertEqual(json.loads(saved.read_text(encoding="utf-8")), prior)
        self.assertEqual({r["decision"] for r in json.loads(
            self.review.read_text(encoding="utf-8")).values()}, {"pending"})
        self.cli(ok=False)

    def test_duplicate_chart_content_and_unsafe_members(self):
        self.start()
        build(self.root / "7.zip")
        for edit in [
            lambda _, d, f: f.update({"chart-1.dat": b"\n" + f["chart-0.dat"]}),
            lambda _, d, f: f.update({"chart-1.dat": json.dumps({
                **json.loads(f["chart-0.dat"]), "basicBeatmapEvents": [{"b": 4, "et": 1}]}).encode()}),
            lambda _, d, f: f.update({"extra.zip": b"x"}),
            lambda _, d, f: f.update({"test.ps1": b"x"}),
            lambda _, d, f: f.update({"empty": b""}),
            lambda _, d, f: f.update({"a/b": b"x"}),
            lambda _, d, f: f.update({"COVER.PNG": b"x"}),
            lambda _, d, f: f.update({"chart-0.dat": b'{"version":"3.3.0","colorNotes":[{"c":3}]}'}),
        ]:
            build(self.root / "1.zip", edit=edit)
            self.cli("--final", ok=False)
        build(self.root / "1.zip")
        judge(self)
        self.cli("--final")

    def test_banned_remote_and_supplied_local_for_chart_only(self):
        self.intent.update(downloads="forbid", task="chart")
        self.tracks["1"].update(kind="other", video="VideoTest01", videos=["a.mp4"])
        self.intent["items"]["1"].extend(["VideoTest01", "a.mp4"])
        raw = b"local"
        clip = self.root / "a.mp4"
        clip.write_bytes(raw)
        save(self.scope, self.intent)
        save(self.sources, self.tracks)
        with patch.object(self.sr.stage_media, "download") as download, \
                patch.object(self.sr.stage_media, "inspect", return_value=dict(
                    source=self.sr.stage_media.key("a.mp4"), path=str(clip), sha256=digest(raw),
                    width=64, height=64, duration=2, bytes=len(raw))):
            self.cli("--init")
            rows = json.loads(self.review.read_text(encoding="utf8"))
            self.assertEqual(len(rows["1"]["media"]), 1)
            self.cli(ok=False)
            rows["1"]["observations"][0].update(scene="Cue", edit="same", at=0, mapAt=0)
            save(self.review, rows)
            self.cli(ok=False)
            rows["1"]["blocker"] = "Cannot view remote footage due to explicit restriction"
            save(self.review, rows)
            self.cli()
            download.assert_not_called()

    def test_prior_forecast_cannot_be_approved_by_delegation(self):
        self.intent.update(delegated=["all"], delivery="install",
                           forecasts={"1": {"Expert++": {"average": [5, 5], "stars": [7, 8]}}})
        rows = self.start()
        build(self.root / "7.zip")
        path = self.root / "1.zip"
        build(path, notes=55)
        flow = importlib.import_module("edition.mapping_progress")
        for key in ("1", "7"):
            enroll(self, flow, key, self.root / f"{key}.zip", rows[key])
        with patch.object(self.sr.chart_checks, "audio_duration", return_value=10):
            error = self.cli("--final", ok=False)
            self.assertIn("confirmation required", error)
            with self.assertRaises(ValueError):
                self.sr.for_install(path, True)
            token = error.split("keep=")[-1].split()[0]
            rows["1"]["approvedGaps"] = {"Expert++": {"keep": token}}
            save(self.review, rows)
            self.cli("--final", ok=False)
            rows["1"]["approvedGaps"]["Expert++"]["basis"] = "Fixture explicitly kept this difference"
            save(self.review, rows)
            judge(self)
            result = self.cli("--final")
            chart = result["variants"]["1"][1]
            self.assertEqual(chart["forecast"]["average"]["gap"], 0.1)
            self.assertEqual(chart["forecast"]["stars"]["relation"], "unknown")
            self.assertEqual(chart["approvedGap"], token)
            self.assertEqual(self.sr.for_install(path, True)["variants"][1]["approvedGap"], token)
            build(path, notes=56)
            self.cli("--final", ok=False)
            build(path, notes=54)
            judge(self)
            self.assertNotIn("approvedGap", self.cli("--final")["variants"]["1"][1])
            self.intent["forecasts"]["1"]["Expert++"]["peak"] = [8, 8]
            save(self.scope, self.intent)
            build(path, notes=50, edit=lambda info, d, f: info.update(_beatsPerMinute=120))
            judge(self)
            result = self.cli("--final")
            self.assertEqual(result["variants"]["1"][1]["peakNps"], 8)
            self.assertEqual(result["variants"]["1"][1]["peakStartSeconds"], 0)

    def test_peak_timeline_accounts_for_tempo_changes_and_boundaries(self):
        check = self.sr.chart_checks.peak_window
        # At 120 BPM beats 0..9 fall inside [0,5). Beat 10 is the next window.
        self.assertEqual(check(range(11), {}, {"_beatsPerMinute": 120}, None), (0, 10))
        self.assertEqual(check(range(12), {"bpmEvents": [{"b": 2, "m": 120}]},
                               {"_beatsPerMinute": 60}, None), (2, 10))
        timing = dict(songFrequency=100, bpmData=[dict(eb=2, ei=200), dict(sb=2, eb=16, si=200, ei=900)])
        self.assertEqual(check(range(12), {}, {}, timing), (2, 10))
        with self.assertRaises(ValueError):
            check([18], {}, {}, timing)
        with self.assertRaises(ValueError):
            check([1], {"_customData": {"_BPMChanges": [{}]}}, {"_beatsPerMinute": 60}, None)


    def test_audio_and_media_resolve_the_same_system_binary(self):
        levels = importlib.import_module("edition.map_loudness")
        with patch.object(levels, "binary", return_value="system-ffmpeg") as system:
            self.assertEqual(levels.ffmpeg_path("explicit"), "explicit")
            system.assert_not_called()
            self.assertEqual(levels.ffmpeg_path(), "system-ffmpeg")
            system.assert_called_once_with("ffmpeg")


class English(Workflow, unittest.TestCase):
    lang = "en"


class Korean(Workflow, unittest.TestCase):
    lang = "ko"


if __name__ == "__main__":
    unittest.main()
