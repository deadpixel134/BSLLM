"""Small, offline v3 stage authoring library. Provides no game file writer.
All times are seconds into the actual audio. Geometry coordinates are metres.
Use a new prefix per scene. Review group ownership, lighting and the in-game view.
"""
from __future__ import annotations
import bisect
import copy
import hashlib
from functools import wraps
import json
import math
from numbers import Real
import re


def require(test, reason):
    if not test:
        raise ValueError(reason)


def clean(n):
    require(isinstance(n, Real) and not isinstance(n, bool) and math.isfinite(n), "A finite number is required")
    return n if type(n) is int else round(float(n), 7)


def vec(v, size=3):
    require(isinstance(v, (tuple, list)) and len(v) == size, f"Expected {size} components")
    return [clean(n) for n in v]


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, allow_nan=False,
                                     separators=(",", ":")).encode()).hexdigest()


def lerp(a, b, v):
    return [x+(y-x)*v for x, y in zip(a, b)]


def anchored_centers(path, scales, size, anchor, roll):
    """Translate the centre to keep a local point on its full-size trajectory."""
    def value(keys, u):
        i = bisect.bisect_right(keys, u, key=lambda row: row[-1])
        if i == len(keys):
            return keys[-1][:-1]
        a, b = keys[i-1], keys[i]
        return lerp(a[:-1], b[:-1], (u-a[-1])/(b[-1]-a[-1]))

    c, s = math.cos(math.radians(roll)), math.sin(math.radians(roll))
    out = []
    # Both lists are piecewise linear in the event's own time.
    for u in sorted({row[-1] for row in path + scales}):
        x, y, z = value(path, u)
        w, h, _ = value(scales, u)
        dx, dy = (anchor[0]-.5)*(size[0]-w), (anchor[1]-.5)*(size[1]-h)
        out.append([clean(x+c*dx-s*dy), clean(y+s*dx+c*dy), clean(z), u])
    return out


class Clock:
    """Piecewise-constant v3 BPM events. zero is audio seconds at beat zero.
    A running event keeps the tempo of its start in the game (Heck and Vivify), so across a tempo change
    its duration is not the distance between two map beats. Use span, length and reach for events.
    """
    def __init__(self, bpm, changes=(), zero=0):
        require(clean(bpm) > 0, "BPM must be positive")
        self.b = [0]
        self.t = [clean(zero)]
        self.r = [bpm / 60]
        prior = -1
        for e in changes:
            b, m = clean(e["b"]), clean(e["m"])
            require(b >= 0 and m > 0 and b > prior, "Unsorted, duplicate or invalid BPM events")
            prior = b
            if b == 0:
                self.r[0] = m / 60
            else:
                self.t.append(self.second(b))
                self.b.append(b)
                self.r.append(m / 60)
        self.turns = [b for b, old, new in zip(self.b[1:], self.r, self.r[1:]) if old != new]

    def second(self, beat):
        clean(beat)
        i = max(0, bisect.bisect_right(self.b, beat)-1)
        return self.t[i]+(beat-self.b[i])/self.r[i]

    def beat(self, sec):
        i = max(0, bisect.bisect_right(self.t, clean(sec))-1)
        return clean(self.b[i]+(sec-self.t[i])*self.r[i])

    def crossed(self, a, b):
        i = bisect.bisect_right(self.turns, a)
        return i < len(self.turns) and self.turns[i] < b

    def length(self, a, b):
        """Duration of an event that starts on map beat a and ends on map beat b."""
        if not self.crossed(a, b):
            return b-a
        return (self.second(b)-self.second(a))*self.r[max(0, bisect.bisect_right(self.b, a)-1)]

    def reach(self, a, duration):
        """Map beat on which an event from map beat a ends."""
        if not self.crossed(a, a+duration):
            return a+duration
        return self.beat(self.second(a)+duration/self.r[max(0, bisect.bisect_right(self.b, a)-1)])

    def start(self, beat):
        """Which tempo counts exactly on a change is not known. Let an animation begin .01 beat later there."""
        return next((clean(b+.01) for b in self.turns if abs(beat-b) < .001), beat)

    def span(self, start, end):
        """Start beat and duration of one event between two audio seconds."""
        a, b = self.start(self.beat(start)), self.beat(end)
        require(0 <= a < b, "A cue needs nonnegative, increasing beat times")
        return a, clean(self.length(a, b))

    def keys(self, start, end, points, size=1):
        """Keyframes for the event of span. Interpolation is linear in audio time."""
        a, d = self.span(start, end)
        p = [(clean(t), vec(values, size)) for t, *values in points]
        require(len(p) >= 2 and p[0][0] == clean(start) and p[-1][0] == clean(end),
                "Provide keyframes at both boundaries in audio seconds")
        require(all(x[0] < y[0] for x, y in zip(p, p[1:])), "Unordered keyframes")
        result = [[*vec(v, size), clean(self.length(a, self.beat(t))/d)] for t, v in p]
        result[0][-1], result[-1][-1] = 0, 1
        require(all(x[-1] < y[-1] for x, y in zip(result, result[1:])), "Indistinguishable keys")
        return result


