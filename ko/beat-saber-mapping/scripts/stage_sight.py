"""Offline angular overlap samples for NEW stage_cues geometry and ribbons.

Run on two project copies with matching V2 Info.dat and v3 chart names.
This is a screening tool. A clear sample does not establish safety, visibility,
or readability in game. The original chart is never modified.
"""
from __future__ import annotations
import argparse
import copy
import json
import math
from collections import defaultdict
from pathlib import Path
import sys

import numpy as np
from stage_audit import additions, audit, binding, hides, read
from stage_motion import jump_profile, map_jump
from stage_cues import Clock, clean, require, vec

BUNDLE = {"InstantiatePrefab", "DestroyObject", "SetMaterialProperty", "SetGlobalProperty", "SetCameraProperty",
          "SetRenderingSettings", "CreateCamera", "CreateScreenTexture", "Blit", "SetAnimatorProperty", "AssignObjectPrefab"}


class NotJudged(ValueError):
    """This tool cannot read the stage. Neither a pass nor a defect."""


def without_bundle(chart, info):
    """Copies without Vivify events and bundle id. Bundle contents are outside this model."""
    chart, info = copy.deepcopy(chart), copy.deepcopy(info)
    events = chart.get("customData", {}).get("customEvents", [])
    kept = [e for e in events if e["t"] not in BUNDLE]
    if len(kept) != len(events):
        chart["customData"]["customEvents"] = kept
    root = info.get("_customData", {})
    if "_assetBundle" in root:
        root["_assetBundle"].pop("_windows2021", None)
        if not root["_assetBundle"]:
            root.pop("_assetBundle")
        if not root:
            info.pop("_customData")
    return chart, info, sum(e["t"] == "InstantiatePrefab" for e in events)


PRESET = Path(__file__).resolve().parents[1] / "references" / "stage-preset.json"


def box_angles(center, half, eye):
    """Bounds of each forward, axis-aligned box in horizontal and vertical degrees."""
    xy = np.asarray(center)[:, :2] - eye
    z = np.asarray(center)[:, 2:3]
    radii = np.broadcast_to(half, np.shape(center))
    depth = radii[:, 2:3]
    require(np.all(z > depth) and np.isfinite(center).all() and np.isfinite(radii).all(),
            "Box crosses the eye plane or has non-finite coordinates")
    lo, hi = xy-radii[:, :2], xy+radii[:, :2]
    return np.degrees(np.arctan(np.column_stack((
        lo/(z+depth*np.sign(lo)), hi/(z-depth*np.sign(hi))))))


def overlaps(a, b, gap):
    return np.all((a[..., :2]-gap < b[..., 2:]) & (a[..., 2:]+gap > b[..., :2]), axis=-1)


def panel_bounds(cfg, eye):
    """Project the preset's fixed panels from a 2D or 3D eye, preserving their world size."""
    d, y = clean(cfg["fallback_hud_depth_m"]), clean(cfg["eye_m"])
    eye = np.asarray(eye, dtype=float)
    require(eye.shape in ((2,), (3,)) and np.isfinite(eye).all(), "Invalid HUD eye")
    depth = d - (eye[2] if len(eye) == 3 else 0.)
    require(d > .01 and depth > .01 and cfg["fallback_hud_deg"], "Empty or invalid HUD")
    bounds = []
    for rect in cfg["fallback_hud_deg"]:
        x0, y0, x1, y1 = vec(rect, 4)
        require(-90 < x0 < x1 < 90 and -90 < y0 < y1 < 90, "Invalid HUD rectangle")
        left, bottom, right, top = np.tan(np.radians(rect))*d
        center = np.array([[(left+right)/2, y+(bottom+top)/2, depth]])
        bounds.append(box_angles(center, [(right-left)/2, (top-bottom)/2, .0065], eye[:2])[0])
    return np.array(bounds)


