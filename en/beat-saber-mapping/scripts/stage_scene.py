"""Place timed cues and optionally add Chroma scenery or Vivify tunnel prefabs to a new v3 copy."""
import argparse
import json
import math
import re
from pathlib import Path
import sys
from types import SimpleNamespace

import stage_layout as sl
import stage_focus as sf
from stage_cues import Clock
from vivify_review import evidence as stage_evidence


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    json.dumps(data, allow_nan=False)
    return data


def overlap(span, other):
    return span[0] < other[-1] and other[0] < span[-1]


def masks(span, windows):
    """Keep separate rectangles. Absence of a sample is not a confirmed pause."""
    notes, blocks = [], []
    known_to = span[0]
    for window in windows:
        a, b = window["beats"]
        if not overlap(span, (a, b)):
            continue
        blocks.extend(window.get("block", []))
        if "notes" in window:
            notes.extend(window["notes"])
            if a <= known_to:
                known_to = max(known_to, b)
    return notes, blocks, known_to >= span[-1]


def sides(cue, cfg):
    default = "both" if cue["zone"] in ("tunnel", "ray") else ("right" if cfg.get("mirror") else "center")
    mode = cue.get("side", default)
    allowed = ("left", "right", "both") if cfg.get("mirror") else ("center",)
    require(mode in allowed, f"Invalid side for {cue['zone']}")
    beats = cue["beats"]
    require(len(beats) == 3 and 0 <= beats[0] < beats[1] < beats[2],
            "Use three increasing beats for entrance, peak and exit")
    delay = cue.get("stagger", 0)
    require(mode == "both" or delay == 0, "Stagger requires a pair")
    for side in (("left", "right") if mode == "both" else (mode,)):
        shift = max(0, delay if side == "right" else -delay)
        yield side, [b + shift for b in beats]


def frame_art(art, limit):
    """Fit a flat asset without stretching, aiming a detail at a ray from the eye."""
    require(set(art) == {"pixels", "focus_px", "aim_deg"}, "Use pixels, focus_px, aim_deg in art")
    w, h = art["pixels"]
    l, top, r, bot = art["focus_px"]
    ax, ay = art["aim_deg"]
    require(0 <= l < r <= w and 0 <= top < bot <= h, "Focus must be inside the asset")
    require(len(limit) == 2 and 0 < min(limit) <= max(limit) < 180, "Invalid size limit")
    # Pixel coordinates start at the top left, stage coordinates at the bottom left.
    core = [l/w, 1-bot/h, r/w, 1-top/h]
    fx, fy = (l+r)/2, h-(top+bot)/2
    x, y = sl.slope(ax), sl.slope(ay)

    def extent(scale):
        bounds = [x-fx*scale, y-fy*scale, x+(w-fx)*scale, y+(h-fy)*scale]
        a, b, c, d = [math.degrees(math.atan(v)) for v in bounds]
        return [(a+c)/2, (b+d)/2], [c-a, d-b]

    # The same angular span can cover different lengths away from the center.
    lo, hi = 0, 1/max(w, h)
    for _ in range(48):
        if any(v >= cap for v, cap in zip(extent(hi)[1], limit)):
            break
        hi *= 2
    for _ in range(50):
        mid = (lo+hi)/2
        if any(v > cap for v, cap in zip(extent(mid)[1], limit)):
            hi = mid
        else:
            lo = mid
    anchor, size = extent(lo)
    return dict(anchor=anchor, size=size, core=core, purpose="detail", lane=None)


def tunnel_bounds(pick, span, eye, start, end, clip=None):
    """Bound a straight section, including the beam's back tip at full size."""
    (x, y, far), (_, _, near) = pick["path_m"]
    rate = (far - near) / (span[-1] - span[0])
    half = pick["length_m"] / 2
    front = far - (end - span[0]) * rate - half
    back = far - (start - span[0]) * rate + half
    if clip is not None:
        if front > clip:
            return None
        back = min(back, clip)
    def limits(c, width):
        angles = [math.degrees(math.atan2(v, z))
                  for v in (c-width/2, c+width/2) for z in (front, back)]
        return min(angles), max(angles)
    left, right = limits(x, pick["size_m"][0])
    bottom, top = limits(y-eye, pick["size_m"][1])
    return [left, bottom, right, top]


