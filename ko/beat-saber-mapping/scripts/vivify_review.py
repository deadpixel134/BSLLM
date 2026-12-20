"""Check the selected Vivify + Noodle Extensions stages in a finished ZIP, read-only."""
import argparse
import json
from collections import Counter
from zipfile import BadZipFile, ZipFile

PAIR = ("Vivify", "Noodle Extensions")
VIVIFY = {"InstantiatePrefab", "SetMaterialProperty", "SetGlobalProperty", "Blit",
          "SetAnimatorProperty", "AssignObjectPrefab", "SetRenderingSettings",
          "CreateCamera", "SetCameraProperty", "CreateScreenTexture"}
FAKES = ("fakeObstacles", "fakeColorNotes", "fakeBombNotes", "fakeBurstSliders")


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
    """With explicit filenames, detect even stages missing BOTH mods and all cues."""
    selected = set(members)
    rows = []
    with ZipFile(package) as archive:
        entries = Counter(archive.namelist())

        def read(name):
            if entries[name] != 1:
                raise ValueError(f"ZIP에서 {name} 파일 하나를 찾을 수 없습니다.")
            return json.loads(archive.read(name).decode("utf-8-sig"))

        info = read("Info.dat" if "Info.dat" in entries else "info.dat")
        if "_difficultyBeatmapSets" not in info:
            raise ValueError("이 검사는 v2 Info.dat와 v3 난이도 조합을 지원합니다.")
        for group in info["_difficultyBeatmapSets"]:
            for diff in group["_difficultyBeatmaps"]:
                name = diff["_beatmapFilename"]
                if selected and name not in selected:
                    continue
                meta = diff.get("_customData") or {}
                required = meta.get("_requirements") or []
                if not isinstance(required, list):
                    raise ValueError(f"{name}의 _requirements 형식을 확인하세요.")
                chart = read(name)
                vivify, noodle = evidence(chart)
                suggested = meta.get("_suggestions") or []
                if not selected and not vivify and "Vivify" not in required and "Vivify" not in suggested:
                    continue
                if not str(chart.get("version", "")).startswith("3."):
                    raise ValueError(f"{name}의 v3 난이도 형식을 확인하세요.")
                rows.append(dict(chart=name, vivify=vivify, noodle=noodle,
                                 missing_requirements=[mod for mod in PAIR if mod not in required],
                                 review_cues=[mod for mod, cues in zip(PAIR, (vivify, noodle)) if not cues]))
    missing = selected.difference(row["chart"] for row in rows)
    if missing:
        raise ValueError(f"Info.dat에 없는 난이도 {sorted(missing)}")
    if not rows:
        raise ValueError("Vivify를 사용한 난이도를 찾지 못했습니다. 대상 파일명을 지정하세요.")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", help="Finished map ZIP")
    parser.add_argument("members", nargs="*", help="Intended paired v3 filenames in Info.dat")
    args = parser.parse_args()
    try:
        results = review(args.package, args.members)
    except (BadZipFile, OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        parser.error(str(exc))
    print(json.dumps(results, ensure_ascii=False, indent=2))
    if any(row["missing_requirements"] or row["review_cues"] for row in results):
        raise SystemExit(1)
