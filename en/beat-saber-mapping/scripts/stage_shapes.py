"""Find where every decorative shape of a v3 chart is at a given audio time. Used by stage_sight.py.

Follows the mods for Chroma geometry, Noodle Extensions walls, parent tracks, keys and easings.
A shape that needs anything else is listed with the reason it was not read. Nothing is guessed.
"""
from __future__ import annotations
from bisect import bisect_left, bisect_right
from collections import defaultdict
from functools import lru_cache
import math

import numpy as np
from scene_review import eased, names, number
from stage_motion import jump_profile

LANE = .6                # Metres per Noodle Extensions unit.
FLOOR, TOP = .1, 3.1     # Underside of a wall at height 0, and the highest top of a wall without its own size.
LEAD, RUNWAY = .5, 100   # Seconds and metres of the approach before the jump.
MESH = dict(Cube=(1, 1, 1), Sphere=(1, 1, 1), Capsule=(1, 2, 1), Cylinder=(1, 2, 1),
            Plane=(10, 0, 10), Quad=(1, 1, 0), Triangle=(1, 1, 0))
TURNS = ("rotation", "localRotation", "offsetWorldRotation")
PLACE = ("scale", "position", "localPosition", "rotation", "localRotation")
FLIGHT = ("definitePosition", "offsetPosition", "offsetWorldRotation", "localRotation", "scale", "dissolve")
MOVES = {*PLACE, *FLIGHT, "time"}
# Events that change what is on screen without a readable shape. Bundle settings follow their prefab.
SCREEN = dict(Blit="A full-screen effect", CreateCamera="An extra camera", AssignObjectPrefab="Replaced note or saber models",
              AssignPlayerToTrack="A moved player. Notes and shapes are compared from a fixed place")


class Unread(ValueError):
    """The reason one shape cannot be followed."""


def euler(v):
    """Quaternions from degrees. Unity applies Euler rotations Z, X, Y."""
    half = np.radians(np.asarray(v, dtype=float))/2
    (a, b, c), (x, y, z) = np.sin(half).T, np.cos(half).T
    return np.array([a*y*z+x*b*c, x*b*z-a*y*c, x*y*c-a*b*z, x*y*z+a*b*c]).T


@lru_cache(maxsize=None)
def fixed(*v):
    return euler(v)


def turn(p, q):
    """Apply q, then p."""
    a, b, c, d = p.T
    x, y, z, w = q.T
    return np.array([d*x+w*a+b*z-c*y, d*y+w*b+c*x-a*z, d*z+w*c+a*y-b*x, d*w-a*x-b*y-c*z]).T


def matrix(q):
    x, y, z, w = q.T
    # Column by column, so that the transpose puts the frames first.
    return np.array([[1-2*(y*y+z*z), 2*(x*y+z*w), 2*(x*z-y*w)],
                     [2*(x*y-z*w), 1-2*(x*x+z*z), 2*(y*z+x*w)],
                     [2*(x*z+y*w), 2*(y*z-x*w), 1-2*(x*x+y*y)]]).T


def between(p, q, f):
    """The shortest turn from p to q."""
    dot = (p*q).sum(-1, keepdims=True)
    q, dot = np.where(dot < 0, -q, q), np.minimum(np.abs(dot), 1)
    angle = np.arccos(dot)
    s = np.sin(angle)
    flat = s < 1e-5
    s = np.where(flat, 1, s)
    r = np.where(flat, 1-f, np.sin((1-f)*angle)/s)*p + np.where(flat, f, np.sin(f*angle)/s)*q
    return r/np.linalg.norm(r, axis=-1, keepdims=True)


@lru_cache(maxsize=None)
def table(name):
    grid = np.linspace(0, 1, 2049)
    return grid, np.array([eased(name, x) for x in grid])


def ease(name, u):
    return u if name in (None, "easeLinear") else np.interp(u, *table(name))


