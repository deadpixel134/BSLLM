"""List jump timing and depth for every variant in each map. Read-only, v2 Info and v3 charts."""
import argparse
from contextlib import contextmanager, nullcontext
import hashlib
import json
from math import isclose
from pathlib import Path
import sys
from zipfile import BadZipFile, ZipFile

from install_map import component
from stage_audit import DRAFT_HELP, FIELDS, check_info, gameplay
from stage_cues import Clock, require
from stage_motion import map_jump


def __getattr__(name):
    # Project-specific reviewers historically use stage_variants.sight.measure.
    # Resolve the optional NumPy dependency only on actual trajectory requests.
    if name == "sight":
        import stage_sight
        return stage_sight
    raise AttributeError(name)


@contextmanager
def package(path):
    """Read root files in place. Never extract a ZIP or follow links out of a map."""
    path = Path(path)
    if path.name.lower() == "info.dat" and path.is_file():
        path = path.parent
    folder = path.is_dir()
    with (nullcontext() if folder else ZipFile(path)) as archive:
        files = {}
        names = (p.name for p in path.iterdir() if p.is_file()) if folder else archive.namelist()
        for name in names:
            if "/" in name or "\\" in name:
                continue
            require(name.casefold() not in files, f"Duplicate root filename: {name}")
            files[name.casefold()] = name

        def load(filename):
            name = files.get(component(filename).casefold())
            require(name is not None, f"Missing {filename} in {path}")
            if folder:
                entry = path / name
                require(entry.resolve().parent == path.resolve(), f"External file: {entry}")
                return entry.read_bytes()
            return archive.read(name)

        info = json.loads(load("Info.dat"))
        require(str(info.get("_version", "")).startswith("2."), "Expected v2 Info.dat")
        require(not info.get("_songTimeOffset"), "Resolve nonzero audio offset before comparing times")
        yield info, load


def ranges(rows):
    def bounds(field):
        values = [r["jump"][field] for r in rows]
        a, b = min(values), max(values)
        return dict(min=a, max=b, spread=b-a)

    return dict(variants=len(rows), jumpStartM=bounds("jumpStartM"), halfSeconds=bounds("halfSeconds"))


def bindings(info):
    slots, names, entries = set(), set(), {}
    for group in info["_difficultyBeatmapSets"]:
        mode = group["_beatmapCharacteristicName"]
        for diff in group["_difficultyBeatmaps"]:
            name = component(diff["_beatmapFilename"])
            slot = mode, diff["_difficulty"]
            require(slot not in slots and name.casefold() not in names,
                    f"Ambiguous chart binding: {mode}/{slot[1]} {name}")
            slots.add(slot)
            names.add(name.casefold())
            entries[name] = (mode, diff)
    require(entries, "No difficulty bindings")
    return entries


def check_bindings(old_info, info, entries, draft=False):
    old = bindings(old_info)
    changed = sorted(old.keys() ^ entries.keys())
    require(not changed, f"Added, missing or renamed charts: {changed}")
    for name, (mode, diff) in entries.items():
        other_mode, other = old[name]
        require(mode == other_mode, f"{name}: characteristic changed")
        for field in FIELDS:
            require(diff.get(field) == other.get(field), f"{name}: {field} changed")
    # Check pack-wide metadata only after locating variant-specific edits.
    for name in entries:
        check_info(old_info, info, name, draft)


def inspect_map(path, *, before=None, review=None, environment=None, groups=(), draft=False):
    """Call review(row, info, chart, old_info, old_chart) once per binding, even with tied distances."""
    rows = []
    baseline = package(before) if before is not None else nullcontext((None, None))
    with package(path) as (info, load), baseline as (old_info, load_old):
        entries = bindings(info)
        groups = list(groups)
        require(environment is not None or not groups, "Supply the target environment for selected groups")
        if environment is not None:
            from stage_environment import select_info, selectors
            require(load_old is not None, "An environment change requires a baseline")
            expected_info = select_info(old_info, environment)
            expected_rules = selectors(groups, environment=environment)
            require(expected_info == info, "Only the selected environment may change in Info.dat")
        if load_old:
            check_bindings(old_info if environment is None else expected_info, info, entries, draft)
        for name, (mode, diff) in entries.items():
            difficulty = diff["_difficulty"]
            try:
                raw = load(name)
                chart = json.loads(raw)
                require(str(chart.get("version", "")).startswith("3."), "Expected a v3 chart")
                old = None
                if load_old:
                    old = json.loads(load_old(name))
                    require(gameplay(old) == gameplay(chart), "Gameplay or timing differs from baseline")
                    if environment is not None:
                        from stage_environment import apply, light_bindings
                        require(light_bindings(old) <= light_bindings(chart),
                                "An existing custom light or event binding disappeared")
                        def ids(c):
                            return [e for e in c.get("customData",{}).get("environment",[]) if "id" in e]
                        for key in ("basicBeatmapEvents","colorBoostBeatmapEvents","basicEventTypesWithKeywords",
                                    "useNormalEventsAsCompatibleEvents","lightColorEventBoxGroups",
                                    "lightRotationEventBoxGroups","lightTranslationEventBoxGroups","vfxEventBoxGroups"):
                            require(old.get(key)==chart.get(key), f"{key} changed during the environment switch")
                        draft = dict(chart, customData=dict(chart.get("customData",{})))
                        draft["customData"]["environment"] = ids(old) + [
                            e for e in chart.get("customData",{}).get("environment",[]) if "id" not in e]
                        apply(draft, expected_info, groups)
                        require(ids(chart) == ids(draft) and all(r in ids(chart) for r in expected_rules),
                                "Unexpected or missing environment selectors")
                jump = map_jump(info, diff, chart)
                clock = Clock(info["_beatsPerMinute"], chart.get("bpmEvents", ()))
                row = dict(mode=mode, difficulty=difficulty, chart=name,
                           label=(diff.get("_customData") or {}).get("_difficultyLabel", ""),
                           sha256=hashlib.sha256(raw).hexdigest(),
                           offsetBeats=diff.get("_noteJumpStartBeatOffset", 0),
                           jump=jump, approachLeadSeconds=jump["halfSeconds"]+jump["leadSeconds"],
                           bpmSegments=len(clock.b))
                if review is not None:
                    result = review(row, info, chart, old_info, old)
                    require(isinstance(result, dict) and result, "Missing variant review")
                    row["review"] = result
                rows.append(row)
            except (KeyError, TypeError, ValueError, OSError, AttributeError) as err:
                raise ValueError(f"{mode}/{difficulty} {name}: {err}") from err
    extent = ranges(rows)
    for r in rows:
        r["farthestJump"] = isclose(r["jump"]["jumpStartM"], extent["jumpStartM"]["max"])
        r["longestJumpLead"] = isclose(r["jump"]["halfSeconds"], extent["halfSeconds"]["max"])
    return dict(path=str(path), title=info.get("_songName"), bpm=info["_beatsPerMinute"],
                comparedTo=str(before) if before is not None else None,
                **extent, charts=rows)


