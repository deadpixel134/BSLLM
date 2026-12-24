"""Screen the packaged movements, not the requested ratings. Findings prompt an audible review."""
from bisect import bisect_right
from collections import defaultdict
import math
from zipfile import ZipFile
from itertools import combinations, groupby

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


def control_warnings(arcs, grid):
    """Report guide paths that need an editor. Deliberate unattached arcs can be valid."""
    times, spans, flags = defaultdict(list), defaultdict(list), defaultdict(list)
    for b, h, *_ in sorted(grid):
        times[h].append(b)
    opposite = (1, 0, 3, 2, 7, 6, 5, 4)
    for i, s in enumerate(arcs):
        h, b, end = s.get("c", 0), s.get("b", 0), s.get("tb", 0)
        if end > b:
            keys = times[h]
            j = bisect_right(keys, b)
            if j < len(keys) and keys[j] < end:
                flags["interveningNote"].append(i)
            spans[h].append((b, end, i))
        if any(type(v) not in (float, int) or not math.isfinite(v) or v < 0
               for v in (s.get("mu", 1), s.get("tmu", 1))):
            flags["multiplier"].append(i)
        mode, d, tc = s.get("m", 0), s.get("d", 0), s.get("tc", 0)
        if (type(mode) is not int or mode not in (0, 1, 2)
                or mode and (s.get("x", 0) != s.get("tx", 0) or type(d) is not int
                             or d not in range(8) or tc not in (d, opposite[d]))):
            flags["midAnchor"].append(i)
    for line in spans.values():
        furthest, prev = -math.inf, None
        for b, end, i in sorted(line):
            if b < furthest:
                flags["overlap"].extend((prev, i))
            if end > furthest:
                furthest, prev = end, i
    return {key: sorted(set(ids)) for key, ids in flags.items()}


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
    result = {"count": len(arcs), "matched": len(arcs)-len(broken), "inspect": broken[:6]}
    warnings = control_warnings(arcs, grid) if arcs else {}
    if warnings:
        result["review"] = warnings
    return result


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


def repeated(one, two, most=3):
    """How far two charts hit the same moments with the same hands. A reason to listen again, never a pass mark."""
    moments, start, last = {}, None, -1
    for beat in sorted({n[0] for n in (*one, *two)}):
        if beat-last > .01:   # The same hit can be written with other decimals in the other chart.
            start = beat
        moments[beat], last = start, beat
    a, b = defaultdict(set), defaultdict(set)
    for grid, rows in ((one, a), (two, b)):
        for beat, hand, *_ in grid:
            rows[moments[beat]].add(hand)
    both = sum(len(a[t] & b[t]) for t in a.keys() & b.keys())
    runs = [list(run) for same, run in groupby(sorted(a.keys() | b.keys()), lambda t: a.get(t) == b.get(t)) if same]
    runs.sort(key=len, reverse=True)
    return dict(sameHands=[round(both/sum(map(len, rows.values())), 4) for rows in (a, b)],
                longestSame=[dict(firstBeat=round(r[0], 4), lastBeat=round(r[-1], 4), attacks=len(r)) for r in runs[:most]])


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
                              **repeated(grids[a], grids[b], 1), sameCuts=grids[a] == grids[b]))
    return dict(files=result, comparisons=pairs), {k: set(v) for k, v in coverage.items()}


def attack_rows(data, name):
    """Group a simultaneous swing before comparing it to another attack."""
    rows = defaultdict(list)
    for beat, color, raw in charts.playable_notes(data, name):
        fields = (raw.get("_lineIndex", raw.get("x", 0)), raw.get("_lineLayer", raw.get("y", 0)),
                  raw.get("_cutDirection", raw.get("d", 0)), raw.get("a", 0))
        if any(type(x) not in (int, float) or not math.isfinite(x) for x in fields):
            return None
        rows[beat].append((color, *fields))
    return {t: tuple(sorted(rows[t])) for t in sorted(rows)}


def shared_passages(entries):
    """Sample matching base cuts. Compare whole attacks, including all simultaneous blocks."""
    index = defaultdict(dict)
    songs, results = {}, {}
    window = 12
    for label, recording, path in entries:
        if label in songs:
            raise ValueError("Duplicate comparison label")
        songs[label] = recording
        groups, counts = {}, {}
        with ZipFile(path) as z:
            files = charts.map_files(z)
            info = parse(z.read(files["info.dat"]), "Info.dat")
            for _, _, _, name, _ in charts.bindings(info):
                rows = attack_rows(parse(z.read(files[name.casefold()]), name), name)
                if rows is None:
                    counts[name] = None
                    continue
                groups[name] = rows
                times = list(rows)
                counts[name] = max(0, len(times)-window+1)
                for start in range(counts[name]):
                    chunk = times[start:start+window]
                    key = tuple((round((t-chunk[0])*48), rows[t]) for t in chunk)
                    index[key].setdefault(label, dict(song=label, chart=name, firstBeat=chunk[0],
                                                       lastBeat=chunk[-1]))
        pairs = []
        for a, b in combinations(groups, 2):
            left, right = groups[a], groups[b]
            common = left.keys() & right.keys()
            pairs.append(dict(files=[a, b], sharedTimes=len(common),
                              sameBlocksAtTime=sum(left[t] == right[t] for t in common)))
        results[label] = dict(windows=counts, pairs=pairs)
    shared, seen = [], set()
    def breadth(group):
        return len({songs[k] for k in group})
    for group in sorted((g for g in index.values() if len(g) > 1), key=breadth, reverse=True):
        if breadth(group) < 2 or all((k, v["chart"]) in seen for k, v in group.items()):
            continue
        seen.update((k, v["chart"]) for k, v in group.items())
        shared.append(list(group.values()))
    return dict(attackCount=window, charts=results, shared=shared,
                scope="Selected matches only. Static grid and angles at 1/48 beat resolution. "
                      "Listen again for phrasing, tempo, arcs, transforms and whether the match fits.")
