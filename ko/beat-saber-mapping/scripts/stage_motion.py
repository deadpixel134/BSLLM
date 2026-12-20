"""Dependency-free note jump profile. A kinematic origin is not a visibility threshold."""
from stage_cues import clean, require


def jump_profile(bpm, njs, offset=0., *, player_offset=0., jump_distance=None, height_offset=0.):
    """BSManager 1.40.7, stationary standard play. Distances describe motion, not visibility."""
    bpm, njs, offset, player_offset, height_offset = map(clean, (bpm, njs, offset, player_offset, height_offset))
    require(bpm > 0 and njs > 0, "Expected positive initial BPM and NJS")
    if jump_distance is not None:
        require(clean(jump_distance) > 0 and not player_offset, "Choose a full replay JD or a player beat offset")
        half = jump_distance / (2*njs)
        source = "full_jump_distance"
    else:
        beats = 4.
        while beats * (60/bpm)*njs > 18-.001:
            beats *= .5
        half = max(.25, beats+offset+player_offset)*60/bpm
        source = "map_plus_player_offset" if player_offset else "map_default"
    start = .65+njs*half
    return dict(source=source, njs=njs, halfSeconds=half, jumpStartM=start, hitM=.65,
                leadSeconds=.5, approachStartM=start+100, heightOffsetM=height_offset)


def map_jump(info, diff, chart, **settings):
    """Build the jump for this Info row. Use Clock separately for note times."""
    require(not chart.get("njsEvents") and not chart.get("rotationEvents")
            and not info.get("_shuffle"), "Resolve changing NJS, rotation or shuffle manually")
    return jump_profile(info["_beatsPerMinute"], diff["_noteJumpMovementSpeed"],
                        diff.get("_noteJumpStartBeatOffset", 0), **settings)