def points(value, library, prop):
    """Times, values, easings and curve marks of one point definition, inline or named."""
    size = dict(dissolve=1, time=1, color=4).get(prop, 3)
    if isinstance(value, str):
        if value not in library:
            raise Unread(f"Missing point definition {value}")
        value = library[value]
    if not isinstance(value, list) or not value:
        raise Unread(f"Unreadable {prop} keys")
    times, values, easings, curves = [], [], [], []
    for row in value if isinstance(value[0], list) else [[*value, 0]]:
        numbers, marks = [x for x in row if type(x) in (float, int)], ()
        if len(numbers) < len(row):
            marks = [x for x in row if isinstance(x, str) and not x.startswith("base")]
        if len(numbers) != size+1 or len(numbers)+len(marks) != len(row):
            raise Unread(f"{prop} keys that the game works out while playing")
        times.append(numbers.pop())
        values.append(numbers)
        easings.append(next((x for x in marks if x.startswith("ease")), None) if marks else None)
        curves.append("splineCatmullRom" in marks)
    if times != sorted(times):
        raise Unread(f"Unordered {prop} keys")
    return times, values, easings, curves


class Table:
    """Point definitions side by side, to look up many of them in one go."""

    def __init__(self, prop, found):
        self.t, self.v, easings, curves = ([x for part in found for x in part[k]] for k in range(4))
        size = np.array([len(part[0]) for part in found])
        self.last = np.cumsum(size)-1
        self.first = self.last-size+1
        self.t, self.v = np.array(self.t, dtype=float), np.array(self.v, dtype=float)
        self.owner = np.repeat(np.arange(len(size)), size)
        self.turning = prop in TURNS
        if self.turning:
            self.v = euler(self.v)
        self.ease = {name: np.array([x == name for x in easings]) for name in set(easings)-{None, "easeLinear"}}
        self.smooth = np.array(curves) & (not self.turning)

    def at(self, row, u):
        """The value of definition row at the fraction u, for each pair."""
        first, last = self.first[row], self.last[row]
        # Definitions follow each other on one axis, far enough apart for a single search.
        low = min(self.t.min(), u.min(initial=0))
        wide = max(self.t.max(), u.max(initial=0))-low+1
        j = np.searchsorted(self.t-low+self.owner*wide, u-low+row*wide, side="left")
        j = np.minimum(np.maximum(j, first+1), last)
        i = np.maximum(j-1, first)
        gap = self.t[j]-self.t[i]
        f = np.clip(np.divide(u-self.t[i], gap, out=np.zeros(len(u)), where=gap > 0), 0, 1)
        for name, marked in self.ease.items():
            hit = marked[j]
            f[hit] = ease(name, f[hit])
        # The first and last keys hold outside their own times, whatever the easing does.
        done = u >= self.t[last]
        f = np.where(done, 1, np.where(u <= self.t[first], 0, f))[:, None]
        j = np.where(done, last, j)
        a, b = self.v[i], self.v[j]
        if self.turning:
            return between(a, b, f)
        out = a+(b-a)*f
        s = self.smooth[j]
        if s.any():
            w, z = self.v[np.maximum(i-1, first)][s], self.v[np.minimum(j+1, last)][s]
            x, y, k = a[s], b[s], f[s]
            out[s] = (2*x+(y-w)*k+(2*w-5*x+4*y-z)*k*k+(3*x-w-3*y+z)*k**3)/2
        return out


def blank(prop, count):
    return np.zeros((count, 4 if prop in TURNS or prop == "color" else 1 if prop == "dissolve" else 3))


class Lane:
    """One property of one track. A later event takes over from the running one."""

    def __init__(self, prop, library):
        self.prop, self.library = prop, library
        self.rows, self.parsed, self.blended = [], {}, False

    def add(self, start, length, d):
        self.rows.append((start, length, 1+int(d.get("repeat") or 0), d.get("easing"), d[self.prop]))

    def close(self):
        self.start, self.length, self.cycles = (np.array([r[k] for r in self.rows], dtype=float) for k in range(3))

    def keys(self, i):
        """Read the keys of an event only when its time comes up."""
        if i not in self.parsed:
            if self.rows[i][4] is None:
                raise Unread(f"A cleared {self.prop}")
            self.parsed[i] = points(self.rows[i][4], self.library, self.prop)
        return self.parsed[i]

    def at(self, t, path=None):
        """Values at increasing times, and whether the property was set by then.
        An event runs through its keys by itself. A path is read at the fraction of the flight."""
        which = np.searchsorted(self.start, t, side="right")-1
        known, out = which >= 0, blank(self.prop, len(t))
        if known.any():
            events, row = np.unique(which[known], return_inverse=True)
            if path is None:
                length, cycles = self.length[events][row], self.cycles[events][row]
                u = np.divide(t[known]-self.start[events][row], length, out=cycles.copy(), where=length > 0)
                u = np.where(u >= cycles, 1, u % 1)
                easings = [self.rows[i][3] for i in events]
                for name in set(easings)-{None, "easeLinear"}:
                    hit = np.array([x == name for x in easings])[row]
                    u[hit] = ease(name, u[hit])
            else:
                u = path[known]
            out[known] = Table(self.prop, [self.keys(i) for i in events]).at(row, u)
        return out, known

    def instants(self, span):
        """Times of the keys. A flash shorter than a frame peaks on one of them."""
        return [a+length*(n+min(max(u, 0), 1)) for i, (a, length, cycles, *_) in enumerate(self.rows)
                if a < span[1] and a+length*cycles >= span[0]
                for n in range(min(cycles, 64)) for u in self.keys(i)[0]]