def tunnel_path(pick, cue, span, windows, active, settings, data):
    """One ray parallel to the lane. Use the same world path for planning and export."""
    x, y, z = pick["plane_center_m"]
    end = pick["end_depth_m"]
    length = (cue.get("length", 1.5) if cue["shape"] == "streak"
              else min(pick["size_m"]))
    length = round(length, 4)
    require(0 < length and 0 < end < z and min(pick["size_m"]) > 0, "Invalid tunnel dimensions")
    pick["length_m"] = length
    pick["path_m"] = [[x, y, round(depth + length/2, 5)] for depth in (z, end)]
    pick["renderer"] = "Vivify" if "prefab" in cue else ("Chroma" if "rgb" in cue else "guide")
    a, peak, b = span
    eye = settings.get("eye", data["eye_m"])
    pad = settings.get("pad", data["clearance_deg"])
    lane = sl.box(settings.get("lane", data["fallback_notes_deg"]))
    spawn = settings.get("spawn_depth")
    def extent(start, stop, clip=None):
        return tunnel_bounds(pick, span, eye, start, stop, clip)
    pick["swept_deg"] = sl.rounded(extent(a, b))
    panels = settings.get("hud") or data["fallback_hud_deg"]
    hud_depth = settings.get("hud_depth")
    if hud_depth is None and not settings.get("hud"):
        hud_depth = data["fallback_hud_depth_m"]
    width, height = pick["size_m"]
    bounds = [x-width/2, y-eye-height/2, x+width/2, y-eye+height/2]
    pick["hud_overlaps"] = sl.front_panels(bounds, end, z+length, panels, z+length)
    pick["hud_front_overlaps"] = sl.front_panels(bounds, end, z+length, panels, hud_depth)
    pick["review"] = [r for r in pick["review"] if r not in ("check_hud_front", "check_hud_depth")]
    if pick["hud_front_overlaps"]:
        pick["review"].append("check_hud_front")
    elif pick["hud_overlaps"] and hud_depth is None:
        pick["review"].append("check_hud_depth")
    pick["peak_deg"] = sl.rounded(extent(peak, peak))
    pick["exit_deg"] = sl.rounded(extent(b, b))
    risks = pick["conflicts"]
    if not (lane[0] <= pick["anchor_deg"][0] <= lane[2]
            and lane[1] <= pick["anchor_deg"][1] <= lane[3]):
        risks.append("start_outside_lane")
    if sl.conflicts(pick["exit_deg"], lane, 0):
        risks.append("exit_inside_lane")
    if spawn is not None and z <= spawn:
        pick["review"].append("start_at_or_in_front_of_spawn")
    if "lane" not in settings:
        pick["review"].append("check_lane_center")
    if spawn is None:
        pick["review"].append("check_spawn_depth")
    for i, w in enumerate(windows):
        if not overlap(span, w["beats"]):
            continue
        start, stop = max(a, w["beats"][0]), min(b, w["beats"][1])
        sweep = extent(start, stop)
        for j, box in enumerate(w.get("block", [])):
            if sl.conflicts(sweep, sl.box(box), pad):
                risks.append(f"windows[{i}].block[{j}]")
        for j, box in enumerate(w.get("notes", [])):
            if sl.conflicts(sweep, sl.box(box), 0):
                tag = f"windows[{i}].notes[{j}]"
                depth = w["note_depths"][j] if "note_depths" in w else spawn
                clipped = extent(start, stop, depth) if depth is not None else None
                if depth is None:
                    pick["review"].append("check_depth_" + tag)
                elif clipped and sl.conflicts(clipped, box, 0):
                    risks.append(tag)
                else:
                    pick["review"].append("contrast_with_" + tag)
    for other in active:
        start, stop = max(a, other["beats"][0]), min(b, other["beats"][-1])
        # Compare simultaneous portions. Different pulses may use the same ray.
        def crosses(left, right, remaining=6):
            fixed = "path_m" not in other
            box = (other["reserve_deg"] if fixed else
                   tunnel_bounds(other, other["beats"], eye, left, right))
            # Gaps between decorative pulses can be smaller than the note clearance.
            if not sl.conflicts(extent(left, right), box, pad if fixed else 0):
                return False
            if fixed or not remaining:
                return True
            mid = (left+right)/2
            return crosses(left, mid, remaining-1) or crosses(mid, right, remaining-1)
        if crosses(start, stop):
            risks.append("cue:" + other["key"])


