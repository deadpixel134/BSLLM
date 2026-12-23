"""Plan one audible part for a prop, then compare independent render observations.

This module neither transcribes audio nor edits charts. See references/musical-objects.md.
Each input describes one attack. Overlap different notes for chords. Clock is stage_cues.Clock.
"""
import math
import re


def _real(value, name):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(f"Expected a finite number for {name}")
    return value


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def note(name):
    """Scientific pitch spelling, 12-TET. White-key centre C4=0; bottom treble line E4=0."""
    if not isinstance(name, str):
        raise ValueError("Supply a spelled note such as Eb4")
    value = name.strip().replace("♯", "#").replace("♭", "b")
    match = re.fullmatch(r"([A-Ga-g])([#b♮]?)(-1|[0-9])", value)
    if not match:
        raise ValueError("Use A-G with an optional single # or b, and an octave (-1 to 9)")
    letter, modifier, octave = match.groups()
    rank = "CDEFGAB".index(letter.upper())
    delta = {"b": -1, "": 0, "♮": 0, "#": 1}[modifier]
    midi = 12 * (int(octave) + 1) + (0, 2, 4, 5, 7, 9, 11)[rank] + delta
    if not 0 <= midi <= 127:
        raise ValueError("Note outside the MIDI range")
    octaves, pc = divmod(midi - 60, 12)
    key_x = 7 * octaves + (0, .5, 1, 1.5, 2, 3, 3.5, 4, 4.5, 5, 5.5, 6)[pc]
    # The written letter determines the staff step even for Cb, B#, E# and Fb.
    # delta is the effective alteration, not an instruction to print a sign every time.
    step = 7 * (int(octave) - 4) + rank - 2
    return {"key": midi, "key_x": key_x, "black": pc in (1, 3, 6, 8, 10), "staff": [step, delta]}


def plan(cues, clock, *, part, evidence, offset=0):
    """Convert one phrase from source seconds to installed audio seconds and v3 beats.
    b and duration suit one animation event. It ends at off even across a tempo change.

    Each row contains start, end and one of note, level or pulse=True. Level is an
    ordinal height. Pulse represents timing only. Gaps are silent. Use independent
    plans for other parts.
    """
    if not _text(part) or not _text(evidence):
        raise ValueError("Identify the audible part and the basis for this resolution")
    offset = _real(offset, "offset")
    mode, out, busy = None, [], {}
    for i, row in enumerate(cues):
        kinds = [k for k in ("note", "level", "pulse") if isinstance(row, dict) and k in row]
        if len(kinds) != 1:
            raise ValueError("Use exactly one of note, level or pulse per attack")
        if mode and kinds[0] != mode:
            raise ValueError("Use a separate phrase when changing the precision")
        mode = kinds[0]
        a, b = (_real(row.get(k), k) for k in ("start", "end"))
        on, off = round(a + offset, 7), round(b + offset, 7)
        if not (0 <= a < b and 0 <= on < off) or (out and on < out[-1]["on"]):
            raise ValueError("Check the attack order, release and offset")
        beat, duration = clock.span(on, off)
        if duration <= 0:
            raise ValueError("Indistinguishable event boundaries")
        if mode == "note":
            info = note(row["note"])
            marker = info["key"]
        elif mode == "level":
            marker = _real(row["level"], "level")
            info = {"level": marker}
        else:
            if row["pulse"] is not True:
                raise ValueError("Specify pulse=True for timing without pitch")
            marker, info = True, {}
        if on < busy.get(marker, -1):
            raise ValueError(f"Overlapping state on the same indicator at attack {i}")
        busy[marker] = off
        out.append({"on": on, "off": off, "b": beat, "duration": duration, **info})
    if not out:
        raise ValueError("Select an audible phrase first")
    return {"part": part, "evidence": evidence, "mode": mode, "events": out}


def _location(item, view):
    if view == "pulse":
        return True
    value = item.get(view)
    if view == "key":
        if type(value) is not int or not 0 <= value <= 127:
            raise ValueError("Read back the actual key index, including its octave")
    elif view == "staff":
        if not (isinstance(value, (list, tuple)) and len(value) == 2
                and all(type(v) is int for v in value) and value[1] in (-1, 0, 1)):
            raise ValueError("Read back [written step, effective alteration]")
        value = tuple(value)
    else:
        value = _real(value, "level")
    return value


def audit(phrase, observed, *, view, tolerance_ms):
    """Compare active intervals in game seconds, one row per sounding mark.

    The caller reads key/step/level from final geometry, independently of event IDs.
    A held mark does not count twice. An old trail is not active unless it still looks active.
    """
    allowed = {"note": ("key", "staff"), "level": ("level",), "pulse": ("pulse",)}
    if view not in allowed.get(phrase["mode"], ()):
        raise ValueError("Use only the musical detail that was established")
    tolerance = _real(tolerance_ms, "tolerance_ms")
    if tolerance < 0:
        raise ValueError("Tolerance must be nonnegative")

    def extract(row):
        start, end = (_real(row.get(k), k) for k in ("on", "off"))
        if not 0 <= start < end:
            raise ValueError("Check observation boundaries")
        return start, end, _location(row, view)

    expected = [extract(row) for row in phrase["events"]]
    seen = [extract(row) for row in observed]
    remaining = set(range(len(seen)))
    problems, matches = [], []
    # A visible release and a new attack on a repeated key must be distinguishable.
    # Group by mark so chord ordering never determines which notes match.
    last = {}
    for j in sorted(remaining, key=lambda k: seen[k][:2]):
        start, end, mark = seen[j]
        if mark in last and start < seen[last[mark]][1]:
            problems.append({"kind": "overlap", "observed": j, "previous": last[mark], view: mark})
        last[mark] = j
    for i, (a, b, location) in enumerate(expected):
        near = [j for j in remaining if seen[j][2] == location
                and round(abs(seen[j][0] - a) * 1000, 5) <= tolerance]
        if not near:
            problems.append({"kind": "missing", "expected": i, "on": a, view: location})
            continue
        j = min(near, key=lambda k: (seen[k][0], abs(seen[k][1] - b), k))
        remaining.remove(j)
        on, off, _ = seen[j]
        result = {"expected": i, "observed": j, "attack_ms": round(1000*(on-a), 5),
                  "release_ms": round(1000*(off-b), 5)}
        matches.append(result)
        if abs(result["release_ms"]) > tolerance:
            problems.append({"kind": "release", **result})
    for j in sorted(remaining):
        a, b, loc = seen[j]
        problems.append({"kind": "extra", "observed": j, "on": a, "off": b, view: loc})
    return {"part": phrase["part"], "view": view, "expected": len(expected), "observed": len(seen),
            "matches": matches, "issues": problems}