def animations(data):
    tracks, bases = {}, {}
    for event in data.get("customEvents", []):
        d = event["d"]
        if event["t"] == "AssignPathAnimation":
            bases[d["track"]] = np.array(d["definitePosition"][0][:3])*.6
        elif event["t"] == "AnimateTrack" and d["duration"]:
            tracks[d["track"]] = event["b"], d
    for obj in data.get("environment", []):
        if hides(obj):
            continue
        t = obj["track"]
        yield t, *tracks[t], obj, None
    for obj in data.get("fakeObstacles", []):
        d = obj["customData"]
        t = d["track"]
        require(np.allclose(d["coordinates"], [-d["size"][0]/2, 0], atol=1e-6),
                "Unknown decorative pivot")
        yield t, *tracks[t], d, bases[t]


def boxes(row, clock, span, fps):
    """Linear timed keys are evaluated on the actual beat timeline, including BPM changes."""
    tag, b, d, obj, base = row
    b1 = b + d["duration"]
    first = max(span[0], clock.second(b))
    last = min(span[1], clock.second(b1))
    if first >= last:
        return None
    frames = np.arange(math.ceil(first*fps), math.ceil(last*fps), dtype=np.int64)
    t = frames/fps
    phase = np.maximum(0, np.searchsorted(clock.t, t, side="right")-1)
    beat = np.asarray(clock.b)[phase]+(t-np.asarray(clock.t)[phase])*np.asarray(clock.r)[phase]
    u = np.clip((beat-b)/d["duration"], 0, 1)
    def values(field):
        keys = np.asarray(d[field], dtype=float)
        return np.column_stack([np.interp(u, keys[:, -1], rows) for rows in keys[:, :-1].T])
    rx, ry, roll = obj["localRotation"]
    require(rx == ry == 0, "Only Z rotation is projected")
    c, s = math.cos(math.radians(roll)), math.sin(math.radians(roll))
    if base is None:
        w, h, z = values("scale").T
        centers = values("position") if "position" in d else np.tile(obj["position"], (len(u),1))
        use = np.maximum(w, h) > .008
    else:
        w, h, z = np.asarray(obj["size"])*.6
        centers = np.tile(base + np.array([-h*s, h*c, z])*.5, (len(u),1))
        if "offsetPosition" in d:
            centers += values("offsetPosition")*.6
        use = values("dissolve")[:, 0] > .03
    half = np.column_stack(np.broadcast_arrays((abs(c)*w+abs(s)*h)*.5, (abs(s)*w+abs(c)*h)*.5,
                                                .5*z, u))[:, :3]
    return frames[use], centers[use], half[use]


def _starts(chart):
    """Approximate the initial floor rows for simultaneous notes and flips."""
    rows = defaultdict(list)
    for key in ("colorNotes", "bombNotes"):
        for note in chart.get(key, []):
            rows[note["b"]].append(note)
    starts = {}
    for b, group in rows.items():
        count = defaultdict(int)
        colors = [q for q in group if q.get("c") in (0, 1)]
        flip = {}
        if len(colors) == 2:
            a, d = sorted(colors, key=lambda q: q["c"])
            if a["c"] != d["c"] and a["x"] > d["x"]:
                flip = {a["x"]:d["x"], d["x"]:a["x"]}
        for q in sorted(group, key=lambda q:q["y"]):
            x = q["x"]
            starts[b,x,q["y"]] = (flip.get(x,x) if "c" in q else x, count[x])
            count[x] += 1
    return starts


def _trajectory(delay, profile, start, target):
    half = profile["halfSeconds"]
    floor = np.maximum(0., delay-half)
    progress = np.clip(1-delay/half, 0., 1.)
    z = (profile["hitM"] + np.minimum(half, delay)*profile["njs"]
         + floor * ((profile["approachStartM"]-profile["jumpStartM"])/profile["leadSeconds"]))
    y0 = .25+.6*start[1]
    y1 = (.85,1.4,1.9)[target[1]] + profile["heightOffsetM"]
    y = y0+(y1-y0)*progress*(2-progress)
    u = np.minimum(1.,progress*2)
    flip = np.where(u<.5,2*u*u,1-2*(1-u)**2)
    x = (start[0]+(target[0]-start[0])*flip-1.5)*.6
    return x,y,z


