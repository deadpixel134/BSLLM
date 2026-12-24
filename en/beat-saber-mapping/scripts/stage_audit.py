"""Read-only audit of a stage_cues layer on a fresh v3 chart. No game access.
Compares to the exact pre-merge chart, not to a stripped copy of a finished map.
Requires matching Info.dat rows. Other authors' event dialects are out of scope.
"""
import argparse
import copy
import hashlib
import json
import math
import sys
import traceback
from collections import Counter, defaultdict
from pathlib import Path
from stage_cues import Clock, clean, digest, require, vec

def hides(entry):
    """An entry that only switches off a built-in object. It adds nothing to project."""
    return set(entry) == {"id", "lookupMethod", "active"} and entry["active"] is False


KEYS = ("version", "colorNotes", "bombNotes", "sliders", "burstSliders", "obstacles",
        "bpmEvents", "rotationEvents", "njsEvents", "waypoints")
FIELDS = ("_difficulty", "_difficultyRank", "_beatmapFilename",
          "_noteJumpMovementSpeed", "_noteJumpStartBeatOffset")
SCREEN = ("_beatsPerMinute", "_songTimeOffset", "_shuffle", "_shufflePeriod",
          "_environmentName", "_songFilename")
DRAFT = "If the baseline is the chart worker's folder, with a temporary environment in its Info.dat, add --draft-info"
DRAFT_HELP = ("The baseline is the chart worker's folder and its Info.dat still has a temporary environment, preview or author. "
              "Difficulty, NJS, offset, tempo and audio must match all the same")


def read(f):
    obj = json.loads(Path(f).read_text(encoding="utf-8-sig"))
    digest(obj)
    return obj


def gameplay(data):
    return digest({k:data[k] for k in KEYS if k in data})


def binding(info, filename):
    found = [(s["_beatmapCharacteristicName"], v) for s in info["_difficultyBeatmapSets"]
             for v in s["_difficultyBeatmaps"] if v["_beatmapFilename"] == filename]
    require(len(found) == 1, f"Need one Info row for {filename}")
    return found[0]


def unlike(a, b, path=""):
    """Names of the values that differ between two JSON objects."""
    if isinstance(a, dict) and isinstance(b, dict):
        return [x for k in sorted(set(a)|set(b)) for x in unlike(a.get(k), b.get(k), f"{path}.{k}" if path else k)]
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return [x for i, (p, q) in enumerate(zip(a, b)) for x in unlike(p, q, f"{path}[{i}]")]
    return [] if a == b else [path]


def plain(err):
    """A bare key or type error names no cause. Say what could not be read and where."""
    if isinstance(err, (ValueError, OSError)):
        return str(err)
    at = traceback.extract_tb(err.__traceback__)[-1]
    return (f"Unsupported stage data, {type(err).__name__} {err} at {Path(at.filename).name}:{at.lineno}. "
            "This tool cannot read it. Not a verdict on the stage")


def same_setup(before, after, filename, draft=False):
    """With draft, the first Info.dat is the one the chart worker used while the stage was still being made."""
    a, u = binding(before, filename)
    b, v = binding(after, filename)
    changed = ([] if a == b else ["_beatmapCharacteristicName"]) + [k for k in FIELDS if u.get(k) != v.get(k)] + [
        k for k in SCREEN if before.get(k) != after.get(k) and not (draft and k == "_environmentName")]
    require(not changed, f"Difficulty, NJS, clock or environment changed: {', '.join(changed)}"
            + (f". {DRAFT}" if changed == ["_environmentName"] else ""))
    return u, v


def same_play(before, result, info_before, info, filename, draft=False):
    """Both charts need the same notes, timing and environment. The stage itself is not judged here."""
    require(str(result.get("version", "")).startswith("3.") and gameplay(before)==gameplay(result),
            "v3 gameplay or timing differs from baseline")
    same_setup(info_before, info, filename, draft)
    require(info.get("_songTimeOffset", 0) == 0, "Resolve nonzero audio offset by anchor before auditing")


def stable(info):
    """Info.dat without what a stage may add, the mod lists and the Windows bundle."""
    v=copy.deepcopy(info)
    root=v.get("_customData",{})
    bundles=root.get("_assetBundle",{})
    bundles.pop("_windows2021",None)
    if not bundles:root.pop("_assetBundle",None)
    if not root:v.pop("_customData",None)
    for group in v["_difficultyBeatmapSets"]:
        for item in group["_difficultyBeatmaps"]:
            cd=item.get("_customData",{})
            cd.pop("_requirements",None)
            cd.pop("_suggestions",None)
            if not cd:item.pop("_customData",None)
    return v


