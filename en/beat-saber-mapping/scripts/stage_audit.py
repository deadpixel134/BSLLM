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


def same_setup(before, after, filename):
    a, u = binding(before, filename)
    b, v = binding(after, filename)
    changed = ([] if a == b else ["_beatmapCharacteristicName"]) + [k for k in FIELDS if u.get(k) != v.get(k)] + [
        k for k in SCREEN if before.get(k) != after.get(k)]
    require(not changed, f"Difficulty, NJS, clock or environment changed: {', '.join(changed)}")
    return u, v


def same_play(before, result, info_before, info, filename):
    """Both charts need the same notes, timing and environment. The stage itself is not judged here."""
    require(str(result.get("version", "")).startswith("3.") and gameplay(before)==gameplay(result),
            "v3 gameplay or timing differs from baseline")
    same_setup(info_before, info, filename)
    require(info.get("_songTimeOffset", 0) == 0, "Resolve nonzero audio offset by anchor before auditing")


def check_info(before, after, filename):
    u, v = same_setup(before, after, filename)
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
    def stable(m):
        v=copy.deepcopy(m)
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
    left, right = stable(before), stable(after)
    require(left==right, f"Unrelated Info.dat changes: {', '.join(unlike(left, right)[:6])}. "
            "Copy the merged Info.dat and take out only the mod lists and the bundle entry")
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


def audit(before, result, info_before, info, chart_name, proof=None, bundle=None, end=None):
    same_play(before, result, info_before, info, chart_name)
    mods = check_info(info_before, info, chart_name)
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
        require(proof and proof.get("platform")=="StandaloneWindows64", "Windows bundle proof required")
        require(proof and bundle and proof.get("loaded") and proof.get("supported")
                and proof.get("materialsLinked") and proof.get("resets"), "Missing native build/load proof")
        require(Path(bundle).name=="bundleWindows2021.vivify" and
                hashlib.sha256(Path(bundle).read_bytes()).hexdigest()==proof["sha256"], "Different bundle")
        require(info["_customData"]["_assetBundle"]["_windows2021"] == proof["crc"]
                and 0 < proof["crc"] < 2**32, "Info CRC differs from Unity CRC")
        require(len(started)==1 and all(v[1]==proof["prefab"] and v[1] in proof["entries"]
                                        for v in started.values()), "Check prefab reference")
        seen = set()
        for b,f,d in props:
            require(any(a<=b and f <= stopped[t]+1e-6 for t,(a,_) in started.items()), "Property outlives prefab")
            require(d["asset"] in proof["entries"] and d["asset"] in {proof["material"],proof["motes"]},
                    "Unverified material path")
            for p in d["properties"]:
                pair = (d["asset"],p["id"])
                require(set(p)=={"type","id","value"} and p["type"]=="Float" and p["id"] in proof["floatProperties"] and pair not in seen,
                        "Unknown or overlapping shader property")
                points(p["value"],1,True,p["id"]=="_Presence")
                seen.add(pair)
        require(all((proof[k],"_Presence") in seen for k in ("material","motes")), "Incomplete material lifecycle")
    else:
        def bundle_id(i):return i.get("_customData",{}).get("_assetBundle",{}).get("_windows2021")
        require(bundle_id(info_before)==bundle_id(info),"Unexpected Windows bundle edit")
    groups = {}
    if layer["basicBeatmapEvents"]:
        require(not any(result.get(k) for k in ("lightColorEventBoxGroups","lightRotationEventBoxGroups",
            "lightTranslationEventBoxGroups","vfxEventBoxGroups")),"Unknown overlap with event boxes")
    locked = {e["et"] for e in before.get("basicBeatmapEvents",())}
    for e in layer["basicBeatmapEvents"]:
        g = e["et"]
        require(set(e)==({"b","et","i","f","customData"} if e["i"] else {"b","et","i","f"})
                and clean(e["f"])>0 and type(g) is int, "Unexpected light or spin field")
        require(g in (0,1,2,3,4,12,13) and g not in locked and e["b"]>=0 and e["i"] in (0,1)
                and e["b"] > groups.get(g,(-1,None))[0], "Unknown or conflicting light command")
        if e["i"]:
            require(set(e["customData"])==({"color"} if g<=4 else {"speed","direction"}), "Bad color or spin metadata")
            required.add("Chroma")
            if g<=4:
                vec(e["customData"]["color"],4)
            else:
                require(e["customData"]["direction"] in (0,1) and 0 < clean(e["customData"]["speed"]) <= 4, "Check spin")
        groups[g]=(e["b"],e["i"])
        ends.append(e["b"])
    require(all(i==0 for _,i in groups.values()), "Light or spin left active")
    require(not required-mods, f"Missing requirements {sorted(required-mods)}")
    require(ends, "No new visual cues")
    last = clock.second(max(ends))
    require(end is None or last<=end+1e-5, "Effect crosses cut")
    return dict(chart=chart_name, gameplay=gameplay(result), layer=digest(layer),
                tracks=len(anim), geometry=len(objs), switchedOff=len(hidden), fakes=len(fake), prefabs=len(started),
                lights=len(layer["basicBeatmapEvents"]), cleared=sorted(groups),
                lastSec=round(last,6), requirements=sorted(required),
                checked="v3 generated layer, source gameplay and bindings. No visibility or runtime claim")


if __name__=="__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("before",type=Path)
    p.add_argument("after",type=Path)
    p.add_argument("--proof",type=Path)
    p.add_argument("--end",type=float)
    a=p.parse_args()
    try:
        require(a.before.name==a.after.name and a.before.resolve()!=a.after.resolve(),"Use separate folders with matching filenames")
        v=a.after.parent
        r=audit(read(a.before),read(a.after),read(a.before.parent/"Info.dat"),read(v/"Info.dat"),a.after.name,
                read(a.proof) if a.proof else None,v/"bundleWindows2021.vivify",a.end)
        print(json.dumps(r,ensure_ascii=False,indent=2))
    except (AttributeError,TypeError,KeyError,IndexError,ValueError,OSError) as e:
        sys.exit(f"stage audit failed: {plain(e)}")
