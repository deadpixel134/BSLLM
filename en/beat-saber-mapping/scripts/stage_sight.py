"""Offline angular overlap samples of stage shapes and decorative walls against the notes.

Run on two project copies with matching V2 Info.dat and v3 chart names. Everything readable in the
second chart is checked. The rest is listed under "unread" and stays unverified.
This is a screening tool. A clear sample does not establish safety, visibility,
or readability in game. The original chart is never modified.
"""
from __future__ import annotations
import argparse
import json
import math
from collections import defaultdict
from pathlib import Path
import sys

import numpy as np
from stage_audit import DRAFT_HELP, audit, binding, plain, read, same_play
from stage_motion import jump_profile, map_jump
from stage_cues import Clock, clean, require, vec
from stage_shapes import Scene, Unread, runs

EYE_GAP = .05  # Metres. Whatever is closer to the eye is cut off before projecting.
NOTES = ("colorNotes", "bombNotes", "sliders", "burstSliders")
STILL = {"color", "spawnEffect", "disableSpawnEffect", "disableDebris"}  # Custom note data that moves nothing.
CORNERS = np.array([[1 if i & bit else -1 for bit in (1, 2, 4)] for i in range(8)], dtype=float)
EDGES = np.array([(i, i | bit) for bit in (1, 2, 4) for i in range(8) if not i & bit])


class NotJudged(ValueError):
    """This tool cannot read the stage. Neither a pass nor a defect."""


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


def corners(center, axes, eye):
    return (center[:, :, None]+axes@CORNERS.T).transpose(0, 2, 1)-[*eye[:2], 0]


def silhouette(center, axes, eye, near, far):
    """Corners of each tilted box between two depths as the eye sees them, and which of them exist."""
    p = corners(center, axes, eye)
    a, b = p[:, EDGES[:, 0]], p[:, EDGES[:, 1]]
    found, exists = [p], [(p[..., 2] >= near) & (p[..., 2] <= far)]
    for depth in (near, far):
        depth = np.broadcast_to(depth, (len(p), 1))
        crossing = (a[..., 2]-depth)*(b[..., 2]-depth) < 0
        f = np.divide(depth-a[..., 2], b[..., 2]-a[..., 2], out=np.zeros(crossing.shape), where=crossing)
        cut = a+(b-a)*f[..., None]
        cut[..., 2] = depth
        found.append(cut)
        exists.append(crossing)
    p, exists = np.concatenate(found, axis=1), np.concatenate(exists, axis=1)
    return p[..., :2]/np.where(exists, p[..., 2], 1)[..., None], exists


def tilted_angles(center, axes, eye, spread=0.):
    """Bounds of each tilted box in degrees, without the empty corners of its upright frame.
    With a spread they hold for every eye up to that far away from this one."""
    p = corners(center, axes, eye)
    out = np.empty((len(p), 4))
    whole = p[..., 2].min(axis=1) > EYE_GAP
    xy, z = p[whole][..., :2], p[whole][..., 2:]
    out[whole, :2], out[whole, 2:] = ((xy-spread)/z).min(axis=1), ((xy+spread)/z).max(axis=1)
    if not whole.all():
        xy, exists = silhouette(center[~whole], axes[~whole], eye, EYE_GAP, 1e9)
        exists, spread = exists[..., None], np.asarray(spread)/EYE_GAP
        out[~whole, :2] = np.where(exists, xy, np.inf).min(axis=1)-spread
        out[~whole, 2:] = np.where(exists, xy, -np.inf).max(axis=1)+spread
    return np.degrees(np.arctan(out))