def check_info(before, after, filename, draft=False):
    u, v = same_setup(before, after, filename, draft)
    old = u.get("_customData") or {}
    new = v.get("_customData") or {}
    require(all(new.get(k) == value for k, value in old.items() if k not in ("_requirements", "_suggestions")),
            "Existing difficulty metadata removed")
    needed = new.get("_requirements", [])
    require(isinstance(needed,list) and set(old.get("_requirements", [])) <= set(needed),
            "Invalid or removed requirements")
    # Chroma also switches on from the optional list. Noodle Extensions and Vivify do not.
    offered = new.get("_suggestions", [])
    require(isinstance(offered,list) and set(old.get("_suggestions", [])) <= set(offered) | set(needed),
            "Invalid or removed suggestions")
    # Only additions to the mod lists and to the Windows bundle field may differ.
    other = unlike(stable(before), stable(after))
    require(draft or not other, f"Unrelated Info.dat changes: {', '.join(other[:6])}. "
            f"Undo what the stage did not need. {DRAFT}")
    for group in before["_difficultyBeatmapSets"]:
        for item in group["_difficultyBeatmaps"]:
            file=item["_beatmapFilename"]
            old_reqs=item.get("_customData",{}).get("_requirements",[])
            new_reqs=binding(after,file)[1].get("_customData",{}).get("_requirements",[])
            require(set(old_reqs)<=set(new_reqs),"Existing requirements removed")
    return set(needed) | ({"Chroma"} & set(offered))


def points(rows, n, hidden=False, unit=False):
    require(isinstance(rows, list) and rows, "Missing animation")
    prev = -1
    for row in rows:
        v = vec(row, n+1)
        require(prev < v[-1] <= 1 and v[-1] >= 0, "Bad normalized times")
        if unit:
            require(all(0 <= x <= 1 for x in v[:-1]), "Opacity out of range")
        prev = v[-1]
    require(rows[0][-1] == 0 and (prev == 1 or len(rows) == 1), "Incomplete animation")
    if hidden:
        require(not any(rows[0][:-1]) and not any(rows[-1][:-1]), "Uncleared animation")
    return rows


def additions(before, result):
    """Recover only new entries. Reject edited or reordered source events."""
    diff = copy.deepcopy(result)
    for k in ("basicBeatmapEvents", "customEvents", "fakeObstacles", "environment", "materials"):
        old, new = ((before, diff) if k == "basicBeatmapEvents" else
                    (before.get("customData", {}), diff.setdefault("customData", {})))
        x = old.get(k, {} if k == "materials" else [])
        y = new.get(k, {} if k == "materials" else [])
        if k == "materials":
            for name, val in x.items():
                require(y.pop(name) == val, "Existing material was changed")
        else:
            extra, i = [], 0
            for row in y:
                if i < len(x) and row == x[i]:
                    i += 1
                else:
                    extra.append(row)
            require(i == len(x), f"Source {k} changed")
            if k != "environment":
                beats = [clean(r["b"]) for r in y]
                require(beats == sorted(beats), f"Unordered timeline {k}")
            y = extra
        new[k] = y
    for old, new, allowed in ((before, diff, {"basicBeatmapEvents", "customData"}),
            (before.get("customData", {}), diff.get("customData", {}),
             {"customEvents","fakeObstacles","environment","materials"})):
        require(all(old.get(k) == new.get(k) for k in set(old)|set(new) if k not in allowed),
                "Unreviewed edits outside the visual layer")
    return dict(customData={k:v for k,v in diff["customData"].items()
                            if k in {"customEvents","fakeObstacles","environment","materials"} and v},
                basicBeatmapEvents=diff["basicBeatmapEvents"])


