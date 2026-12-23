"""Offline lyric motion planning and read-only comparison of supported v3 track paths.
See references/lyric-transitions.md. No audio recognition or game file writer.
"""
import argparse
import json
import math
from pathlib import Path
import sys
from zipfile import BadZipFile, ZipFile

from stage_cues import clean, require, vec, Clock, lerp


_SAMPLES = (.21, .28, .36, .45, .54, .62, .70, .78)
_KNOTS = (0, .26, .54, .77, 1)


def audit_accents(lines, rendered):
    """Compare planned word spans with effects independently read back by the renderer.

    No text is required. Empty plans are intentional. Does not infer meaning,
    listen to vocals, or discover which glyphs a custom renderer decorated.
    """
    sizes, planned, seen = {}, {}, set()
    issues = []

    def target(tag, entry):
        a, b = vec(entry["span"], 2)
        require(type(a) is int and type(b) is int and 0 <= a < b <= sizes[tag],
                f"{tag}: invalid text span")
        return tag, a, b

    for line in lines:
        tag, size = line["id"], line["length"]
        require(isinstance(tag, str) and tag.strip() and tag not in sizes,
                "Use a unique ID for every occurrence")
        require(type(size) is int and size > 0, f"{tag}: invalid text length")
        sizes[tag] = size
        for mark in line.get("accents", []):
            k = target(tag, mark)
            require(k not in planned, f"{tag}: duplicate accent")
            a, b = vec(mark["window"], 2)
            require(0 <= a < b, f"{tag}: invalid source window")
            require(all(isinstance(mark.get(key), str) and mark[key].strip()
                        for key in ("role", "evidence")), f"{tag}: explain both meaning and timing")
            planned[k] = (a, b)
    require(sizes, "Include all displayed lines, including those without accents")
    for effect in rendered:
        tag = effect["id"]
        require(tag in sizes, f"{tag}: unknown occurrence")
        k = target(tag, effect)
        t = clean(effect["peak"])
        seen.add(k)
        if k not in planned:
            issues.append(["unplanned", *k, t])
        elif not planned[k][0] <= t <= planned[k][1]:
            issues.append(["off_cue", *k, t])
    issues.extend(["missing", *k] for k in planned if k not in seen)
    return {"lines": len(sizes), "planned": len(planned), "observed": len(seen), "issues": issues}


def plan(headings, parts=1):
    """Give (origin, destination) bearings in degrees for each vocal, or None per free bearing.
    Route variation alone is not an effect. Choose the hand-off first (stage_transitions).
    Each pair returned holds entrance and reversed exit routes, with three XY guides per part.
    """
    import numpy as np
    require(type(parts) is int and parts > 0, "Specify the number of independently moving parts")
    headings = list(headings)
    require(headings, "Missing vocal cues")
    # Spread the guides over arcs, hooks, converging strokes and short rebounds.
    k = np.arange(max(1536, 32*len(headings)))[:, None]
    phase = np.linspace(-1, 1, parts) if parts > 1 else np.array([0.])
    spread = np.array([0, 36, -42, 87, -90, 16, -18])[k.astype(int) % 7]
    bearing = 360*((k*.61803398875) % 1)
    a = np.radians(bearing + spread*phase)
    sweep = np.radians((k*137.17 % 244)-122 + 42*phase*np.sin(k*.73))
    def polar(angle, radius):
        return np.stack([np.cos(angle)*radius, np.sin(angle)*radius], axis=2)
    start = polar(a, .25+.32*((k*.41421356) % 1))
    bend = polar(a+sweep, .08+.33*((k*.73205081) % 1))
    finish = .26*bend+polar(a+2*np.pi*((k*.23606798) % 1), .185*np.cos(1.082*k))
    pool = np.stack([start, bend, finish], axis=2)
    # Score the same visible times as the audit; avoid counting endpoints at scale zero.
    weights = np.array([np.interp(_SAMPLES, _KNOTS, row)
                        for row in ((1,1,0,0,0), (0,0,1,0,0), (0,0,0,1,0))])
    flat = np.einsum("npkd,kt->ntpd", pool, weights).reshape(len(pool), -1)
    closest = np.ones(len(pool))
    adjacent = np.ones(len(pool))
    result = []
    for pair in headings:
        require(len(pair) == 2, "Each vocal needs an entrance and exit direction")
        item = []
        for hint in pair:
            # Preserve separation first; prefer a different shape from the previous cut.
            score = closest + .036*np.minimum(adjacent, .48)
            if hint is not None:
                diff = np.abs((bearing[:, 0]-clean(hint)+180) % 360-180)
                score = np.where(diff <= 42, score-.00013*diff, -np.inf)
            j = int(np.argmax(score))
            require(math.isfinite(score[j]) and closest[j] > 0,
                    "Directions exhausted. Expand directions or design a new assembly.")
            item.append(pool[j].round(6).tolist())
            delta = flat-flat[j]
            adjacent = np.sqrt(np.einsum("ij,ij->i", delta, delta)/(parts*len(_SAMPLES)))
            closest = np.minimum(closest, adjacent)
            closest[j] = -np.inf
        result.append(item)
    return result