def inventory(paths, **options):
    maps = [inspect_map(path, **options) for path in paths]
    require(maps, "Expected one or more maps")
    return dict(maps=maps, acrossPackages=ranges([r for m in maps for r in m["charts"]]),
                largestWithinPackageM=max(m["jumpStartM"]["spread"] for m in maps),
                scope="Each package is independent. Map defaults describe movement only. "
                      "Even a shared scene needs a separate visibility check per chart.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("maps", nargs="+", type=Path, help="Map folders, Info.dat paths or flat ZIPs")
    p.add_argument("--before", type=Path, help="Check one stage edit against its original package")
    p.add_argument("--draft-info", action="store_true", help="With --before. " + DRAFT_HELP)
    p.add_argument("--environment", metavar="NAME", help="With --before, allow only the named environment and selected structural removals")
    p.add_argument("--group", action="append", default=[], metavar="NAME",
                   help="structure, floor, spectrum, rings or a name from stage_environment.py --list")
    p.add_argument("--span", nargs=2, type=float, metavar=("START_SEC", "END_SEC"),
                   help="With --before, compare the shapes with the notes of all charts using stage_sight")
    p.add_argument("--fps", type=int, default=60)
    p.add_argument("--strict", action="store_true", help="Exit 1 on a --span review candidate")
    p.add_argument("--all", action="store_true",
                   help="With --span, print every row. By default a long list keeps one row for each of its first 5 tracks "
                        "and notShown counts the rest.")
    a = p.parse_args()
    if a.before and len(a.maps) != 1:
        p.error("Compare one edited package per --before")
    if a.group and not a.environment:
        p.error("--group needs --environment")
    if a.environment and (not a.before or a.span):
        p.error("--environment requires --before and a separate review of the final scene")
    if a.draft_info and (not a.before or a.environment):
        p.error("--draft-info requires --before without --environment")
    if (a.span and not a.before) or ((a.strict or a.all) and not a.span):
        p.error("--span requires --before, --strict and --all require --span")

    if a.span:
        try:
            import stage_sight as sight
        except ModuleNotFoundError as exc:
            if exc.name != "numpy":
                raise
            p.error("--span uses NumPy. Omit --span for the standard-library jump and binding inventory.")

    def project(row, info, chart, old_info, old):
        try:
            found = sight.measure(old, chart, old_info, info, row["chart"], a.span,
                                  fps=a.fps, near=.65, motion=True, draft=a.draft_info)
        except sight.NotJudged as err:
            return dict(judged="none", reason=str(err), needsReview=False)
        return found if a.all else sight.brief(found, 5)

    try:
        result = inventory(a.maps, before=a.before, review=project if a.span else None, environment=a.environment, groups=a.group,
                           draft=a.draft_info)
        if a.span:
            charts = result["maps"][0]["charts"]
            result["needsReview"] = any(r["review"]["needsReview"] for r in charts)
        print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
        if a.span:
            left = [f"{r['chart']} ({r['review']['judged']})" for r in charts if r["review"]["judged"] != "all"]
            if left:
                print("stage variants did not judge everything. See unread and reason in", ", ".join(left), file=sys.stderr)
            if any("notShown" in r["review"] for r in charts):
                print("stage variants cut long lists. See notShown, and add --all for every row", file=sys.stderr)
            if all(r["review"]["judged"] == "none" for r in charts):
                return 3
        return int(a.strict and result["needsReview"])
    except (ValueError, IndexError, KeyError, TypeError, AttributeError, OSError, OverflowError, BadZipFile) as err:
        print(f"stage variants failed: {err}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    sys.exit(main())
