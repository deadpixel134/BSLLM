"""Per-song handoffs for local mapping work. No scheduling, network or installation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile
from zipfile import BadZipFile

if __package__:
    from . import map_loudness, read_section, request_scope as req, stage_review as review, stage_media
else:
    import map_loudness
    import read_section
    import request_scope as req
    import stage_review as review
    import stage_media

ROLES = ("brief", "chart", "stage", "package", "install")


SKILL = Path(__file__).resolve().parents[1] / "SKILL.md"
SKILL_DOCS = SKILL.parent / "references"


NAMES = {"main": ("메인", "Lead"), "chart": ("채보", "Chart"), "stage": ("무대", "Stage")}


def step_guide(role, number):
    """The live row of the step table, with one command that prints every required section."""
    rows = []
    for line in SKILL.read_text(encoding="utf-8-sig").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        head = re.match(r"\*\*([0-9]+)\. .+?\*\* \(?(\w+)", cells[0])
        if line.startswith("|") and len(cells) == 5 and head and int(head[1]) == number and (
                head[2].casefold() in {n.casefold() for n in NAMES[role]}):
            rows.append(cells)
    req.require(len(rows) == 1, f"Read the step table in {SKILL} directly")
    row, must, extra, run, leave = rows[0]
    links = []
    for link in re.findall(r"\]\((references/[^)]+)\)", must):
        if "#" not in link:  # A document name alone would list headings.
            text = (SKILL_DOCS / Path(link).name).read_text(encoding="utf-8-sig")
            link = f"{Path(link).stem}:1-{len(text.splitlines())}"
        links.append(link)
    return dict(row=row, read=f'python -B "{Path(__file__).resolve().with_name("read_section.py")}" ' + " ".join(links),
                outputTokens=read_section.budget(read_section.collect(links)) + 200,
                readIf=extra, run=run, leave=leave)


def played_notes(path):
    """Number of notes, or None for a file that is no chart, such as v4 lights and audio data."""
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except ValueError as error:
        raise ValueError(f"Unreadable chart {path.name}: {error}") from error
    if not isinstance(data, dict) or "_difficultyBeatmapSets" in data or "_regions" in data:
        return None
    if "colorNotes" in data or "_notes" in data:
        return len(data.get("colorNotes") or data.get("_notes") or ())
    return 0 if str(data.get("version", data.get("_version", ""))).startswith(("2.", "3.")) else None


def role_guidance(role):
    """Read the live role bullets. Never copy policy from a worker template or checkpoint."""
    req.require(role in NAMES, "Choose main, chart or stage")
    lines = SKILL.read_text(encoding="utf-8-sig").splitlines()
    selected = []
    shared = ("무인과 대화형", "Unattended or interactive") if role == "main" else ("제작 전", "Before building")
    for labels in (("위임·재개", "Delegation"), shared, NAMES[role]):
        prefixes = tuple(f"- **{label}**" for label in labels)
        matches = [line for line in lines if line.startswith(prefixes)]
        req.require(len(matches) == 1, f"Read {SKILL} directly. Check the role labels {labels}.")
        selected.append(matches[0])
    return selected


def digest(path):
    req.require(path.is_file() and not path.is_symlink(), f"Missing or linked handoff file: {path}")
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def snapshot(paths):
    return {str(p.resolve()): digest(p) for p in paths}


def review_stamp(row, role):
    # The coordinator supplies these two fields only after merging both workers' files.
    if role == "stage":
        row = {k: v for k, v in row.items() if k not in ("ratings", "repetition")}
    return req.fingerprint(row)


def atomic(path, record):
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(record, indent=2, ensure_ascii=False, allow_nan=False)
    tmp = None
    try:
        with NamedTemporaryFile("w", dir=path.parent, encoding="utf-8", delete=False) as f:
            tmp = Path(f.name)
            f.write(payload + "\n")
            f.flush()
            os.fsync(f.fileno())
        tmp.replace(path)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


class Progress:
    def __init__(self, directory, key):
        self.folder = directory.resolve()
        self.scope, songs, stamps = req.roster(self.folder)
        req.require(key in songs, "Unknown or excluded song")
        self.song, self.source, self.stamp = key, songs[key], stamps[key]
        self.chart_only = self.scope.get("task") == "chart"
        self.root = self.folder / "mapping-progress" / req.fingerprint(key)
        req.require(self.root.resolve() == self.root, "Use a local checkpoint folder without links")
        self.states, self.obstacle = {}, None
        self.reload()

    def locate(self, path):
        """A path from the current folder, or from the work folder when nothing is there."""
        for place in (path, self.folder / path):
            if place.is_file():
                return place
        raise ValueError(f"No such file: {path}. Looked in {Path.cwd()} and {self.folder}")

    def inputs(self):
        """Bind to this source and media, not to another worker's changing notes or ratings."""
        row = req.read(self.folder, req.REVIEW)[self.song]
        review.validate_source(row, self.stamp, self.scope["mode"] == "unattended")
        footage = req.available(self.scope, self.source)
        if footage and row["unattended"]:
            try:
                stage_media.check_files(self.folder, footage, row.get("media"))
            except (OSError, ValueError) as error:
                self.obstacle = str(error)  # Keep the record readable, so that the reason can be saved.
        local = [self.folder / p for p in self.scope["items"][self.song]
                 if not stage_media.url(p) and (self.folder / p).is_file()]
        return req.fingerprint([self.stamp, row.get("media"), snapshot(local),
                                self.scope.get("forecasts", {}).get(self.song)])

    def dependencies(self, role):
        if role == "brief":
            return []
        if role == "package":
            return self.states.get("brief", {}).get("roles", req.roles(self.scope))
        return ["package"] if role == "install" else ["brief"]

    def recording_for(self, role):
        """A chart or stage follows the take, a package follows the exact file."""
        if role == "brief" or not self.recording:
            return None
        return self.recording["take" if role in ("chart", "stage") else "sha256"]

    def reload(self):
        self.states = {}
        source = self.inputs()
        self.recording = review.quality_review.recording(self.folder, self.song)
        for role in ROLES:
            path = self.root / (role + ".json")
            if not path.exists():
                continue
            saved = req.read(self.root, path.name)
            req.require(saved.get("song") == self.song and saved.get("role") == role, "Wrong checkpoint identity")
            reasons = []
            if "review" in saved and review_stamp(req.read(self.folder, req.REVIEW)[self.song], role) != saved["review"]:
                reasons.append("changed review")
            if saved["source"] != source:
                reasons.append("changed input")
            if self.obstacle and saved["state"] == "ready":
                reasons.append(self.obstacle)
            if saved.get("recording") != self.recording_for(role):
                reasons.append("changed recording")
            for name, expected in saved["files"].items():
                try:
                    if digest(Path(name)) != expected:
                        reasons.append(name)
                except (OSError, ValueError):
                    reasons.append(name)
            for parent in self.dependencies(role):
                other = self.states.get(parent, {})
                if other.get("state") != "ready" or saved["parents"].get(parent) != req.fingerprint(other):
                    reasons.append(parent)
            if reasons:
                saved.update(recordedState=saved["state"], state="stale", recheck=reasons)
            self.states[role] = saved
        self.identity = source

    def register(self, path, lead, offset=0):
        """Fix the finished recording that every worker uses. A pure level change keeps their work ready."""
        req.require(review.seconds(lead) and type(offset) in (int, float) and abs(offset) < float("inf"),
                    "Give --lead (seconds of silence added before the song, 0 for none) and --offset (_songTimeOffset)")
        path = self.locate(path)
        old, stamp = self.recording, digest(path)
        note = "first registration"
        same = bool(old) and (old["lead"], old["offset"]) == (lead, offset)
        if old:
            note = "leading silence or offset changed"
        if same and old["sha256"] != stamp:
            same = Path(old["file"]).is_file() and digest(Path(old["file"])) == old["sha256"]
            note = "the earlier recording is missing or changed, so it was not compared"
            if same:
                same, reason = map_loudness.same_take(old["file"], path)
                note = "same timing and waveform as the earlier recording" if same else "not confirmed as the same recording: " + reason
        elif same:
            note = "same file"
        # Work made for an earlier take may be out of place when the sound starts at another second or the offset moved.
        moved = list(old.get("moved", [])) if old else []
        if old and not same and (old["offset"] != offset or old["sha256"] != stamp and not (
                Path(old["file"]).is_file() and map_loudness.same_take(old["file"], path)[0])):
            moved.append(old["take"])
        record = dict(file=str(path.resolve()), sha256=stamp, lead=lead, offset=offset, moved=moved,
                      seconds=review.chart_checks.song_seconds(path.read_bytes()),
                      take=old["take"] if same else req.fingerprint([stamp, lead, offset]),
                      editions=list(dict.fromkeys([*(old["editions"] if same else []), stamp])))
        atomic(self.root / "recording.json", record)
        self.reload()
        return dict(recording=self.shared_recording(), note=note,
                    recheck=[role for role, saved in self.states.items() if "changed recording" in saved.get("recheck", [])])

    def shared_recording(self):
        if not self.recording:
            return None
        return dict({k: self.recording[k] for k in ("file", "sha256", "seconds", "lead", "offset")},
                    beatZeroSecond=self.recording["offset"])

    def save(self, role, state, next_step, files=(), *, roles=None, agent=None, reopen=False,
             heard=None, analyzed=None, solo=None, checked=None, anchors=None):
        req.require(role in ROLES and state in ("ready", "working", "blocked") and req.filled(next_step),
                    "Choose a role, state and a concrete next step")
        req.require(state != "ready" or not self.obstacle,
                    f"{self.obstacle}. Until then save --state blocked with the reason in --next")
        previous = self.states.get(role, {})
        req.require(reopen or previous.get("state") != "ready", "Already ready. Inspect first or use --reopen")
        req.require(role == "brief" or roles is None and solo is None, "Only the brief chooses the roles and a single worker")
        req.require(solo is None or req.prose(solo) and len(req.roles(self.scope)) == 2 and
                    not self.scope.get("separateWorkers"),
                    "Give the reason nobody else can be assigned. The user may require separate workers")
        req.require(checked is None or role in ("chart", "stage") and req.prose(checked),
                    "Describe what the finished chart or stage review covered")
        req.require(state != "ready" or role != "brief" or self.recording,
                    "Register the finished recording first with --recording FILE --lead SECONDS")
        if role in ("stage", "chart"):
            req.require(role in self.dependencies("package"), "Role outside assignment")
            # Find a second hat now, not after the whole map is built.
            other = self.states.get("stage" if role == "chart" else "chart", {})
            who, alone = agent or previous.get("agent"), self.states.get("brief", {}).get("solo")
            req.require(alone or not (who and other.get("agent")) or
                        who.strip().casefold() != other["agent"].strip().casefold(),
                        "Chart and stage need different workers. Where nobody else can be assigned, record why with "
                        "--save brief --reopen --solo. See references/handoffs.md")
            req.require(not alone or state != "ready" or checked,
                        "Review this finished part on its own and record it with --checked")
        if role == "install":
            req.require(self.scope["delivery"] == "install", "ZIP delivery excludes installation")
        parents = {}
        for parent in self.dependencies(role):
            current = self.states.get(parent, {})
            req.require(current.get("state") == "ready" or state == "blocked", f"Recheck {parent} before starting {role}")
            parents[parent] = req.fingerprint(current)
        outputs = [self.locate(p) for p in files]
        if state == "ready" and role == "chart":
            counts = {p.name: played_notes(p) for p in outputs if p.suffix.lower() == ".dat" and p.is_file()
                      and "lightshow" not in p.name.casefold()}
            empty = [name for name, count in counts.items() if count == 0]
            req.require(not empty, f"No notes in {', '.join(empty)}. Save --state working until the chart is finished")
            req.require(any(counts.values()), "Give the finished difficulty files with --file")
        if state == "ready" and role in ("stage", "package", "install"):
            row = req.read(self.folder, req.REVIEW)[self.song]
            review.check_row(self.folder, self.source, row, self.stamp, self.scope, complete=role == "stage")
        if state == "ready" and role in ("package", "install"):
            if self.chart_only:
                candidates = [p for p in outputs if p.name == self.source["zip"]]
                req.require(len(candidates) == 1, "Include the chart ZIP with --file")
                package = candidates[0]
            else:
                package = self.folder / self.source["zip"]
            review.check_package(package.parent, self.source, row, self.scope, self.song, materials=self.folder)
            outputs.extend(review.quality_review.proof_files(self.folder, package.name))
            outputs.append(package)
            if role == "install":
                receipt = package.with_name(package.name + ".installed.json")
                installed = req.read(receipt.parent, receipt.name)
                req.require(installed.get("zipSHA256") == digest(package), "Stale installation receipt")
                actual = Path(installed["folder"])
                from zipfile import ZipFile
                with ZipFile(package) as z:
                    expected = {k: hashlib.sha256(z.read(k)).hexdigest() for k in z.namelist()}
                req.require(expected == installed["files"] and {p.name for p in actual.iterdir()} == expected.keys()
                            and all(digest(actual / k) == h for k, h in expected.items()), "Installed files differ")
                outputs.extend([receipt, *(actual / k for k in expected)])
        req.require(state != "ready" or outputs, "Ready requires verified handoff files")
        req.require(not any(self.root in p.resolve().parents for p in outputs), "Keep checkpoints outside artifacts")
        record = dict(song=self.song, role=role, state=state, source=self.identity, agent=agent or previous.get("agent"),
                      next=next_step, files=snapshot(outputs), parents=parents)
        if self.recording_for(role):
            record["recording"] = self.recording_for(role)
        if role in ("chart", "stage") and previous and self.recording and (outputs or state != "ready"):
            same = not outputs or record["files"] == previous["files"]
            if same and (previous.get("unmoved") or previous.get("recording") in self.recording.get("moved", ())):
                req.require(state != "ready" or checked and checked != previous.get("checked"),
                            "The recording or its start changed, but this is the same file as before. Move its beats, "
                            "or explain with --checked why it already fits the new recording")
                record["unmoved"] = True
        if checked is not None:
            record["checked"] = checked
        # Self-reported coverage is independent of file checks and the next action.
        req.require(not anchors or self.recording and all(
            review.seconds(sec) and review.seconds(beat) and sec >= self.recording["lead"]-.05 for sec, beat in anchors),
                    "Give --anchor SECOND BEAT for a strong beat that sounds in the registered file, after any silence "
                    "added before the song, and its map beat")
        for name, value in (("heard", heard), ("analyzed", analyzed), ("anchors", anchors or None)):
            if value is not None:
                req.require(role in ("chart", "stage") and (value if name == "anchors" else req.filled(value)),
                            "Record audio evidence on the assigned chart or stage role")
                record[name] = value
            elif (previous.get("source") == self.identity
                  and previous.get("recording") == record.get("recording")
                  and previous.get("agent") == record["agent"] and name in previous):
                record[name] = previous[name]
        req.require(state != "ready" or role not in ("chart", "stage") or "heard" in record or "analyzed" in record,
                    f"Record how the whole song was covered before finishing the {role}: --heard for direct listening, "
                    "--analyzed for tools")
        if not outputs and previous and state != "ready":
            record["files"] = previous["files"]
        if role == "brief":
            chosen = roles or previous.get("roles") or req.roles(self.scope)
            req.require(req.strings(chosen) and chosen and set(chosen) <= {"chart", "stage"} and
                        set(chosen) == set(req.roles(self.scope)), "Check the assigned roles")
            record["roles"] = chosen
            if solo or previous.get("solo"):
                record["solo"] = solo or previous["solo"]
        if role in ("stage", "package", "install") and state == "ready":
            record["review"] = review_stamp(row, role)
        self.reload()
        req.require(self.identity == record["source"] and self.states.get(role, {}) == previous and
                    self.recording_for(role) == record.get("recording") and
                    all(req.fingerprint(self.states.get(p, {})) == h for p, h in parents.items()),
                    "Handoff changed while saving. Inspect again")
        if "review" in record:
            req.require(review_stamp(req.read(self.folder, req.REVIEW)[self.song], role) == record["review"],
                        "Review changed while saving. Inspect again")
        atomic(self.root / (role + ".json"), record)
        self.states[role] = record

    def handoff(self, role):
        """One worker, one song. Keep the user's recorded scope separate from saved work."""
        req.require(role == "main" or role in req.roles(self.scope) and role in self.dependencies("package"),
                    "Role outside assignment")
        status = brief_status(self.status())
        scope = {k: self.scope[k] for k in ("mode", "delivery", "task", "downloads", "variants",
                                           "requirements", "delegated") if k in self.scope}
        scope["playbackRequired"] = self.song in self.scope.get("playback", [])
        source = self.source
        scope.update({k: source[k] for k in ("omitLyrics", "playerHeight") if k in source})
        media = dict(audio=source["audio"], kind=source["kind"],
                     videos=stage_media.references(source) if source["kind"] != "audio" else [])
        shared = self.states.get("brief", {})
        files = list(shared.get("files", {})) if shared.get("state") == "ready" else []
        return dict(skill=str(SKILL), guidance=role_guidance(role), song=self.song, role=role,
                    directory=str(self.folder), zip=source["zip"], request=scope, media=media,
                    recording=self.shared_recording(),
                    brief=status["brief"], sharedFiles=files, resume=status if role == "main" else status[role],
                    step=self.step(role, status), afterSummary=self.resume_command(role))

    def step(self, role, status):
        """Where this role stands according to the saved records."""
        # The lead writes this marker while the user still has to confirm a choice.
        pending = str(status["brief"].get("next", "")).strip().casefold().startswith(("합의 대기", "waiting for agreement"))
        agreement = ["agreement"] if pending else []
        if role != "main":
            if status[role]["state"] == "ready":
                return "ready"
            studied = "heard" in status[role] or "analyzed" in status[role]
            guide = step_guide(role, 2 if not studied else 3 if role == "chart" else 4)
            return dict(guide, waitingFor=agreement) if studied and agreement else guide
        if status["brief"]["state"] != "ready":
            return step_guide(role, 1)
        waiting = [r for r in self.dependencies("package") if status[r]["state"] != "ready"]
        if waiting:
            return dict(step_guide(role, 2 if agreement else 5), waitingFor=agreement or waiting)
        if status["package"]["state"] != "ready":
            return step_guide(role, 5)
        return step_guide(role, 6)

    def resume_command(self, role):
        """The one command to run first after a summary, an interruption or a change of step."""
        role = role if role in ("chart", "stage") else "main"
        return f'python -B "{Path(__file__).resolve()}" "{self.folder}" --song {self.song} --handoff {role}'

    def status(self):
        order = ["brief", *self.dependencies("package"), "package"]
        if self.scope["delivery"] == "install":
            order.append("install")
        return {k: self.states.get(k, {"state": "missing"}) for k in order}


