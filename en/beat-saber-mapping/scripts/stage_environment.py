"""Optional v3 Chroma backdrop for v2 Standard maps. No game files, XR or dependencies.
The CLI only inspects selectors. Authors can apply the profile to private build copies.
"""
import argparse
import copy
import json
import math
import os
from pathlib import Path
import re

MIRROR = "BigMirrorEnvironment"
FIT = "FitBeatEnvironment"
# Direct mesh roots only. The player's similarly named platform is a different path.
PROFILES = {
    MIRROR: {"structure": "Construction", "floor": "Floor", "spectrum": "Spectrograms"},
    FIT: {"structure": "TrackConstruction", "floor": "TrackMirror", "spectrum": "Spectrograms"},
}
COMMON = ("CoreLighting", "LightEffects", "LightWithIdManager", "FrontLights",
          "BSBakedLightingLightWithIds", "PlayersPlace")
CACHE = Path(os.environ.get("LOCALAPPDATA") or Path.home()/".cache") / "beat-saber-mapping/env"
GROUPS = ("structure", "floor", "spectrum")
# Names that carry light, score panels or the player's own platform. These are never offered.
KEEP = re.compile("Light|Laser|HUD|PlayersPlace|Ring|Neon|Bloom|Tube|Logo|Projector|Static Batch", re.I)
def numbered(label,count):
    return (label,)+tuple(f"{label} ({i})" for i in range(1,count))

PROTECTED = {
    MIRROR: COMMON + ("BasicGameHUD","BigTrackLaneRings","NearBuildingLeft","NearBuildingRight",
                      "BackColumns","NeonTubeDirectionalL","NeonTubeDirectionalR",
                      "NeonTubeDirectionalFL","NeonTubeDirectionalFR")
            + numbered("DoubleColorLaser",10) + numbered("RotatingLasersPair",4),
    FIT: COMMON + ("NarrowGameHUD","PanelsLightsTrackLaneRings","BigCenterLightsTrackLaneRings")
         + numbered("RotatingLasersPair",8),
}


def scene(environment):
    """Paths, meshes and lights read from the local game by stage_backdrop_env.py. None without that file."""
    try:
        data = json.loads((CACHE/f"{environment}.json").read_text(encoding="utf-8"))
        return data if data.get("format") == 3 and data["environment"] == environment else None
    except (OSError, ValueError, KeyError):
        return None


def child(path):
    """The direct child of Environment this path belongs to."""
    found = re.search(r"(?:^|\])Environment\.\[\d+\]([^.]+)", path)
    return found[1] if found else None


def removable(environment):
    """Direct children with a solid body, and how many built-in lights would go dark with each."""
    data = scene(environment)
    if data is None:
        return {}
    names = {child(m["path"]) for m in data["meshes"] if m["active"]} - {None}
    lamps = [child(t["path"]) for t in data["tubes"] if t["active"] and t["id"]]
    return {n: lamps.count(n) for n in sorted(names) if not KEEP.search(n)}


def profile(environment):
    """Checked names for the two known environments, otherwise names found in the extracted scene."""
    if environment in PROFILES:
        return PROFILES[environment]
    names = removable(environment)
    if not names:
        raise ValueError(f"{environment}: unknown structure. Run stage_backdrop_env.py GAME_ROOT {environment} once.")
    known = dict(structure=("Construction","TrackConstruction"), floor=("TrackMirror","Floor","FloorMirror","Mirror"),
                 spectrum=("Spectrograms",))
    return {g: next(n for n in options if n in names) for g, options in known.items() if any(n in names for n in options)}


def target(environment, group):
    """A group word, or the exact name of one structure listed by --list."""
    named = profile(environment)
    if group in named:
        return named[group]
    if group in removable(environment):
        return group
    raise ValueError(f"{group} is not a removable structure of {environment}. See the names with --list.")


def protected(environment):
    if environment in PROTECTED:
        return PROTECTED[environment]
    return sorted({child(p) for p in scene(environment)["paths"]} - {None} - removable(environment).keys())