def reaches(center, axes, eye, target, far):
    """Does the part of each tilted box up to a depth meet its target rectangle?
    The upright frame of a long diagonal line is mostly empty, so compare the outline itself:
    two convex shapes are apart when a line along one of their edges separates them."""
    far = np.broadcast_to(np.asarray(far, dtype=float), (len(center),))[:, None]
    result = np.zeros(len(center), dtype=bool)
    for s in (slice(i, i+20000) for i in range(0, len(center), 20000)):
        c, a = center[s], axes[s]
        xy, exists = silhouette(c, a, eye, EYE_GAP, np.minimum(far[s], 1e9))
        p = corners(c, a, eye)
        faces = np.cross(a[:, :, [1, 2, 0]], a[:, :, [2, 0, 1]], axis=1).transpose(0, 2, 1)
        lines = np.concatenate([np.cross(p[:, EDGES[:, 0]], p[:, EDGES[:, 1]])[..., :2], faces[..., :2],
                                np.broadcast_to(np.eye(2), (len(c), 2, 2))], axis=1)
        box = np.tan(np.radians(target[s]))[:, [[0, 1], [2, 1], [0, 3], [2, 3]]]
        shape, rect = lines@xy.transpose(0, 2, 1), lines@box.transpose(0, 2, 1)
        exists = exists[:, None]
        apart = ((np.where(exists, shape, -np.inf).max(axis=2) < rect.min(axis=2))
                 | (np.where(exists, shape, np.inf).min(axis=2) > rect.max(axis=2)))
        result[s] = exists[:, 0].any(axis=1) & ~apart.any(axis=1)
    return result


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


def fold(rows, *keys):
    """Join columns collected in pieces and put them in order. The first key counts most."""
    columns = [np.concatenate(c) for c in zip(*rows)]
    order = np.lexsort([columns[k] for k in reversed(keys)])
    return [c[order] for c in columns]