def brief_status(status):
    """Keep recovery instructions and stale evidence without duplicating file manifests."""
    fields = ("state", "recordedState", "agent", "next", "heard", "analyzed", "anchors", "checked", "solo", "recheck")
    result = {role: {k: step[k] for k in fields if k in step} for role, step in status.items()}
    if status.get("brief", {}).get("files"):
        result["brief"]["read"] = list(status["brief"]["files"])  # The user's wishes live here, not in the states.
    return result


def main():
    p = argparse.ArgumentParser(description="Read or save local per-song handoffs outside the map ZIP")
    p.add_argument("folder", type=Path)
    p.add_argument("--song")
    action = p.add_mutually_exclusive_group()
    action.add_argument("--save", choices=ROLES)
    action.add_argument("--handoff", choices=("main", "chart", "stage"),
                        help="Read the role's current guidance, recorded scope, resume point and next step for one --song. "
                             "Run this first after a summary or interruption")
    action.add_argument("--recording", type=Path, metavar="FILE",
                        help="Register the finished recording for all workers. Run again after a new export")
    p.add_argument("--lead", type=float, help="With --recording: seconds of silence added before the song, 0 for none")
    p.add_argument("--offset", type=float, help="With --recording: _songTimeOffset in Info.dat, default 0")
    p.add_argument("--state", choices=("working", "blocked", "ready"))
    p.add_argument("--agent", help="Worker label and selected model, never credentials")
    p.add_argument("--heard", help="Direct listening only: recording and cumulative covered times")
    p.add_argument("--analyzed", help="Signal estimates: recording, range, findings and any input limitation")
    p.add_argument("--anchor", type=float, nargs=2, action="append", metavar=("SECOND", "BEAT"),
                   help="Chart or stage: a strong beat heard at SECOND of the registered file and its map BEAT. Repeat after tempo changes")
    p.add_argument("--solo", metavar="REASON", help="Brief only: why one worker has to do both chart and stage")
    p.add_argument("--checked", help="Chart or stage by a single worker: its own finished review of this part")
    p.add_argument("--next", help="Exact next action or last verified passage")
    p.add_argument("--file", type=Path, action="append", default=[])
    p.add_argument("--roles", nargs="+", choices=("chart", "stage"))
    p.add_argument("--reopen", action="store_true")
    p.add_argument("--brief", action="store_true", help="Show states, agents, next actions and recheck reasons. Saving always prints this short form")
    args = p.parse_args()
    try:
        if args.save:
            req.require(args.song and args.next and args.state, "Use --song, --state and --next when saving")
        else:
            req.require(not any((args.state, args.agent, args.heard, args.analyzed, args.next, args.file, args.roles, args.reopen,
                                 args.solo, args.checked, args.anchor)), "State changes need --save")
        req.require(args.recording or args.lead is None and args.offset is None, "Use --lead and --offset with --recording")
        if args.recording:
            req.require(args.song and args.lead is not None, "Use --song and --lead with --recording")
            print(json.dumps({args.song: Progress(args.folder, args.song).register(args.recording, args.lead, args.offset or 0)},
                             ensure_ascii=False, indent=2))
            return
        if args.handoff:
            req.require(args.song, "Use --song with --handoff")
            packet = Progress(args.folder, args.song).handoff(args.handoff)
            print(json.dumps(packet, ensure_ascii=False, separators=(",", ":")))
            return
        result, short = {}, args.brief
        for key in ([args.song] if args.song else req.roster(args.folder)[1]):
            work = Progress(args.folder, key)
            if args.save:
                work.save(args.save, args.state, args.next, args.file,
                          roles=args.roles, agent=args.agent, reopen=args.reopen,
                          heard=args.heard, analyzed=args.analyzed, solo=args.solo, checked=args.checked, anchors=args.anchor)
            status = work.status()
            short = args.brief or bool(args.save)
            result[key] = brief_status(status) if short else status
            if args.save:
                result["afterSummary"] = work.resume_command(args.save)
        print(json.dumps(result, ensure_ascii=False, indent=None if short else 2))
    except (ValueError, KeyError, OSError, TypeError, OverflowError, BadZipFile) as error:
        p.exit(2, f"{p.prog}: error: {error}\n")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    main()
