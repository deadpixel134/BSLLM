"""Check declared and used mods on the Vivify stages of a finished ZIP, read-only."""
import argparse
import json
from collections import Counter
import sys
from zipfile import BadZipFile, ZipFile

PAIR = ("Vivify", "Noodle Extensions")
VIVIFY = {"InstantiatePrefab", "SetMaterialProperty", "SetGlobalProperty", "Blit",
          "SetAnimatorProperty", "AssignObjectPrefab", "SetRenderingSettings",
          "CreateCamera", "SetCameraProperty", "CreateScreenTexture"}
FAKES = ("fakeObstacles", "fakeColorNotes", "fakeBombNotes", "fakeBurstSliders")


# Heck reads these on notes and walls only when Noodle Extensions is on.
PLACED = {"coordinates", "worldRotation", "localRotation", "size", "scale", "uninteractable", "disableNoteGravity",
          "disableNoteLook", "noteJumpMovementSpeed", "noteJumpStartBeatOffset"}
MOVED = {"offsetPosition", "definitePosition", "offsetWorldRotation", "localRotation", "scale", "dissolve",
         "dissolveArrow", "interactable", "time"}
OBJECTS = ("colorNotes", "bombNotes", "obstacles", "sliders", "burstSliders")


def mods_used(chart):
    """Mods whose effects a v3 chart cannot show without a declaration in Info.dat."""
    custom = chart.get("customData") or {}
    events = custom.get("customEvents") or ()
    kinds = {e.get("t") for e in events}
    objects = [obj.get("customData") or {} for key in OBJECTS for obj in chart.get(key) or ()]
    listed = lambda value: value if isinstance(value, list) else [value]
    tracks = {t for data in objects if data.get("track") for t in listed(data["track"])}
    moved = any(e.get("t") in ("AnimateTrack", "AssignPathAnimation") and MOVED & (d := e.get("d") or {}).keys()
                and tracks & set(listed(d.get("track"))) for e in events)
    found = dict.fromkeys(["Vivify"] if kinds & VIVIFY else [])
    if (kinds & {"AssignTrackParent", "AssignPlayerToTrack"} or any(custom.get(key) for key in FAKES)
            or moved or any(PLACED & data.keys() or MOVED & (data.get("animation") or {}).keys() for data in objects)):
        found["Noodle Extensions"] = None
    if (custom.get("environment") or "AnimateComponent" in kinds
            or any(e.get("customData") for e in chart.get("basicBeatmapEvents") or ())):
        found["Chroma"] = None
    return list(found)


def evidence(chart):
    """Count common stage cues, excluding shared AnimateTrack and gameplay edits."""
    custom = chart.get("customData") or {}
    vivify, noodle = Counter(), Counter()
    for event in custom.get("customEvents") or ():
        name, data = event.get("t"), event.get("d")
        if not isinstance(data, dict) or not data or "b" not in event:
            continue
        if name in VIVIFY:
            vivify[name] += 1
        if name == "AssignTrackParent" and data.get("parentTrack") and data.get("childrenTracks"):
            noodle[name] += 1
    for key in FAKES:
        count = sum(isinstance(obj, dict) and "b" in obj for obj in custom.get(key) or ())
        if count:
            noodle[key] = count
    return vivify, noodle


def review(package, members=()):
    """With explicit filenames, detect even intended Vivify stages missing every cue.
    Vivify alone is valid. Only a mod that is really used needs its requirement."""
    selected = set(members)
    rows = []
    with ZipFile(package) as archive:
        entries = Counter(archive.namelist())

        def read(name):
            if entries[name] != 1:
                raise ValueError(f"Expected one {name} file in the ZIP.")
            return json.loads(archive.read(name).decode("utf-8-sig"))

        info = read("Info.dat" if "Info.dat" in entries else "info.dat")
        if "_difficultyBeatmapSets" not in info:
            raise ValueError("This check supports v2 Info.dat with v3 difficulties.")
        for group in info["_difficultyBeatmapSets"]:
            for diff in group["_difficultyBeatmaps"]:
                name = diff["_beatmapFilename"]
                if selected and name not in selected:
                    continue
                meta = diff.get("_customData") or {}
                required = meta.get("_requirements") or []
                if not isinstance(required, list):
                    raise ValueError(f"Check _requirements in {name}.")
                chart = read(name)
                vivify, noodle = evidence(chart)
                suggested = meta.get("_suggestions") or []
                if not selected and not vivify and "Vivify" not in required and "Vivify" not in suggested:
                    continue
                if not str(chart.get("version", "")).startswith("3."):
                    raise ValueError(f"Check the v3 difficulty structure of {name}.")
                rows.append(dict(chart=name, vivify=vivify, noodle=noodle,
                                 missing_requirements=[mod for mod, cues in zip(PAIR, (vivify, noodle))
                                                       if cues and mod not in required],
                                 review_cues=[] if vivify else ["Vivify"]))
    missing = selected.difference(row["chart"] for row in rows)
    if missing:
        raise ValueError(f"Difficulties missing from Info.dat {sorted(missing)}")
    if not rows:
        raise ValueError("No Vivify difficulty found. Specify a difficulty filename.")
    return rows


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", help="Finished map ZIP")
    parser.add_argument("members", nargs="*", help="Intended Vivify v3 filenames in Info.dat")
    args = parser.parse_args()
    try:
        results = review(args.package, args.members)
    except (BadZipFile, OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        parser.error(str(exc))
    print(json.dumps(results, ensure_ascii=False, indent=2))
    if any(row["missing_requirements"] or row["review_cues"] for row in results):
        raise SystemExit(1)
