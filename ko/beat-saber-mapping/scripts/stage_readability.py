"""Check required lyrics against sightlines and the preceding line, independently of the HUD.

Pass final, transformed world points to sample() in the map-specific projector.
audit() also accepts planned angular bounds alone, with explicit missing coverage.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import numpy as np

from stage_cues import clean, require, vec
from stage_sight import hud_masks, overlaps, panel_bounds


def _points(value, name):
    pts = np.asarray(value, dtype=float)
    require(pts.ndim == 2 and pts.shape[1] == 3 and len(pts) and np.isfinite(pts).all(),
            f"Supply finite Nx3 {name} world points")
    return pts


def depth_sampler(triangles, eye):
    """Project opaque, near-clipped world triangles once per environment pose and eye.

    Return nearest positive scene Z relative to the eye for each (x/z, y/z) ray.
    Double-sided geometry is conservative. Cull non-occluders before calling.
    """
    tris = np.asarray(triangles, dtype=float)
    require(tris.ndim == 3 and tris.shape[1:] == (3, 3) and len(tris) and np.isfinite(tris).all(),
            "Need opaque environment triangles. Use None if unavailable.")
    tris = tris - vec(list(eye))
    tris = tris[np.max(tris[:, :, 2], axis=1) > 0]
    require(np.all(tris[:, :, 2] > 0), "Clip triangles crossing the eye plane before projection")
    items = []
    for tri in tris:
        uv = tri[:, :2]/tri[:, 2:]
        basis = (uv[1:]-uv[0]).T
        if abs(np.linalg.det(basis)) < 1e-12:
            continue
        items.append((uv.min(0), uv.max(0), uv[0], np.linalg.inv(basis).T, 1/tri[:, 2]))

    def depth(rays):
        rays = np.asarray(rays, dtype=float)
        require(rays.ndim == 2 and rays.shape[1] == 2 and np.isfinite(rays).all(), "Invalid screen rays")
        nearest = np.full(len(rays), np.inf)
        x,y = rays.T
        for lo,hi,origin,inverse,inv_z in items:
            sel = np.flatnonzero((x>=lo[0]) & (x<=hi[0]) & (y>=lo[1]) & (y<=hi[1]))
            if not len(sel):
                continue
            uv = (rays[sel]-origin) @ inverse
            weights = np.column_stack((1-uv.sum(1),uv))
            good = np.all(weights >= -1e-9, axis=1)
            take = sel[good]
            nearest[take] = np.minimum(nearest[take], 1/(weights[good] @ inv_z))
        return nearest
    return depth


def sample(t, side, eye, ink, *, backing=None, scene_depth=None, hud=None, overlay=False):
    """One active frame and eye. Supply the glyph faces and optional backing, already transformed.

    scene_depth(rays) must exclude HUD, notes and the caption itself. For a depth
    buffer convert to linear view-space z, not Euclidean distance or hardware depth.
    """
    require(side in ("L","R","C"), "Use L, R or C for the projection")
    eye = np.array(vec(list(eye)))
    ink = _points(ink, "ink")
    pts = ink if backing is None else np.vstack((ink, _points(backing,"backing")))
    rel = pts - eye
    require(np.all(rel[:,2] > 0), "Caption touches or passes the eye plane")
    rays = rel[:,:2]/rel[:,2:]
    deg = np.degrees(np.arctan(rays))
    bounds = np.r_[deg[:len(ink)].min(0), deg[:len(ink)].max(0)]
    row = dict(t=clean(t), eye=side, bounds=bounds.tolist(), inkPoints=len(ink),
               backingPoints=len(pts)-len(ink), inkHidden=None, backingHidden=None)
    if scene_depth is not None:
        z = np.asarray(scene_depth(rays), dtype=float)
        require(z.shape==(len(pts),) and np.all(z>0), "Need one positive scene depth or +inf per ray")
        hidden = z <= rel[:,2]+.001
        row.update(inkHidden=int(hidden[:len(ink)].sum()), backingHidden=int(hidden[len(ink):].sum()))
    if hud is not None:
        # Match the measured panel coordinates for the given eye. No angular HUD margin.
        panels = panel_bounds(hud, eye)
        panel_z = clean(hud["fallback_hud_depth_m"]) - eye[2]
        shape = np.r_[deg.min(0),deg.max(0)]
        touch = overlaps(shape, panels, 0).any()
        flags = hud_masks(touch, rel[:,2].min(), rel[:,2].max(), panel_z, overlay=overlay)
        row["hud"] = [k for k,v in flags.items() if v]
    return row


def _box(rect):
    l,b,r,t = vec(rect,4)
    require(-90 < l <= r < 90 and -90 < b <= t < 90, "Use horizontal/vertical bounds in degrees")
    return np.array([l,b,r,t])


def _caption_pairs(lookup, rows, hz):
    """Compare simultaneous angular extents per eye, including entrance/release."""
    timeline = sorted(lookup.values(), key=lambda c: c["times"][0])
    samples = {}
    flags = {row["id"]: set(row["review"]) for row in rows}
    events = []
    for c in timeline:
        by_eye = {side: {} for side in ("L", "R", "C")}
        for f in c.get("frames", []):
            by_eye[f["eye"]].setdefault(clean(f["t"]), []).append(vec(f["bounds"], 4))
        samples[c["id"]] = by_eye

    def phase(cue, t):
        return "entry" if t < cue["times"][1] else "exit" if t > cue["times"][2] else "reading"

    for i, a in enumerate(timeline):
        for j in range(i+1, len(timeline)):
            b = timeline[j]
            start = b["times"][0]
            end = min(a["times"][3], b["times"][3])
            if start >= a["times"][3]:
                break
            ids = [a["id"], b["id"]]
            hits, missing = [], []
            for side in ("L", "R", "C"):
                left, right = (samples[k][side] for k in ids)
                times = sorted(t for t in left.keys() & right.keys() if start <= t < end)
                if side != "C" and (not times or max(np.diff([start, *times, end])) > 1.51/hz):
                    missing.append(side)
                for t in times:
                    for x in left[t]:
                        for y in right[t]:
                            w = min(x[2], y[2])-max(x[0], y[0])
                            h = min(x[3], y[3])-max(x[1], y[1])
                            if w > 0 and h > 0:
                                area = min((u[2]-u[0])*(u[3]-u[1]) for u in (x, y))
                                hits.append((w*h/area, t, side))
            if not (hits or missing):
                continue
            item = dict(ids=ids, span=[start, end], unsampledEyes=missing)
            if hits:
                ratio, t, eye = max(hits, key=lambda h: (h[0], -h[1]))
                item.update(first=min(x[1] for x in hits), last=max(x[1] for x in hits),
                            peak=t, eye=eye, phases=[phase(a, t), phase(b, t)],
                            fractionOfSmallerBox=round(ratio, 5))
            for k in ids:
                if missing:
                    flags[k].add("caption_unsampled")
                if hits:
                    flags[k].add("caption_overlap")
            events.append(item)
    for row in rows:
        row["review"] = sorted(flags[row["id"]])
    return events


def audit(cues, *, window=(-16,-8,16,18), view=None, max_shift=20., short_gap=1.5, speed=1., hz=60):
    """Use 'side' for peripheral captions. Only central reading needs a gaze switch.

    Angles use the fixed note-reading direction. The optional visible view is
    the measured common crop, not a copy of the central attention window.
    """
    window = _box(window)
    view = _box(view) if view is not None else None
    require(clean(speed)>0 and clean(max_shift)>0 and clean(short_gap)>=0 and clean(hz)>0,
            "Invalid playback speed, sampling rate or switch thresholds")
    require(isinstance(cues, list) and cues, "Supply at least one caption")
    lookup = {}
    for c in cues:
        key = c["id"]
        require(c.get("placement","center") in ("center","side"), "Expected center or side placement")
        require(isinstance(key,(str,int)) and not isinstance(key,bool) and key not in lookup,
                "Use a unique string or integer id")
        start,on,off,end = vec(c["times"],4)
        require(0<=start<=on<off<=end, "Expected entry, readable start/end, exit")
        lookup[key] = dict(c, times=[start,on,off,end])
    rows = []
    prior = None
    for c in sorted(lookup.values(), key=lambda c:c["times"][1]):
        start,on,off,end = c["times"]
        placement = c.get("placement", "center")
        duplicate = c.get("echoOf")
        if duplicate is not None:
            other = lookup.get(duplicate)
            require(other and "echoOf" not in other and other.get("textKey")
                    and other["textKey"] == c.get("textKey") and other["times"][1] <= on
                    and other["times"][2] >= off, "An echo needs a simultaneous, matching primary caption")
        frames = c.get("frames", [])
        points, issues, behind, hud_samples = [], set(), 0, 0
        covered = {"L":[], "R":[]}
        hidden = {}
        for f in frames:
            t,side = clean(f["t"]),f["eye"]
            require(start-1e-6<=t<=end+1e-6 and side in ("L","R","C"), "Frame outside cue or unknown eye")
            bounds = _box(f["bounds"])
            if on<=t<=off:
                points.append(bounds)
            if f.get("inkHidden") is None or f.get("backingHidden") is None:
                issues.add("environment_unverified")
            else:
                if side in covered:
                    covered[side].append(t)
                for field in ("inkHidden","backingHidden"):
                    require(isinstance(f[field], int) and not isinstance(f[field], bool) and f[field]>=0,
                            "Invalid hidden-point count")
                    if f[field]>0:
                        phase = "entry" if t<on else "exit" if t>off else "reading"
                        kind = field+"_"+phase
                        issues.add(kind)
                        hidden[kind] = min(t,hidden.get(kind,t))
            hud_samples += int("hud" in f)
            for key in f.get("hud",[]):
                require(key in ("hudBehind","hudFront","hudPlane","hudOverlay","hudUnknown"),
                        "Classify HUD contacts by depth and actual draw order")
                if key=="hudBehind":
                    behind += 1
                else:
                    issues.add(key)
        if not frames:
            issues.add("environment_unverified")
        for side, times in covered.items():
            # Short readable holds or transitions may fit entirely between two samples.
            if (not times or max(np.diff(sorted([start,*times,end])))>1.51/hz
                    or not any(on<=t<=off for t in times)
                    or (start<on and min(times)>=on) or (off<end and max(times)<=off)):
                issues.add("incomplete_"+side)
        if not points:
            require("bounds" in c, "Supply planned bounds or samples during the readable interval")
            points = [_box(c["bounds"])]
            issues.add("reading_unsampled")
        points = np.array(points)
        box = np.r_[points[:,:2].min(0),points[:,2:].max(0)]
        centers = (points[:,:2]+points[:,2:])*.5
        center = np.median(centers,axis=0)
        row = dict(id=c["id"], placement=placement, stableSeconds=round((off-on)/speed,4),
                   bounds=box.round(3).tolist(),
                   hudBehindSamples=behind, hudSamples=hud_samples, frameCount=len(frames), firstHidden=hidden)
        if duplicate is None:
            if view is not None and ((box[:2]<view[:2]).any() or (box[2:]>view[2:]).any()):
                issues.add("outside_visible_view")
            central = placement=="center"
            if central and ((box[:2]<window[:2]).any() or (box[2:]>window[2:]).any()):
                issues.add("outside_reading_window")
            if prior is not None:
                key,last,prev,prev_central = prior
                shift = float(np.linalg.norm(center-prev))
                gap = max(0.,on-last)/speed
                row.update(previous=key, centerSeparationDeg=round(shift,3), gapSeconds=round(gap,4))
                if central and prev_central and gap <= short_gap and shift > max_shift:
                    issues.add("rapid_retarget")
            prior = c["id"],off,center,central
        row["review"] = sorted(issues)
        rows.append(row)
    pairs = _caption_pairs(lookup, rows, hz)
    return dict(captionPairs=pairs, windowDeg=window.tolist(), viewDeg=None if view is None else view.tolist(),
                speed=speed, hz=hz, cues=rows,
                needsReview=any(row["review"] for row in rows),
                scope="Projected samples only. Caption box overlap needs an ink and order check. Side-to-side separation does not imply a gaze switch. "
                      "No measured crop when viewDeg is null. Verify contrast, glow and headset reading.")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path, help="JSON with cues and optional audit parameters")
    p.add_argument("--strict", action="store_true", help="Return 1 for risks or missing coverage")
    args = p.parse_args(argv)
    try:
        report = audit(**json.loads(args.input.read_bytes()))
        print(json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2))
        return int(args.strict and report["needsReview"])
    except (OSError, TypeError, IndexError, KeyError, ValueError, AttributeError, OverflowError) as exc:
        print("stage readability failed:",exc,file=sys.stderr)
        return 2


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    sys.exit(main())
