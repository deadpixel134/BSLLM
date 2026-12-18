"""Place timed stage cues. Optionally add non-playable Chroma geometry to a new v3 copy."""
import argparse
import json
import math
import re
from pathlib import Path
from types import SimpleNamespace

import stage_layout as sl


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
    mode = cue.get("side", "right" if cfg.get("mirror") else "center")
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


def options(cue, side, span, settings, windows, placed, data):
    cfg = data["zones"][cue["zone"]]
    notes, blocks, covered = masks(span, windows)
    active = [p for p in placed if overlap(span, p["beats"])]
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
    args.update(zone=cue["zone"], notes=notes, quiet=covered and not notes,
                left=side == "left", block=blocks + [p["reserve_deg"] for p in active])
    result = sl.layout(SimpleNamespace(**args), data)
    for opt in result["candidates"]:
        if not covered:
            opt["review"].append("missing_note_coverage")
        for field in ("view", "flat_view"):
            if not args[field]:
                opt["review"].append("missing_" + field)
        for i, tag in enumerate(opt["conflicts"]):
            if tag.startswith("block["):
                index = int(tag[6:-1]) - len(blocks)
                if index >= 0:
                    opt["conflicts"][i] = "cue:" + active[index]["key"]
    return result["candidates"], result["using_defaults"]


def plan(scene):
    data = sl.preset()
    require(set(scene) <= {"settings", "windows", "cues", "prefix", "origin_m"}, "Unknown scene field")
    settings = scene.get("settings", {})
    windows = sorted(scene.get("windows", []), key=lambda w: w["beats"][0])
    for window in windows:
        a, b = window["beats"]
        require(a < b and set(window) <= {"beats", "notes", "block"}, "Invalid window")
    placed, rejected, ids = [], [], set()
    require(scene["cues"], "No cues")
    for cue in scene["cues"]:
        name, zone, shape = cue["id"], cue["zone"], cue["shape"]
        require(re.fullmatch(r"[A-Za-z0-9_-]+", name) and name not in ids, "Use unique cue ids")
        ids.add(name)
        require(set(cue) <= {"id", "beats", "zone", "side", "stagger", "shape", "rgb",
                             "anchor", "size", "depth", "travel", "core", "zoom", "purpose", "art"},
                f"Unknown option in {name}")
        require(shape in ("guide", "frame", "bars", "spark", "streak"), "Unknown shape")
        cfg = data["zones"][zone]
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
                if shape == "streak":
                    # The tail can leave a crop. Make the actual musical accent visible.
                    a, peak, b = beats
                    x, y, z = pick["plane_center_m"]
                    y -= settings.get("eye", data["eye_m"])
                    width, height = pick["size_m"]
                    depth = z + (pick["end_depth_m"]-z)*(peak-a)/(b-a)
                    pad = settings.get("pad", data["clearance_deg"])
                    bounds = sl.rounded([math.degrees(math.atan(v/depth)) for v in
                                         (x-width/2, y-height/2, x+width/2, y+height/2)])
                    pick["peak_deg"] = bounds
                    for k in ("view", "flat_view"):
                        if k in settings:
                            l, bot, r, top = settings[k]
                            if (bounds[0] < l+pad or bounds[1] < bot+pad
                                    or bounds[2] > r-pad or bounds[3] > top-pad):
                                pick["conflicts"].append("peak_"+k)
                if trial and overlap(beats, trial[0]["beats"]) and sl.conflicts(
                        reserve, trial[0]["reserve_deg"], settings.get("pad", data["clearance_deg"])):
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
    require(str(chart.get("version", "")).startswith("3."), "Chroma export requires a v3 difficulty")
    require(not report["rejected"], "Resolve placement conflicts before export")
    prefix = scene.get("prefix", "stageCue") + "."
    require(re.fullmatch(r"[A-Za-z0-9_-]+\.", prefix) and prefix not in json.dumps(chart),
            "Use a unique prefix for the new scene")
    origin = scene.get("origin_m", [0, 0, 0])
    require(len(origin) == 3 and all(map(math.isfinite, origin)), "Invalid origin_m")
    custom = chart.setdefault("customData", {})
    materials = custom.setdefault("materials", {})
    objects = custom.setdefault("environment", [])
    events = custom.setdefault("customEvents", [])
    specs = {c["id"]: c for c in scene["cues"]}
    added = []
    for p in report["placed"]:
        if p["shape"] == "guide":
            continue
        a, peak, b = p["beats"]
        rgb = specs[p["id"]]["rgb"]
        require(len(rgb) == 3 and all(0 <= v <= 1 for v in rgb), "Use RGB components in [0,1]")
        material = prefix + p["id"]
        materials[material] = dict(shader="Glowing", color=[*rgb, 0])
        x, y, z = [v+shift for v, shift in zip(p["plane_center_m"], origin)]
        end = p["end_depth_m"] + origin[2]
        u = (peak-a)/(b-a)
        for j, (dx, dy, w, h) in enumerate(strokes(p["shape"], *p["size_m"])):
            tag = prefix + p["key"] + "." + str(j)
            # Put the front face at the measured depth, including the end of a flyby.
            length = min(.85, (z-end)*.2) if p["shape"] == "streak" else .012
            point = sl.rounded([x+dx, y+dy, z+length/2])
            size = sl.rounded([w, h, length])
            require(min(size) > 0, "Shape too small for the output precision")
            objects.append(dict(geometry=dict(type="Cube", material=material, collision=False),
                                track=tag, position=point, scale=[0, 0, 0]))
            animation = dict(track=tag, duration=b-a,
                             scale=[[0, 0, 0, 0], [*size, u, "easeOutCubic"], [0, 0, 0, 1, "easeInCubic"]])
            if p["shape"] == "streak":
                animation["position"] = [[*point, 0], [*point[:2], round(end+length/2, 4), 1]]
            added.append(dict(b=a, t="AnimateTrack", d=animation))
    require(added, "Guide-only scenes have no geometry to export")
    # Keep original event order, including unsorted timelines or editor-specific null beats.
    beats = [e.get("b") for e in events]
    ordered = all(isinstance(b, (int, float)) for b in beats) and beats == sorted(beats)
    events.extend(sorted(added, key=lambda e: e["b"]))
    if ordered:
        events.sort(key=lambda e: e["b"])
    else:
        report["review_existing_event_order"] = True
    return len(added)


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
            chart = read(args.chart)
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
    main()
