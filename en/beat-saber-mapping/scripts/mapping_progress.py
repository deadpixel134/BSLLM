"""Per-song handoffs for local mapping work. No scheduling, network or installation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import BadZipFile

if __package__:
    from . import request_scope as req, stage_review as review, stage_media
else:
    import request_scope as req
    import stage_review as review
    import stage_media

ROLES = ("brief", "chart", "stage", "package", "install")


SKILL = Path(__file__).resolve().parents[1] / "SKILL.md"


def role_guidance(role):
    """Read the live role bullets. Never copy policy from a worker template or checkpoint."""
    names = {"chart": ("채보", "Chart"), "stage": ("무대", "Stage")}
    req.require(role in names, "Choose chart or stage")
    lines = SKILL.read_text(encoding="utf-8-sig").splitlines()
    selected = []
    for labels in (("위임·재개", "Delegation"), ("제작 전", "Before building"), names[role]):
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
        self.states = {}
        self.reload()

    def inputs(self):
        """Bind to this source and media, not to another worker's changing notes or ratings."""
        row = req.read(self.folder, req.REVIEW)[self.song]
        review.validate_source(row, self.stamp, self.scope["mode"] == "unattended")
        footage = req.available(self.scope, self.source)
        if footage and row["unattended"]:
            stage_media.check_files(self.folder, footage, row.get("media"))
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

    def reload(self):
        self.states = {}
        source = self.inputs()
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

    def save(self, role, state, next_step, files=(), *, roles=None, agent=None, reopen=False,
             heard=None, analyzed=None):
        req.require(role in ROLES and state in ("ready", "working", "blocked") and req.filled(next_step),
                    "Choose a role, state and a concrete next step")
        previous = self.states.get(role, {})
        req.require(reopen or previous.get("state") != "ready", "Already ready. Inspect first or use --reopen")
        req.require(role == "brief" or roles is None, "Only the brief chooses the roles")
        if role in ("stage", "chart"):
            req.require(role in self.dependencies("package"), "Role outside assignment")
        if role == "install":
            req.require(self.scope["delivery"] == "install", "ZIP delivery excludes installation")
        parents = {}
        for parent in self.dependencies(role):
            current = self.states.get(parent, {})
            req.require(current.get("state") == "ready", f"Recheck {parent} before starting {role}")
            parents[parent] = req.fingerprint(current)
        outputs = list(files)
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
        # Self-reported coverage is independent of file checks and the next action.
        for name, value in (("heard", heard), ("analyzed", analyzed)):
            if value is not None:
                req.require(role in ("chart", "stage") and req.filled(value),
                            "Record audio evidence on the assigned chart or stage role")
                record[name] = value
            elif (previous.get("source") == self.identity and previous.get("parents") == parents
                  and previous.get("agent") == record["agent"] and name in previous):
                record[name] = previous[name]
        if not outputs and previous and state != "ready":
            record["files"] = previous["files"]
        if role == "brief":
            chosen = roles or previous.get("roles") or req.roles(self.scope)
            req.require(req.strings(chosen) and chosen and set(chosen) <= {"chart", "stage"} and
                        set(chosen) == set(req.roles(self.scope)), "Check the assigned roles")
            record["roles"] = chosen
        if role in ("stage", "package", "install") and state == "ready":
            record["review"] = review_stamp(row, role)
        self.reload()
        req.require(self.identity == record["source"] and self.states.get(role, {}) == previous and
                    all(req.fingerprint(self.states.get(p, {})) == h for p, h in parents.items()),
                    "Handoff changed while saving. Inspect again")
        if "review" in record:
            req.require(review_stamp(req.read(self.folder, req.REVIEW)[self.song], role) == record["review"],
                        "Review changed while saving. Inspect again")
        atomic(self.root / (role + ".json"), record)
        self.states[role] = record

    def handoff(self, role):
        """One worker, one song. Keep the user's recorded scope separate from saved work."""
        req.require(role in req.roles(self.scope) and role in self.dependencies("package"),
                    "Role outside assignment")
        status = brief_status(self.status())
        scope = {k: self.scope[k] for k in ("mode", "delivery", "task", "downloads", "variants",
                                           "requirements", "delegated") if k in self.scope}
        scope["playbackRequired"] = self.song in self.scope.get("playback", [])
        source = self.source
        media = dict(audio=source["audio"], kind=source["kind"],
                     videos=stage_media.references(source) if source["kind"] != "audio" else [])
        shared = self.states.get("brief", {})
        files = list(shared.get("files", {})) if shared.get("state") == "ready" else []
        return dict(skill=str(SKILL), guidance=role_guidance(role), song=self.song, role=role,
                    directory=str(self.folder), zip=source["zip"], request=scope, media=media,
                    brief=status["brief"], sharedFiles=files, resume=status[role])

    def status(self):
        order = ["brief", *self.dependencies("package"), "package"]
        if self.scope["delivery"] == "install":
            order.append("install")
        return {k: self.states.get(k, {"state": "missing"}) for k in order}


def brief_status(status):
    """Keep recovery instructions and stale evidence without duplicating file manifests."""
    fields = ("state", "recordedState", "agent", "next", "heard", "analyzed", "recheck")
    return {role: {k: step[k] for k in fields if k in step} for role, step in status.items()}


def main():
    p = argparse.ArgumentParser(description="Read or save local per-song handoffs outside the map ZIP")
    p.add_argument("folder", type=Path)
    p.add_argument("--song")
    action = p.add_mutually_exclusive_group()
    action.add_argument("--save", choices=ROLES)
    action.add_argument("--handoff", choices=("chart", "stage"),
                        help="Read current skill guidance, recorded scope and resume point for one --song")
    p.add_argument("--state", choices=("working", "blocked", "ready"))
    p.add_argument("--agent", help="Worker label and selected model, never credentials")
    p.add_argument("--heard", help="Direct listening only: recording and cumulative covered times")
    p.add_argument("--analyzed", help="Signal estimates: recording, range, findings and any input limitation")
    p.add_argument("--next", help="Exact next action or last verified passage")
    p.add_argument("--file", type=Path, action="append", default=[])
    p.add_argument("--roles", nargs="+", choices=("chart", "stage"))
    p.add_argument("--reopen", action="store_true")
    p.add_argument("--brief", action="store_true", help="Show states, agents, next actions and recheck reasons")
    args = p.parse_args()
    try:
        if args.save:
            req.require(args.song and args.next and args.state, "Use --song, --state and --next when saving")
        else:
            req.require(not any((args.state, args.agent, args.heard, args.analyzed, args.next, args.file, args.roles, args.reopen)),
                        "State changes need --save")
        if args.handoff:
            req.require(args.song, "Use --song with --handoff")
            packet = Progress(args.folder, args.song).handoff(args.handoff)
            print(json.dumps(packet, ensure_ascii=False, separators=(",", ":")))
            return
        result = {}
        for key in ([args.song] if args.song else req.roster(args.folder)[1]):
            work = Progress(args.folder, key)
            if args.save:
                work.save(args.save, args.state, args.next, args.file,
                          roles=args.roles, agent=args.agent, reopen=args.reopen,
                          heard=args.heard, analyzed=args.analyzed)
            status = work.status()
            result[key] = brief_status(status) if args.brief else status
        print(json.dumps(result, ensure_ascii=False, indent=None if args.brief else 2))
    except (ValueError, KeyError, OSError, TypeError, OverflowError, BadZipFile) as error:
        p.error(str(error))


if __name__ == "__main__":
    main()