class Sight:
    """Compare batches of placed shapes with the notes and the HUD, eye by eye."""

    def __init__(self, before, clock, profile, span, fps, near, far, pad, cfg, depth, eyes, motion):
        self.fps, self.pad, self.depth, self.eyes, self.motion = fps, pad, depth, eyes, motion
        self.profile, self.start = profile, math.ceil(span[0]*fps)
        self.count = max(0, math.ceil(span[1]*fps)-self.start)
        self.nt, self.pts, self.passing, labels = approach(before, clock, profile["njs"], span, fps, near, far,
                                                           profile=profile, identify=True)
        self.note_far = self.pts[:, 2]+.26
        self.views = [(panel_bounds(cfg, e), box_angles(self.pts, [.26]*3, e)) for e in eyes]
        # The HUD is NOT a reserved screen rectangle. Only foreground, depth intersection
        # or a known draw-order override creates a review. Its margin is always zero.
        self.marks = {k: np.zeros(self.count, dtype=bool) for k in ("note", "noteMargin", "noteBehind", "hudBehind")}
        self.behind = dict(noteBehind=set(), hudBehind=set())
        self.hits, self.passes = defaultdict(list), []
        # Everything a frame's notes can meet, to skip shapes that stay clear of all of them.
        first = np.flatnonzero(np.diff(self.nt, prepend=-1))
        self.fields = []
        for _, notes in self.views:
            field = np.tile([np.inf, np.inf, -np.inf, -np.inf], (self.count+1, 1))
            if len(first):
                field[self.nt[first]-self.start] = np.column_stack([
                    np.minimum.reduceat(notes[:, :2], first), np.maximum.reduceat(notes[:, 2:], first)])
            self.fields.append(field)
        # The same for all eyes together: one rough pass drops most of the scenery.
        ends = np.min(eyes, axis=0), np.max(eyes, axis=0)
        self.middle, self.spread = (ends[0]+ends[1])/2, (ends[1]-ends[0])/2
        self.field, self.panel = (np.concatenate([np.min(v, axis=0)[:, :2], np.max(v, axis=0)[:, 2:]], axis=1)
                                  for v in (self.fields, [hud for hud, _ in self.views]))
        self.cues, cue = np.unique(labels, return_inverse=True)
        order = np.lexsort((self.nt, cue))
        self.follow = np.full(len(cue), -1)
        next_one = (cue[order][1:] == cue[order][:-1]) & (self.nt[order][1:] == self.nt[order][:-1]+1)
        self.follow[order[:-1][next_one]] = order[1:][next_one]
        self.cue = cue

    def note(self, key, own, t, view):
        """Information goes into sets. Anything to look at keeps its shape, time and eye."""
        if not len(t):
            return
        if key in self.marks:
            self.marks[key][t-self.start] = True
            if key in self.behind:
                self.behind[key].update(np.unique(own).tolist())
        else:
            rows = np.unique(np.column_stack([own, t]), axis=0)
            self.hits[key].append((rows[:, 0], rows[:, 1], np.full(len(rows), view)))

    def add(self, own, t, centers, axes, overlay=False):
        """own names the shape of each row. Rows of one shape are together and in time order."""
        fresh = np.ones(len(own), dtype=bool)
        fresh[1:] = ((own[1:] != own[:-1]) | (centers[1:] != centers[:-1]).any(axis=1)
                     | (axes[1:] != axes[:-1]).any(axis=(1, 2)))
        # A shape that stands still is worked out once. pose tells which result each row shows.
        pose, centers, axes = np.cumsum(fresh)-1, centers[fresh], axes[fresh]

        def pick(rows, *by_pose):
            """Keep some rows and only the poses they show."""
            nonlocal own, t, pose
            own, t, pose = own[rows], t[rows], pose[rows]
            used = np.zeros(len(by_pose[0]), dtype=bool)
            used[pose] = True
            pose = (np.cumsum(used)-1)[pose]
            return [v[used] for v in by_pose]

        def steps():
            """Rows followed by the same shape in another pose one frame later."""
            if not self.motion:
                return np.array([], dtype=int)
            return np.flatnonzero((own[1:] == own[:-1]) & (t[1:] == t[:-1]+1) & (pose[1:] != pose[:-1]))

        def crossing(frame, field):
            step = steps()
            at = t[step]-self.start
            return step[overlaps(both(frame[pose[step]], frame[pose[step+1]]), both(field[at], field[at+1]), 0)]

        def near_any(frame):
            """Rows that some eye may see close to a note, on a panel or crossing a cue."""
            keep = (overlaps(frame[pose], self.field[t-self.start], self.pad)
                    | overlaps(frame[:, None, :], self.panel, 0).any(axis=1)[pose])
            x = crossing(frame, self.field)
            keep[x] = keep[x+1] = True
            return keep

        size = np.abs(axes)
        tilted = ((size > 1e-6*np.maximum(size.max(axis=(1, 2), keepdims=True), 1e-9)).sum(axis=1) > 1).any(axis=1)
        half = size.sum(axis=2)
        hi = centers[:, 2]+half[:, 2]
        centers, axes, tilted, half, hi = pick((hi > EYE_GAP*2)[pose], centers, axes, tilted, half, hi)
        lo = centers[:, 2]-half[:, 2]
        near = np.maximum(lo, EYE_GAP)
        solid = centers.copy()
        solid[:, 2], half[:, 2] = (near+hi)/2, (hi-near)/2
        frame = box_angles(solid, half+[*self.spread, 0], self.middle)
        parts = pick(near_any(frame), frame, centers, axes, tilted, solid, half, near, lo, hi)
        frame, centers, axes, tilted = parts[:4]
        if tilted.any():
            # The upright frame of a long diagonal line is mostly empty.
            frame[tilted] = tilted_angles(centers[tilted], axes[tilted], self.middle, self.spread)
            parts = pick(near_any(frame), *parts)
        frame, centers, axes, tilted, solid, half, near, lo, hi = parts
        if not len(t):
            return
        for view, (hud, notes) in enumerate(self.views):
            eye, field = self.eyes[view], self.fields[view]
            obj = box_angles(solid, half, eye)
            if tilted.any():
                obj[tilted] = tilted_angles(centers[tilted], axes[tilted], eye)
            close = np.flatnonzero(overlaps(obj[pose], field[t-self.start], self.pad))
            i, j = pair_indices(t[close], self.nt)
            i = close[i]
            take = overlaps(obj[pose[i]], notes[j], self.pad)
            i, j = i[take], j[take]
            self.note("noteMargin", own[i], t[i], view)
            take = overlaps(obj[pose[i]], notes[j], 0)
            i, j = i[take], j[take]
            self.note("note", own[i], t[i], view)
            p = pose[i]
            masks = note_masks(np.ones(len(i), dtype=bool), lo[p], self.note_far[j], overlay=overlay)
            if not overlay:
                split_contact(masks, "noteOcclusion", "noteBehind", solid[p], half[p], eye, notes[j], self.note_far[j])
            for key in ("noteOcclusion", "noteOverlay"):
                if key in masks:
                    k = np.flatnonzero(masks[key] & tilted[p])
                    far = np.inf if overlay else self.note_far[j[k]]
                    k = k[~reaches(centers[p[k]], axes[p[k]], eye, notes[j[k]], far)]
                    masks[key][k] = False
                    if not overlay and len(k):
                        masks["noteBehind"][k] = reaches(centers[p[k]], axes[p[k]], eye, notes[j[k]], np.inf)
            for key, mask in masks.items():
                self.note(key, own[i[mask]], t[i[mask]], view)
                if key == "noteOcclusion":
                    early = mask & (self.pts[j, 2] > self.profile["jumpStartM"])
                    self.note("preJumpOcclusion", own[i[early]], t[i[early]], view)
            self.panels(own, t, pose, centers, axes, solid, half, near, hi, tilted, obj, hud, view, overlay)
            x = crossing(obj, field)
            if len(x):
                self.sweep(x, own, t, pose, centers, axes, solid, half, lo, tilted, obj, notes, view, overlay)

    def panels(self, own, t, pose, centers, axes, solid, half, lo, hi, tilted, obj, hud, view, overlay):
        eye, back = self.eyes[view], self.depth+.0065
        k = np.flatnonzero(overlaps(obj[:, None, :], hud, 0).any(axis=1))
        if not len(k):
            return
        masks = hud_masks(np.ones(len(k), dtype=bool), lo[k], hi[k], self.depth, overlay=overlay)
        split_contact(masks, "hudPlane", "hudBehind", solid[k], half[k], eye, hud[None], back)
        for key, mask in masks.items():
            if key != "hudBehind":
                turned = np.flatnonzero(mask & tilted[k])
                far = np.inf if overlay else back
                mask[turned] = np.any([reaches(centers[k[turned]], axes[k[turned]], eye,
                                               np.tile(panel, (len(turned), 1)), far) for panel in hud], axis=0)
            hit = np.zeros(len(lo), dtype=bool)
            hit[k[mask]] = True
            self.note(key, own[hit[pose]], t[hit[pose]], view)

    def sweep(self, x, own, t, pose, centers, axes, solid, half, lo, tilted, obj, notes, view, overlay):
        """Edges that cross a cue between rows x and x+1, unless they pass behind it."""
        x = x[(np.abs(obj[pose[x+1]]-obj[pose[x]])[:, [0, 2]] > 1e-8).any(axis=1)]
        i, p = pair_indices(t[x], self.nt)
        x, q = x[i], self.follow[p]
        u, v = pose[x], pose[x+1]
        gap = np.column_stack([lo[u]-self.note_far[p], lo[v]-self.note_far[q]])
        take = (q >= 0) & (overlay | (gap.min(axis=1) <= 0))
        take[take] = overlaps(both(obj[u[take]], obj[v[take]]), both(notes[p[take]], notes[q[take]]), 0)
        x, p, q, u, v, gap = (w[take] for w in (x, p, q, u, v, gap))
        if not len(x):
            return
        for k, hit, start, end in edge_intervals(obj[u], obj[v], notes[p], notes[q]):
            x1, a, b, c, d, g = x[hit], u[hit], v[hit], p[hit], q[hit], gap[hit]
            if not overlay:
                # Judge the depth where the edge is on the note, using only the part in front of its back face.
                f = ((start+end)/2)[:, None]
                def then(m, n):
                    return m+(n-m)*(f if m.ndim == 2 else f[:, 0] if m.ndim == 1 else f[..., None])
                far, note = then(self.note_far[c], self.note_far[d]), then(notes[c], notes[d])
                keep = np.minimum(g[:, 0]+(g[:, 1]-g[:, 0])*start, g[:, 0]+(g[:, 1]-g[:, 0])*end) <= 0
                lean = tilted[a] | tilted[b]
                for group, test, first, second in ((keep & ~lean, front_overlap, solid, half),
                                                   (keep & lean, None, centers, axes)):
                    n = np.flatnonzero(group)
                    if len(n):
                        m, r = then(first[a], first[b])[n], then(second[a], second[b])[n]
                        eye = self.eyes[view]
                        keep[n] = (front_overlap(m, r, eye, note[n], far[n]) if test else
                                   reaches(m, r, eye, note[n], far[n]))
                x1, a, b, c, d, start, end = (w[keep] for w in (x1, a, b, c, d, start, end))
            if len(a):
                early = np.minimum(self.pts[c, 2], self.pts[d, 2]) > self.profile["jumpStartM"]
                self.passes.append((own[x1], self.cue[c], np.full(len(a), k), (t[x1]+start)/self.fps, (t[x1]+end)/self.fps,
                                    np.full(len(a), view), np.abs(obj[b, k]-obj[a, k])*self.fps,
                                    np.full(len(a), overlay), early))

    def frames(self):
        seen = {k: np.unique(np.concatenate([r[1] for r in rows])).size for k, rows in self.hits.items()}
        return seen | {k: int(v.sum()) for k, v in self.marks.items()}

    def findings(self, name):
        """One entry per shape or track, with the first eye that saw each kind of overlap."""
        found = defaultdict(dict)
        for key, rows in self.hits.items():
            own, t, view = fold(rows, 0, 1, 2)
            for a, b in zip(*runs(own)):
                found[name[own[a]]][key] = dict(
                    frames=np.unique(t[a:b]).size, first=round(float(t[a])/self.fps, 5),
                    last=round(float(t[b-1])/self.fps, 5), eye=self.eyes[view[a]])
        return [dict(track=tag, intersections=v) for tag, v in found.items()]

    def edge_passes(self, name):
        """One row per sweep of an edge across a cue. The eyes see it a moment apart."""
        if not self.passes:
            return []
        own, cue, k, start, end, view, speed, over, early = fold(self.passes, 0, 1, 2, 3, 4, 5)
        group = np.cumsum(np.concatenate([[0], (own[1:] != own[:-1]) | (cue[1:] != cue[:-1]) | (k[1:] != k[:-1])]))
        # The latest end so far within each group. Times stay far below the step between groups.
        reached = np.maximum.accumulate(end+group*1e5)-group*1e5
        first = np.flatnonzero(np.concatenate([[True], (group[1:] != group[:-1]) | (start[1:] > reached[:-1]+2/self.fps)]))
        rows = [dict(track=name[own[a]], cue=str(self.cues[cue[a]]), eye=self.eyes[view[a]],
                     edge="left" if k[a] == 0 else "right", start=float(start[a]), end=float(e), peakDegPerSec=float(v),
                     depth="overlay" if over[a] else "possible_obstruction", preJump=bool(z))
                for a, e, v, z in zip(first, np.maximum.reduceat(end, first), np.maximum.reduceat(speed, first),
                                      np.logical_and.reduceat(early, first))]
        return sorted(rows, key=lambda r: (r["preJump"], r["start"], r["track"], r["cue"]))