def approach(chart, clock, njs, span, fps, near, far, *, identify=False, profile=None):
    """Sparse trajectories. Explicit profile enables floor travel and jump for custom projections."""
    starts = _starts(chart) if profile else {}
    if profile:
        require(abs(njs-profile["njs"])<1e-6, "Jump profile NJS does not match the difficulty")
        lead = profile["halfSeconds"] + profile["leadSeconds"]
    pts, times, labels = [], [], []
    for key in ("colorNotes","bombNotes","sliders","burstSliders"):
        for index, q in enumerate(chart.get(key, [])):
            require(not q.get("customData"), "Check custom note or slider motion manually")
            for prefix in (("", "t") if key in ("sliders","burstSliders") else ("",)):
                stamp = clock.second(q[prefix+"b"])
                lo = max(span[0], stamp - (lead if profile else far/njs))
                hi = min(span[1], stamp if profile else stamp-near/njs)
                if hi < lo:
                    continue
                column, layer = clean(q[prefix+"x"]), clean(q[prefix+"y"])
                step = np.arange(math.floor(lo*fps), math.ceil(hi*fps)+1, dtype=np.int64)
                delay = stamp-step/fps
                if profile:
                    require(column in range(4) and layer in range(3), "Resolve non-grid starts manually")
                    base = starts.get((q[prefix+"b"], column, layer), (column,0))
                    x,y,z = _trajectory(delay, profile, base, (column,int(layer)))
                else:
                    x, y, z = (column-1.5)*.6, .85+.6*layer, delay*njs
                take = (z >= near) & (z <= far) & (step/fps >= span[0]) & (step/fps < span[1])
                if profile:
                    take &= (delay>=0) & (delay<=lead)
                if take.any():
                    times.append(step[take])
                    pts.append(np.column_stack(np.broadcast_arrays(x, y, z))[take])
                    if identify:
                        labels.append(f"{key}[{index}]" + (".tail" if prefix else ""))
    if not pts:
        empty = np.empty(0, dtype=np.int64), np.empty((0,3)), 0
        return empty + (np.array([], dtype=str),) if identify else empty
    t = np.concatenate(times)
    order = np.argsort(t)
    result = t[order], np.concatenate(pts)[order], len(pts)
    if identify:
        return result + (np.repeat(labels, [len(x) for x in times])[order],)
    return result


def pair_indices(t, nt):
    starts = np.searchsorted(nt,t)
    lengths = np.searchsorted(nt,t,"right")-starts
    i = np.repeat(np.arange(len(t)), lengths)
    j = np.repeat(starts, lengths)+np.arange(len(i))-np.repeat(np.cumsum(lengths)-lengths,lengths)
    return i, j


def edge_intervals(a, b, c, d):
    """Times within a frame step when a laterally moving edge meets a cue.

    a,b = projected decoration boxes at the two ends, c,d = the SAME cue
    at those times. Each is an N x 4 array [left,bottom,right,top] in degrees
    from one viewpoint. Interpolate projected edges. Never merge two objects.
    """
    a, b, c, d = (np.asarray(x, dtype=float) for x in (a,b,c,d))
    require(all(x.shape == a.shape and x.ndim == 2 and x.shape[1] == 4
                and np.isfinite(x).all() and np.all(x[:, :2] <= x[:, 2:])
                for x in (a,b,c,d)), "Use matching finite, ordered projected rectangles")
    for k in (0,2):
        # Solve all four linear inequalities at a COMMON fraction of this step.
        # The other edge may stay fixed when a stroke grows from an anchor.
        lo, hi = np.zeros(len(a)), np.ones(len(a))
        moving = np.abs(b[:, k]-a[:, k]) > 1e-8
        for start, end in ((a[:,k]-c[:,0], b[:,k]-d[:,0]),
                           (c[:,2]-a[:,k], d[:,2]-b[:,k]),
                           (a[:,3]-c[:,1], b[:,3]-d[:,1]),
                           (c[:,3]-a[:,1], d[:,3]-b[:,1])):
            moving &= (start >= 0) | (end >= 0)
            enter, leave = (start < 0) & (end >= 0), (start >= 0) & (end < 0)
            u = np.divide(start, start-end, out=np.zeros_like(start), where=enter | leave)
            lo[enter] = np.maximum(lo[enter], u[enter])
            hi[leave] = np.minimum(hi[leave], u[leave])
        hit = np.flatnonzero(moving & (lo <= hi))
        yield k, hit, lo[hit], hi[hit]