def ray_options(cue, side, span, settings, windows, placed, data):
    """A musical phrase drawn from the depth of the stage. The far end stays fixed."""
    eye = (0, settings.get("eye", data["eye_m"]), 0)
    start, end = sf.ray_points(cue["root"], cue["tip"], side, eye[1])
    w = cue["width"]
    geo = sf.beam(start, end, w)
    hud = settings.get("hud") or data["fallback_hud_deg"]
    hud_z = settings.get("hud_depth", None if settings.get("hud") else data["fallback_hud_depth_m"])
    def touches(rect, depth=None):
        return sf.crosses(start, end, w, rect, depth, eye)
    risks, review, contacts = [], [], []
    for i, box in enumerate(hud):
        if touches(box):
            if hud_z is None:
                review.append("check_hud_depth")
            elif touches(box, hud_z+.0065):
                review.append("check_hud_front")
    for i, win in enumerate(windows):
        if not overlap(span, win["beats"]):
            continue
        for j, box in enumerate(win.get("block", [])):
            if touches(box):
                risks.append(f"windows[{i}].block[{j}]")
        for j, box in enumerate(win.get("notes", [])):
            if not touches(box):
                continue
            face = win["note_depths"][j] if "note_depths" in win else settings.get("spawn_depth")
            tag = f"windows[{i}].notes[{j}]"
            if face is None:
                review.append("check_depth_" + tag)
            elif touches(box, face):
                risks.append(tag)
            else:
                contacts.append(dict(note=tag, relation="behind", far_face_m=face))
    if not masks(span, windows)[2]:
        review.append("missing_note_coverage")
    for p in placed:
        if p["shape"] == "ray" or not overlap(span, p["beats"]):
            continue
        if touches(p["reserve_deg"], p["plane_center_m"][2]):
            review.append("check_ray_in_front_of_" + p["key"])
    sign = -1 if side == "left" else 1
    ax, ay = sign*cue["root"][0], cue["root"][1]
    bx, by = sign*cue["tip"][0], cue["tip"][1]
    for key in ("view", "flat_view"):
        if key not in settings:
            review.append("missing_" + key)
        else:
            l,b,r,t = sl.box(settings[key])
            if not (l <= ax <= r and b <= ay <= t):
                risks.append("root_outside_" + key)
            elif not (l <= bx <= r and b <= by <= t):
                review.append("tail_outside_" + key)
    box = [min(ax,bx),min(ay,by),max(ax,bx),max(ay,by)]
    return [dict(anchor_deg=[ax,ay], tip_deg=[bx,by], endpoints_m=[start,end],
                 width_m=w, plane_center_m=geo["position"], end_depth_m=end[2],
                 swept_deg=box, core_swept_deg=None, conflicts=risks, review=review,
                 note_contacts=contacts)], [k for k in ("eye","hud") if k not in settings]