def load_report(proof, bundle, info):
    """Check the bundle-check.json that is handed off with a Windows bundle. Name everything it lacks at once,
    so that nobody has to read this source to write one."""
    where = "See references/stage-tools.md#build-a-vivify-bundle-in-linear-color"
    require(isinstance(proof, dict), f"A Vivify stage needs --proof with the bundle-check.json of its bundle. {where}")
    lacks = [k for k, kind in (("sha256",str),("crc",int),("entries",list),("floatProperties",list))
             if not isinstance(proof.get(k), kind)]
    lacks += [k for k in ("loaded","supported","materialsLinked","resets") if not proof.get(k)]
    if proof.get("platform") != "StandaloneWindows64":
        lacks.append('platform "StandaloneWindows64"')
    require(not lacks, f"bundle-check.json lacks {', '.join(lacks)}. Add each to that file once Unity has confirmed it, "
            f"never before. {where}")
    require(bundle and Path(bundle).name=="bundleWindows2021.vivify" and
            hashlib.sha256(Path(bundle).read_bytes()).hexdigest()==proof["sha256"].lower(),
            "bundle-check.json belongs to a different bundle. Its sha256 is not the one of bundleWindows2021.vivify")
    bound = ((info.get("_customData") or {}).get("_assetBundle") or {}).get("_windows2021")
    require(bound==proof["crc"] and 0 < bound < 2**32,
            f"Info.dat gives the bundle CRC {bound}, bundle-check.json {proof['crc']}")


def check_lights(events, baseline, required):
    """Check timing for every command. Only persistent groups need an explicit off."""
    locked = {e["et"] for e in baseline}
    latest, state, counts, unverified = {}, {}, Counter(), []
    fields = {"b", "et", "i", "f"}
    for e in events:
        g, value, beat = e["et"], e["i"], clean(e["b"])
        at = f"et={g}, i={value}, beat={beat}"
        data = e.get("customData", {})
        require(type(g) is int and g >= 0 and type(value) is int and value >= 0
                and beat >= 0 and clean(e["f"]) > 0 and isinstance(data, dict)
                and set(e) in (fields, fields | {"customData"}), f"Invalid light fields at {at}")
        require(g not in locked and beat > latest.get(g, -1), f"Conflicting light command at {at}")
        latest[g] = beat
        if "color" in data:
            vec(data["color"], 4)
            required.add("Chroma")
        if g <= 4:
            require(not data or (value and set(data) == {"color"}), f"Bad color metadata at {at}")
            kind = {0: "off", 1: "on", 3: "fade", 4: "transition"}.get(value)
        elif g in (12, 13):
            kind = {0: "spinOff", 1: "spin"}.get(value)
            if value == 1 or data:
                require(value and set(data) == {"speed", "direction"}
                        and type(data["direction"]) is int and data["direction"] in (0, 1)
                        and 0 < clean(data["speed"]) <= 4, f"Bad spin metadata at {at}")
                required.add("Chroma")
        elif g == 8 and value == 0 and not data:
            counts["ringRotation"] += 1
            continue
        else:
            kind = None
        if kind is None:
            unverified.append(dict(et=g, i=value, b=beat))
            continue
        counts[kind] += 1
        state[g] = value
    active = sorted(g for g, value in state.items() if value)
    require(not active, f"Light or spin left active in groups {active}")
    return sorted(state.keys() - {e["et"] for e in unverified}), counts, unverified