def motion_steps(t, i, j, labels):
    """Adjacent samples with the same cue, track and view only."""
    order = np.lexsort((t[i], labels[j]))
    x, y = order[:-1], order[1:]
    valid = (t[i[y]] == t[i[x]]+1) & (labels[j[x]] == labels[j[y]])
    x, y = x[valid], y[valid]
    return i[x], i[y], j[x], j[y]


def edge_passes(steps, t, obj, notes, labels, fps, eye, *, near=None, note_far=None, overlay=False):
    """Merge only touching intervals for a single edge, cue and viewpoint."""
    x, y, p, q = steps
    if not len(x):
        return
    for k, hit, lo, hi in edge_intervals(obj[x], obj[y], notes[p], notes[q]):
        current = None
        for h, start, end in zip(hit, lo, hi):
            cue = str(labels[p[h]])
            first = (int(t[x[h]])+float(start))/fps
            last = (int(t[x[h]])+float(end))/fps
            speed = float(abs(obj[y[h],k]-obj[x[h],k])*fps)
            relation = "unknown"
            if overlay:
                relation = "overlay"
            elif near is not None and note_far is not None:
                # Compare the two depths only while the edge intersects the note.
                # A possible crossing anywhere within this interval needs review.
                a = near[x[h]] - note_far[p[h]]
                b = near[y[h]] - note_far[q[h]]
                sep = min(a+(b-a)*start, a+(b-a)*end)
                relation = "behind" if sep > 0 else "possible_obstruction"
            if (current is None or current["cue"] != cue or current["depth"] != relation
                    or first > current["end"] + 1e-10):
                if current is not None:
                    yield current
                current = dict(cue=cue, eye=eye, edge="left" if k == 0 else "right",
                               start=first, end=last, peakDegPerSec=speed, depth=relation)
            else:
                current["end"] = last
                current["peakDegPerSec"] = max(current["peakDegPerSec"], speed)
        if current is not None:
            yield current


def front_overlap(center, half, eye, target, far):
    """Can the part of a box no farther than a target cover its angular bounds?

    Each box has a matching target (N,4) or shares a set of panels (1,M,4).
    Keep the whole target. Intersect the possible occluder with the forward
    half-space ending at the farthest face of the target before projecting.
    Only for ordinary depth testing. Overlay materials bypass this test.
    """
    c = np.array(center, dtype=float, copy=True)
    require(c.ndim == 2 and c.shape[1] == 3, "Use a row per box")
    r = np.broadcast_to(half, c.shape).astype(float, copy=True)
    z = np.broadcast_to(np.asarray(far, float), (len(c),))
    b = np.asarray(target, float)
    panels = b.ndim == 3 and b.shape[0] == 1 and b.shape[2] == 4
    require((panels or b.shape == (len(c), 4)) and np.isfinite(b).all()
            and (b[..., :2] <= b[..., 2:]).all(), "Use ordered angle bounds")
    require(np.isfinite(z).all() and (z > 0).all() and np.isfinite(c).all()
            and np.isfinite(r).all() and (r >= 0).all(), "Check box dimensions and depth")
    near = c[:, 2]-r[:, 2]
    end = np.maximum(near, np.minimum(c[:, 2]+r[:, 2], z))
    c[:, 2] = (near+end)*.5
    r[:, 2] = (end-near)*.5
    rect = box_angles(c, r, eye)
    hits = overlaps(rect[:, None], b, 0).any(axis=1) if panels else overlaps(rect, b, 0)
    return (near <= z) & hits