def runs(v):
    """Start and end of each stretch of equal neighbours."""
    if not len(v):
        return (), ()
    edge = np.flatnonzero(np.diff(v))+1
    return np.concatenate([[0], edge]), np.concatenate([edge, [len(v)]])


def triple(v, what, blank=None):
    if v is None:
        return blank
    if not isinstance(v, list) or len(v) != 3 or not all(map(number, v)):
        raise Unread(f"Unreadable {what}")
    return v


def single(track):
    tracks = names(track)
    if len(tracks) > 1:
        raise Unread("One shape on several tracks")
    return tracks[0] if tracks else None


class Solid:
    """A Chroma shape. Also the invisible object that carries the children of a parent track."""

    def __init__(self, scene, name, data, track, mesh=(1, 1, 1), born=-math.inf):
        self.scene, self.name, self.mesh, self.born = scene, name, np.array(mesh, dtype=float)/2, born
        self.lanes = {p: scene.lanes[track, p] for p in PLACE if (track, p) in scene.lanes}
        self.link = scene.link(track)
        if self.link and (self.lanes.keys() | (data.keys() if born > -math.inf else set())) & {"position", "rotation"}:
            raise Unread("World coordinates below a parent track")
        spot = triple(data.get("localPosition"), "localPosition") or triple(data.get("position"), "position", [0, 0, 0])
        angle = triple(data.get("localRotation"), "localRotation") or triple(data.get("rotation"), "rotation", [0, 0, 0])
        self.rest = dict(scale=np.array(triple(data.get("scale"), "scale", [1, 1, 1]), dtype=float),
                         position=np.array(spot, dtype=float), rotation=fixed(*angle))
        # A parent made in mid-song takes over old values only when its track is next animated.
        self.since = born
        if born > 0:
            live = [max(a, born) for (tr, _), lane in scene.lanes.items() if tr == track
                    for a, length, cycles, *_ in lane.rows if a+length*cycles >= born]
            self.since = min(live, default=math.inf)

    def value(self, kind, t):
        out = np.tile(self.rest[kind], (len(t), 1))
        for prop in {"scale": ("scale",), "position": ("position", "localPosition"),
                     "rotation": ("rotation", "localRotation")}[kind]:
            if prop in self.lanes:
                v, known = self.lanes[prop].at(t)
                known &= t >= self.since
                out[known] = v[known]
        return out

    def world(self, t, at=None, size=None):
        """Axes and position in metres."""
        axes = matrix(self.value("rotation", t))*(self.value("scale", t) if size is None else size)[:, None, :]
        return self.scene.carry(self.link, t, at, axes, self.value("position", t))

    def pose(self, t, at=None):
        if len(t) > 1 and not self.lanes and not self.link:
            # Nothing can move it. Work it out once.
            use, spot, axes = self.pose(t[:1])
            count = len(t)*len(use)
            return np.arange(count), np.repeat(spot, count, axis=0), np.repeat(axes, count, axis=0)
        size = self.value("scale", t)
        use = np.flatnonzero((np.abs(size*self.mesh) > 1e-6).sum(axis=1) > 1)
        axes, spot = self.world(t[use], None if at is None else at[use], size[use])
        return use, spot, axes*self.mesh

    def instants(self, span):
        return [x for lane in self.lanes.values() for x in lane.instants(span)]


