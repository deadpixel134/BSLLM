"""Original single-line Korean lettering for the studio trials. Small alphabet only.
Supply authored lines you can use. Review the resulting syllables at actual size.
"""
import math
from stage_cues import require, atomic

# Square nib. Stroke coordinates in a local grid, top to bottom.
ROUND = [(5+5*math.sin(i*math.pi/6), 5-5*math.cos(i*math.pi/6)) for i in range(13)]
BOX = [(0,0),(10,0),(10,10),(0,10),(0,0)]
SHAPES = {
    "ㄱ":[[(0,0),(10,0),(10,10)]],
    "ㄴ":[[(0,0),(0,10),(10,10)]],
    "ㄷ":[[(10,0),(0,0),(0,10),(10,10)]],
    "ㄹ":[[(0,0),(10,0),(10,5),(0,5),(0,10),(10,10)]],
    "ㅁ":[BOX],
    "ㅂ":[[(0,0),(0,10),(10,10),(10,0)],[(0,5),(10,5)]],
    "ㅅ":[[(0,10),(5,0),(10,10)]],
    "ㅇ":[ROUND],
    "ㅈ":[[(0,0),(10,0)],[(0,10),(5,0),(10,10)]],
    "ㅊ":[[(3,0),(7,0)],[(0,3),(10,3)],[(0,10),(5,3),(10,10)]],
    "ㅋ":[[(0,0),(10,0),(10,10)],[(0,5),(10,5)]],
    "ㅎ":[[(3,0),(7,0)],[(0,2.5),(10,2.5)],[(x,4+y*.6) for x,y in ROUND]],
    "ㅏ":[[(0,0),(0,10)],[(0,5),(10,5)]],
    "ㅓ":[[(10,0),(10,10)],[(0,5),(10,5)]],
    "ㅣ":[[(0,0),(0,10)]],
    "ㅗ":[[(0,10),(10,10)],[(5,0),(5,10)]],
    "ㅜ":[[(0,0),(10,0)],[(5,0),(5,10)]],
}


