"""Find busy backgrounds at approaching note edges and captions that sink into what lies behind them. Suggest frames, never a verdict."""
import numpy as np

import stage_sight as sight
from stage_cues import Clock, require
from stage_motion import map_jump

HZ = 120
EDGE = np.array([(i, j) for i in np.linspace(-.9, .9, 8) for j in (-1.2, -.92, .92, 1.2)])
EDGE = np.concatenate((EDGE, EDGE[:, ::-1]))
LINEAR = np.array([c/12.92 if c <= .04045 else ((c+.055)/1.055)**2.4 for c in np.arange(256)/255], np.float32)
FAINT, PART = 10, .15   # Finished songs that read at a glance stayed above 10 for nearly all of their letters.


def sunken(shown, bare, dark, light):
    """The share of a caption's letters that hardly differ from what lies behind them, and boxes around those places.

    Four RGB arrays of one moment: the picture, the same without the letters, the letters alone over black and over white.
    The difference is taken at the size of a stroke, because a hairline outline does not help when the eyes are on the notes.
    None when no letters are in the picture."""
    from scipy import ndimage   # the rest of this file does without it
    unit = shown.shape[0]/720
    ink = 1-(LINEAR[light]-LINEAR[dark]).mean(axis=2)
    rows, columns = np.nonzero(ink > .3)
    if len(rows) < 40*unit*unit:
        return None
    room = round(24*unit)
    top, left = max(0, rows.min()-room), max(0, columns.min()-room)
    part = slice(top, rows.max()+room), slice(left, columns.max()+room)
    ink = ink[part]

    def tone(picture):
        y = ndimage.gaussian_filter(LINEAR[picture[part]] @ np.array([.2126, .7152, .0722], np.float32), 2.2*unit)
        return np.where(y > .008856, 116*np.cbrt(y)-16, 903.3*y)

    near, cell = 2*round(5*unit)+1, 2*round(20*unit)+1
    around = ndimage.maximum_filter(ink, near) > .3
    weight = ndimage.uniform_filter(around.astype(np.float32), cell)+1e-6
    change = np.where(around, tone(shown)-tone(bare), 0)
    mean = ndimage.uniform_filter(change, cell)/weight
    spread = np.sqrt(np.maximum(ndimage.uniform_filter(change*change, cell)/weight-mean*mean, 0))
    # The middle of a very thick stroke is even by itself, so only its rim counts.
    rim = (ink > .5) & (ndimage.minimum_filter(ink, near) < .5)
    if not rim.any():
        return None
    weak = rim & (spread < FAINT)
    share = float(weak.sum()/rim.sum())
    if share < PART:
        return dict(share=round(share, 3), boxes=[])
    found, _ = ndimage.label(ndimage.maximum_filter(weak, 2*round(12*unit)+1))   # neighbouring letters share a box
    size = np.bincount(found[weak])
    boxes = [(int(left+x.start), int(top+y.start), int(left+x.stop), int(top+y.stop))
             for i, (y, x) in enumerate(ndimage.find_objects(found), 1) if size[i] >= min(.05*rim.sum(), size.max())]
    return dict(share=round(share, 3), boxes=boxes)


def locations(view, info, entry, chart):
    """Projected outlines in native pixels, relative to the crop."""
    require(str(chart.get("version", "")).startswith("3."), "Check v3 notes")
    jump = map_jump(info, entry, chart)
    clock = Clock(info["_beatsPerMinute"], chart.get("bpmEvents", []))
    notes = chart.get("colorNotes", [])
    end = max((clock.second(n["b"]) for n in notes), default=0)
    ticks, xyz, _, labels = sight.approach(chart, clock, jump["njs"], (0, end), HZ, 2.7,
                                          jump["jumpStartM"], identify=True, profile=jump)
    keep = np.char.startswith(labels, "colorNotes[")
    x, y, z = xyz[keep].T
    n = np.array([int(s[11:-1]) for s in labels[keep]], dtype=int)
    side = np.array([notes[i]["c"] for i in n], dtype=int)
    w, h = view["size"]
    left, top = view["rect"][:2]
    f = view["focal"]/z
    cx = w/2 - left + x*f
    cy = h/2 - top - (y - view["eye"])*f
    return ticks[keep], cx, cy, .235*f, n, side


def assess(frames, view, info, rows, charts, palette):
    """Measure each note against the stage without notes. Keep the real presentation times."""
    colors = np.array(palette, np.float32)
    positions = {n: locations(view, info, rows[n][1], ch) for n, ch in charts.items()}
    candidates = {n: [] for n in charts}
    _, _, cw, ch = view["rect"]
    last = -1
    count = 0
    for t, image in frames:
        require(t >= 0 and t > last, "Expected increasing frame times")
        last = t
        count += 1
        rgb = np.asarray(image.convert("RGB"))
        tick = round(t*HZ)
        for name, (grid, cx, cy, r, note, side) in positions.items():
            for i in range(grid.searchsorted(tick), grid.searchsorted(tick, "right")):
                x = np.floor((cx[i]+r[i]*EDGE[:, 0])*image.width/cw).astype(int)
                y = np.floor((cy[i]+r[i]*EDGE[:, 1])*image.height/ch).astype(int)
                if x.min() < 0 or y.min() < 0 or x.max() >= image.width or y.max() >= image.height:
                    continue
                ring = rgb[y, x].astype(np.float32)
                luma = ring @ [.2126, .7152, .0722]
                distance = np.linalg.norm(ring-colors[side[i]], axis=1)
                candidates[name].append(dict(second=float(t), note=int(note[i]),
                                             brightness=float(luma.mean()), detail=float(luma.std()),
                                             distance=float(np.sort(distance)[:len(ring)//4].mean())))
    result = {}
    for name, group in candidates.items():
        picks = []
        for metric in ("brightness", "detail", "distance"):
            if not group:
                break
            choose = min if metric == "distance" else max
            picks.append(dict(reason=metric, **choose(group, key=lambda v: v[metric])))
        result[name] = dict(notes=len(charts[name].get("colorNotes", [])),
                            sampled=len({x["note"] for x in group}), inspect=picks)
    return dict(frames=count, charts=result, palette=palette, projectionHz=HZ,
                scope="Relative prompts from a scaled render and approximate note edges. "
                      "Review the full-size samples. No visibility score or headset claim.")


def marker(pen, x, y, half, color, note):
    """Show the intended grid cut at full opacity, with no claim about skins or spin."""
    import math
    from flow_review import decode
    angle = decode(note).heading()
    pen.rounded_rectangle((x-half, y-half, x+half, y+half), max(1, round(half*.2)),
                          fill=color, outline="#151b29", width=max(1, round(half*.09)))
    if angle is None:
        r = max(1., .28*half)
        pen.ellipse((x-r, y-r, x+r, y+r), fill="#151b29")
    else:
        # The chart's y axis points up. Image coordinates increase downwards.
        a = math.radians(angle)
        c, s = math.cos(a)*half, math.sin(a)*half
        pen.polygon([(x+u*c-v*s, y-u*s-v*c) for u, v in
                     [(.75, 0), (-.5, .57), (-.22, 0), (-.5, -.57)]], fill="#151b29")
    return angle
