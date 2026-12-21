"""Screen the packaged movements, not the requested ratings. Findings prompt an audible review."""
from collections import defaultdict
from itertools import combinations

if __package__:
    from . import chart_checks as charts
    from .request_scope import parse
else:
    import chart_checks as charts
    from request_scope import parse


def notes(data, name):
    for beat, hand, detail in charts.playable_notes(data, name):
        x = detail.get("_lineIndex", detail.get("x", 0))
        y = detail.get("_lineLayer", detail.get("y", 0))
        cut = detail.get("_cutDirection", detail.get("d", 0))
        yield beat, hand, x, y, cut


def guides(data, grid):
    if not str(data.get("version", "")).startswith("3."):
        return {"count": len(data.get("arcs", data.get("_sliders", []))), "anchors": "manual"}
    actual = set(grid)
    broken = []
    arcs = data.get("sliders", [])
    for i, s in enumerate(arcs):
        b, end = s.get("b", 0), s.get("tb", 0)
        start = (b, s.get("c", 0), s.get("x", 0), s.get("y", 0), s.get("d", 0))
        tail = (end, s.get("c", 0), s.get("tx", 0), s.get("ty", 0), s.get("tc", 0))
        if end <= b or start not in actual or tail not in actual:
            broken.append(i)
    return {"count": len(arcs), "matched": len(arcs)-len(broken), "inspect": broken[:6]}


def movements(data, info, timing, name):
    grid = sorted(notes(data, name))
    beats = [n[0] for n in grid]
    result = dict(guides=guides(data, grid), first=beats[0] if grid else None,
                  last=beats[-1] if grid else None)
    if not beats:
        return result, set(), grid
    try:
        times = charts.beat_times(beats, data, info, timing)
    except (KeyError, TypeError, ValueError, IndexError):
        result["clock"] = "Check unresolved timing manually"
        return result, set(beats), grid
    left = rapid = 0
    longest, peak, hands = (0, 0, 0, 0), (0, 0), {}
    for i, ((b, h, x, y, _), sec) in enumerate(zip(grid, times)):
        while left < i and sec - times[left] >= 5-1e-9:
            left += 1
        if i-left+1 > peak[0]:
            peak = i-left+1, beats[left]
        prev = hands.get(h)
        if prev and sec-prev[0] <= .36 and (x, y) == prev[1]:
            run, start = prev[2]+1, prev[3]
            rapid += int(sec-prev[0] <= .340001)
        else:
            run, start = 1, b
        hands[h] = sec, (x, y), run, start
        if run > longest[0]:
            longest = run, start, b, h
    length, start, end, hand = longest
    result.update(rapidSameCellFraction=round(rapid/len(grid), 4),
                  longest=dict(notes=length, firstBeat=start, lastBeat=end, hand=hand),
                  denseWindow=dict(startBeat=peak[1], notesInFiveSeconds=peak[0]))
    return result, set(beats), grid


def inspect(z, files, info):
    timing = (info.get("audio") or {}).get("audioDataFilename")
    if timing:
        timing = parse(z.read(files[timing.casefold()]), timing)
    result, coverage, grids = {}, {}, {}
    for _, _, _, name, _ in charts.bindings(info):
        data = parse(z.read(files[name.casefold()]), name)
        result[name], coverage[name], grids[name] = movements(data, info, timing, name)
    pairs = []
    for a, b in combinations(coverage, 2):
        first, second = coverage[a], coverage[b]
        if first and second:
            both = len(first & second)
            pairs.append(dict(files=[a, b], attackCoverage=[round(both/len(s), 4) for s in (first, second)],
                              sameCuts=grids[a] == grids[b]))
    return dict(files=result, comparisons=pairs), {k: set(v) for k, v in coverage.items()}