def atomic(fn):
    """Undo all appends, material assignments and name claims on a failed cue."""
    @wraps(fn)
    def call(stage, *args, **kwargs):
        lengths = [(s, len(s)) for s in (stage.events, stage.lamps, stage.walls, stage.env)]
        names, mats, used = stage.names.copy(), stage.mats.copy(), stage.vivify
        try:
            return fn(stage, *args, **kwargs)
        except Exception:
            for seq, n in lengths:
                del seq[n:]
            stage.names, stage.mats, stage.vivify = names, mats, used
            raise
    return call


class Stage:
    """Generate a separate visual layer. No gameplay, player motion or global shader changes."""
    def __init__(self, prefix, clock):
        require(re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", prefix), "Unsafe scene prefix")
        self.prefix = prefix+"."
        self.clock = clock
        self.names = set()
        self.events, self.lamps, self.walls, self.env, self.mats = [], [], [], [], {}
        self.vivify = False

    def claim(self, name):
        require(re.fullmatch(r"[\w.-]+", name), "Invalid identifier")
        tag = self.prefix+name
        require(tag not in self.names, f"Duplicate target {tag}")
        self.names.add(tag)
        return tag

    def event(self, time, kind, **fields):
        beat = self.clock.beat(time)
        if fields.get("duration"):
            beat = self.clock.start(beat)
        require(beat >= 0, "Preparation starts before beat zero")
        self.events.append(dict(b=beat, t=kind, d=fields))

    def light(self, sec, group, rgb=None, intensity=1):
        """One static-group change. Off uses no Chroma color override."""
        require(type(group) is int and group in range(5), "Verify a legacy group 0..4")
        require(self.clock.beat(sec) >= 0 and clean(intensity) > 0, "Invalid lamp event")
        row = dict(b=self.clock.beat(sec), et=group, i=0 if rgb is None else 1,
                   f=1 if rgb is None else clean(intensity))
        if rgb is not None:
            row["customData"] = dict(color=[*vec(rgb), 1])
        self.lamps.append(row)

    def spin(self, sec, side, speed=0, clockwise=True):
        require(side in (2, 3) and self.clock.beat(sec) >= 0 and 0 <= clean(speed) <= 4,
                "Use restrained rotation on supported left/right laser groups")
        row = dict(b=self.clock.beat(sec), et=side+10, i=1 if speed else 0, f=1)
        if speed:
            row["customData"] = dict(speed=clean(speed), direction=int(bool(clockwise)))
        self.lamps.append(row)

    @atomic
    def shape(self, name, pos, size, rgb, envelope, roll=0, path=None, primitive="Cube",
              *, anchor=(.5, .5)):
        """Chroma shape. pos/path describe the full-size centre. anchor is local
        XY from bottom left. Envelope rows are [seconds, scale] or [seconds, sx, sy, sz].
        """
        tag = self.claim(name)
        require(primitive in ("Cube", "Sphere") and min(vec(size)) > 0, "Unsupported shape")
        require(vec(pos)[2] > 0 and (path is None or all(vec(v,4)[3] > 0 for v in path)),
                "Keep front geometry in front of the player")
        anchor = vec(anchor, 2)
        require(all(0 <= x <= 1 for x in anchor), "Use a local anchor inside the shape")
        scales = []
        for t, *v in envelope:
            factors = v*3 if len(v) == 1 else v
            # Keep the original precision until Clock.keys rounds the products.
            require(len(factors) == 3 and all(isinstance(x, Real) and not isinstance(x, bool)
                    and math.isfinite(x) and x >= 0 for x in factors),
                    "Use one or three nonnegative shape scales")
            scales.append([t, *(f*x for f,x in zip(factors, size))])
        require(len(scales) >= 2 and not any(scales[0][1:]) and not any(scales[-1][1:]),
                "Begin and end with a hidden shape on every axis")
        color = [*vec(rgb), 0]
        material = self.prefix+"m"+digest(color)[:12]
        self.mats[material] = dict(shader="Glowing", color=color)
        obj = dict(geometry=dict(type=primitive, material=material, collision=False),
                   track=tag, position=vec(pos), scale=[0, 0, 0], localRotation=[0, 0, clean(roll)])
        self.env.append(obj)
        a, b = envelope[0][0], envelope[-1][0]
        fields = dict(scale=self.clock.keys(a, b, scales, 3))
        if path is not None:
            require(vec(pos) == vec(path[0][1:]), "Initial position discontinuity")
            fields["position"] = self.clock.keys(a, b, path, 3)
        if anchor != [.5, .5]:
            centers = fields.get("position", [[*vec(pos), 0], [*vec(pos), 1]])
            fields["position"] = anchored_centers(centers, fields["scale"], size, anchor, roll)
            obj["position"] = fields["position"][0][:-1]
        self.event(a, "AnimateTrack", track=tag, duration=self.clock.span(a, b)[1], **fields)
        return tag

    @atomic
    def ribbon(self, name, pos, size, rgb, envelope, roll=0, offsets=None):
        """Noodle decorative wall. pos is the front bottom centre in metres.
        Place path and invisibility on its private track before spawn. Absolute
        time opacity and offsets do not depend on the difficulty's jump offset.
        """
        tag = self.claim(name)
        x, y, z = vec(pos)
        width, height, length = (clean(v/.6) for v in vec(size))
        require(min(width, height, length) > 0 and z > 0, "Invalid decorative wall")
        a, b = envelope[0][0], envelope[-1][0]
        # The wall itself follows every tempo change. Only its animations keep the first tempo.
        hit, dur = self.clock.beat(a), self.clock.span(a, b)[1]
        require(hit >= 6, "Provide at least six beats of preparation")
        require(envelope[0][1] == envelope[-1][1] == 0 and
                all(0 <= v <= 1 for _, v in envelope), "Use hidden endpoints and 0..1 dissolve")
        cd = dict(uninteractable=True, track=tag, coordinates=[clean(-width/2), 0],
                  size=[width, height, length], color=[*vec(rgb), 1],
                  noteJumpMovementSpeed=14, noteJumpStartBeatOffset=0,
                  localRotation=[0, 0, clean(roll)])
        if offsets is not None:
            require(all(vec(row,4)[3] + z > 0 for row in offsets), "Decorative wall crosses the player")
        self.walls.append(dict(b=hit, x=0, y=0, w=1, h=1, d=clean(self.clock.beat(b)-hit), customData=cd))
        base = vec([x/.6, y/.6, z/.6])
        self.event(self.clock.second(hit-6), "AssignPathAnimation", track=tag,
                   duration=0, definitePosition=[[*base, 0], [*base, 1]])
        self.event(self.clock.second(hit-6), "AnimateTrack", track=tag, duration=0, dissolve=[[0, 0]])
        args = dict(dissolve=self.clock.keys(a, b, envelope))
        if offsets is not None:
            args["offsetPosition"] = self.clock.keys(a, b,
                [[t, *(s/.6 for s in v)] for t, *v in offsets], 3)
        self.event(a, "AnimateTrack", track=tag, duration=dur, **args)
        return tag

    @atomic
    def prefab(self, name, asset, start, end, position=(0, 0, 0)):
        tag = self.claim(name)
        self.clock.span(start, end)
        require(isinstance(asset,str) and asset.startswith("assets/") and asset.endswith(".prefab")
                and ".." not in asset, "Use the verified prefab entry from the bundle")
        self.vivify = True
        self.event(start, "InstantiatePrefab", id=tag, asset=asset,
                   position=vec(position), scale=[1, 1, 1])
        self.event(end, "DestroyObject", id=tag)
        return tag

    @atomic
    def surface(self, asset, start, end, curves):
        """Float properties only. Use a private material and reset it at exit."""
        require(curves, "No material properties supplied")
        require(isinstance(asset,str) and asset.startswith("assets/") and asset.endswith(".mat")
                and ".." not in asset, "Use a private material from the bundle")
        for k, keys in curves.items():
            require(k and keys and keys[0][1]==keys[-1][1]==0, "Restore the zero-default Float property")
        props = [dict(id=k, type="Float", value=self.clock.keys(start, end, v))
                 for k, v in curves.items()]
        self.vivify = True
        self.event(start, "SetMaterialProperty", asset=asset, properties=props,
                   duration=self.clock.span(start, end)[1])

    def layer(self):
        cd = {}
        if self.env:
            cd.update(environment=self.env, materials=self.mats)
        if self.events:
            cd["customEvents"] = sorted(self.events, key=lambda e: e["b"])
        if self.walls:
            cd["fakeObstacles"] = sorted(self.walls, key=lambda e: e["b"])
        return copy.deepcopy(dict(customData=cd, basicBeatmapEvents=sorted(self.lamps, key=lambda e: e["b"])))

    def requirements(self):
        return (["Chroma"] if self.env or self.walls or any("customData" in e for e in self.lamps) else []) + (
            ["Noodle Extensions"] if self.walls else []) + (["Vivify"] if self.vivify else [])

    def merge(self, chart):
        """Return a new chart. Refuse to take over existing lighting channels."""
        require(str(chart.get("version", "")).startswith("3."), "Expected v3 chart")
        require(self.prefix not in json.dumps(chart, ensure_ascii=False), "Prefix already present")
        data, new = copy.deepcopy(chart), self.layer()
        require(len({(e["b"],e["et"]) for e in self.lamps})==len(self.lamps), "Conflicting light cues")
        def combine(old, extra):
            beats = [e.get("b") for e in old]
            require(all(type(x) in (int, float) and math.isfinite(x) for x in beats)
                    and beats == sorted(beats), "Existing timeline needs manual ordering")
            return sorted(old+extra, key=lambda e: e["b"])
        if new["basicBeatmapEvents"]:
            used = {e["et"] for e in data.get("basicBeatmapEvents", [])}
            require(not used.intersection(e["et"] for e in self.lamps), "Occupied light channels")
            require(not any(data.get(k) for k in ("lightColorEventBoxGroups",
                    "lightRotationEventBoxGroups", "lightTranslationEventBoxGroups", "vfxEventBoxGroups")),
                    "Review existing event boxes before adding lights")
            data["basicBeatmapEvents"] = combine(data.get("basicBeatmapEvents", []), new["basicBeatmapEvents"])
        cd = data.setdefault("customData", {})
        for k, part in new["customData"].items():
            if k == "materials":
                cd.setdefault(k, {}).update(part)
            elif k == "environment":
                cd.setdefault(k, []).extend(part)
            else:
                cd[k] = combine(cd.get(k, []), part)
        digest(data)
        return data