class Wall:
    """A decorative wall. Its origin is the middle of the lower front edge."""

    def __init__(self, scene, name, row, njs, hit, held, half):
        cd = row.get("customData") or {}
        self.scene, self.name, self.njs, self.hit = scene, name, njs, hit
        self.jump, self.flight = hit-half, 2*half+held
        track = single(cd.get("track"))
        if (track, "time") in scene.lanes:
            raise Unread("A wall with its own time")
        self.link = scene.link(track)
        if self.link and self.link[2]:
            raise Unread("worldPositionStays on a wall")
        spot, size = ((list(cd.get(k) or ())+[None]*3)[:3] for k in ("coordinates", "size"))
        x, y = row.get("x", 0)-2 if spot[0] is None else spot[0], row.get("y", 0) if spot[1] is None else spot[1]
        w = row.get("w", 1) if size[0] is None else size[0]
        base = FLOOR+LANE*y+scene.jump["heightOffsetM"]
        h = min(row.get("h", 5)*LANE, TOP-base) if size[1] is None else size[1]*LANE
        depth = njs*held if size[2] is None else size[2]*LANE
        self.base = np.array([LANE*(x+w/2), base, 0])
        self.half = np.array([w*LANE, h, depth])/2
        spin = cd.get("worldRotation", 0)
        self.spin = fixed(*([0, spin, 0] if number(spin) else triple(spin, "worldRotation")))
        self.lean = fixed(*triple(cd.get("localRotation"), "localRotation", [0, 0, 0]))
        self.scale = np.array(triple(cd.get("scale"), "scale", [1, 1, 1]), dtype=float)
        own = cd.get("animation") or {}
        self.path = {p: points(own[p], scene.library, p) for p in FLIGHT if own.get(p) is not None}
        self.paths = {p: scene.paths[track, p] for p in FLIGHT if p not in self.path and (track, p) in scene.paths}
        self.lanes = {p: scene.lanes[track, p] for p in FLIGHT if p != "definitePosition" and (track, p) in scene.lanes}

    def parts(self, prop, t):
        """The flight and track values of one property, each with the times it applies to."""
        u = np.clip((t-self.jump)/self.flight, 0, 1)
        if prop in self.path:
            yield Table(prop, [self.path[prop]]).at(np.zeros(len(t), dtype=int), u), np.ones(len(t), dtype=bool)
        elif prop in self.paths:
            lane = self.paths[prop]
            if lane.blended:
                raise Unread("A path that blends into another path")
            yield lane.at(t, u)
        if prop in self.lanes:
            yield self.lanes[prop].at(t)

    def product(self, prop, t, start):
        out = np.tile(np.asarray(start, dtype=float), (len(t), 1))
        for v, known in self.parts(prop, t):
            out[known] *= v[known]
        return out

    def turned(self, prop, t, start):
        out = np.tile(start, (len(t), 1))
        for v, known in reversed(list(self.parts(prop, t))):
            out[known] = turn(out[known], v[known])
        return out

    def pose(self, t, at=None):
        use = np.arange(np.searchsorted(t, self.jump-LEAD), np.searchsorted(t, self.jump+self.flight, side="right"))
        use = use[self.product("dissolve", t[use], [1])[:, 0] > .03]
        t = t[use]
        # The start lies one runway further out and closes in at an even speed.
        runway = RUNWAY*np.clip(1-(t-self.jump+LEAD)/LEAD, 0, 1)
        spot = np.zeros((len(t), 3))
        spot[:, 2] = .65+self.njs*np.minimum(self.hit-t, self.hit-self.jump)
        for v, known in self.parts("definitePosition", t):
            spot[known] = v[known]*LANE
        for v, known in self.parts("offsetPosition", t):
            spot[known] += v[known]*LANE
        spot += self.base
        spot[:, 2] += runway
        spin = self.turned("offsetWorldRotation", t, self.spin)
        size = self.product("scale", t, self.scale)*self.half
        axes = matrix(turn(spin, self.turned("localRotation", t, self.lean)))*size[:, None, :]
        spot = (matrix(spin)@spot[:, :, None])[:, :, 0]
        axes, spot = self.scene.carry(self.link, t, None if at is None else at[use], axes, spot)
        return use, spot+axes[:, :, 1]+axes[:, :, 2], axes

    def instants(self, span):
        own = {u for keys in self.path.values() for u in keys[0]}
        own |= {u for lane in self.paths.values() for i in range(len(lane.rows)) for u in lane.keys(i)[0]}
        return [x for lane in self.lanes.values() for x in lane.instants(span)] + [
            self.jump+self.flight*min(max(u, 0), 1) for u in own | {0, 1}]