def options(cue, side, span, settings, windows, placed, data):
    if cue["zone"] == "ray":
        return ray_options(cue, side, span, settings, windows, placed, data)
    cfg = data["zones"][cue["zone"]]
    notes, blocks, covered = masks(span, windows)
    window_blocks = len(blocks)
    live = [p for p in placed if overlap(span, p["beats"])]
    active = [p for p in live if p["shape"] != "ray"]
    args = dict(eye=None, pad=None, lane=None, view=None, flat_view=None, hud=None,
                hud_depth=None, spawn_depth=None)
    require(set(settings) <= set(args), "Unknown view setting")
    args.update(settings)
    if cue.get("anchor") or not cfg.get("relative_to"):
        args["lane"] = None
    for key in ("anchor", "depth", "size", "travel", "zoom", "core", "purpose"):
        args[key] = cue.get(key)
    if "art" in cue:
        require(cue["shape"] == "guide" and not set(cue).intersection(
            {"side", "stagger", "anchor", "core", "purpose"}) and not cfg.get("mirror"),
            "Use a single unmirrored guide with an explicit art aim")
        args.update(frame_art(cue["art"], cue.get("size", cfg["size"])))
    if cue["shape"] != "guide":
        # Exported strokes use the complete footprint, with no unmodelled extra travel.
        require(not any(k in cue for k in ("core", "travel", "zoom", "purpose")),
                "core, travel, zoom and purpose are only for guides")
        args.update(travel=[0, 0], zoom=1)
        if cfg.get("core"):
            args["core"] = [0, 0, 1, 1]
    args.update(zone=cue["zone"], left=side == "left")
    tunnel = cue["zone"] == "tunnel"
    if tunnel:
        # Check the moving beam per window below, not against a whole-phrase union.
        args.update(notes=[], block=[], quiet=True, end_depth=cue.get("end_depth"))
    else:
        for p in active:
            if "path_m" in p:
                start, stop = max(span[0], p["beats"][0]), min(span[-1], p["beats"][-1])
                box = tunnel_bounds(p, p["beats"], settings.get("eye", data["eye_m"]), start, stop)
            else:
                box = p["reserve_deg"]
            blocks.append(box)
        depths = [v for w in windows if overlap(span, w["beats"])
                  for v in w.get("note_depths", [settings.get("spawn_depth")] * len(w.get("notes", [])))]
        args.update(notes=notes, note_depths=depths, quiet=covered and not notes, block=blocks)
    result = sl.layout(SimpleNamespace(**args), data)
    for opt in result["candidates"]:
        for p in live:
            if p["shape"] == "ray" and sf.crosses(*p["endpoints_m"], p["width_m"],
                    opt["core_swept_deg"] or opt["swept_deg"], opt["plane_center_m"][2],
                    eye=(0,settings.get("eye",data["eye_m"]),0)):
                opt["review"].append("check_ray_in_front_" + p["key"])
        if tunnel:
            tunnel_path(opt, cue, span, windows, active, settings, data)
        if not covered:
            opt["review"].append("missing_note_coverage")
        for field in ("view", "flat_view"):
            if not args[field]:
                opt["review"].append("missing_" + field)
        for i, tag in enumerate(opt["conflicts"]):
            if tag.startswith("block["):
                index = int(tag[6:-1]) - window_blocks
                if index >= 0:
                    opt["conflicts"][i] = "cue:" + active[index]["key"]
    return result["candidates"], result["using_defaults"]