def accent(chart, start, end, *, event_type, light_id, width=.03, intensity=.45, fog=.05):
    """Attach a slim TransparentLight to a checked existing basic-event group.
    Use distinct IDs. A group with explicit IDs only needs its own authoring pass.
    """
    if (not str(chart.get("version","")).startswith("3.") or type(event_type) is not int or event_type not in range(5)
            or type(light_id) is not int or light_id < 0 or len(start)!=3 or len(end)!=3
            or not all(map(math.isfinite, (*start,*end,width,intensity,fog)))
            or min(start[2],end[2],width,intensity)<=0 or fog<0):
        raise ValueError("Expected v3, a basic light group, a free ID and finite front geometry")
    events = [e for e in chart.get("basicBeatmapEvents", []) if e.get("et")==event_type]
    if not any(e.get("i",0)>0 and "lightID" not in (e.get("customData") or {}) for e in events):
        raise ValueError("No untargeted on-event for this group. Preserve authored ID routing.")
    dx,dy,dz = [b-a for a,b in zip(start,end)]
    length = math.hypot(dx,dy,dz)
    if length <= 0:
        raise ValueError("A light needs different endpoints")
    data = chart.setdefault("customData", {})
    env = data.setdefault("environment", [])
    used = [o.get("components",{}).get("ILightWithId",{}).get("lightID") for o in env]
    for e in chart.get("basicBeatmapEvents", []):
        ids = (e.get("customData") or {}).get("lightID", [])
        used.extend(ids if isinstance(ids,list) else [ids])
    if light_id in used:
        raise ValueError("New ID would collide with an existing light or targeted event")
    name = "stageAccentTube"
    mat = dict(shader="TransparentLight",color=[1,1,1,1])
    mats = data.setdefault("materials", {})
    if name in mats and mats[name] != mat:
        raise ValueError("Material already in use")
    mats[name]=mat
    # The tube is long along local Y. Unity applies Euler rotations Z, X, Y.
    item = dict(geometry=dict(type="Cube",material=name,collision=False),
                position=[(a+b)/2 for a,b in zip(start,end)], scale=[width,length,width],
                rotation=[math.degrees(math.atan2(dz,dy)),0,math.degrees(math.atan2(-dx,math.hypot(dy,dz)))],
                components=dict(ILightWithId=dict(type=event_type,lightID=light_id),
                    TubeBloomPrePassLight=dict(colorAlphaMultiplier=intensity,bloomFogIntensityMultiplier=fog)))
    env.append(item)
    return item


def selectors(groups=(), *, environment=MIRROR):
    """Allow a clean environment switch without removals. Reject broad selectors."""
    groups = list(groups)
    names = [target(environment, g) for g in groups] if groups else profile(environment) and []
    if len(set(names)) != len(names):
        raise ValueError("Name each structure once")
    return [dict(id=r"(^|\])Environment\.\[\d+\]" + re.escape(n) + r"$",
                 lookupMethod="Regex", active=False) for n in names]