class Scene:
    """Every readable shape of one chart at the frames t of an interval, plus the parts that were not read."""

    def __init__(self, chart, clock, jump, bpm, offset, span, t):
        self.clock, self.jump, self.span, self.t = clock, jump, span, t
        self.half = lru_cache(maxsize=None)(lambda njs, own: jump_profile(
            bpm, njs, offset if own is None else own)["halfSeconds"])
        custom = chart.get("customData") or {}
        self.library = custom.get("pointDefinitions") or {}
        self.lanes, self.paths, self.colours = {}, {}, {}
        self.links, self.parents, self.missed = defaultdict(list), {}, []
        self.frames = lru_cache(maxsize=64)(lambda parent: parent.world(t, np.arange(len(t))))
        events = sorted(custom.get("customEvents") or (), key=lambda e: e["b"])
        for e in events:
            self.event(e, clock.second(e["b"]))
        for lane in (*self.lanes.values(), *self.paths.values(), *self.colours.values()):
            lane.close()
        self.prefabs(events)
        self.shapes = []
        for i, item in enumerate(custom.get("environment") or ()):
            if "geometry" in item:
                if item.get("active") is not False:
                    self.add(f"environment[{i}]", item.get("track"), lambda name, item=item: Solid(
                        self, name, item, single(item.get("track")), self.mesh(item["geometry"])), item)
            elif self.moved(item):
                self.miss("Built-in structures that were switched on, moved, resized or copied",
                          "Their shape is not in the chart", item.get("id", "?"))
        for i, row in enumerate(custom.get("fakeObstacles") or ()):
            self.add(f"fakeObstacles[{i}]", (row.get("customData") or {}).get("track"),
                     lambda name, row=row: self.wall(name, row), row)
        for key in ("fakeColorNotes", "fakeBombNotes", "fakeBurstSliders"):
            for i, row in enumerate(custom.get(key) or ()):
                _, hit, held, half = self.flight(row, row.get("tb", row["b"])-row["b"])
                self.miss("Decorative notes and bombs", "Only shapes and walls are read", f"{key}[{i}]",
                          hit-half-LEAD, hit+held+half)

    def event(self, e, start):
        kind, d = e["t"], e.get("d") or {}
        # The tempo at the start counts for the whole event.
        length = (d.get("duration") or 0)/self.clock.r[max(0, bisect_right(self.clock.b, e["b"])-1)]
        if kind in ("AnimateTrack", "AssignPathAnimation"):
            group = self.lanes if kind == "AnimateTrack" else self.paths
            for track in names(d.get("track")):
                if kind == "AnimateTrack" and "color" in d:
                    self.colours.setdefault(track, Lane("color", self.library)).add(start, length, d)
                for prop in MOVES & d.keys():
                    lane = group.get((track, prop))
                    if lane is None:
                        lane = group[track, prop] = Lane(prop, self.library)
                    lane.blended |= bool(length and lane.rows)
                    lane.add(start, length, d)
        elif kind == "AssignTrackParent":
            for child in names(d.get("childrenTracks")):
                self.links[child].append((start, d, bool(d.get("worldPositionStays"))))
        elif kind in SCREEN:
            self.miss(SCREEN[kind], "Not part of any readable shape", kind, start,
                      start+length if kind == "Blit" else math.inf)

    def prefabs(self, events):
        """Vivify objects from creation to removal. An open end lasts to the end of the song."""
        gone = [(e["b"], names((e.get("d") or {}).get("id"))) for e in events if e["t"] == "DestroyObject"]
        for e in events:
            if e["t"] == "InstantiatePrefab":
                d = e.get("d") or {}
                end = next((b for b, ids in gone if b >= e["b"] and d.get("id") in ids), None)
                self.miss("Vivify objects", "Their shape is inside the bundle. stage_backdrop.py looks for notes it covers and draws both with --look SECONDS", d.get("id") or d.get("asset", "?"),
                          self.clock.second(e["b"]), math.inf if end is None else self.clock.second(end))

    def mesh(self, geometry):
        if geometry.get("type") not in MESH:
            raise Unread(f"Unknown shape type {geometry.get('type')}")
        return MESH[geometry["type"]]

    def flight(self, row, beats):
        """Speed in metres a second, hit time, length and half the jump in seconds."""
        cd = row.get("customData") or {}
        njs, offset = cd.get("noteJumpMovementSpeed"), cd.get("noteJumpStartBeatOffset")
        half = self.jump["halfSeconds"]
        if njs is not None or offset is not None:
            half = self.half(self.jump["njs"] if njs is None else njs, offset)
        hit = self.clock.second(row["b"])
        return self.jump["njs"] if njs is None else njs, hit, self.clock.second(row["b"]+beats)-hit, half

    def wall(self, name, row):
        """A wall, or nothing when its whole flight lies outside the interval."""
        njs, hit, held, half = self.flight(row, row.get("d", 0))
        if (hit-half-LEAD < self.span[1] and hit+half+held >= self.span[0]
                or any((track, "time") in self.lanes for track in names((row.get("customData") or {}).get("track")))):
            return Wall(self, name, row, njs, hit, held, half)

    def moved(self, item):
        """False for structures that are only switched off, or shrunk to nothing and back."""
        if item.get("active") is False and not item.get("duplicate"):
            return False
        used = [p for p in PLACE if p in item]
        tracks = names(item.get("track"))
        lanes = [(p, self.lanes[t, p]) for t in tracks for p in PLACE if (t, p) in self.lanes]
        if item.get("duplicate") or item.get("active") or set(used)-{"scale"} or any(
                p != "scale" for p, _ in lanes) or any(t in self.links for t in tracks):
            return True
        try:
            sizes = [triple(item["scale"], "scale")] if used else []
            sizes += [v for _, lane in lanes for i in range(len(lane.rows)) for v in lane.keys(i)[1]]
        except Unread:
            return True
        return any(v not in ([0, 0, 0], [1, 1, 1]) for v in sizes)

    def link(self, track):
        """The parent of a track, with the time it took over."""
        rows = self.links.get(track)
        if not rows:
            return None
        if len(rows) > 1:
            raise Unread("A track that changes its parent")
        start, d, stays = rows[0]
        if id(d) not in self.parents:
            self.parents[id(d)] = "A track that carries itself"
            try:
                self.parents[id(d)] = Solid(self, "parent", d, d.get("parentTrack"), born=start)
            except Unread as err:
                self.parents[id(d)] = str(err)
        parent = self.parents[id(d)]
        if isinstance(parent, str):
            raise Unread(parent)
        if stays and parent.link:
            raise Unread("worldPositionStays below another parent")
        return start, parent, stays

    def below(self, track, top):
        """Whether one of these tracks is top or hangs below it."""
        seen, rows = set(), names(track)
        while rows:
            if top in rows:
                return True
            seen.update(rows)
            rows = [p for n in rows for _, d, _ in self.links.get(n, ()) for p in names(d.get("parentTrack")) if p not in seen]
        return False

    def carry(self, link, t, at, axes, spot):
        """Move local axes and positions along with the parent."""
        if link:
            start, parent, _ = link
            on = t >= start
            if on.any():
                m, p = parent.world(t[on]) if at is None else (x[at[on]] for x in self.frames(parent))
                axes[on], spot[on] = m@axes[on], (m@spot[on][:, :, None])[:, :, 0]+p
        return axes, spot

    def add(self, name, track, make, source=None):
        """Name a shape after its track, or after its place in the chart. The source is its entry there."""
        name = "+".join(names(track)) or name
        try:
            shape = make(name)
            if shape:
                shape.source = source
                self.shapes.append(shape)
        except Unread as err:
            self.miss("Shapes", str(err), name)
        except (KeyError, TypeError, ValueError, IndexError, AttributeError) as err:
            self.miss("Shapes", f"Unexpected data, {type(err).__name__} {err}", name)

    def miss(self, what, why, name, start=-math.inf, end=math.inf):
        self.missed.append((what, why, str(name), start, end))

    def unread(self, prefix=""):
        """The parts not read within the interval, grouped by reason."""
        rows, span = defaultdict(list), self.span
        for what, why, name, start, end in self.missed:
            if start < span[1] and end > span[0] and name.startswith(prefix):
                rows[what, why].append((name, max(start, span[0]), min(end, span[1])))
        return [dict(what=what, why=why, count=len(found), names=sorted({f[0] for f in found})[:3],
                     seconds=[round(min(f[1] for f in found), 3), round(max(f[2] for f in found), 3)])
                for (what, why), found in rows.items()]