def plan(scene):
    data = sl.preset()
    require(set(scene) <= {"settings", "windows", "cues", "prefix", "origin_m", "bpm"}, "Unknown scene field")
    settings = scene.get("settings", {})
    require(set(settings) <= {"eye","pad","lane","view","flat_view","hud","hud_depth","spawn_depth"},
            "Unknown view setting")
    windows = sorted(scene.get("windows", []), key=lambda w: w["beats"][0])
    for window in windows:
        a, b = window["beats"]
        require(a < b and set(window) <= {"beats", "notes", "note_depths", "block"}, "Invalid window")
        if "note_depths" in window:
            require("notes" in window and len(window["note_depths"]) == len(window["notes"])
                    and all(v is None or (math.isfinite(v) and v > 0) for v in window["note_depths"]),
                    "Use one positive far-face depth or null per simultaneous note rectangle")
    placed, rejected, ids = [], [], set()
    require(scene["cues"], "No cues")
    for cue in scene["cues"]:
        name, zone, shape = cue["id"], cue["zone"], cue["shape"]
        require(re.fullmatch(r"[A-Za-z0-9_-]+", name) and name not in ids, "Use unique cue ids")
        ids.add(name)
        require(set(cue) <= {"id", "beats", "zone", "side", "stagger", "shape", "rgb",
                             "anchor", "size", "depth", "travel", "core", "zoom", "purpose", "art",
                             "length", "end_depth", "prefab", "root", "tip", "width"},
                f"Unknown option in {name}")
        cfg = {"mirror": True} if zone == "ray" else data["zones"][zone]
        if zone != "ray":
            require(not {"root","tip","width"}.intersection(cue), "Use root, tip and width with ray only")
        if zone == "ray":
            require(shape == "ray" and set(cue) <= {"id","beats","zone","side","stagger","shape",
                    "rgb","root","tip","width"}, "Specify ray endpoints and width only")
        elif zone == "tunnel":
            require(shape in ("streak", "particle"), "Use streak or particle for tunnel")
            require("length" not in cue or shape == "streak", "length is for a laser only")
            if "prefab" in cue:
                path = cue["prefab"]
                require("rgb" not in cue and isinstance(path, str) and path.lower().endswith(".prefab")
                        and path.strip() == path and path and ".." not in path.split("/"),
                        "Specify a bundle prefab path without Chroma rgb")
        else:
            require(not {"length", "end_depth", "prefab"}.intersection(cue), "Tunnel options on another zone")
            require(shape in ("guide", "frame", "bars", "spark", "streak"), "Unknown shape")
            require(shape == "guide" or (shape == "streak") == ("near_ratio" in cfg),
                    "Use streak for approaching outer/lower zones only")
        candidates = []
        for side, beats in sides(cue, cfg):
            opts, defaults = options(cue, side, beats, settings, windows, placed, data)
            candidates.append((side, beats, opts, defaults))
        # Pick the first feasible shared anchor for the pair, including staggered responses.
        failed = []
        for i in range(len(candidates[0][2])):
            trial = []
            for side, beats, opts, defaults in candidates:
                pick = opts[i]
                reserve = pick["core_swept_deg"] or pick["swept_deg"]
                if shape in ("streak", "particle"):
                    # The tail can leave a crop. Make the actual musical accent visible.
                    if "peak_deg" not in pick:
                        a, peak, b = beats
                        x, y, z = pick["plane_center_m"]
                        y -= settings.get("eye", data["eye_m"])
                        width, height = pick["size_m"]
                        depth = z + (pick["end_depth_m"]-z)*(peak-a)/(b-a)
                        pick["peak_deg"] = sl.rounded([math.degrees(math.atan(v/depth)) for v in
                                                       (x-width/2, y-height/2, x+width/2, y+height/2)])
                    pad = settings.get("pad", data["clearance_deg"])
                    bounds = pick["peak_deg"]
                    for k in ("view", "flat_view"):
                        if k in settings:
                            l, bot, r, top = settings[k]
                            if (bounds[0] < l+pad or bounds[1] < bot+pad
                                    or bounds[2] > r-pad or bounds[3] > top-pad):
                                pick["conflicts"].append("peak_"+k)
                pair_pad = 0 if zone == "tunnel" else settings.get("pad", data["clearance_deg"])
                if zone != "ray" and trial and overlap(beats, trial[0]["beats"]) and sl.conflicts(
                        reserve, trial[0]["reserve_deg"], pair_pad):
                    pick["conflicts"].append("pair_overlap")
                if "art" in cue:
                    pick["aim_deg"] = cue["art"]["aim_deg"]
                trial.append(dict(key=name+"."+side, id=name, shape=shape, beats=beats,
                                  reserve_deg=reserve, using_defaults=defaults,
                                  candidate_index=i, **pick))
            if all(not p["conflicts"] for p in trial):
                placed.extend(trial)
                break
            failed.append([dict(key=p["key"], anchor=p["anchor_deg"], conflicts=p["conflicts"])
                           for p in trial])
        else:
            rejected.append(dict(id=name, attempts=failed))
    return dict(state="adjust" if rejected else "candidate", placed=placed, rejected=rejected)


