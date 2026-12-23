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
import sys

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
UNKNOWN = "{0}: unknown structure. Run stage_backdrop_env.py GAME_ROOT {0} once."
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


# Rings appear when the song starts: manager, spawned object, how many, lamps on each, solid part or None.
# The spawned rings are root objects, so switching off only their manager leaves them standing. Only the
# pillars of BTS are children of it. Read from the files of game version 1.40.8.
RINGS = {name+"Environment": rows for name, rows in dict(
    BTS=[("[13]PillarTrackLaneRingsR", "PillarTrackLaneRing", 30, 0, "Cube"),
         ("[14]PillarTrackLaneRingsR (1)", "PillarTrackLaneRing", 30, 0, "Cube")],
    BigMirror=[("[12]BigTrackLaneRings", "BigTrackLaneRing", 15, 4, "Ring")],
    CrabRave=[("[15]SmallTrackLaneRings", "SmallTrackLaneRing", 20, 0, "Ring")],
    Default=[("[19]BigTrackLaneRings", "BigTrackLaneRing", 15, 4, "Ring"),
             ("[18]SmallTrackLaneRings", "SmallTrackLaneRing", 30, 0, "Ring")],
    Dragons=[("[14]BigTrackLaneRings", "BigTrackLaneRing", 15, 4, "Ring"),
             ("[13]PanelsTrackLaneRings", "PanelsTrackLaneRing", 30, 0, "Ring")],
    FitBeat=[("[12]BigCenterLightsTrackLaneRings", "BigCenterLightTrackLaneRing", 15, 2, "Ring"),
             ("[11]PanelsLightsTrackLaneRings", "PanelLightTrackLaneRing", 15, 2, "Ring")],
    GreenDay=[("[10]LightLinesTrackLaneRings", "LightLinesTrackLaneRing", 30, 2, None)],
    GreenDayGrenade=[("[10]LightLinesTrackLaneRings", "LightLinesTrackLaneRing", 30, 2, None)],
    Kaleidoscope=[("[6]DistantRings", "ConeRingBig", 20, 2, None), ("[5]SmallTrackLaneRings", "ConeRing", 20, 14, "Cone")],
    Monstercat=[("[16]SmallTrackLaneRings", "SmallTrackLaneRing", 20, 0, "Ring")],
    Nice=[("[12]BigTrackLaneRings", "BigTrackLaneRing", 10, 4, "Ring"),
          ("[11]SmallTrackLaneRings", "SmallTrackLaneRing", 30, 0, "Ring")],
    Origins=[("[17]BigLightsTrackLaneRings", "LightsTrackLaneRing", 15, 4, None)],
    Panic=[("[15]Panels4TrackLaneRings", "Panels4TrackLaneRing", 30, 2, "Ring")],
    Skrillex=[("[17]TrackLaneRings1", "SkrillexTrackRing1", 5, 12, None),
              ("[18]TrackLaneRings2", "SkrillexTrackRing2", 5, 12, None)],
    Timbaland=[("[14]PairLaserTrackLaneRings", "PairLaserTrackLaneRing", 10, 6, "Ring")],
    Triangle=[("[10]BigTrackLaneRings", "BigTrackLaneRing", 15, 4, "Ring"),
              ("[9]TriangleTrackLaneRings", "TriangleTrackLaneRing", 30, 0, "Ring")],
).items()}
NESTED = ("BTSEnvironment",)
# Shared systems, the score panels and the player's own platform. Not even an exact name switches these off.
NEVER = re.compile("CoreLighting|LightEffects|LightWithIdManager|BSBakedLighting|PlayersPlace|HUD", re.I)


def scene(environment):
    """Paths, meshes and lights read from the local game by stage_backdrop_env.py. None without that file."""
    try:
        data = json.loads((CACHE/f"{environment}.json").read_text(encoding="utf-8"))
        return data if data.get("format") in (3, 4) and data["environment"] == environment else None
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


def ring_sets(environment):
    """The rings an environment spawns. An environment newer than the table is read from the local game file."""
    keys, rows, nested = ("manager", "prefab", "count", "lamps", "solid"), RINGS.get(environment), environment in NESTED
    found = [dict(zip(keys, row), nested=nested) for row in rows] if rows else [
        dict({k: ring[k] for k in keys[1:4]}, manager=ring["manager"].partition("]Environment.")[2],
             solid=ring["parts"][0]["name"] if ring["parts"] else None, nested=ring["nested"])
        for ring in (scene(environment) or {}).get("rings", ())]
    return [dict(ring, name=ring["manager"].rpartition("]")[2]) for ring in found]


