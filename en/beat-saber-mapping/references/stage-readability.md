# Check approach and visibility

Plan clear swings, note approaches, HUD and lettering. Preserve gameplay and jump settings during visual edits. Once merged, run one geometric pass across each chart.

- Use tempo changes, NJS and jump offsets to trace notes from pre-jump through the hit. Project translated, rotated and scaled bounds at matching times. Flag only overlap in front of notes or the HUD, including depth crossings. Keep central scenery behind notes.
- For supported additions use [stage_sight](stage-tools.md) with `--near 0.65 --motion`, and for Vivify bundles [stage_backdrop](stage-focus.md#fix-empty-background-or-built-in-lights-only-under-these-conditions). Use real bounds for custom meshes. Identify unmodelled video, bloom and shaders. Verify suspected obstructions locally before changing the stage.

**Use the diagnostics below only as needed.** If the next arrow appears late or a dodge cue disappears, inspect timing and depth locally. If lettering blends into the background, check contrast and exposure. Reserve per-eye projection, frame analysis and layer toggles for suspected problems or specific requests. Adjust only confirmed obstructions.

## Read the package first

```sh
python -B -S scripts/stage_variants.py Map.zip
python -B -S scripts/stage_variants.py Revised.zip --before Original.zip
python -B -S scripts/stage_variants.py Revised.zip --before Original.zip --environment BigMirrorEnvironment --group structure
```

The [variant inspector](../scripts/stage_variants.py) accepts a map folder, a v2 Info.dat path or a flat ZIP with v3 difficulties. Use the final form only for an intentional switch with those exact removals. Repeat `--group` for each selected structural group. Omit it for an unmodified environment. Check effect IDs, controller paths and retained events [separately](stage-focus.md#keep-the-lights-and-lasers).

The [fixed-view movement model](../scripts/stage_motion.py) places the hit at 0.65 m and the jump start at `0.65 + NJS × halfSeconds`. A full jump distance gives `0.65 + JD/2`. It also models 100 m of travel in the preceding 0.5 s. The first motion, start of the jump and first visible frame are distinct. Equal start depths still require individual checks because the notes and times may differ. Review changing NJS, shuffle, rotation and custom trajectories outside this model.

After adjusting brightness or opacity, briefly hide the notes. Look for a broken horizon or a fixed dark patch in the middle. Restore the notes and compare both versions at the same moment. Correct the specific bright source or passage when needed. Preserve scenery that lies behind the notes.

## When one block hides the next cut

Use [stage_notes.py](../scripts/stage_notes.py) with NumPy, v2 Info and v3 charts. Set the height in `python -B scripts/stage_notes.py Map.zip --eye 1.6` to match the view. It marks frames when an earlier block or bomb covers the centre or arrow tip in any of five views. Dots have only a centre.

Compare the moment around `lastCover` with `earlierClearWindow` at normal speed. An empty list means no clear sample before the last overlap. The longest interval (`longestClearWindow`) can also come afterwards. `finalMs` runs from the first clear sample after the last overlap to the hit. A short final interval can work if the direction is clear earlier. Revisit an unexpected switch when both windows are short. Preserve the rhythm and compare entry and recovery.

These estimates use boxes and intended directions during the jump. Check actual spin, walls, arcs, body movement and `unsampled` notes separately. Use the times to choose a passage to review. Never remove notes automatically or infer safety.

## Align a cropped render before combining layers

Check the original target size, vertical field of view, eye height, crop and start time for a fixed forward camera. Placing an upper crop at the centre of a new frame can make clear text look obstructed. Restore the original principal point and scale. If calibration is missing or the camera moves, re-render from the same viewpoint or inspect the layers separately and leave occlusion unresolved.

The [projection tool](../scripts/stage_projection.py) places note markers for each v3 chart with v2 Info on a matching render. Use FFmpeg, NumPy and Pillow.

~~~sh
python -B scripts/stage_projection.py Map.zip stage.mp4 sample --size 1280 960 --crop 0 400 1280 560 --vfov 60 --eye 1.55 --offset 0 --seconds 32.5 61
~~~

Add `--contrast` to that command to check bright backgrounds. From a render without notes it samples up to eight frames per second, from jump start to 2.7 m. It flags bright or busy edges and colours close to the example blocks. See `contrast` in `projection.json` for sampled versus total notes and suggested frames. Crops and sampling can miss motion. Arrows show intended cuts. Actual rotation, skins and bloom may differ. Check the passage again at native size and normal speed.

Give the full render size. The optional crop uses left, bottom, width and height in native pixels from the lower left. Offset is clip seconds minus song seconds. Align edits separately. Keep a centred, level camera and the original scale. For different stages, repeat `--chart filename.dat` only for the charts matching this render and inspect each stage separately. Compare actual frame times in `projection.json` with the samples. Grey denotes unrecorded space. The boxes approximate note faces. Check arrow rotation, occlusion order, glow and reading time in the actual scene.

## Inspect motion and captions

```sh
python -B scripts/stage_variants.py Revised.zip --before Original.zip --span 32 60 --fps 120 --strict
python -B scripts/stage_sight.py old/ExpertPlus.dat new/ExpertPlus.dat --span 32 60 --near 0.65 --motion
python -B scripts/stage_readability.py samples.json --strict
```

Use NumPy for projection. The first two windows above use audio seconds. For an environment change, first check its switch separately. Project additions against a baseline that already uses the new environment, or add `--draft-info` when the baseline is the chart worker's folder. Supply a corresponding Info.dat beside each DAT. `--before` alone checks bindings and gameplay. `--span` compares the shapes and walls of every difficulty with its notes. A difficulty that cannot be judged stays as `judged: none` while the others are checked. In strict mode investigate exit 1 for candidates and 2 for invalid input. Exit 3 means nothing could be judged. Everything in [`unread`](stage-tools.md#try-an-original-18-second-exercise), custom shaders, full arc bodies and actual glow require separate inspection. A clean result cannot certify those layers.

Use [stage_sight](../scripts/stage_sight.py) for map defaults first. A matching replay may then supply either `--jump-distance` in metres or `--player-offset` in beats. Keep the observed height and play modifiers separate from the map defaults. Recheck the edited passage in charts sharing the change and restrict any remaining adjustment to its affected variant.

Test upper captions against ceilings, columns and rails **before** raising them. Preserve an alternating left/right response. To pull side text inward, try keeping X fixed while increasing Z. Moving each caption from 13.6 m to 16.6 m at |X|=7.8 m reduces the horizontal angle from about 29.8° to 25.2°. Recover letter size by scaling around the caption's center. Check the support plate, line breaks, dwell, first and last glyph, both eyes and any flat spectator crop.

[stage_readability](../scripts/stage_readability.py) accepts sampled cues. Use the actual projected ink, plate and obstruction data for the same view and time. Report missing geometry explicitly. A panel behind a letter, a foreground rail crossing it and a shader drawn over the panel require different fixes.

## Try a deliberately incomplete input

Save the following as `samples.json`. The four times are entrance, readable start, readable end and exit in seconds. With planned angular bounds alone, `--strict` should return 1. That is the expected warning for an unmeasured environment.

```json
{"cues":[{"id":"answer","placement":"side","times":[1.0,1.2,2.1,2.3],"bounds":[14,-3,20,3]}]}
```

Sample simultaneous captions on a common clock per eye. `captionPairs` shows missing joint coverage (`caption_unsampled`) and candidate intersections (`caption_overlap`) during entry, reading and release. Inspect the first, last and peak contacts frame by frame and at normal speed. Change timing or paths only if ink, backing or afterimages impede the intended reading.

For an actual review provide `frames` across the entrance, hold and release, sampled for each eye with `t`, `eye` (`L` or `R`), `bounds` and observed `inkHidden` and `backingHidden` counts. Use `sample` and `depth_sampler` with scene geometry when available. Do not substitute zero for an unknown obstruction. An identified rear HUD contact can be logged as `hudBehind`. Verify actual overlay behavior separately.