def pictured(chart, clock, jump, bpm, offset, t, plain=(1, .19, .19, 1)):
    """Every readable shape and wall at the increasing times t, to draw it. Also the scene, for what was not read.
    A row holds the frame, the middle, three half axes, the colour with its opacity, the place of the type in MESH,
    plus 10 when light falls on it, and the place of the shape in scene.shapes. plain is the colour of a wall without its own."""
    custom = chart.get("customData") or {}
    scene = Scene({**chart, "customData": {**custom, "fakeObstacles": []}}, clock, jump, bpm, offset, (t[0], t[-1]), t)
    for key, rows in (("obstacles", chart.get("obstacles")), ("fakeObstacles", custom.get("fakeObstacles"))):
        for i, row in enumerate(rows or ()):
            track = (row.get("customData") or {}).get("track")
            _, hit, held, half = scene.flight(row, row.get("d", 0))
            # Most walls of a song are not up at any of a few seconds.
            if bisect_left(t, hit-half-LEAD) < bisect_right(t, hit+held+half) or any(
                    (x, "time") in scene.lanes for x in names(track)):
                scene.add(f"{key}[{i}]", track, lambda name, row=row: scene.wall(name, row), row)

    def tint(own, tracks, at, path=None):
        """The colour at the times at. An animated one replaces the colour of the object."""
        out = np.tile(np.array([*own, 1][:4], dtype=float), (len(at), 1))
        moving = np.ones((len(at), 4)) if path is None else path
        known = np.full(len(at), path is not None)
        for track in tracks:
            if track in scene.colours:
                v, on = scene.colours[track].at(at)
                moving[on] *= v[on]
                known |= on
        out[known] = moving[known]
        return out

    found, index, types = [], np.arange(len(t)), list(MESH)
    for n, shape in enumerate(scene.shapes):
        try:
            use, spot, axes = shape.pose(t, index)
            if not len(use):
                continue
            at = t[use]
            if isinstance(shape, Wall):
                own = shape.source.get("customData") or {}
                path = (own.get("animation") or {}).get("color")
                if path is not None:
                    path = Table("color", [points(path, scene.library, "color")]).at(
                        np.zeros(len(use), dtype=int), np.clip((at-shape.jump)/shape.flight, 0, 1))
                colour, kind = tint(own.get("color") or plain, names(own.get("track")), at, path), 0
                # A wall is a bright frame around a faint middle. A thin one is all frame.
                colour[:, 3] = (.35+.65*np.clip(colour[:, 3], 0, 1))*shape.product("dissolve", at, [1])[:, 0]
            else:
                look = shape.source["geometry"].get("material") or {}
                look = (custom.get("materials") or {}).get(look, {}) if isinstance(look, str) else look
                shader = look.get("shader") or "Standard"
                colour = tint(look.get("color") or (1, 1, 1), names(look.get("track")), at)
                colour[:, 3] = np.clip(colour[:, 3], .1, 1) if shader == "TransparentLight" else 1   # Elsewhere this is glow.
                kind = types.index(shape.source["geometry"]["type"])+10*(shader == "Standard")
        except (ArithmeticError, IndexError, KeyError, TypeError, ValueError) as err:
            scene.miss("Shapes", str(err) if isinstance(err, Unread) else f"Unexpected data, {type(err).__name__} {err}", shape.name)
            continue
        found.append(np.column_stack((use, spot, axes.transpose(0, 2, 1).reshape(-1, 9), colour, np.full(len(use), kind), np.full(len(use), n))))
    return np.concatenate(found) if found else np.zeros((0, 19)), scene