def inspect(groups=(), inventory=None, *, environment=MIRROR):
    """Inspect literal root paths. Optional component data adds a signal check.
    A matched path never implies that the runtime has been seen or that a beam is visible.
    """
    groups = list(groups)
    rules = selectors(groups, environment=environment)
    result = dict(environment=environment, state="environment_unverified", selectors=rules,
                  renderVerified=False, lighting="unverified")
    names = [target(environment, g) for g in groups]
    known = scene(environment)
    if known:
        lamps = removable(environment)
        result.update(lightsLost={n: lamps[n] for n in names if lamps.get(n)}, groupedLights=known["groupedTubes"])
        inventory = inventory or dict(environment=environment, paths=known["paths"])
    if inventory is None:
        return result
    if not isinstance(inventory,dict) or inventory.get("environment") != environment:
        raise ValueError("Use the path inventory of the selected environment")
    paths = inventory.get("paths")
    if not isinstance(paths,list) or not paths or not all(isinstance(p,str) and p for p in paths):
        raise ValueError("Use a nonempty list of scene paths")
    matches, missing, unexpected, disabled = {}, [], [], set()
    for group, rule in zip(groups,rules):
        hits = [p for p in paths if re.search(rule["id"],p)]
        matches[group] = hits
        if not hits:
            missing.append(target(environment, group))
        if len(hits)>1 and environment in PROFILES:
            unexpected += hits
        for hit in hits:
            disabled.update(p for p in paths if p==hit or p.startswith(hit+"."))
    def root(leaf):
        return [p for p in paths if re.search(r"(^|\])Environment\.\[\d+\]"+re.escape(leaf)+r"$",p)]
    for name in protected(environment):
        if name in names:
            continue            # asked for by its exact name
        found = root(name)
        if not found:
            missing.append(name)
        if (len(found)>1 and environment in PROFILES) or any(p in disabled for p in found):
            unexpected+=found
    for path in disabled:
        if child(path) in names and environment not in PROFILES or child(path) in groups:
            continue            # its lights are counted in lightsLost
        if re.search("Light|Laser|HUD|PlayersPlace|Ring|Neon|Bloom|Tube", path.split("]Environment.")[-1], re.I):
            unexpected.append(path)
    if "controls" in inventory and environment not in PROFILES:
        raise ValueError("Component data is checked for Big Mirror and FitBeat only")
    if "controls" in inventory:
        controls = inventory["controls"]
        if not isinstance(controls,list) or not all(isinstance(c,dict) and c.get("path") in paths for c in controls):
            raise ValueError("Include the actual scene path for each light component")
        unexpected.extend(c["path"] for c in controls if c["path"] in disabled)
        signals = {c["event"]:c["group"] for c in controls if c.get("type")=="group"}
        devices = [c for c in controls if c.get("type")=="tube"]
        expected_rotors = set(p for key in PROTECTED[environment] if key.startswith("RotatingLasersPair")
                              for p in root(key))
        rotations = {c["path"] for c in controls if c.get("type")=="rotation" and c.get("events")==[12,13]}
        tubes = len(devices)
        # Removing the whole ring rig loses a group, even with all static tubes present.
        rings=[c for c in controls if c.get("type")=="ring"]
        expected_rings=({"BigTrackLaneRings":[2,2,2,2]} if environment==MIRROR else
                        {"PanelsLightsTrackLaneRings":[1,1],"BigCenterLightsTrackLaneRings":[2,2]})
        for key,groups_on_ring in expected_rings.items():
            rig=[c for c in rings if c["path"] in root(key)]
            if len(rig)!=1 or rig[0].get("groups")!=groups_on_ring or rig[0].get("count",0)<=0:
                missing.append("review ring lights on "+key)
        if (signals != {k:k+1 for k in range(5)} or rotations!=expected_rotors
                or len(rotations)!=(4 if environment==MIRROR else 8)
                or tubes < (42 if environment==MIRROR else 18)
                or any(c.get("group") not in signals.values() for c in devices)):
            missing.append("review light groups, tubes and rotations")
        result.update(lighting="review" if missing or unexpected else "connections_preserved",
                      events=signals, rotationPairs=len(rotations), tubes=tubes, ringLights=rings)
    result.update(state="check_selectors" if missing or unexpected else "paths_matched",
                  matches=matches, missing=missing, unexpected=sorted(set(unexpected)),
                  disabledPaths=sorted(disabled))
    return result


def light_bindings(chart):
    """Existing custom targets must still receive events with the same type."""
    targets = set()
    for o in chart.get("customData",{}).get("environment",[]):
        x = o.get("components",{}).get("ILightWithId",{})
        if not x:
            continue
        kind, number = x.get("type"), x.get("lightID")
        if (type(kind) is not int or kind not in range(5) or type(number) is not int
                or number<0 or o.get("active") is False):
            raise ValueError("Review incomplete, inactive or non-basic light bindings manually")
        target = (kind,number)
        if target in targets:
            raise ValueError("Duplicate light type and ID")
        targets.add(target)
    return targets


def routing(chart):
    """Inventory v3 basic-event targets. Stock IDs need a manual check on a switch."""
    ids = light_bindings(chart)
    groups, targets, moves, untargeted = set(),set(),set(),set()
    for e in chart.get("basicBeatmapEvents",[]):
        kind=e["et"]
        if kind in (12,13):
            moves.add(kind)
        if kind not in (0,1,2,3,4,6,7,10,11):      # some environments also light on 6, 7, 10 and 11
            continue
        groups.add(kind)
        cd=e.get("customData") or {}
        if "lightID" in cd:
            values=cd["lightID"]
            targets.update((kind,v) for v in (values if isinstance(values,list) else [values]))
        elif e.get("i",0)>0:
            untargeted.add(kind)
    boxes=[k for k in ("lightColorEventBoxGroups","lightRotationEventBoxGroups",
                       "lightTranslationEventBoxGroups","vfxEventBoxGroups") if chart.get(k)]
    return dict(basic=sorted(groups), globalOn=sorted(untargeted), rotations=sorted(moves),
                targets=len(targets), defined=len(ids), unresolved=sorted(targets-ids), boxes=boxes)