def lamps(environment):
    """Direct children with built-in lights. One of them can be switched off by its exact name."""
    data = scene(environment)
    names = ([child(t["path"]) for t in data["tubes"] if t["active"] and t["id"]] if data else
             [n for n in PROTECTED.get(environment, ()) if re.search("Light|Laser|Neon", n)])
    return {n: names.count(n) for n in sorted(set(names)-{None}) if not NEVER.search(n)}


def lookup(rule, path):
    """Chroma's search for one object. None when Python cannot read the pattern."""
    key, way = str(rule.get("id", "")), rule.get("lookupMethod", "Exact")
    try:
        return (bool(re.search(key, path)) if way == "Regex" else key == path if way == "Exact" else
                key in path if way == "Contains" else path.startswith(key) if way == "StartsWith" else
                path.endswith(key) if way == "EndsWith" else False)
    except re.error:
        return None


def removed(rule):
    """Switched off, shrunk to nothing or moved out of sight."""
    away = [x for k in ("position", "localPosition") for x in rule.get(k) or [] if type(x) in (int, float)]
    return rule.get("active") is False or rule.get("scale") in ([0, 0, 0], 0) or any(abs(x) >= 500 for x in away)


def ring_state(chart, environment):
    """{ring manager: "on", "off" or "unknown"} after the environment rules of a v3 chart.
    A ring that is moved, resized or animated is unknown. The file does not show where it ends up."""
    rules = [r for r in (chart.get("customData") or {}).get("environment") or () if r.get("id") and not r.get("duplicate")]
    moves = ("scale", "position", "localPosition", "rotation", "localRotation", "track", "components")
    result = {}
    for ring in ring_sets(environment):
        root = f"{environment}.[0]Environment"
        manager = f"{root}.{ring['manager']}"
        state = ["on"]*120  # Root numbers differ between games, so try more than there are rings.
        for rule in rules:
            gone, moved = removed(rule), any(k in rule for k in moves)
            change = ("unknown" if moved and rule.get("active") is not False and "track" in rule else "off" if gone else
                      "unknown" if moved else "on" if rule.get("active") is True else None)
            if lookup(rule, "") is None and "Ring" in rule["id"]:
                state = ["unknown" if s == "on" else s for s in state]
                continue
            if change is None:
                continue
            above = lookup(rule, manager) or ring["nested"] and lookup(rule, root)
            if above and (ring["nested"] or change == "unknown"):
                state = [change]*len(state)
            for i in range(len(state)):
                copy = (manager if ring["nested"] else "GameCore") + f".[{i}]{ring['prefab']}(Clone)"
                if lookup(rule, copy) or change == "off" and ring["solid"] and lookup(rule, f"{copy}.[0]{ring['solid']}"):
                    state[i] = change
        left = ring["count"]-state.count("off")-state.count("unknown")
        result[ring["name"]] = "on" if left > 0 else "unknown" if "unknown" in state else "off"
    return result


def profile(environment):
    """Checked names for the two known environments, otherwise names found in the extracted scene."""
    if environment in PROFILES:
        return PROFILES[environment]
    names = removable(environment)
    if not names:
        raise ValueError(UNKNOWN.format(environment))
    known = dict(structure=("Construction","TrackConstruction"), floor=("TrackMirror","Floor","FloorMirror","Mirror"),
                 spectrum=("Spectrograms",))
    return {g: next(n for n in options if n in names) for g, options in known.items() if any(n in names for n in options)}


def target(environment, group):
    """A group word, or the exact name of one structure or one light."""
    named = profile(environment)
    if group in named:
        return named[group]
    if group in removable(environment) or group in lamps(environment):
        return group
    raise ValueError(f"{group} cannot be switched off in {environment}. See structures and rings with --list. Give lights one exact name each.")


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


