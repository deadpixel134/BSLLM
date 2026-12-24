"""Find v3 cuts whose centre or direction is briefly covered by an earlier block or bomb."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from zipfile import BadZipFile

import numpy as np
from flow_review import decode
from stage_cues import Clock, clean, require
from stage_motion import map_jump
from stage_sight import STILL, approach, pair_indices, box_angles
from stage_variants import package, bindings

HALF = .235


def traces(chart, clock, jump, fps):
    """Only colour and bomb blocks have bodies here. Ignore duplicated slider endpoints."""
    notes = chart.get("colorNotes", [])
    require(notes and str(chart.get("version", "")).startswith("3."), "Use a v3 chart with colour notes")
    hits = np.array([clock.second(n["b"]) for n in notes])
    require(np.all(hits >= 0), "Resolve pre-roll manually")
    blocks = {key: chart.get(key, []) for key in ("colorNotes", "bombNotes")}
    ticks, xyz, _, labels = approach(blocks, clock, jump["njs"], (0, hits.max()+1/fps), fps,
                                     jump["hitM"], jump["jumpStartM"], identify=True, profile=jump)
    ids = np.array([int(s[11:-1]) if s.startswith("colorNotes") else -1 for s in labels], dtype=int)
    # Two points on the front face. A dot has only a centre.
    angles = [decode(x).heading() for x in notes]
    unit = np.radians([a if a is not None else 0 for a in angles])
    tips = np.column_stack((np.cos(unit), np.sin(unit)))*(.65*HALF)
    tips[[x is None for x in angles]] = 0
    return hits, ticks, xyz, labels, ids, tips


def occlusions(ticks, xyz, ids, tips, views):
    """Keep the sample, blocker, viewpoint and part together. Never sum coverage across eyes."""
    near, far = pair_indices(ticks, ticks)
    keep = (ids[far] >= 0) & (xyz[near, 2] < xyz[far, 2]-1e-6)
    near, far = near[keep], far[keep]
    source = np.full(len(ticks), -1, dtype=int)
    view = np.zeros(len(ticks), dtype=int)
    part = np.zeros(len(ticks), dtype=int)
    # Preserve a centre hit in preference to a tip-only hit.
    for which in (1, 0):
        for v, eye in enumerate(views):
            if not len(far):
                break
            xy = xyz[far, :2] - eye
            if which:
                xy += tips[ids[far]]
            target = np.degrees(np.arctan(xy/(xyz[far, 2:]-HALF)))
            box = box_angles(xyz, HALF, eye)[near]
            covered = ((target >= box[:, :2]) & (target <= box[:, 2:])).all(axis=1)
            i = far[covered]
            source[i], view[i], part[i] = near[covered], v, which
    return source, view, part


def measure(info, entry, chart, *, eye=1.5, fps=90, take=3):
    require(type(fps) is int and 1 <= fps <= 240 and type(take) is int and take > 0, "Check FPS and take")
    y = clean(eye)
    views = [(0, y), (-.032, y-.05), (.032, y-.05), (-.032, y+.05), (.032, y+.05)]
    jump = map_jump(info, entry, chart)
    clock = Clock(info["_beatsPerMinute"], chart.get("bpmEvents", []))
    hits, t, xyz, labels, ids, tips = traces(chart, clock, jump, fps)
    source, view, part = occlusions(t, xyz, ids, tips, views)
    spans = [[] for _ in hits]
    for i in np.flatnonzero(ids >= 0):
        spans[ids[i]].append(i)
    review, missing = [], []
    for n, series in enumerate(spans):
        if not series:
            missing.append(n)
            continue
        covered = np.flatnonzero(source[series] >= 0)
        if not len(covered):
            continue
        last = series[covered[-1]]
        start = covered[-1]+1
        free = float(t[series[start]]/fps) if start < len(series) else None
        edges = np.r_[-1, covered, len(series)]
        def interval(gap):
            start, stop = edges[gap]+1, edges[gap+1]
            return [float(t[series[q]]/fps) for q in (start, stop-1)] if start < stop else []
        gaps = np.diff(edges)-1
        window = interval(np.argmax(gaps))
        earlier = interval(np.argmax(gaps[:-1]))
        longest = int(max(gaps))
        centre = int((part[np.array(series)[covered]] == 0).sum())
        review.append(dict(note=n, beat=chart["colorNotes"][n]["b"], hit=float(hits[n]),
                           lastCover=float(t[last]/fps), blockedBy=str(labels[source[last]]),
                           where=("centre", "tip")[part[last]], eye=views[view[last]],
                           clearFrom=free, finalMs=round(1000*(float(hits[n])-free), 2) if free is not None else 0,
                           centreCovers=centre, tipOnly=len(covered)-centre,
                           earlierClearWindow=earlier, longestClearWindow=window,
                           longestClearSamples=longest, clearSamples=len(series)-len(covered),
                           samples=len(series)))
    selected = []
    for field in ("finalMs", "longestClearSamples"):
        for row in sorted(review, key=lambda v: (v[field], v["hit"]))[:take]:
            if row not in selected:
                selected.append(row)
    return dict(views=views, fps=fps, jump=jump, notes=len(hits), unsampled=missing,
                coveredNotes=len(review), inspect=selected)


def overtaken(info, entry, chart, *, eye=1.6, fps=60, late=.35):
    """Notes that an earlier note of another row still covers less than late seconds before their own hit, from the front.

    One hand beating the same cell is left out, its first two arrows tell the rest. Second value: moving notes, not judged.
    """
    plain = [dict(dict.fromkeys("bxycda", 0), **{k: v for k, v in raw.items() if k != "customData"}) for raw in chart["colorNotes"]
             if set(raw.get("customData", {})) <= STILL and decode(raw).on_grid()]
    if not plain:
        return [], len(chart["colorNotes"])
    jump, clock = map_jump(info, entry, chart), Clock(info["_beatsPerMinute"], chart.get("bpmEvents", []))
    hits, ticks, xyz, _, ids, tips = traces(dict(chart, colorNotes=plain, bombNotes=[]), clock, jump, fps)
    left = hits[ids]-ticks/fps
    near = (left >= 0) & (left < late)
    ticks, xyz, ids, left = (v[near] for v in (ticks, xyz, ids, left))
    layer = np.array([n["y"] for n in plain])
    front, back = pair_indices(ticks, ticks)
    pick = (xyz[front, 2] < xyz[back, 2]-1e-6) & (layer[ids[front]] != layer[ids[back]])
    front, back = front[pick], back[pick]
    box, covered = box_angles(xyz, HALF, (0, eye))[front], np.zeros(len(back), dtype=bool)
    for reach in (0, 1):   # The centre, then the tip of the arrow.
        seen = np.degrees(np.arctan((xyz[back, :2]+reach*tips[ids[back]]-(0, eye))/(xyz[back, 2:]-HALF)))
        covered |= ((seen >= box[:, :2]) & (seen <= box[:, 2:])).all(axis=1)
    last = {}
    for f, b in sorted(zip(front[covered], back[covered]), key=lambda pair: left[pair[1]]):
        last.setdefault(int(ids[b]), (int(ids[f]), float(left[b])))
    return [dict(note=plain[n], by=plain[m], left=round(s, 2))
            for n, (m, s) in sorted(last.items(), key=lambda item: hits[item[0]])], len(chart["colorNotes"])-len(plain)


def inspect(path, **settings):
    with package(path) as (info, load):
        charts = {}
        for name, (_, entry) in bindings(info).items():
            blob = load(name)
            charts[name] = dict(sha256=hashlib.sha256(blob).hexdigest(),
                                **measure(info, entry, json.loads(blob), **settings))
    return dict(charts=charts, scope="Shortest sampled clear intervals among cuts with overlap in any view. "
                "Conservative boxes during the jump, no floor, walls, actual rotations, arc bodies, "
                "saber, headset or reaction-time verdict.")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("map", type=Path, help="Local v2 Info.dat, map folder or ZIP")
    p.add_argument("--fps", type=int, default=90)
    p.add_argument("--eye", type=float, default=1.5, help="Height of central view in m")
    p.add_argument("--take", type=int, default=3, help="Shortest clear intervals per measure and chart")
    args = p.parse_args()
    try:
        print(json.dumps(inspect(args.map, eye=args.eye, fps=args.fps, take=args.take), indent=2))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError, BadZipFile) as err:
        p.error(f"{args.map}: {err}")