def split_contact(masks, key, rear, centers, radii, eye, target, far):
    """Reclassify broad rectangle hits that occur only beyond the target."""
    if key not in masks or not masks[key].any():
        return
    use = np.flatnonzero(masks[key])
    front = front_overlap(centers[use], radii[use], eye,
                          target if target.ndim == 3 else target[use],
                          np.broadcast_to(far, masks[key].shape)[use])
    back = use[~front]
    masks[key][back] = False
    masks[rear][back] = True


def note_masks(overlap, z_near, note_far, *, overlay=False):
    """Compare the closest visible decoration face with the far note face at the same time."""
    hit, near, far = np.broadcast_arrays(np.asarray(overlap, bool), np.asarray(z_near, float),
                                        np.asarray(note_far, float))
    if overlay:
        return {"noteOverlay": hit}
    known = np.isfinite(near) & np.isfinite(far) & (far > 0)
    return {"noteBehind": hit & known & (near > far),
            "noteOcclusion": hit & known & (near <= far),
            "noteUnknown": hit & ~known}


def hud_masks(overlap, z_near, z_far, hud_depth, *, overlay=False, half_thickness=.0065):
    """Classify same-frame angular intersections. Only hudBehind is informational."""
    mask, lo, hi = np.broadcast_arrays(np.asarray(overlap, bool), np.asarray(z_near, float),
                                       np.asarray(z_far, float))
    require(np.isfinite(lo).all() and np.isfinite(hi).all() and (lo<=hi).all(),
            "Use finite HUD contact depths in near-to-far order")
    if overlay:
        return {"hudOverlay":mask}
    if hud_depth is None:
        return {"hudUnknown":mask}
    require(clean(hud_depth)>0 and clean(half_thickness)>=0, "Invalid HUD plane")
    front, behind = hi < hud_depth-half_thickness, lo > hud_depth+half_thickness
    return {"hudFront":mask & front, "hudPlane":mask & ~(front | behind), "hudBehind":mask & behind}


def clip_masks(lo, hi, planes):
    """Screen axis-aligned box extents along the camera forward axis, in metres."""
    front, back = vec(planes, 2)
    require(0 < front < back, "Use positive camera clip planes in increasing order")
    lo, hi = np.asarray(lo, dtype=float), np.asarray(hi, dtype=float)
    require(lo.shape == hi.shape and np.isfinite(lo).all() and np.isfinite(hi).all()
            and np.all(lo <= hi), "Use matching finite bounds in near-to-far order")
    return {"nearOutside": hi < front, "nearCrossing": (lo < front) & (hi >= front),
            "farOutside": lo > back, "farCrossing": (hi > back) & (lo <= back)}