def chosen(environment, groups):
    """One (group, name, rule) per object. rings covers every spawned ring together with its manager."""
    rows = []
    for g in groups:
        rings = [r for r in ring_sets(environment) if g in ("rings", r["name"])]
        if rings:
            rows += [(g, r["name"], rf"\]({re.escape(r['name'])}|{re.escape(r['prefab'])}\(Clone\))$") for r in rings]
        elif g == "rings":
            raise ValueError(f"{environment} has no spawned rings that this tool knows. Leave out --group rings")
        else:
            name = target(environment, g)
            rows.append((g, name, r"(^|\])Environment\.\[\d+\]" + re.escape(name) + r"$"))
    if len({name for _, name, _ in rows}) != len(rows):
        raise ValueError("Name each structure once")
    return [(g, name, dict(id=key, lookupMethod="Regex", active=False)) for g, name, key in rows]


def selectors(groups=(), *, environment=MIRROR):
    """Allow a clean environment switch without removals. Reject broad selectors."""
    groups = list(groups)
    return [rule for _, _, rule in chosen(environment, groups)] if groups else profile(environment) and []


def inspect(groups=(), inventory=None, *, environment=MIRROR):
    """Inspect literal root paths. Optional component data adds a signal check.
    A matched path never implies that the runtime has been seen or that a beam is visible.
    """
    groups = list(groups)
    rules = selectors(groups, environment=environment)
    result = dict(environment=environment, state="environment_unverified", selectors=rules,
                  renderVerified=False, lighting="unverified")
    rows = chosen(environment, groups)
    names = [name for _, name, _ in rows]
    # Asked for by its exact name or as a ring. Its lights are counted in lightsLost.
    asked = {name for g, name, _ in rows if g in (name, "rings") or environment not in PROFILES}
    known = scene(environment)
    dark = {r["name"]: r["count"]*r["lamps"] for r in ring_sets(environment)}
    if known:
        dark = {**lamps(environment), **removable(environment), **dark}
        result.update(groupedLights=known["groupedTubes"])
        inventory = inventory or dict(environment=environment, paths=known["paths"])
    if known or any(dark.get(n) for n in names):
        result.update(lightsLost={n: dark[n] for n in names if dark.get(n)})
    if inventory is None:
        return result
    if not isinstance(inventory,dict) or inventory.get("environment") != environment:
        raise ValueError("Use the path inventory of the selected environment")
    paths = inventory.get("paths")
    if not isinstance(paths,list) or not paths or not all(isinstance(p,str) and p for p in paths):
        raise ValueError("Use a nonempty list of scene paths")
    matches, missing, unexpected, disabled = {}, [], [], set()
    for group, name, rule in rows:
        hits = [p for p in paths if re.search(rule["id"],p)]
        matches.setdefault(group, []).extend(hits)
        if not hits:
            missing.append(name)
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
        if child(path) in asked:
            continue
        if re.search("Light|Laser|HUD|PlayersPlace|Ring|Neon|Bloom|Tube", path.split("]Environment.")[-1], re.I):
            unexpected.append(path)
    if "controls" in inventory and environment not in PROFILES:
        raise ValueError("Component data is checked for Big Mirror and FitBeat only")
    if "controls" in inventory:
        controls = inventory["controls"]
        if not isinstance(controls,list) or not all(isinstance(c,dict) and c.get("path") in paths for c in controls):
            raise ValueError("Include the actual scene path for each light component")
        unexpected.extend(c["path"] for c in controls if c["path"] in disabled and child(c["path"]) not in asked)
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
            if key in asked:
                continue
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
    p.add_argument("--list", action="store_true", help="Structures and rings that can be switched off, with the lights each one carries")
    p.add_argument("--group", dest="groups", metavar="NAME", action="append", default=[],
                   help="structure, floor, spectrum, rings, one exact name from --list, or the exact name of one light")
    p.add_argument("--chart", type=Path, help="Inspect light IDs and event boxes in a v3 difficulty")
    p.add_argument("--inventory", type=Path, help="JSON with environment and paths from actual scene")
    a = p.parse_args()
    try:
        if a.list:
            rings = {r["name"]: dict(count=r["count"], opaque=bool(r["solid"]), lights=r["count"]*r["lamps"])
                     for r in ring_sets(a.environment)}
            result = dict(environment=a.environment, rings=rings)
            if not rings or a.environment in PROFILES or scene(a.environment):
                result.update(groups=profile(a.environment), structures=removable(a.environment))
            else:
                result.update(unknown=UNKNOWN.format(a.environment))
            print(json.dumps(result, indent=2, ensure_ascii=False))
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
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    raise SystemExit(main())