def before_jump(hits):
    """Does a shape only cover notes that have not started their jump? Distant backdrops usually do."""
    early = hits.get("preJumpOcclusion", {}).get("frames")
    return set(hits) == {"noteOcclusion", "preJumpOcclusion"} and hits["noteOcclusion"]["frames"] == early


def both(a, b):
    """The frame around two frames."""
    return np.concatenate([np.minimum(a[:, :2], b[:, :2]), np.maximum(a[:, 2:], b[:, 2:])], axis=1)


def note_chart(chart):
    """The chart without notes that move on their own, and how many those are."""
    kept = {k: [q for q in chart.get(k, ()) if not set(q.get("customData") or ())-STILL] for k in NOTES}
    left = sum(len(chart.get(k, ())) for k in NOTES)-sum(map(len, kept.values()))
    return dict(chart, **{k: [{a: b for a, b in q.items() if a != "customData"} for q in v]
                          for k, v in kept.items()}), left


def measure(before, after, original, info, name, span, *, proof=None, bundle=None, fps=60,
            near=2.7, far=None, pad=None, cfg=None, prefix="", hud_depth=None, overlays=(), motion=False,
            player_offset=0., jump_distance=None, height_offset=0., camera_clip=None, draft=False):
    same_play(before, after, original, info, name, draft)
    if proof is not None:
        audit(before, after, original, info, name, proof, bundle, draft=draft)
    mode, diff = binding(info, name)
    if before.get("njsEvents") or before.get("rotationEvents") or info.get("_shuffle"):
        raise NotJudged("Changing NJS, lane rotation or shuffle moves the notes in ways this tool does not follow")
    profile = map_jump(info, diff, before, player_offset=player_offset,
                       jump_distance=jump_distance, height_offset=height_offset)
    njs = profile["njs"]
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
    if camera_clip is not None:
        camera_clip = vec(camera_clip, 2)
        clip_masks([], [], camera_clip)
    clock = Clock(info["_beatsPerMinute"], before.get("bpmEvents", ()))
    eyes = [(0,y), (-.032,y-.05), (.032,y-.05), (-.032,y+.05), (.032,y+.05)]
    notes, moving = note_chart(before)
    sight = Sight(notes, clock, profile, span, fps, near, far, pad, cfg, depth, eyes, motion)
    grid = np.arange(sight.start, sight.start+sight.count, dtype=np.int64)
    scene = Scene(after, clock, profile, info["_beatsPerMinute"],
                  diff.get("_noteJumpStartBeatOffset", 0)+player_offset, span, grid/fps)
    if moving:
        scene.miss("Notes with their own motion", "Custom note movement is not followed", "notes")
    require(scene.shapes or scene.missed or before != after, "Both charts show the same thing. Point the second path at the finished chart")

    tags, number, missing, sampled, clipped = [], {}, set(), set(), defaultdict(dict)
    matched_overlays, seen = set(), np.zeros(sight.count, dtype=bool)
    bounds, batch, held = [math.inf, -math.inf], defaultdict(list), [0, 0]

    def send(overlay):
        rows, held[overlay] = batch.pop(overlay, None), 0
        if rows:
            sight.add(*(np.concatenate(c) for c in zip(*rows)), overlay=overlay)

    def visible(shape, times, at=None):
        use, centers, axes = shape.pose(times, at)
        require(np.isfinite(centers).all() and np.isfinite(axes).all(), "Non-finite coordinates")
        shown = np.abs(axes[:, :2]).sum(axis=2).max(axis=1) > .004
        return use[shown], centers[shown], axes[shown]

    index, read_shapes = np.arange(sight.count), 0
    for shape in scene.shapes:
        tag = shape.name
        if not tag.startswith(prefix):
            continue
        try:
            use, centers, axes = visible(shape, scene.t, index)
            if not len(use):
                # Nothing on any frame. A key inside the interval may still flash between two of them.
                keys = np.unique([x for x in shape.instants(span) if span[0] <= x < span[1]])
                if len(keys) and len(visible(shape, keys)[0]):
                    missing.add(tag)
        except (ArithmeticError, IndexError, KeyError, TypeError, ValueError) as err:
            scene.miss("Shapes", str(err) if isinstance(err, Unread) else f"Unexpected data, {plain(err)}", tag)
            continue
        read_shapes += 1
        if not len(use):
            continue
        if tag not in number:
            number[tag] = len(tags)
            tags.append(tag)
        sampled.add(tag)
        seen[use] = True
        reach = np.abs(axes[:, 2]).sum(axis=1)
        lo, hi = centers[:, 2]-reach, centers[:, 2]+reach
        bounds = [min(bounds[0], float(lo.min())), max(bounds[1], float(hi.max()))]
        if camera_clip is not None:
            for kind, mask in clip_masks(lo, hi, camera_clip).items():
                clipped[tag].setdefault(kind, set()).update(grid[use[mask]].tolist())
        on_top = {x for x in overlays if tag.startswith(x)}
        matched_overlays.update(on_top)
        overlay = bool(on_top)
        batch[overlay].append((np.full(len(use), number[tag]), grid[use], centers, axes))
        held[overlay] += len(use)
        if held[overlay] > 40000:
            send(overlay)
    send(False)
    send(True)

    missing -= sampled
    unread = scene.unread(prefix)
    if unread and not sampled and not missing:
        own = after.get("customData") or {}
        bundled = any(r["what"] == "Vivify objects" for r in unread) and not (
            own.get("fakeObstacles") or any("geometry" in e for e in own.get("environment", ())))
        raise NotJudged("No shape in this interval could be read. "
                        + ". ".join(f"{r['what']} ×{r['count']}: {r['why']}" for r in unread)
                        + (". This is not a pass. The whole stage has no shapes or walls, so do not repeat this for other spans. "
                           "One run of stage_backdrop.py on the merged folder checks every difficulty" if bundled else
                           ". This is not a pass. Look at pictures of the stage with its notes and report what was not seen"))
    require(sampled or missing or not prefix, "No shape with this prefix in this interval")
    require(set(overlays)==matched_overlays, "An overlay prefix did not match a visible track")
    clipped = [dict(track=tag, events={kind: dict(frames=len(f), first=round(min(f)/fps, 5), last=round(max(f)/fps, 5))
                                       for kind, f in kinds.items() if f}) for tag, kinds in clipped.items() if any(kinds.values())]
    types = ("note","noteMargin","noteBehind","noteOverlay","noteUnknown","noteOcclusion",
             "preJumpOcclusion","hudBehind","hudFront","hudPlane","hudOverlay")
    totals = dict.fromkeys(types, 0) | sight.frames()
    problems = sight.findings(tags)
    problems.sort(key=lambda r: (before_jump(r["intersections"]),
                                 min(x["first"] for x in r["intersections"].values()), r["track"]))
    result = dict(chart=name, mode=mode, difficulty=diff["_difficulty"],
                judged="part" if unread else "all", unread=unread,
                seconds=span, fps=fps, eyes=eyes, padDegrees=pad, depthsM=[near,far], njs=njs,
                presetHudDegrees=cfg["fallback_hud_deg"], hudDepthM=depth, hudDepthSource="argument" if hud_depth is not None else "preset",
                hudPadding=0, hudBehindTracks=len(sight.behind["hudBehind"]), noteBehindTracks=len(sight.behind["noteBehind"]),
                overlayPrefixes=sorted(matched_overlays),
                prefix=prefix, shapesRead=read_shapes, activeTracks=len(sampled | missing), sampledTracks=len(sampled),
                visibleFrames=int(seen.sum()),
                approachPoints=sight.passing, jump=profile, croppedApproach=far < profile["approachStartM"],
                wallsOutsideModel=len(before.get("obstacles",[])),
                prefabsOutsideModel=sum(m[0] == "Vivify objects" for m in scene.missed), missingSamples=sorted(missing),
                frames=totals, findings=problems,
                needsReview=bool(problems or missing), noteCheck="sampled" if sight.passing else "no approach samples",
                scope="Per-frame union across five viewpoints. Only notes have a margin, including direct overlap. "
                      "note, noteMargin, noteBehind and hudBehind are informational. Check actual depth tests and draw order. "
                      "For normal depth tests, clip scenery at each note or panel back face before flagging obstruction. Ranges can be discontinuous. "
                      "Motion starts before the jump. Modeled depth is not measured visibility. "
                      "noteOcclusion and its preJumpOcclusion subset compare depth, not opacity. "
                      "Uses boxes for incoming notes, bombs and slider endpoints. Spheres and other round shapes count as their boxes, "
                      "light tubes as always lit. Frames skip geometry below "
                      "0.008 m width and height and walls at dissolve <=0.03. "
                      "Everything listed in unread is unverified. "
                      "Excludes moving camera, player cuts, arc bodies, avoidance walls, flip lift, existing effects, "
                      "Vivify contents, lights, bloom and text contrast. Verify both eyes in the intended runtime.")
    result["cameraDepth"] = dict(boundsM=bounds if sampled else None,
                                 clipM=camera_clip, findings=clipped,
                                 checked=bool(camera_clip is not None and sampled))
    result["needsReview"] |= bool(clipped)
    result["scope"] += (" Camera planes apply to sampled stage bounds along the forward axis."
                        " Review shader overrides, omitted objects and runtime camera changes separately.")
    if motion:
        result["edgePasses"] = sight.edge_passes(tags)
        result["needsReview"] |= bool(result["edgePasses"])
        result["scope"] += (" edgePasses interpolates moving left/right bounds between consecutive "
                            "visible samples of the same cue and track. One row joins all five viewpoints. No padding or HUD test. "
                            "Crossings behind a cue are left out. "
                            "Check turns, hidden samples and first/last visibility separately.")
    return result


