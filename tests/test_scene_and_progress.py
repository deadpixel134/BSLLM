"""Exercise real review gates and interruptions without network, game or user data."""
import contextlib
import importlib
import io
import json
from example_review import enroll, judge, lyric_files, register
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from zipfile import ZipFile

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
    entries[part].setdefault("_customData", {})["_requirements"] = ["Chroma"]


class Cases(Fixture):
    def setUp(self):
        super().setUp()
        self.prog = importlib.import_module("edition.mapping_progress")
        self.a = self.work / "brief.json"
        self.b = self.work / "chart.dat"
        self.c = self.work / "stage.dat"
        for p in (self.a, self.b, self.c):
            p.write_text(p.name, encoding="utf-8")
        self.b.write_text(json.dumps(dict(version="3.3.0", colorNotes=[dict(b=4, x=1, y=0, c=0, d=1)])), encoding="utf-8")

    def progress(self, key="1"):
        return register(self.prog.Progress(self.root, key), self.root, b"music")

    def start(self):
        rows = super().start()
        for key in ("1", "7"):
            self.lyric_record((), None, key)
        return rows

    def lyric_record(self, sung, shown, key="1", **extra):
        lyric_files(self.root, key + ".zip", b"music", sung, shown, **extra)

    def test_rendered_bundle_must_match_package_and_explicit_asset_references(self):
        # Test metadata and handoffs only. No real game or assets.
        import hashlib
        q = self.sr.quality_review
        archive = self.root / "scene.zip"
        bundle = self.work / "bundleWindows2021.vivify"
        log = self.work / "bundle-check.json"
        raw = b"UnityFS\x00mock-bundle"
        prefab = "assets/plaza/clock.prefab"
        material = "assets/plaza/face.mat"

        def check(*, crc=234, prefix="assets/", proof=True, handed=True, packaged=True,
                  data=raw, entries=None, digest=None):
            def edit(info, diffs, files):
                info["_customData"] = {"_assetBundle": {"_windows2021": crc}}
                if packaged:
                    files[bundle.name] = data
                # A typo in only the last difficulty must still be noticed.
                name = "chart-2.dat"
                chart = json.loads(files[name])
                chart["customData"] = dict(customEvents=[
                    dict(b=0, t="InstantiatePrefab", d=dict(asset=prefab)),
                    dict(b=2, t="SetMaterialProperty", d=dict(asset=prefix+"plaza/face.mat"))])
                files[name] = json.dumps(chart).encode()
            files = build(archive, edit=edit)
            targets = {}
            for name, value in files.items():
                if name.startswith("chart-") or (name == bundle.name and handed):
                    path = self.work / name
                    path.write_bytes(value)
                    targets[str(path)] = hashlib.sha256(value).hexdigest()
            if proof:
                save(log, dict(sha256=digest or hashlib.sha256(data).hexdigest(),
                               crc=234, entries=entries if entries is not None else [prefab, material]))
                targets[str(log)] = hashlib.sha256(log.read_bytes()).hexdigest()
            return q.merged_files({"stage": dict(files=targets)}, ["stage"], archive)

        check()
        for case in [dict(crc=235), dict(crc=True), dict(prefix="assets/x/"), dict(proof=False),
                     dict(handed=False), dict(data=b"truncated"), dict(digest="d"*64),
                     dict(entries=[material]), dict(entries=[])]:
            with self.subTest(case=case), self.assertRaises(ValueError):
                check(**case)
        # A reviewed bundle that is missing from the actual archive.
        bundle.write_bytes(raw)
        with self.assertRaises(ValueError):
            check(packaged=False)

    def test_shared_passages_group_all_blocks_at_a_time(self):
        first, second = self.work/"a.zip", self.work/"b.zip"
        def fixture(tweak):
            def alter(info, descriptors, files):
                for i in range(len(descriptors)):
                    key = f"chart-{i}.dat"
                    # Twelve attacks. At beat 5 there are two colours on the same beat.
                    notes = [dict(b=n+tweak, c=n%2, x=n%4, y=0, d=n%2) for n in range(12)]
                    notes.append(dict(b=5+tweak, c=0, x=0, y=1, d=3, a=10 if i else 0))
                    data = json.loads(files[key])
                    data["colorNotes"] = notes[::-1] if tweak else notes
                    files[key] = json.dumps(data).encode()
            return alter
        build(first, edit=fixture(0))
        build(second, version=4, edit=fixture(8))
        fn = self.sr.pattern_review.shared_passages
        r = fn([("a", "1", first), ("b", "2", second)])
        self.assertEqual([m["firstBeat"] for m in r["shared"][0]], [0, 8])
        self.assertEqual(r["charts"]["a"]["pairs"][0]["sharedTimes"], 12)
        self.assertEqual(r["charts"]["a"]["pairs"][0]["sameBlocksAtTime"], 11)
        self.assertFalse(fn([("a", "1", first), ("b", "1", second)])["shared"])
        with self.assertRaises(ValueError):
            fn([("a", "1", first), ("a", "2", second)])

    def test_legacy_and_separate_note_data_and_short_passages(self):
        pr = self.sr.pattern_review
        old = dict(_version="2.0.0", _notes=[dict(_time=1, _type=0, _cutDirection=5), dict(_time=1, _type=3)])
        new = dict(version="4.0.0", colorNotes=[dict(b=1, i=0)], colorNotesData=[dict(d=5)])
        self.assertEqual(pr.attack_rows(old, "a"), pr.attack_rows(new, "b"))
        new["colorNotesData"][0]["a"] = "unknown"
        self.assertIsNone(pr.attack_rows(new, "b"))
        a = self.work/"short.zip"
        build(a, notes=11)
        one = pr.shared_passages([("one", "1", a)])
        self.assertEqual(one["charts"]["one"]["windows"]["chart-0.dat"], 0)
        self.assertFalse(one["shared"])

    def test_identical_local_names_in_different_review_folders(self):
        a, b = self.work/"a.zip", self.work/"b.zip"
        build(a)
        build(b, version=4, edit=lambda info, rows, files: files.update({"song.ogg": b"second audio"}))
        local = dict(audio="song.ogg")
        remote = dict(audio="https://example.org/audio")
        self.assertNotEqual(self.sr.comparison_source(local, a), self.sr.comparison_source(local, b))
        self.assertEqual(self.sr.comparison_source(remote, a), self.sr.comparison_source(remote, b))

    def test_cut_vectors_and_unrotated_arrows(self):
        flow = importlib.import_module("edition.flow_review")
        notes = [dict(b=i, c=i%2, x=2, y=0, d=i, a=0) for i in range(9)]
        chart = dict(colorNotes=notes[::-1])
        rows = flow.cuts(chart)
        self.assertEqual("".join(n["arrow"] for n in rows), "↑↓←→↖↗↙↘·")
        self.assertEqual([n["heading"] for n in rows], [90, 270, 180, 0, 135, 45, 225, 315, None])
        notes[1].update(a=-30, customData=dict(coordinates=[-1, 1], track="sweep"))
        notes[2].update(b=1, a=30)
        pair = flow.cuts(chart, 1, 2)
        self.assertEqual([n["heading"] for n in pair], [210, 240])
        self.assertEqual(pair[1]["xy"], [1, 1])
        self.assertEqual(pair[1]["color"], 1)
        self.assertTrue(pair[1]["transform"])
        self.assertEqual(pair[1]["arrow"], "↓")
        self.assertEqual(pair[1]["offset"], -30)
        with self.assertRaises(ValueError):
            flow.cuts(chart, 12, 11)

    def coverage(self, reference, placements):
        scene = self.sr.scene_review
        return {**scene.lyric_reference(reference), **scene.lyric_output(placements)}

    def test_lyrics_follow_all_occurrences_without_retaining_text(self):
        scene = self.sr.scene_review
        lines = [(2, "Open the gate!"), (6, "다시 한 번"), (10, "Open the gate!")]
        shown = [(2, "OPEN\nthe gate", "track:call"), (6, "다시 한 번", "cinema"),
                 (10, "Open the gate", "track:call")]
        match = self.coverage(lines, shown)
        self.assertEqual(match["lines"], 3)
        self.assertNotIn("gate", json.dumps(match, ensure_ascii=False).casefold())
        self.assertNotIn("다시", json.dumps(match, ensure_ascii=False))
        scene.check_coverage({"mode": "stage", "coverage": match}, True)
        for bad in (shown[:2], [shown[0], (6, "다시", "cinema"), shown[2]],
                    [shown[0], shown[1], (11, *shown[-1][1:])],
                    [shown[0], (6, shown[0][1], "cinema"), shown[2]]):
            with self.assertRaisesRegex(ValueError, "complete phrases"):
                scene.check_coverage({"mode": "stage", "coverage": self.coverage(lines, bad)}, True)
        match["cues"][-1][0] = 11
        with self.assertRaisesRegex(ValueError, "original vocal cue"):
            scene.check_coverage({"mode": "stage", "coverage": match}, True)
        with self.assertRaises(ValueError):
            scene.lyric_reference([])
        with self.assertRaises(ValueError):
            scene.lyric_output([(2, "Open the gate", "light:1")])

    def test_lyrics_need_an_output_when_stage_becomes_ready(self):
        rows = self.start()
        row = rows["1"]
        row["lyrics"] = dict(mode="stage", reason="A question is sung twice", beat=2,
                             wordsOnly="Letters alone", withReaction="Letters strike the bell")
        row["scenes"] = [dict(beat=2, sound="Voice", change="Frame opens",
                              target="track:glyph-1", words="track:glyph-0")]
        save(self.review, rows)
        self.cli()
        self.progress().save("brief", "ready", "Song checked", [self.a], agent="lead")
        def finish():
            self.progress().save("stage", "ready", "Merge stage", [self.c], agent="lights", analyzed="Take A 0-90")
        (self.root / "lyrics/1.sung.json").unlink()
        with self.assertRaisesRegex(ValueError, "Missing lyrics/1.sung.json"):
            finish()
        with self.assertRaisesRegex(ValueError, "Missing lyrics/1.sung.json"):
            self.sr.inspect_song(self.root, "1")
        lines = [(2, "Shall we go"), (12, "Shall we go")]
        self.lyric_record(lines, None)
        with self.assertRaisesRegex(ValueError, "Missing lyrics/1.shown.json"):
            finish()
        for part, message in (([(2, "go"), (12, "go")], "only part of the phrase"),
                              (lines[:1], "sung line 2 at beat 12 is not displayed"),
                              ([*lines, (30, "Another line")], "displayed line 3")):
            self.lyric_record(lines, [(b, text, "track:glyph-0") for b, text in part])
            with self.assertRaisesRegex(ValueError, message) as error:
                finish()
            self.assertNotIn("Shall", str(error.exception))
        self.lyric_record(lines, [(b, text, "track:glyph-0", 7) for b, text in lines])   # The second would leave before it comes.
        with self.assertRaisesRegex(ValueError, "line 2: a line leaves after") as error:
            finish()
        self.assertNotIn("Shall", str(error.exception))
        for whole in (1, 7.5, 8):   # Its last word cannot come in before it starts or once it has left.
            self.lyric_record(lines, [(2, lines[0][1], "track:glyph-0", 7.5, whole), (12, lines[1][1], "track:glyph-0")])
            with self.assertRaisesRegex(ValueError, "line 1: the beat its last word is in"):
                finish()
        self.lyric_record(lines, [(2, lines[0][1], "track:glyph-0", 7.5), (12, lines[1][1], "track:glyph-0", 20, 14)])
        finish()
        self.assertEqual(self.progress().status()["stage"]["state"], "ready")

    def test_repeated_lyrics_check_unfeatured_beat_in_every_variant(self):
        rows = self.start()
        lines = [(2.25, "Shall we go"), (6.25, "Shall we go")]
        self.lyric_record(lines, [(b, text, "track:glyph-0") for b, text in lines])
        rows["1"].update(lyrics=dict(mode="stage", reason="A returning call", beat=2.25,
                                     wordsOnly="A plain line", withReaction="A line on the bell"),
                         scenes=[dict(beat=2.25, sound="Voice", change="Frame opens",
                                      target="track:glyph-1", words="track:glyph-0")])
        save(self.review, rows)
        build(self.root / "7.zip")
        def edit(info, entries, files, missing=False):
            for i in range(3):
                movement(info, entries, files, part=i, repeats=1 if i == 2 and missing else 2)
        build(self.root / "1.zip", edit=lambda *args: edit(*args, missing=True))
        for key in ("1", "7"):
            enroll(self, self.prog, key, self.root / f"{key}.zip", rows[key])
        self.assertIn("chart-2.dat: missing scene evidence track:glyph-0 at beat 6.25",
                      self.cli("--final", ok=False))
        build(self.root / "1.zip", edit=edit)
        judge(self)
        self.cli("--final")

    def test_a_wrong_lyric_beat_or_scene_is_named(self):
        """A worker compared the words at a beat without lettering and was only told to compare them."""
        plan = self.sr.scene_review.plan
        cue = dict(sound="Voice", change="Frame opens", target="track:frame")
        row = dict(lyrics=dict(mode="stage", reason="A returning call", beat=50, wordsOnly="A plain line", withReaction="A line on the bell"),
                   scenes=[dict(cue, beat=2.25, words="track:call"), dict(cue, beat=50), dict(cue, beat=52.55573, words="track:call")],
                   development="The same singer returns", decision="skip")
        for beat in (50, None):
            row["lyrics"]["beat"] = beat
            with self.assertRaisesRegex(ValueError, rf"lyrics\.beat is {beat}\..*: 2\.25, 52\.55573$"):
                plan(row, complete=True)
        row["lyrics"]["beat"] = 52.55573
        plan(row, complete=True)
        row["lyrics"]["withReaction"] = "a plain line "
        with self.assertRaisesRegex(ValueError, "not in the same words"):
            plan(row, complete=True)
        row["lyrics"]["withReaction"] = "A line on the bell"
        for change, named in ((dict(change=" "), "Scene 2: check change\\."), (dict(beat=1, target="frame"), "Scene 2: check beat, target\\."),
                              (dict(sound="ok"), "Scene 2: check sound\\.")):
            with self.assertRaisesRegex(ValueError, named):
                plan({**row, "scenes": [row["scenes"][0], {**row["scenes"][1], **change}, row["scenes"][2]]}, complete=True)
        with self.assertRaisesRegex(ValueError, "no scene names its lettering"):
            plan({**row, "scenes": [row["scenes"][1]]}, complete=True)

    def test_video_lyrics_have_full_cues_and_need_playback(self):
        scene = self.sr.scene_review
        lines = [(2, "Luz del sur"), (8, "Luz del sur")]
        proof = self.coverage(lines, [(b, text, "cinema") for b, text in lines])
        row = dict(lyrics=dict(mode="video", reason="The screen carries the text", beat=2,
                               withWords="Line on film", withoutWords="Empty screen", coverage=proof),
                   scenes=[dict(beat=2, sound="Voice", change="Title opens", target="cinema", words="cinema")],
                   development="The same singer returns", decision="use")
        scene.plan(row, complete=True, legacy=True)
        with self.assertRaisesRegex(ValueError, "wordsOnly"):
            scene.plan(row, complete=True)
        row["decision"] = "skip"
        with self.assertRaisesRegex(ValueError, "playback"):
            scene.plan(row, complete=True, legacy=True)
        with self.assertRaises(ValueError):
            scene.check_coverage({"mode": "omit", "coverage": proof}, True)

    def test_video_lyrics_can_share_a_beat_with_repeated_stage_motion(self):
        scene = self.sr.scene_review
        lines = [(2, "The light returns"), (6, "The light returns")]
        shown = [[beat, "cinema"] for beat, _ in lines]
        row = dict(decision="use", development="The same pulse follows both sung answers",
                   lyrics=dict(mode="video", reason="Follow the lettering on screen", beat=2,
                               wordsOnly="Writing alone", withReaction="A rim follows the writing"),
                   scenes=[dict(beat=beat, sound="Answer", change="Rim lights up with the last stroke",
                                words="cinema", target="track:glyph-0") for beat, _ in lines])
        scene.plan(row, complete=True)
        def edit(info, entries, files):
            files["cinema-video.json"] = b'{"videoID":"DemoMovie01","offset":0}'
            for i in range(3):
                movement(info, entries, files, part=i, repeats=2)
        path = self.root / "1.zip"
        files = build(path, edit=edit)
        with ZipFile(path) as archive:
            names = self.sr.chart_checks.map_files(archive)
            info = json.loads(files["Info.dat"])
            self.assertEqual(len(scene.examine(archive, names, info, row, shown)), 3)
            row["scenes"][-1]["target"] = "track:absent"
            with self.assertRaisesRegex(ValueError, "missing scene evidence"):
                scene.examine(archive, names, info, row, shown)

    def test_lyric_holds_and_unaccented_replies_are_valid(self):
        cues = importlib.import_module("edition.stage_cues")
        with patch.dict(sys.modules, {"stage_cues": cues}):
            lettering = importlib.import_module("edition.stage_lyrics")
        lines = [dict(id=tag, length=8) for tag in ("call", "reply")]
        no_marks = lettering.audit_accents(lines, [])
        self.assertEqual(no_marks["issues"], [])
        extra = lettering.audit_accents(lines, [dict(id="reply", span=(7, 8), peak=2)])
        self.assertEqual(extra["issues"][0][0], "unplanned")
        review = importlib.import_module("edition.stage_transitions").review
        holds = review([{"from": a, "to": b, "method": "hold", "reason": "The note sustains"}
                        for a, b in [(None, 1), (1, 2), (2, None)]])
        self.assertEqual(holds["cues"], 2)
        self.assertEqual(holds["consecutive"], [1, 2])
        self.assertFalse(holds["missingReasons"])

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

    def test_guide_paths_can_be_wrong_despite_matched_heads_and_tails(self):
        g = self.sr.pattern_review.guides
        grid = [(k, 0, 0, 0, d) for k, d in enumerate([4, 7, 4, 5])]
        grid.append((.25, 1, 1, 1, 1))
        arcs = [dict(b=b, tb=b+1, d=d, tc=tc, m=2) for b, d, tc in ((0, 4, 7), (1, 7, 4))]
        chart = {"version": "3.3.0", "sliders": arcs}
        self.assertNotIn("review", g(chart, grid))
        arcs.insert(1, dict(b=0, tb=3, d=4, tc=5, m=1, mu=-.1))
        result = g(chart, grid)
        self.assertEqual(result["matched"], 3)
        self.assertEqual(result["review"], {"midAnchor": [1], "overlap": [0, 1, 2],
                                             "interveningNote": [1], "multiplier": [1]})

    def test_guide_mid_anchor_and_invalid_tail_control(self):
        g = self.sr.pattern_review.guides
        guide = dict(b=0, tb=1, tx=1, d=0, tc=1, tmu=None, m=1)
        chart = {"version": "3.0.0", "sliders": [guide]}
        grid = [(0, 0, 0, 0, 0), (1, 0, 1, 0, 1)]
        result = g(chart, grid)
        self.assertEqual(result["review"], {"midAnchor": [0], "multiplier": [0]})
        guide.update(m=0, tmu=0, mu=0)
        self.assertNotIn("review", g(chart, grid))

    def test_reading_and_main_scene_may_have_different_cues(self):
        rows = self.start()
        rows["1"].update(lyrics=dict(mode="stage", reason="Two lines from a question", beat=2.25,
                                     wordsOnly="Letters alone", withReaction="Letters ring the bell"),
                         scenes=[dict(beat=2.25, sound="Phone", change="A word appears",
                                      target="track:glyph-1", words="track:glyph-0"),
                                 dict(beat=2.75, sound="Drum fill", change="Street fills with light",
                                      target="track:glyph-2")])
        save(self.review, rows)
        self.lyric_record([(2.25, "Who")], [(2.25, "Who", "track:glyph-0")])
        build(self.root / "7.zip")
        def edit(info, entries, files):
            for i in range(3):
                movement(info, entries, files, part=i)
        build(self.root / "1.zip", edit=edit)
        judge(self)
        place = Path(self.sr.inspect_song(self.root, "1")["saveAs"])
        report = json.loads(place.read_text(encoding="utf-8"))
        stage = report["stage"]
        stage["beat"] = 2.75
        save(place, report)
        self.assertIn("stage.wordsBeat", self.cli("--final", ok=False))
        stage["wordsBeat"] = 2.5  # Inside track lifetime but no such reviewed cue
        save(place, report)
        self.assertIn("words cue", self.cli("--final", ok=False))
        stage["wordsBeat"] = 2.25
        save(place, report)
        self.cli("--final")
        stage["words"] = ""
        save(place, report)
        self.assertIn("reading window", self.cli("--final", ok=False))

    def test_actual_words_track_and_time_in_every_variant(self):
        rows = self.start()
        row = rows["1"]
        row.update(lyrics=dict(mode="stage", reason="Question meets the reply", beat=2.5,
                               wordsOnly="The reply on its own", withReaction="The door spells the reply"),
                   scenes=[dict(beat=2.5, sound="Question", change="Frame opens",
                                target="track:glyph-1", words="track:glyph-0")])
        save(self.review, rows)
        self.lyric_record([(2.5, "Here")], [(2.5, "Here", "track:glyph-0")])
        self.cli()
        build(self.root / "7.zip")
        def edit(info, entries, files, bad=False):
            for i in range(3):
                movement(info, entries, files, part=i, unbound=(i == 2 and bad))
        build(self.root / "1.zip", edit=lambda *args: edit(*args, bad=True))
        for key in ("1", "7"):
            enroll(self, self.prog, key, self.root / f"{key}.zip", rows[key])
        self.assertIn("chart-2.dat", self.cli("--final", ok=False))
        build(self.root / "1.zip", edit=edit)
        judge(self)
        self.cli("--final")
        row["lyrics"]["beat"] = row["scenes"][0]["beat"] = 4
        save(self.review, rows)
        self.assertIn("missing scene evidence", self.cli("--final", ok=False))

    def test_brief_keeps_the_review_and_does_not_skip_checks(self):
        self.start()
        build(self.root / "7.zip")
        build(self.root / "1.zip", edit=lambda *args: movement(*args, repeats=7))
        judge(self, keys=["1"])
        full = self.cli("--inspect", "1")
        short = self.cli("--inspect", "1", "--brief")
        self.assertEqual(short["review"], full["review"])
        self.assertEqual(short["saveAs"], full["saveAs"])
        self.assertEqual(short["charts"][0]["repeatGroups"], len(full["variants"][0]["repeatCandidates"]))
        self.assertNotIn("variants", short)
        self.cli("--final", "--brief", ok=False)
        judge(self, keys=["7"])
        done = self.cli("--final", "--brief")
        self.assertEqual(done["phase"], "final")
        self.assertGreater(done["repeatGroups"]["1"], 0)
        self.assertIn("passages", done)
        self.assertNotIn("variants", done)

    def test_brief_status_keeps_resume_state(self):
        status = dict(stage=dict(state="stale", recordedState="blocked", next="Check cue 9",
                                 agent="stage", files={"large": "digest"}, recheck=["changed file"]))
        short = self.prog.brief_status(status)["stage"]
        self.assertEqual(short, {k: v for k, v in status["stage"].items() if k != "files"})
        self.assertIn("files", status["stage"])

    def test_musical_mirrors_are_advisory_and_optional_notes_must_match(self):
        rows = self.start()
        package = self.root / "1.zip"
        build(self.root / "7.zip")
        build(package, edit=lambda *args: movement(*args, repeats=7))
        # The ordinary merged review still applies without a separate comparison.
        self.cli("--final", ok=False)
        judge(self)
        finding = self.cli("--final")["variants"]["1"][0]["repeatCandidates"][0]
        self.assertEqual((finding["returns"], finding["opposite"]), (7, 6))

        note = dict(sha256="0" * 64, comparison="The second singer answers from the opposite side.")
        rows["1"]["repetition"] = note
        save(self.review, rows)
        self.assertIn("repetition.sha256", self.cli("--final", ok=False))
        note["sha256"] = digest(package.read_bytes())
        save(self.review, rows)
        self.cli("--final")
        del rows["1"]["repetition"]
        save(self.review, rows)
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

    def test_same_movements_with_different_graphics(self):
        def animated(index, *, varied=True, v4=False):
            p = self.work / f"scene-{index}.zip"
            def edit(info, entries, files):
                events = []
                for j in range(8):
                    line = [0, 2, 1, -3] if j % 2 and varied else [4, -3, 1, 0]
                    for i in range(4+index):
                        tag = f"shape-{index}-{j}-{i}"
                        positions = [[i+v*(-1)**index*(index+1), i, 25, n/3] for n, v in enumerate(line)]
                        events.append(dict(b=j*(4+index), t="AnimateTrack", d=dict(track=tag,
                                           duration=2, position=positions)))
                if v4:
                    names = ["lights.dat"]
                else:
                    names = [e["_beatmapFilename"] for e in entries]
                for name in names:
                    data = json.loads(files[name])
                    data["customData"] = dict(customEvents=events)
                    files[name] = json.dumps(data).encode()
            build(p, version=4 if v4 else 2, edit=edit)
            return p
        a, b, c = animated(0), animated(1, v4=True), animated(2, varied=False)
        sample = self.sr.scene_review.shared_motion
        output = sample([("a", "first", a), ("b", "second", b), ("c", "third", c)])
        self.assertEqual(set(output["windows"]["b"].values()), {3})
        self.assertEqual(set(output["windows"]["c"].values()), {0})
        hit, = output["shared"]
        self.assertEqual(hit["axis"], "x")
        self.assertEqual([v["song"] for v in hit["examples"]], ["a","b"])
        self.assertEqual(hit["examples"][0]["occurrences"], 2)
        self.assertEqual(hit["examples"][1]["beats"], [0, 5, 10, 15, 20, 25])
        self.assertFalse(sample([("a", "same", a), ("b", "same", b)])["shared"])

    def test_static_and_aliased_tracks_are_not_a_motion_sequence(self):
        line = [[0, 0, 25, 0], [1, 0, 28, .2], [0, 0, 24, 1]]
        events = [dict(b=i, t="AnimateTrack",
                       d=dict(track=["a", "b", "c"], duration=4, position=line)) for i in range(8)]
        events += [dict(b=i, t="AnimateTrack", d=dict(track=str(j), duration=4,
                       position=[1, 7, 9])) for j in range(6) for i in range(8)]
        data = dict(customData=dict(customEvents=events))
        self.assertFalse(list(self.sr.scene_review.motion_windows(data)))

    def test_handoff_uses_current_skill_and_only_the_requested_role(self):
        self.intent.update(requirements={"Expert++": dict(minNps=5, stars=[7.4, 10])},
                           delegated=["stage"])
        self.start()
        job = self.progress()
        job.save("brief", "ready", "Share", [self.a])
        job.save("stage", "working", "An early idea: always show a giant prop", [self.c])
        job.save("chart", "working", "Keep the pickup", [self.b])
        before = {p: p.read_bytes() for p in job.root.iterdir()}
        stage, chart = job.handoff("stage"), job.handoff("chart")
        self.assertEqual(stage["request"]["requirements"], self.intent["requirements"])
        self.assertEqual(stage["request"]["delegated"], ["stage"])
        self.assertEqual(stage["media"]["audio"], "music-1.ogg")
        self.assertNotIn("music-7.ogg", json.dumps(stage))
        self.assertIn("giant prop", stage["resume"]["next"])
        self.assertNotIn("giant prop", json.dumps(chart))
        self.assertNotIn("giant prop", str(stage["request"]) + str(stage["guidance"]))
        self.assertEqual(stage["sharedFiles"], [str(self.a.resolve())])
        self.assertNotIn("Keep the pickup", json.dumps(stage))
        self.assertNotEqual(chart["guidance"][-1], stage["guidance"][-1])
        skill = self.work / "SKILL.md"
        original = Path(stage["skill"]).read_text(encoding="utf-8")
        updated = stage["guidance"][-1] + " Reuse this phrase."
        skill.write_text(original.replace(stage["guidance"][-1], updated), encoding="utf-8")
        with patch.object(self.prog, "SKILL", skill):
            self.assertEqual(job.handoff("stage")["guidance"][-1], updated)
            self.assertEqual(job.handoff("chart")["guidance"], chart["guidance"])
        self.assertEqual(before, {p: p.read_bytes() for p in job.root.iterdir()})

    def test_handoff_names_the_next_step_for_each_role(self):
        self.start()
        job = self.progress()
        self.assertIn("**1. ", job.handoff("main")["step"]["row"])
        job.save("brief", "ready", "합의 대기", [self.a])
        main, chart, stage = (job.handoff(r)["step"] for r in ("main", "chart", "stage"))
        self.assertEqual(main["waitingFor"], ["agreement"])
        self.assertIn("**2. ", chart["row"])
        self.assertNotEqual(chart["read"], stage["read"])
        self.assertNotIn("waitingFor", chart)
        for role in ("chart", "stage"):
            job.save(role, "working", "Pause", agent=role, analyzed="0:00-0:20")
            self.assertEqual(job.handoff(role)["step"]["waitingFor"], ["agreement"])
        job.save("brief", "ready", "Build", [self.a], reopen=True)
        self.assertIn("**3. ", job.handoff("chart")["step"]["row"])
        self.assertIn("**4. ", job.handoff("stage")["step"]["row"])
        self.assertNotIn("waitingFor", job.handoff("stage")["step"])
        self.assertEqual(job.handoff("main")["step"]["waitingFor"], ["chart", "stage"])
        self.assertIn("--handoff stage", job.handoff("stage")["afterSummary"])
        for number in (5, 6):
            self.assertIn(f"**{number}. ", self.prog.step_guide("main", number)["row"])

    def test_empty_chart_cannot_be_ready_and_saves_stay_short(self):
        self.start()
        job = self.progress()
        job.save("brief", "ready", "Share", [self.a])
        empty = self.work / "Expert.dat"
        empty.write_text(json.dumps(dict(version="3.3.0", colorNotes=[])), encoding="utf-8")
        for files, reason in (([empty], "No notes"), ([self.a], "difficulty files")):
            with self.assertRaisesRegex(ValueError, reason):
                job.save("chart", "ready", "Merge", files, analyzed="0:00-0:20")
        empty.write_text("{", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Unreadable chart"):
            job.save("chart", "ready", "Merge", [empty], analyzed="0:00-0:20")
        out = io.StringIO()
        argv = ["mapping_progress.py", str(self.root), "--song", "1", "--save", "chart", "--state", "working",
                "--next", "Bar 9"]
        with patch.object(sys, "argv", argv), contextlib.redirect_stdout(out):
            self.prog.main()
        shown = json.loads(out.getvalue())
        self.assertNotIn("files", shown["1"]["chart"])
        self.assertIn("--handoff chart", shown["afterSummary"])

    def test_handoff_preserves_interrupted_work_and_stale_inputs(self):
        self.start()
        job = self.progress()
        job.save("brief", "ready", "Share", [self.a])
        job.save("stage", "blocked", "Audio unavailable at bar 19", [self.c])
        self.a.write_text("Changed", encoding="utf-8")
        packet = self.progress().handoff("stage")
        self.assertEqual(packet["brief"]["state"], "stale")
        self.assertEqual(packet["sharedFiles"], [])
        self.assertEqual(packet["resume"]["recordedState"], "blocked")
        self.assertIn("brief", packet["resume"]["recheck"])
        self.assertEqual(packet["resume"]["next"], "Audio unavailable at bar 19")

    def test_audio_evidence_is_scoped_to_worker_and_edit(self):
        self.start()
        job = self.progress()
        job.save("brief", "ready", "Share", [self.a])
        job.save("chart", "working", "Rest", agent="one", heard="take A 0-10",
                 analyzed="take A 0-90, voice enters at 8")
        job.save("stage", "working", "Lights", analyzed="no audio input, take A 0-90")
        job.save("chart", "blocked", "Quota")
        job = self.progress()
        self.assertEqual(job.handoff("chart")["resume"]["heard"], "take A 0-10")
        self.assertIn("0-90", job.handoff("chart")["resume"]["analyzed"])
        self.assertNotIn("heard", job.handoff("stage")["resume"])
        job.save("chart", "working", "Review", agent="two")
        self.assertNotIn("heard", job.handoff("chart")["resume"])
        self.a.write_text("new edit", encoding="utf-8")
        job = self.progress()
        job.save("brief", "ready", "Recheck", [self.a])
        job.save("stage", "working", "Same take, new notes")
        self.assertIn("analyzed", job.handoff("stage")["resume"])
        other = self.work / "other-take.ogg"
        other.write_bytes(b"another edit")
        job.register(other, 0)
        job.save("brief", "ready", "Recheck", [self.a], reopen=True)
        job.save("stage", "working", "Read new edit")
        self.assertNotIn("analyzed", job.handoff("stage")["resume"])

    def test_handoff_excludes_unassigned_roles_and_songs(self):
        self.intent.update(task="stage-only")
        self.start()
        self.assertEqual(self.progress().handoff("stage")["resume"]["state"], "missing")
        with self.assertRaises(ValueError):
            self.progress().handoff("chart")
        with self.assertRaises(ValueError):
            self.progress("14").handoff("stage")

    def test_handoff_cli_is_read_only_and_scoped(self):
        self.start()
        job = self.prog.Progress(self.root, "1")
        argv = ["mapping_progress.py", str(self.root), "--handoff", "chart"]
        out = io.StringIO()
        with patch.object(sys, "argv", argv + ["--song", "1"]), contextlib.redirect_stdout(out):
            self.prog.main()
        self.assertEqual(json.loads(out.getvalue()), job.handoff("chart"))
        for extra in ([], ["--song", "1", "--save", "brief", "--next", "x", "--state", "working"],
                      ["--song", "1", "--agent", "new"]):
            with patch.object(sys, "argv", argv + extra), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as error:
                    self.prog.main()
                self.assertEqual(error.exception.code, 2)
        self.assertFalse(job.root.exists())

    def test_resume_a_single_worker_and_recheck_dependents(self):
        rows = self.start()
        job = self.progress()
        job.save("brief", "ready", "Assign both roles", [self.a])
        job.save("chart", "working", "Verse 2", [self.b], agent="one")
        job.save("stage", "ready", "Inspect chorus", [self.c], agent="two", analyzed="Take A 0-90")
        job = self.progress()
        job.save("chart", "blocked", "Quota exhausted after bar 33")
        self.assertIn(str(self.b), self.progress().status()["chart"]["files"])
        self.assertEqual(self.progress().status()["stage"]["state"], "ready")
        with self.assertRaises(ValueError):
            self.progress().save("package", "ready", "Deliver")
        self.progress().save("chart", "ready", "Done", [self.b], analyzed="Take A 0-90")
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
        self.assertEqual(states["chart"]["recordedState"], "ready")
        self.assertEqual(self.progress("7").status()["chart"]["state"], "missing")
        self.a.write_text("Updated source", encoding="utf-8")
        self.assertTrue(all(s["state"] == "stale" for s in self.progress().status().values()))

    def test_quota_block_after_unsaved_edits_remains_visible(self):
        self.start()
        work = self.progress()
        work.save("brief", "ready", "Assign both roles", [self.a])
        work.save("chart", "working", "Check bar 34", [self.b], agent="rhythm")
        work.save("stage", "ready", "Compare lighting", [self.c], agent="stage", analyzed="Take A 0-90")
        self.b.write_text("bar 34 in progress", encoding="utf-8")
        prior = self.progress().status()["chart"]
        self.assertEqual((prior["state"], prior["recordedState"]), ("stale", "working"))
        self.progress().save("chart", "blocked", "Quota exhausted after bar 33")
        current = self.progress()
        saved = current.status()["chart"]
        self.assertEqual((saved["state"], saved["recordedState"]), ("stale", "blocked"))
        self.assertEqual((saved["agent"], saved["next"]), ("rhythm", "Quota exhausted after bar 33"))
        self.assertIn(str(self.b), saved["recheck"])
        self.assertEqual(current.status()["stage"]["state"], "ready")
        with self.assertRaises(ValueError):
            current.save("package", "working", "Combine")
        current.save("chart", "working", "Review bar 34", [self.b])
        verified = self.progress().status()["chart"]
        self.assertEqual(verified["state"], "working")
        self.assertNotIn("recordedState", verified)
        self.assertNotIn("recheck", verified)

    def test_failed_flush_keeps_old_checkpoint_and_no_partial_record(self):
        self.start()
        work = self.progress()
        work.save("brief", "ready", "Assign both roles", [self.a])
        work.save("chart", "working", "Bar 31", [self.b], agent="rhythm")
        def files():
            return {x.name: x.read_bytes() for x in work.root.iterdir() if x.is_file()}
        original = files()
        with patch.object(self.prog.os, "fsync", side_effect=OSError("Interrupted write")):
            with self.assertRaisesRegex(OSError, "Interrupted write"):
                work.save("chart", "blocked", "Quota exhausted after bar 33")
        self.assertEqual(files(), original)
        self.assertEqual(self.progress().status()["chart"]["next"], "Bar 31")

    def test_stage_resume_follows_lyrics_but_not_later_ratings(self):
        rows = self.start()
        job = self.progress()
        job.save("brief", "ready", "Start", [self.a])
        job.save("chart", "ready", "Compare the first chorus", [self.b], analyzed="Take A 0-90")
        rows["1"].pop("lyrics")
        save(self.review, rows)
        with self.assertRaises(ValueError):
            self.progress().save("stage", "ready", "Inspect text", [self.c], analyzed="Take A 0-90")
        rows["1"]["lyrics"] = dict(mode="instrumental", reason="Only strings")
        save(self.review, rows)
        self.progress().save("stage", "ready", "Inspect strings", [self.c], analyzed="Take A 0-90")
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
                job.save("stage", "ready", "Done", [self.c], analyzed="Take A 0-90")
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
        job.save("stage", "ready", "Finish", [self.c], agent="artist", analyzed="Take A 0-90")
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