def syllable(c):
    """Yield segments in a 10x10 box. Unsupported combinations fail closed."""
    n = ord(c)-0xAC00
    require(0 <= n < 11172, f"Unsupported glyph {c!r}")
    onset = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"[n//588]
    vowel = "ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ"[n//28%21]
    final = " ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ"[n%28]
    end = final != " "
    def part(shape, left, top, w, h):
        if shape in ("ㄲ", "ㄸ"):
            for x in (0, .60):
                yield from part("ㄱ" if shape == "ㄲ" else "ㄷ", left+x*w, top, .4*w, h)
            return
        require(shape in SHAPES, f"Add strokes for {shape} in {c}")
        for line in SHAPES[shape]:
            pts = [(left+x*w*.1, top+y*h*.1) for x,y in line]
            yield from zip(pts, pts[1:])
    if vowel in "ㅏㅓㅣ":
        h = (5.1 if final == "ㄹ" else 5.8) if end else 10
        yield from part(onset, 0, .45, 5.35 if vowel != "ㅓ" else 4.6, h-.95)
        yield from part(vowel, {"ㅏ":7.6,"ㅓ":6.1,"ㅣ":8.25}[vowel], 0,
                        {"ㅏ":2.4,"ㅓ":2.7,"ㅣ":1.6}[vowel], h)
    elif vowel in "ㅜㅗ":
        top = 2.45 if final == "ㄹ" else 3 if end else 5
        yield from part(onset, 1.3, 0, 7.4, top)
        yield from part(vowel, 0, top+1.15 if end else 6.6, 10, 1.45 if end else 3.4)
    elif vowel == "ㅝ" and not end:
        yield from part(onset, .35, 0, 4.65, 5.3)
        yield from part("ㅜ", 0, 7, 5.7, 2.65)
        yield from part("ㅓ", 6.45, 0, 2.55, 10)
    else:
        raise ValueError(f"Compose this vowel first {vowel} in {c}")
    if end:
        top = 6.4 if final == "ㄹ" else 7.15
        yield from part(final, 1.65 if final != "ㅇ" else 3.35,
                        top, 7.05 if final != "ㅇ" else 3.45, 10-top)


def _stroke_envelope(times, orders, x, y):
    """Scale individual strokes in the chosen order. The whole syllable holds still."""
    a, on, release, b = times
    radius = math.hypot(x-.5, y-.5)*math.sqrt(2)
    ranks = {"top": y, "bottom": 1-y, "left": x, "right": 1-x,
             "center": radius, "edges": 1-radius}

    def side(outer, inner, order):
        def key(f, scale):
            return outer+(inner-outer)*f, scale

        if order == "together":
            return [(outer, 0), key(.26, .82), (inner, 1)]
        require(order in ranks, "Unknown stroke order")
        rank = max(0, min(1, ranks[order]))
        if inner < outer:  # first to disappear on the way out
            rank = 1-rank
        return [(outer, 0), key(.08+.44*rank, .18), key(.22+.56*rank, .94), (inner, 1)]

    return side(a, on, orders[0]) + side(b, release, orders[1])[::-1]


@atomic
def lettering(stage, label, line, start, end, rgb, highlight=None, delayed=None,
              depth=15, elevation=13, height=3.8, tracking=1.32, nib=.072,
              *, motion=None, reading=None, travel=1, azimuth=0, strokes=None):
    """Use legacy stagger, or explicit lyric motion with a shared (arrival, release) in seconds.
    Optional strokes=(first to grow, first to shrink) acts within each glyph.
    Motion returns a cue for stage_lyrics.audit. Judge the reading interval in the song.
    """
    require(line.strip() and depth > 0 and 0 < height < 15, "Choose readable size")
    if motion is None:
        require(strokes is None, "Stroke order needs an explicit lyric motion")
        require(reading is None and end-start > 1.2, "Choose readable duration")
    else:
        from stage_lyrics import path as lyric_path
        require(delayed is None and reading is not None and travel > 0, "Use explicit common hold")
        on, release = reading
        require(0 <= start < on < release < end, "Leave time for arrival, reading and exit")
        require(len(motion) == 2 and len(motion[0]) == len(motion[1]) and
                len(motion[0]) in (1, len(line.replace(" ", ""))), "One route per line or per glyph")
        times = (start, on, release, end)
        if strokes is None:
            strokes = ("together", "together")
        require(isinstance(strokes, (list, tuple)) and len(strokes) == 2, "Specify both stroke orders")
        tags = []
    require(0 < nib < .1 and tracking >= 1.15, "Invalid nib or tracking")
    width = sum(.49 if c == " " else tracking for c in line)-tracking+1
    require(width*height <= 28, "Split long lines instead of compressing them")
    h = 2*depth*math.tan(math.radians(height/2))
    center = 1.5+depth*math.tan(math.radians(elevation))
    require(-90 < azimuth < 90, "Keep the anchor in front")
    left, j = -width/2+depth*math.tan(math.radians(azimuth))/h, 0
    for c in line:
        if c == " ":
            left += .49
            continue
        emphasized = j == delayed
        if motion is None:
            a = start+.056*j+(.43 if emphasized else 0)
            require(end-.26-(a+.36) >= .9, "Insufficient settled reading time")
            env = [(a,0), (a+.19,.88), (a+.36,1), (end-.26,1), (end,0)]

        for m, ((x0,y0),(x1,y1)) in enumerate(syllable(c)):
            x, y = h*(left+(x0+x1)*.05), center+h*(.5-(y0+y1)*.05)
            length = h*(math.hypot(x1-x0, y1-y0)/10+nib*.77)
            roll = math.degrees(math.atan2(y0-y1, x1-x0))
            if motion is None:
                step = h*(.42 if emphasized else .11)
                path = [(a,x,y+step,depth),(a+.19,x,y+step*.18,depth),
                        (a+.36,x,y,depth),(end-.26,x,y,depth),(end,x,y-.08*h,depth)]
            else:
                env = _stroke_envelope(times, strokes, (x0+x1)*.05, (y0+y1)*.05)
                part_index = 0 if len(motion[0]) == 1 else j
                path = lyric_path(times, (x,y,depth), width*h*travel, motion, part_index)
            tag = stage.shape(f"{label}.{j}.{m}", path[0][1:], (length, h*nib, .014),
                              highlight if emphasized and highlight else rgb, env, roll, path)
            if motion is not None and m == 0:
                tags.append(tag)
        left += tracking
        j += 1
    require(delayed is None or 0 <= delayed < j, "Unknown emphasized character")
    if motion is not None:
        beats = [stage.clock.beat(t) for t in times]
        return dict(tracks=tags, beats=[stage.clock.start(beats[0]), *beats[1:]], width=width*h/depth)
