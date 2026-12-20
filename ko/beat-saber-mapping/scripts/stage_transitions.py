"""Review the hand-off between two lyrics, separately from path variety.
Input is authored metadata plus sampled, *rendered* geometry, never a classifier.
See references/lyric-transitions.md for the sampling contract and its limits.
"""
from collections import Counter


def probe(frames, threshold=.08):
    """Look for change within the word after removing common movement, rotation and scale."""
    import numpy as np
    if not frames or len(frames) < 3 or not 0 < threshold < 1:
        raise ValueError("Supply at least three views across a transition")
    size = len(frames[0])
    shapes = []
    for frame in frames:
        if len(frame) != size:
            raise ValueError("Keep stable landmarks; use None for hidden ones")
        ids = [i for i, p in enumerate(frame) if p is not None]
        if not ids:
            continue
        xy = np.asarray([frame[i] for i in ids], dtype=float)
        if xy.shape != (len(ids), 2) or not np.isfinite(xy).all():
            raise ValueError("Expected projected XY pairs")
        if len(ids) < 3:
            continue
        xy -= xy.mean(axis=0)
        radius = np.linalg.norm(xy)
        if radius <= 1e-9:
            continue
        shapes.append((tuple(ids), xy / radius))
    if len(shapes) < 2:
        return dict(result="unresolved", views=len(shapes))
    base_ids, base = max(shapes, key=lambda p: len(p[0]))
    visible_change = deviation = 0.
    for ids, shape in shapes:
        # A palette/track swap and two complete words trading places do not
        # count as assembly. Use coverage and compare corresponding pieces.
        visible_change = max(visible_change, 1 - len(ids) / len(base_ids))
        if ids == base_ids:
            u, _, vt = np.linalg.svd(shape.T @ base)
            deviation = max(deviation, float(np.linalg.norm(shape @ u @ vt - base)))
    return dict(result="rigid" if max(visible_change, deviation) < threshold else "inspect",
                views=len(shapes), coverageChange=round(visible_change, 4), shapeChange=round(deviation, 4))


def intact_parts(frames, parts, threshold=.065):
    """Did the individual glyphs keep their layout while their centres diverged?
    A flat card in perspective may be intact too. Review the carrier and the hand-off.
    """
    import numpy as np
    if not frames or len(parts) != len(frames[0]) or any(len(f) != len(parts) for f in frames):
        raise ValueError("Use a consistent group id per landmark")
    checked = 0
    for name in dict.fromkeys(parts):
        ids = [i for i, tag in enumerate(parts) if tag == name]
        sequences = [[frame[i] for i in ids] for frame in frames]
        shown = [s for s in sequences if any(p is not None for p in s)]
        if not shown:
            continue
        if len(ids) < 4 or len(shown) < 2:
            return None
        # Ignore permanently hidden landmarks, not a stroke disappearing while its neighbours stay.
        exposed = [i for i in range(len(ids)) if any(s[i] is not None for s in shown)]
        if len(exposed) < 4:
            return None
        if any(s[i] is None for s in shown for i in exposed):
            return False
        views = np.array([[s[i] for i in exposed] for s in shown], dtype=float)
        if views.shape[2:] != (2,) or not np.isfinite(views).all():
            raise ValueError("Expected finite projected XY pairs")
        views -= views.mean(axis=1, keepdims=True)
        norms = np.linalg.norm(views, axis=(1, 2))
        views = views[norms > 1e-8]
        if len(views) < 2:
            return None
        views /= np.linalg.norm(views, axis=(1, 2))[:, None, None]
        values = np.linalg.svd(views, compute_uv=False)
        best = int(values[:, 1].argmax())
        if values[best, 1] < .02:
            return None
        # Take out each component's translation, stretching, tilt and planar rotation.
        ref = views[best]
        predicted = (ref @ np.linalg.pinv(ref)) @ views
        if np.linalg.norm(views-predicted, axis=(1, 2)).max() > threshold:
            return False
        checked += 1
    return True if checked else None


def review(rows):
    """One record per hand-off, including separate first entrance and final exit per phrase.
    Use a shared method name for all route, speed and palette variants of a mechanism.
    """
    intact, untested = [], []
    previous = None
    methods, incoming, outgoing = Counter(), {}, {}
    repeats, paths, rigid, unknown, missing = [], [], [], [], []
    for index, row in enumerate(rows):
        a, b, mode = row['from'], row['to'], row['method']
        if (a is None and b is None) or a == b or not isinstance(mode, str) or not mode.strip():
            raise ValueError("Identify the incoming or outgoing utterance and the mechanism")
        if a is not None:
            if a in outgoing:
                raise ValueError("Duplicate exit")
            outgoing[a] = mode
        if b is not None:
            if b in incoming:
                raise ValueError("Duplicate entrance")
            incoming[b] = mode
        if previous == mode:
            repeats.append(index)
        previous = mode
        methods[mode] += 1
        if mode == "move":
            paths.append(index)
        if mode in ("move", "hold") and not str(row.get("reason") or "").strip():
            missing.append(index)
        result = probe(row['frames'])['result'] if row.get('frames') else 'unresolved'
        if row.get("parts") is not None and row.get("frames"):
            test = intact_parts(row["frames"], row["parts"])
            if test is True:
                intact.append(index)
            elif test is None:
                untested.append(index)
        if result == "unresolved":
            unknown.append(index)
        elif result == "rigid":
            rigid.append(index)
    if not incoming or set(incoming) != set(outgoing):
        raise ValueError("Each sung occurrence must arrive and leave once")
    pairs = Counter((m, outgoing[k]) for k, m in incoming.items())
    def reused(phases):
        groups = {}
        for occurrence, method in phases.items():
            groups.setdefault(method, []).append(occurrence)
        return {m: keys for m, keys in groups.items() if len(keys) > 1}
    return dict(cues=len(incoming), transitions=sum(methods.values()), methods=dict(methods),
                entryMethods=len(set(incoming.values())), exitMethods=len(set(outgoing.values())),
                repeatedEntries=reused(incoming), repeatedExits=reused(outgoing),
                combinations=len(pairs), consecutive=repeats, move=paths, missingReasons=missing,
                rigid=rigid, unresolved=unknown, intactParts=intact, unresolvedParts=untested)