def path(times, anchor, span, motion, part=0):
    """Timed metre coordinates for a part, with a fixed reading pose. Times in seconds."""
    a, on, release, b = vec(times, 4)
    x, y, z = vec(anchor)
    require(0 <= a < on < release < b and z > 0 and clean(span) > 0, "Bad motion window or extent")
    require(len(motion) == 2 and 0 <= part < len(motion[0]) == len(motion[1]), "Missing motion part")
    def edge(t, at, route):
        outer, corner, finish = (vec(p, 2) for p in route[part])
        keys = zip(_KNOTS, (outer, outer, corner, finish, (0, 0)))
        return [(t+(at-t)*u if u != 1 else at, x+span*dx, y+span*dy, z)
                for u, (dx, dy) in keys]
    return edge(a, on, motion[0]) + edge(b, release, motion[1])[::-1]


_EASE = {
    "easeLinear": lambda t: t, "easeInSine": lambda t: 1-math.cos(t*math.pi/2),
    "easeOutSine": lambda t: math.sin(t*math.pi/2), "easeInOutSine": lambda t: (1-math.cos(t*math.pi))*.5,
    "easeInQuad": lambda t: t*t, "easeOutQuad": lambda t: t*(2-t),
    "easeInCubic": lambda t: t**3, "easeOutCubic": lambda t: 1-(1-t)**3,
    "easeInOutCubic": lambda t: 4*t**3 if t < .5 else 1-4*(1-t)**3,
}


def _curve(keys):
    require(isinstance(keys, list) and keys and isinstance(keys[0], list), "Expected animated vector keys")
    rows = []
    for p in keys:
        require(len(p) in (4, 5) and (len(p) == 4 or p[4] in _EASE), "Unknown curve or easing")
        t = clean(p[3])
        require(0 <= t <= 1 and (not rows or t > rows[-1][0]), "Unordered curve")
        rows.append((t, vec(p[:3]), _EASE[p[4] if len(p) == 5 else "easeLinear"]))
    def at(u):
        t, a, _ = rows[0]
        if u <= t:
            return a
        for stop, b, ease in rows[1:]:
            if u <= stop:
                return lerp(a, b, ease((u-t)/(stop-t)))
            t, a = stop, b
        return a
    return at


def _anchors(chart, clock):
    data = chart["customData"]
    direct = {g["track"] for g in data.get("environment", []) if "geometry" in g
              and g.get("active", True) and isinstance(g.get("track"), str)}
    bindings, children, tracks = {}, set(), {}
    for e in data["customEvents"]:
        d = e["d"]
        if e["t"] == "AssignTrackParent":
            bindings[d["parentTrack"]] = (e["b"], d["childrenTracks"])
            children.update(d["childrenTracks"])
        if e["t"] == "AnimateTrack" and any(f in d for f in ("position", "localPosition", "scale")):
            for tag in d["track"] if isinstance(d["track"], list) else [d["track"]]:
                tracks.setdefault(tag, []).append((e["b"], d))
    def get(tag, a, b):
        bound, tags = bindings.get(tag, (0, []))
        require(tag not in children and (tag in direct or (bound <= a and direct.intersection(tags))),
                f"{tag}: need direct geometry or a root with attached geometry")
        overlap = [(t, d) for t, d in tracks.get(tag, []) if t < b-1e-5 and
                   (clock.reach(t, d.get("duration", 0)) > a+1e-5 or t > a+1e-5)]
        require(len(overlap) == 1, f"{tag}: missing or overlapping animations at {a}")
        t, d = overlap[0]
        require(abs(t-a) <= 1e-5 and abs(clock.reach(t, d["duration"])-b) <= 1e-5 and isinstance(d["track"], str)
                and "position" in d and "scale" in d and not {"localPosition","easing","repeat"} & d.keys(),
                f"{tag}: expected a single absolute position and scale event spanning the cue")
        xyz, size = _curve(d["position"]), _curve(d["scale"])
        def at(beat, eye):
            u = clock.length(t, beat)/d["duration"]
            x, y, z = xyz(u)
            require(z > 0 and min(size(u)) > 0, f"{tag}: hidden anchor at beat {beat}")
            return x/z, (y-eye)/z
        return at
    return get