def measure(before, after, original, info, name, span, *, proof=None, bundle=None, fps=60,
            near=2.7, far=None, pad=None, cfg=None, prefix="", hud_depth=None, overlays=(), motion=False,
            player_offset=0., jump_distance=None, height_offset=0., camera_clip=None):
    prefabs = None
    if proof is None:
        before, original, _ = without_bundle(before, original)
        after, info, prefabs = without_bundle(after, info)
    if prefabs:
        new = additions(before, after)["customData"]
        if not new.get("fakeObstacles") and all(hides(e) for e in new.get("environment", ())):
            raise NotJudged("Every shape of this stage is inside the Vivify bundle, which this tool cannot read. "
                            "Compare rendered frames with the notes instead and report what was not seen")
    audit_result = audit(before, after, original, info, name, proof, bundle)
    mode, diff = binding(info, name)
    profile = map_jump(info, diff, before, player_offset=player_offset,
                       jump_distance=jump_distance, height_offset=height_offset)
    njs = profile["njs"]
    require(not before.get("customData",{}).get("customEvents"),
            "Review existing custom event transforms before projecting")
    cfg = cfg or read(PRESET)
    if hud_depth is not None:
        cfg = dict(cfg, fallback_hud_depth_m=clean(hud_depth))
    depth = clean(cfg["fallback_hud_depth_m"])
    require(depth > .01, "Invalid HUD depth")
    require(all(isinstance(x,str) and x.strip() for x in overlays), "Expected explicit HUD overlay prefixes")
    y = clean(cfg["eye_m"])
    if pad is None:
        pad = cfg["clearance_deg"]
    pad = clean(pad)
    span = vec(span, 2)
    require(0 <= span[0] < span[1] and span[1]-span[0] <= 180,
            "Enter two increasing audio seconds. Scan sections of at most 180 s per call.")
    if far is None:
        far = profile["approachStartM"]
    require(0 < pad < 30 and .1 < clean(near) < clean(far) and isinstance(fps,int) and 1 <= fps <= 240,
            "Check margins, approach depth and sample frequency")
    clock = Clock(info["_beatsPerMinute"], before.get("bpmEvents", ()))
    eyes = [(0,y), (-.032,y-.05), (.032,y-.05), (-.032,y+.05), (.032,y+.05)]
    nt, pts, n, *extra_data = approach(before, clock, njs, span, fps, near, far,
                                     profile=profile, identify=motion)
    sweeps = []
    half_note = [.26,.26,.26]
    views = [(panel_bounds(cfg, e), box_angles(pts, half_note,e)) for e in eyes]
    # The HUD is NOT a reserved screen rectangle. Only foreground, depth intersection
    # or a known draw-order override creates a review. Its margin is always zero.
    types = ("note","noteMargin","noteBehind","noteOverlay","noteUnknown","noteOcclusion",
             "preJumpOcclusion","hudBehind","hudFront","hudPlane","hudOverlay")
    note_far = pts[:,2] + half_note[2]
    behind_notes = set()
    rear_tracks = set()
    matched_overlays = set()
    totals = {k:set() for k in types}
    problems = []
    seen = set()
    missing = []
    tracks, sampled = 0, 0
    depth_min, depth_max = math.inf, -math.inf
    clipped = []
    if camera_clip is not None:
        camera_clip = vec(camera_clip, 2)
        clip_masks([], [], camera_clip)
    for row in animations(additions(before, after)["customData"]):
        tag = row[0]
        if not tag.startswith(prefix):
            continue
        samples = boxes(row, clock, span, fps)
        if samples is None:
            continue
        tracks += 1
        t, centers, radii = samples
        if not len(t):
            missing.append(tag)
            continue
        sampled += 1
        seen.update(t.tolist())
        i,j = pair_indices(t, nt)
        if motion:
            steps = motion_steps(t, i, j, extra_data[0])
        problems_for_track = defaultdict(set)
        first = {}
        def record(key, frames, view):
            if not len(frames):
                return
            if key in ("hudBehind", "note", "noteMargin", "noteBehind"):
                totals[key].update(frames.tolist())
                if key == "hudBehind":
                    rear_tracks.add(tag)
                elif key == "noteBehind":
                    behind_notes.add(tag)
                return
            problems_for_track[key].update(frames.tolist())
            hit = int(frames[0])
            if key not in first or hit < first[key][0]:
                first[key] = (hit,view)
        overlay = {x for x in overlays if tag.startswith(x)}
        matched_overlays.update(overlay)
        lo, hi = centers[:,2]-radii[:,2], centers[:,2]+radii[:,2]
        depth_min = min(depth_min, float(lo.min()))
        depth_max = max(depth_max, float(hi.max()))
        if camera_clip is not None:
            events = {}
            for kind, mask in clip_masks(lo, hi, camera_clip).items():
                frames = t[mask]
                if frames.size:
                    events[kind] = dict(frames=int(frames.size), first=round(float(frames[0])/fps, 5),
                                        last=round(float(frames[-1])/fps, 5))
            if events:
                clipped.append(dict(track=tag, events=events))
        for idx, (hud, notes) in enumerate(views):
            obj = box_angles(centers, radii, eyes[idx])
            if motion:
                sweeps.extend(dict(track=tag, **r) for r in
                              edge_passes(steps, t, obj, notes, extra_data[0], fps, eyes[idx],
                                          near=lo, note_far=note_far, overlay=bool(overlay)))
            if len(i):
                contact = overlaps(obj[i], notes[j], 0)
                record("note", t[i[contact]], idx)
                record("noteMargin", t[i[overlaps(obj[i], notes[j], pad)]], idx)
                masks = note_masks(contact, lo[i], note_far[j], overlay=bool(overlay))
                if not overlay and masks["noteOcclusion"].any():
                    split_contact(masks, "noteOcclusion", "noteBehind", centers[i], radii[i],
                                  eyes[idx], notes[j], note_far[j])
                for key, hits in masks.items():
                    record(key, t[i[hits]], idx)
                    if key == "noteOcclusion":
                        record("preJumpOcclusion", t[i[hits & (pts[j,2] > profile["jumpStartM"])]], idx)
            mask = overlaps(obj[:,None,:], hud, 0).any(axis=1)
            if not mask.any():
                continue
            masks = hud_masks(mask, lo, hi, depth, overlay=bool(overlay))
            split_contact(masks, "hudPlane", "hudBehind", centers, radii, eyes[idx],
                          hud[None], depth+.0065)
            for key, hits in masks.items():
                record(key, t[hits], idx)
        if problems_for_track:
            counts = {}
            for key, frames in problems_for_track.items():
                totals[key].update(frames)
                counts[key] = dict(frames=len(frames), first=round(first[key][0]/fps,5),
                                   last=round(max(frames)/fps,5), eye=eyes[first[key][1]])
            problems.append(dict(track=tag, intersections=counts))
    require(tracks > 0, "No added geometry or ribbon in this interval and track prefix")
    require(set(overlays)==matched_overlays, "An overlay prefix did not match a visible track")
    problems.sort(key=lambda r:(not bool(set(r["intersections"])&{"noteOcclusion","noteOverlay","hudFront","hudPlane","hudOverlay"}),
                  min(x["first"] for x in r["intersections"].values()), r["track"]))
    result = dict(chart=name, mode=mode, difficulty=diff["_difficulty"], layer=audit_result["layer"],
                seconds=span, fps=fps, eyes=eyes, padDegrees=pad, depthsM=[near,far], njs=njs,
                presetHudDegrees=cfg["fallback_hud_deg"], hudDepthM=depth, hudDepthSource="argument" if hud_depth is not None else "preset",
                hudPadding=0, hudBehindTracks=len(rear_tracks), noteBehindTracks=len(behind_notes),
                overlayPrefixes=sorted(matched_overlays),
                prefix=prefix, activeTracks=tracks, sampledTracks=sampled, visibleFrames=len(seen),
                approachPoints=n, jump=profile, croppedApproach=far < profile["approachStartM"],
                wallsOutsideModel=len(before.get("obstacles",[])),
                prefabsOutsideModel=audit_result["prefabs"] if prefabs is None else prefabs, missingSamples=missing,
                frames={k:len(v) for k,v in totals.items()}, findings=problems,
                needsReview=bool(problems or missing), noteCheck="sampled" if n else "no approach samples",
                scope="Per-frame union across five viewpoints. Only notes have a margin, including direct overlap. "
                      "note, noteMargin, noteBehind and hudBehind are informational. Check actual depth tests and draw order. "
                      "For normal depth tests, clip scenery at each note or panel back face before flagging obstruction. Ranges can be discontinuous. "
                      "Motion starts before the jump. Modeled depth is not measured visibility. "
                      "noteOcclusion and its preJumpOcclusion subset compare depth, not opacity. "
                      "Uses boxes for incoming notes, bombs and slider endpoints. Frames skip geometry below "
                      "0.008 m width and height and walls at dissolve <=0.03. "
                      "Excludes moving camera, player cuts, arc bodies, avoidance walls, flip lift, existing effects, "
                      "Vivify contents, lights, bloom and text contrast. Verify both eyes in the intended runtime.")
    result["cameraDepth"] = dict(boundsM=[depth_min, depth_max] if sampled else None,
                                 clipM=camera_clip, findings=clipped,
                                 checked=bool(camera_clip is not None and sampled))
    result["needsReview"] |= bool(clipped)
    result["scope"] += (" Camera planes apply to sampled stage bounds along the forward axis."
                        " Review shader overrides, omitted objects and runtime camera changes separately.")
    if motion:
        result["edgePasses"] = sorted(sweeps, key=lambda r: (r["start"], r["track"], r["cue"]))
        result["needsReview"] |= any(event["depth"] != "behind" for event in sweeps)
        result["scope"] += (" edgePasses interpolates moving left/right bounds between consecutive "
                            "visible samples of the same cue and track per view. No padding or HUD test. "
                            "Crossings with depth=behind are informational. Review other crossings for occlusion. "
                            "Check turns, hidden samples and first/last visibility separately.")
    return result