def strokes(shape, width, height):
    """Yield local center and full width/height in metres, within the planned rectangle."""
    t = min(width, height) * 0.058
    if shape == "frame":
        for sign in (-1, 1):
            yield 0, sign*(height-t)/2, width, t
            yield sign*(width-t)/2, 0, t, height-2*t
    elif shape == "bars":
        for i, fraction in enumerate((.42, .71, 1, .71, .42)):
            yield (i-2)*width/5, 0, width*.085, height*fraction
    elif shape == "spark":
        yield 0, 0, width, t
        yield 0, 0, t, height
    else:
        yield 0, 0, width, height


def merge_v3(chart, scene, report):
    """Add scenery only. Call on a freshly read chart and write to a separate path."""
    require(str(chart.get("version", "")).startswith("3."), "Stage export requires a v3 difficulty")
    require(not report["rejected"], "Resolve placement conflicts before export")
    prefix = scene.get("prefix", "stageCue") + "."
    require(re.fullmatch(r"[A-Za-z0-9_-]+\.", prefix) and prefix not in json.dumps(chart),
            "Use a unique prefix for the new scene")
    origin = scene.get("origin_m", [0, 0, 0])
    require(len(origin) == 3 and all(map(math.isfinite, origin)), "Invalid origin_m")
    changes = chart.get("bpmEvents") or []
    require("bpm" in scene or not changes or changes[0]["b"] == 0,
            "This chart changes tempo. Keep Info.dat beside it or add the song BPM to the scene as bpm")
    clock = Clock(scene.get("bpm", 60), changes)
    custom = chart.setdefault("customData", {})
    events = custom.setdefault("customEvents", [])
    prefabs = geometry = 0
    specs = {c["id"]: c for c in scene["cues"]}
    added = []
    for p in report["placed"]:
        if p["shape"] == "guide":
            continue
        a, peak, b = p["beats"]
        spec = specs[p["id"]]
        prefab = spec.get("prefab")
        if not prefab:
            rgb = spec.get("rgb", [])
            require(len(rgb) == 3 and all(0 <= v <= 1 for v in rgb), "Supply Chroma rgb or a tunnel prefab for export")
            material = prefix + p["id"]
            custom.setdefault("materials", {})[material] = dict(shader="Glowing", color=[*rgb, 0])
        x, y, z = [v+shift for v, shift in zip(p["plane_center_m"], origin)]
        end = p["end_depth_m"] + origin[2]
        # Prefabs come and go on map beats. An animation keeps the tempo of its first beat.
        first = clock.start(a)
        duration = clock.length(first, b)
        u = clock.length(first, peak)/duration
        if p["shape"] == "ray":
            tag = prefix + p["key"] + ".0"
            start, finish = [[v+off for v,off in zip(pt,origin)] for pt in p["endpoints_m"]]
            ray = sf.beam(start, finish, p["width_m"])
            custom.setdefault("environment", []).append(dict(
                geometry=dict(type="Cube", material=material, collision=False),
                track=tag, position=start, scale=[0,0,0], rotation=ray["rotation"]))
            # Identical easing for position and length keeps the inner endpoint pinned.
            added.append(dict(b=first, t="AnimateTrack", d=dict(track=tag, duration=duration,
                position=[[*start,0],[*ray["position"],u,"easeOutCubic"],[*start,1,"easeInCubic"]],
                scale=[[0,0,0,0],[*ray["scale"],u,"easeOutCubic"],[0,0,0,1,"easeInCubic"]])))
            geometry += 1
            continue
        for j, (dx, dy, w, h) in enumerate(strokes(p["shape"], *p["size_m"])):
            tag = prefix + p["key"] + "." + str(j)
            # Put the front face at the measured depth, including the end of a flyby.
            if "path_m" in p:
                length = p["length_m"]
                point, finish = [[round(v+s, 5) for v,s in zip(pt, origin)] for pt in p["path_m"]]
            else:
                length = min(.85, (z-end)*.2) if p["shape"] == "streak" else .012
                point = sl.rounded([x+dx, y+dy, z+length/2])
            size = sl.rounded([w, h, length])
            require(min(size) > 0, "Shape too small for the output precision")
            if prefab:
                # A centered unit asset, authored without autonomous drift or colliders.
                added.append(dict(b=a, t="InstantiatePrefab", d=dict(asset=prefab, id=tag,
                                  track=tag, position=point, scale=[0, 0, 0])))
                prefabs += 1
            else:
                primitive = "Sphere" if p["shape"] == "particle" else "Cube"
                obj = dict(geometry=dict(type=primitive, material=material, collision=False),
                           track=tag, position=point, scale=[0, 0, 0])
                custom.setdefault("environment", []).append(obj)
                geometry += 1
            animation = dict(track=tag, duration=duration,
                             scale=[[0, 0, 0, 0], [*size, u, "easeOutCubic"], [0, 0, 0, 1, "easeInCubic"]])
            if "path_m" in p:
                animation["position"] = [[*point, 0], [*finish, 1, "easeLinear"]]
            elif p["shape"] == "streak":
                animation["position"] = [[*point, 0], [*point[:2], round(end+length/2, 4), 1]]
            added.append(dict(b=first, t="AnimateTrack", d=animation))
            if prefab:
                added.append(dict(b=b, t="DestroyObject", d=dict(id=tag)))
    require(added, "Guide-only scenes have no geometry to export")
    # Keep original event order, including unsorted timelines or editor-specific null beats.
    beats = [e.get("b") for e in events]
    ordered = all(isinstance(b, (int, float)) for b in beats) and beats == sorted(beats)
    events.extend(sorted(added, key=lambda e: e["b"]))
    if ordered:
        events.sort(key=lambda e: e["b"])
    else:
        report["review_existing_event_order"] = True
    if prefabs:
        report["added_prefabs"] = prefabs
        report["noodle_stage_cues"] = dict(stage_evidence(chart)[1])
    return geometry


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene", type=Path)
    parser.add_argument("--chart", type=Path, help="Read an existing v3 difficulty")
    parser.add_argument("--out", type=Path, help="Write a NEW v3 difficulty file")
    args = parser.parse_args()
    try:
        require(bool(args.chart) == bool(args.out), "Supply --chart and --out together")
        scene = read(args.scene)
        report = plan(scene)
        if args.out and not report["rejected"]:
            chart, beside = read(args.chart), args.chart.with_name("Info.dat")
            if "bpm" not in scene and beside.is_file():
                info = read(beside)
                bpm = info.get("_beatsPerMinute") or (info.get("audio") or {}).get("bpm")
                scene.update(dict(bpm=bpm) if bpm else {})
            report["added_geometry"] = merge_v3(chart, scene, report)
            encoded = json.dumps(chart, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            with args.out.open("x", encoding="utf-8") as f:
                f.write(encoded)
        print(json.dumps(report, indent=2, allow_nan=False))
        if report["rejected"]:
            raise SystemExit(2)
    except (ValueError, OSError, TypeError, KeyError, IndexError, AttributeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    main()