def audit(chart, cues, bpm=None, eye=1.5, tolerance=.06):
    """One repeated phrase and one panel at a time. Angles use x/z, (y-eye)/z.
    Flag near matches even across rounding bins. Never infer visual quality from counts.
    """
    import numpy as np
    require(str(chart.get("version", "")).startswith("3.") and cues, "Expected v3 and nonempty cues")
    require(clean(tolerance) >= 0, "Bad comparison tolerance")
    changes = chart.get("bpmEvents", [])
    require(bpm is not None or not changes, "Supply base BPM to sample across tempo changes")
    clock = Clock(bpm if bpm is not None else 60, changes)
    eye = clean(eye)
    get = _anchors(chart, clock)
    us = _SAMPLES
    paths, starts = [], []
    for row in cues:
        a, on, release, b = vec(row["beats"], 4)
        tags, width = row["tracks"], clean(row["width"])
        require(isinstance(tags, list) and tags and all(isinstance(t, str) and t for t in tags)
                and len(set(tags)) == len(tags) == len(cues[0]["tracks"]),
                "Keep a consistent set of distinct, ordered letter anchors")
        require(0 <= a < on < release < b and width > 0 and (not starts or starts[-1] < on),
                "Expect increasing vocal times, a stable hold and a positive projected width")
        starts.append(on)
        parts = [get(k, a, b) for k in tags]
        base = np.array([at(release, eye) for at in parts])
        # Sample the reverse of the exit, so both phases point towards the lyric.
        for outside, inside in [(a, on), (b, release)]:
            lo, hi = clock.second(outside), clock.second(inside)
            beats = [clock.beat(lo+(hi-lo)*u) for u in us]
            points = np.array([[at(t, eye) for at in parts] for t in beats])
            paths.append((points-base)/width)
    x = np.array(paths).reshape(len(paths), -1)
    require(np.isfinite(x).all(), "Non-finite projection")
    def label(i):
        return {"beat": starts[i//2], "phase": "exit" if i%2 else "entry"}
    def clusters(rows):
        return len(np.unique(np.round(rows/.1), axis=0))
    report = {"cues": len(cues), "entryBins": clusters(x[::2]), "exitBins": clusters(x[1::2]),
              "combinedBins": clusters(x), "tolerance": tolerance, "samples": len(us),
              "near": [], "stationary": []}
    for i, path_row in enumerate(x):
        if np.max(np.abs(path_row)) < .01:
            report["stationary"].append(label(i))
        if i == 0:
            continue
        distances = np.linalg.norm(x[:i]-path_row, axis=1)/math.sqrt(x.shape[1]/2)
        # Preserve the closest same-phase and reversed matches separately.
        for parity in (0, 1):
            ds = distances[parity::2]
            if ds.size and ds.min() <= tolerance:
                j = int(ds.argmin())*2+parity
                report["near"].append({"first": label(j), "second": label(i),
                                       "distance": round(float(ds.min()), 6)})
    return report


def main():
    p = argparse.ArgumentParser(description="Compare repeated lyric paths in one v3 DAT or ZIP member")
    p.add_argument("chart", type=Path)
    p.add_argument("cues", type=Path, help="JSON array, one lyric and panel, in singing order")
    p.add_argument("--member", help="Exact DAT filename inside the ZIP")
    p.add_argument("--bpm", type=float)
    p.add_argument("--eye", type=float, default=1.5)
    p.add_argument("--tolerance", type=float, default=.06)
    args = p.parse_args()
    try:
        if args.member:
            with ZipFile(args.chart) as z:
                data = z.read(args.member)
        else:
            data = args.chart.read_bytes()
        report = audit(json.loads(data), json.loads(args.cues.read_bytes()), args.bpm, args.eye, args.tolerance)
    except (BadZipFile, KeyError, TypeError, ValueError, OSError, IndexError) as err:
        p.error(str(err))
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    main()