def select_info(info, environment):
    """Return the exact expected metadata on an explicitly selected environment switch.
    Preserve existing binding indices. Refuse to flatten multi-environment maps.
    """
    selectors(environment=environment)
    out = copy.deepcopy(info)
    if not str(info.get("_version","")).startswith("2.") or not info.get("_environmentName"):
        raise ValueError("Use a v2 map with a named initial environment")
    if "_environmentNames" in out:
        names = out["_environmentNames"]
        if not isinstance(names,list) or len(names) > 1 or (names and names[0]!=out["_environmentName"]):
            raise ValueError("Choose the environment separately for each binding")
        if names:
            out["_environmentNames"] = [environment]
    if not out.get("_difficultyBeatmapSets"):
        raise ValueError("No difficulty bindings")
    for group in out["_difficultyBeatmapSets"]:
        if group["_beatmapCharacteristicName"] not in ("Standard","Lawless"):
            raise ValueError("Review other characteristics separately")
        for diff in group["_difficultyBeatmaps"]:
            if diff.get("_environmentNameIdx",0) != 0:
                raise ValueError("Unexpected environment index")
            if "Chroma" not in diff.get("_customData",{}).get("_requirements",[]):
                raise ValueError("Declare and verify Chroma on each affected difficulty")
    out["_environmentName"] = environment
    return out


def apply(chart, info, groups=(), *, inventory=None):
    """Add only reviewed inactive roots to a v3 BUILD COPY with selected metadata.
    Check pre-existing environment IDs and event types before changing environment.
    """
    name = info.get("_environmentName")
    if info != select_info(info, name) or not str(chart.get("version","")).startswith("3."):
        raise ValueError("Expected v3 and matching environment bindings")
    groups = list(groups)
    proof = inspect(groups, inventory, environment=name)
    proof["routing"] = routing(chart)
    if proof["routing"]["unresolved"] or proof["routing"]["boxes"]:
        raise ValueError("Verify stock or unresolved light IDs and event boxes in the new environment")
    if proof["state"] == "check_selectors":
        raise ValueError("Environment paths differ from the selected roots")
    env = chart.setdefault("customData",{}).setdefault("environment",[])
    selected = proof["selectors"]
    for entry in env:
        if "id" not in entry or entry in selected:
            continue
        if ("spectrum" in groups and entry.get("active") is False and entry.get("lookupMethod") == "EndsWith"
                and entry.get("id")=="Spectrograms" and set(entry)=={"id","lookupMethod","active"}):
            continue
        raise ValueError("Reconcile existing environment IDs before applying a profile")
    if "spectrum" in groups:
        env[:] = [entry for entry in env if entry.get("id") != "Spectrograms"]
    env[:0] = [rule.copy() for rule in selected if rule not in env]
    return proof


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--environment", required=True, help="e.g. BigMirrorEnvironment")
    p.add_argument("--list", action="store_true", help="Structures that can be switched off, with the lights each one carries")
    p.add_argument("--group", dest="groups", metavar="NAME", action="append", default=[],
                   help="structure, floor, spectrum, or one exact name from --list")
    p.add_argument("--chart", type=Path, help="Inspect light IDs and event boxes in a v3 difficulty")
    p.add_argument("--inventory", type=Path, help="JSON with environment and paths from actual scene")
    a = p.parse_args()
    try:
        if a.list:
            profile(a.environment)
            print(json.dumps(dict(environment=a.environment, groups=profile(a.environment), structures=removable(a.environment)), indent=2, ensure_ascii=False))
            return 0
        inv = json.loads(a.inventory.read_text(encoding="utf-8-sig")) if a.inventory else None
        result = inspect(a.groups, inv, environment=a.environment)
        if a.chart:
            route = routing(json.loads(a.chart.read_text(encoding="utf-8-sig")))
            result["routing"]=route
            if route["unresolved"] or route["boxes"]:
                result["state"]="check_selectors"
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return int(result["state"]=="check_selectors")
    except (OSError, TypeError, ValueError) as err:
        p.error(str(err))


if __name__ == "__main__":
    raise SystemExit(main())