def audit(before, result, info_before, info, chart_name, proof=None, bundle=None, end=None, draft=False):
    same_play(before, result, info_before, info, chart_name, draft)
    mods = check_info(info_before, info, chart_name, draft)
    clock = Clock(info["_beatsPerMinute"], before.get("bpmEvents", ()))
    layer = additions(before, result)
    cd = layer["customData"]
    mats = cd.get("materials", {})
    added = cd.get("environment", ())
    require(all("geometry" in e or hides(e) for e in added),
            "Unsupported environment edit. Only switched-off built-in objects are read here. Review the rest separately")
    hidden = [e for e in added if "geometry" not in e]
    made = [e for e in added if "geometry" in e]
    objs, fake = {}, {}
    anim, paths = defaultdict(list), {}
    started, stopped, props = {}, {}, []
    required = set()
    ends = []
    for m in mats.values():
        require(set(m)=={"shader","color"} and m["shader"]=="Glowing" and vec(m["color"],4)[3]==0,
                "Unsupported material. Only Glowing shapes with zero bloom alpha are read here. Review the rest separately")
    require({e["geometry"]["material"] for e in made}==set(mats),"Orphan material")
    if hidden:
        required.add("Chroma")
    for obj in made:
        require(set(obj)=={"geometry","track","position","scale","localRotation"} and
                set(obj["geometry"])=={"type","material","collision"}, "Unknown geometry field")
        t = obj["track"]
        g = obj["geometry"]
        require(isinstance(t,str) and t and t not in objs and g["collision"] is False
                and g["type"] in {"Cube","Sphere"} and g["material"] in mats, "Unbound unsafe geometry")
        require(vec(obj["scale"]) == [0,0,0] and vec(obj["position"])[2] > 0, "Invalid geometry start")
        vec(mats[g["material"]]["color"],4)
        vec(obj["localRotation"])
        objs[t] = obj
        required.add("Chroma")
    for wall in cd.get("fakeObstacles", ()):
        d = wall["customData"]
        t = d["track"]
        require(set(wall)=={"b","x","y","w","h","d","customData"} and
                set(d)=={"uninteractable","track","coordinates","size","color","noteJumpMovementSpeed",
                         "noteJumpStartBeatOffset","localRotation"}, "Unknown fake wall field")
        require(isinstance(t,str) and t and t not in objs and t not in fake and d.get("uninteractable") is True
                and clean(wall["d"]) > 0 and min(vec(d["size"])) > 0, "Unsafe or duplicate fake obstacle")
        require(d.get("noteJumpMovementSpeed") == 14 and d.get("noteJumpStartBeatOffset") == 0,
                "Re-evaluate spawn lead time for edited fake")
        vec(d["coordinates"],2)
        vec(d["color"],4)
        vec(d["localRotation"])
        fake[t] = wall
        required.update(("Noodle Extensions","Chroma"))
    for e in cd.get("customEvents", ()):
        b, k, d = clean(e["b"]), e["t"], e["d"]
        dur = clean(d.get("duration", 0))
        require(set(e)=={"b","t","d"} and b >= 0 and dur >= 0, "Unknown event field or negative event time")
        spec={"AssignPathAnimation":{"track","duration","definitePosition"},
              "DestroyObject":{"id"},"InstantiatePrefab":{"id","asset","position","scale"},
              "SetMaterialProperty":{"asset","properties","duration"}}
        if k in spec:require(set(d)==spec[k], "Unsupported event property")
        ends.append(clock.reach(b,dur))
        if k in ("AnimateTrack","AssignPathAnimation"):
            t = d["track"]
            require(t in objs or t in fake, f"Dangling target {t}")
            if k == "AnimateTrack":
                anim[t].append((b,dur,d))
            else:
                require(t in fake and t not in paths and dur == 0, "Invalid path target")
                pos = points(d["definitePosition"],3)
                require(len(pos)==2 and pos[0][:3]==pos[1][:3] and pos[0][2]>0, "Review path manually")
                paths[t] = (b,pos[0][:3])
        elif k == "InstantiatePrefab":
            t = d["id"]
            require(t and t not in started and vec(d["scale"]) == [1,1,1], "Duplicate or invalid prefab")
            vec(d["position"])
            started[t] = (b,d["asset"])
            required.add("Vivify")
        elif k == "DestroyObject":
            t = d["id"]
            require(t in started and t not in stopped and started[t][0] < b, "Unpaired destroy")
            stopped[t] = b
        elif k == "SetMaterialProperty":
            require(dur>0 and d["properties"], "Empty surface animation")
            props.append((b,clock.reach(b,dur),d))
            required.add("Vivify")
        else:
            raise ValueError(f"Unsupported event {k}. Review separately")
    old_data=json.dumps(before,ensure_ascii=False)
    require(not any(json.dumps(t,ensure_ascii=False) in old_data for t in set(anim)|set(started)),
            "Track or prefab ID collides with source data")
    require(set(started)==set(stopped), "Prefab left alive")
    require(set(anim)==(set(objs)|set(fake)) and set(fake)==set(paths), "Unanimated or unbound objects")
    for t,obj in objs.items():
        require(len(anim[t])==1, "Unexpected geometry animation")
        a, dur, d = anim[t][0]
        require(dur > 0 and set(d) <= {"track","duration","scale","position"}, "Review geometry track")
        sizes = points(d["scale"],3,True)
        require(max(max(v[:3]) for v in sizes)>0 and min(min(v[:3]) for v in sizes)>=0, "Invalid scale")
        if "position" in d:
            path = points(d["position"],3)
            require(path[0][:3] == obj["position"] and min(v[2] for v in path)>0, "Unsafe path")
    for t,w in fake.items():
        require(len(anim[t])==2, "Expected hidden preparation and timed reveal")
        (a, zero, f), (b, dur, d) = anim[t]
        require(set(f)=={"duration","track","dissolve"} and a==paths[t][0] and b-a>=5.99999 and zero==0 and f["dissolve"]==[[0,0]]
                and clock.start(w["b"])==b and abs(clock.length(b,w["b"]+w["d"])-dur)<1e-6, "Unsafe lifetime")
        require(set(d) <= {"track","duration","dissolve","offsetPosition"}, "Review fake transform")
        require(max(v[0] for v in points(d["dissolve"],1,True,True))>0, "Invisible wall")
        if "offsetPosition" in d:
            require(min(v[2]+paths[t][1][2] for v in points(d["offsetPosition"],3)) > 0,
                    "Decorative wall crosses viewer")
    if "Vivify" in required:
        load_report(proof, bundle, info)
        entries = proof["entries"]
        require(len(started)==1, f"Unsupported number of prefabs, {len(started)}. This check reads one. Review separately")
        (_, prefab), = started.values()
        require(prefab in entries and proof.get("prefab", prefab)==prefab, f"The bundle has no verified prefab {prefab}")
        # The entries are the prefab and every material the chart controls. Older reports name two materials instead.
        controlled = {proof[k] for k in ("material","motes") if k in proof} or {e for e in entries if e.endswith(".mat")}
        seen = set()
        for b,f,d in props:
            require(any(a<=b and f <= stopped[t]+1e-6 for t,(a,_) in started.items()), "Property outlives prefab")
            require(d["asset"] in entries and d["asset"] in controlled, f"The bundle has no verified material {d['asset']}")
            for p in d["properties"]:
                pair = (d["asset"],p["id"])
                require(set(p)=={"type","id","value"} and p["type"]=="Float" and p["id"] in proof["floatProperties"] and pair not in seen,
                        f"Unknown or overlapping shader property {p.get('id')} of {d['asset']}")
                points(p["value"],1,True,p["id"]=="_Presence")
                seen.add(pair)
        idle = sorted(m for m in controlled if (m,"_Presence") not in seen)
        require(not idle, f"Incomplete material lifecycle. No _Presence shows and hides {', '.join(idle)}")
    else:
        def bundle_id(i):return i.get("_customData",{}).get("_assetBundle",{}).get("_windows2021")
        require(bundle_id(info_before)==bundle_id(info),"Unexpected Windows bundle edit")
    events = layer["basicBeatmapEvents"]
    if events:
        require(not any(result.get(k) for k in ("lightColorEventBoxGroups","lightRotationEventBoxGroups",
            "lightTranslationEventBoxGroups","vfxEventBoxGroups")),"Unknown overlap with event boxes")
    cleared, commands, unverified = check_lights(events, before.get("basicBeatmapEvents", ()), required)
    ends.extend(e["b"] for e in events)
    require(not required-mods, f"Missing requirements {sorted(required-mods)}")
    require(ends, "No new visual cues")
    last = clock.second(max(ends))
    require(end is None or last<=end+1e-5, "Effect crosses cut")
    return dict(chart=chart_name, gameplay=gameplay(result), layer=digest(layer),
                tracks=len(anim), geometry=len(objs), switchedOff=len(hidden), fakes=len(fake), prefabs=len(started),
                lights=len(events), cleared=cleared, lightCommands=dict(commands), unverifiedLights=unverified,
                lastSec=round(last,6), requirements=sorted(required),
                **({"infoChanges": unlike(stable(info_before), stable(info))} if draft else {}),
                checked="v3 generated layer except unverifiedLights, source gameplay and bindings. No visibility or runtime claim")


if __name__=="__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("before",type=Path)
    p.add_argument("after",type=Path)
    p.add_argument("--proof",type=Path,help="the bundle-check.json handed off with a Vivify bundle")
    p.add_argument("--end",type=float)
    p.add_argument("--draft-info",action="store_true",help=DRAFT_HELP+". Every other difference is listed as infoChanges")
    a=p.parse_args()
    try:
        require(a.before.name==a.after.name and a.before.resolve()!=a.after.resolve(),"Use separate folders with matching filenames")
        v=a.after.parent
        r=audit(read(a.before),read(a.after),read(a.before.parent/"Info.dat"),read(v/"Info.dat"),a.after.name,
                read(a.proof) if a.proof else None,v/"bundleWindows2021.vivify",a.end,a.draft_info)
        print(json.dumps(r,ensure_ascii=False,indent=2))
    except (AttributeError,TypeError,KeyError,IndexError,ValueError,OSError) as e:
        sys.exit(f"stage audit failed: {plain(e)}")