def check(old, new, span, proof=None, **opts):
    old, new = Path(old), Path(new)
    require(old.name == new.name and old.resolve() != new.resolve(), "Use separate folders with matching filenames")
    return measure(read(old), read(new), read(old.parent/"Info.dat"), read(new.parent/"Info.dat"),
                   new.name, span, proof=read(proof) if proof else None,
                   bundle=new.parent/"bundleWindows2021.vivify", **opts)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("before", type=Path)
    p.add_argument("after", type=Path)
    p.add_argument("--span", nargs=2, type=float, required=True, metavar=("START_SEC","END_SEC"))
    p.add_argument("--proof", type=Path)
    p.add_argument("--fps", type=int, default=60)
    p.add_argument("--pad", type=float, help="Note margin only, in degrees. No HUD padding.")
    p.add_argument("--hud-depth", type=float, help="Measured panel depth in metres. Default uses the preset.")
    p.add_argument("--over-hud", "--overlay", action="append", default=[], metavar="PREFIX",
                   help="Tracks drawing over foreground HUD or notes regardless of depth. Repeat if needed.")
    p.add_argument("--near", type=float, default=2.7)
    p.add_argument("--far", type=float, help="Limit the depth scan. By default include the 0.5 s floor approach.")
    p.add_argument("--camera-clip", nargs=2, type=float, metavar=("NEAR_M", "FAR_M"),
                   help="Also screen stage bounds against known camera planes, independently of the note approach.")
    override = p.add_mutually_exclusive_group()
    override.add_argument("--player-offset", type=float, default=0., help="Additional player beat offset")
    override.add_argument("--jump-distance", type=float, help="Full recorded JD in m (not its half or a spawn depth)")
    p.add_argument("--height-offset", type=float, default=0., help="Jump apex offset in metres")
    p.add_argument("--preset", type=Path, default=PRESET)
    p.add_argument("--prefix", default="", help="Only check track names with this exact prefix")
    p.add_argument("--motion", action="store_true", help="Also trace lateral edges across incoming cues between samples")
    p.add_argument("--strict", action="store_true", help="Exit 1 for possible obstruction, camera clipping or missing samples. Rear overlaps are informational.")
    a = p.parse_args()
    try:
        out = check(a.before, a.after, a.span, a.proof, fps=a.fps, pad=a.pad, near=a.near, far=a.far,
                    cfg=read(a.preset), prefix=a.prefix, hud_depth=a.hud_depth, overlays=a.over_hud, motion=a.motion,
                    player_offset=a.player_offset, jump_distance=a.jump_distance, height_offset=a.height_offset,
                    camera_clip=a.camera_clip)
        print(json.dumps(out, ensure_ascii=False, indent=2, allow_nan=False))
        return int(a.strict and out["needsReview"])
    except NotJudged as err:
        print("stage sight not judged:", err, file=sys.stderr)
        return 3
    except (ValueError, IndexError, KeyError, TypeError, AttributeError, OSError, OverflowError) as err:
        print("stage sight failed:", err, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