def brief(result, rows=15):
    """Cut long lists to the first row of each track and count the rest in notShown."""
    out, left = dict(result), {}
    for key in ("findings", "edgePasses", "missingSamples"):
        found = result.get(key, ())
        if len(found) > rows:
            first = {}
            for r in found:
                first.setdefault(r if isinstance(r, str) else r["track"], r)
            out[key] = list(first.values())[:rows]
            left[key] = len(found)-len(out[key])
    return out | dict(notShown=left) if left else out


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
    p.add_argument("--draft-info", action="store_true", help=DRAFT_HELP)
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
    p.add_argument("--all", action="store_true", help="Print every row. By default a long list keeps one row for each of its first 15 tracks and notShown counts the rest.")
    a = p.parse_args()
    try:
        out = check(a.before, a.after, a.span, a.proof, fps=a.fps, pad=a.pad, near=a.near, far=a.far,
                    cfg=read(a.preset), prefix=a.prefix, hud_depth=a.hud_depth, overlays=a.over_hud, motion=a.motion,
                    player_offset=a.player_offset, jump_distance=a.jump_distance, height_offset=a.height_offset,
                    camera_clip=a.camera_clip, draft=a.draft_info)
        shown = out if a.all else brief(out)
        print(json.dumps(shown, ensure_ascii=False, indent=2, allow_nan=False))
        if "notShown" in shown:
            print("stage sight cut long lists. See notShown, and add --all for every row", file=sys.stderr)
        if out["unread"]:
            print("stage sight judged only a part. Not checked:", ". ".join(
                f"{r['what']} ×{r['count']}: {r['why']}" for r in out["unread"]), file=sys.stderr)
        return int(a.strict and out["needsReview"])
    except NotJudged as err:
        print("stage sight not judged:", err, file=sys.stderr)
        return 3
    except (ValueError, IndexError, KeyError, TypeError, AttributeError, OSError, OverflowError) as err:
        print("stage sight failed:", plain(err), file=sys.stderr)
        return 2


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    sys.exit(main())
