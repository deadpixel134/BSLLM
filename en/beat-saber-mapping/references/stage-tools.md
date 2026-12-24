# Choose the smallest useful check

Run commands from the directory containing SKILL.md, preferably with Python 3.12 or newer. The [example preview](stage-focus.md#preview-a-phrase-without-xr) works with the Python standard library alone. The basic workflow needs no local map collection, headset or XR toolkit. Keep source media and private paths outside the map ZIP. Check availability before installing anything.

| Task | Additional requirements |
| --- | --- |
| [Stage decisions](stage-review.md) without downloads, [layout and export](stage-scene.md), SVG, environment inspection, [variant inventory](stage-readability.md), chart checks | Python standard library |
| [Review files](quality.md) | Standard library for SVG, Pillow or FFmpeg for raster images, FFmpeg for video |
| Time-ordered frames and scene comparisons | NumPy and Pillow, plus FFmpeg for audio and video files |
| Video acquisition | yt-dlp executable or Python module (`yt_dlp`), Deno or Node for YouTube, ffprobe on PATH or via `FFPROBE`, FFmpeg for merging separate streams |
| [Practice Lightshow](../scripts/stage_demo.py) and [audio level](audio-levels.md) | FFmpeg. Every tool looks in the `FFMPEG` environment variable, PATH and `C:/ffmpeg/bin` on Windows, so look there too when you call it by hand. Use a build with libvorbis for encoding and ebur128 for measurement. |
| [Projection](../scripts/stage_sight.py), caption sampling, motion reviews, `stage_variants --span` | NumPy |
| [Local video alignment](../scripts/stage_sync.py), `map_loudness --compare` | FFmpeg, NumPy and SciPy |
| [Empty background and built-in light candidates](stage-focus.md#fix-empty-background-or-built-in-lights-only-under-these-conditions) | Unity 2021.3 on Windows, NumPy, SciPy and Pillow, plus UnityPy to read environments. Without them report the result as unverified. |
| [Map installation](install.md) | Windows and an explicitly selected game directory |

## Fetch assigned references

For unattended production, prepare the [original request and working list](stage-review.md) and run `python -B scripts/stage_review.py DIR --init --unattended` before listening. Use `python -B scripts/stage_review.py DIR --fetch` for retries. If downloads are prohibited, use `--init` alone and retry local files with `--refresh` alone. The [media helper](../scripts/stage_media.py) uses ffprobe to check for a timed video stream and audio. Watch the footage to confirm the content. The helper reuses verified downloads and attached local files. Downloads go in `stage-media` beside the ZIP directory. With `DIR` set to `project/dist`, look in `project/stage-media`.

## Try an original 18-second exercise

```sh
python -B scripts/stage_demo.py --out two-shores
python -B scripts/stage_audit.py two-shores/before/ExpertPlusLightshow.dat two-shores/stage/ExpertPlusLightshow.dat --end 16
python -B scripts/stage_sight.py two-shores/before/ExpertPlusLightshow.dat two-shores/stage/ExpertPlusLightshow.dat --span 0 16
```

Use a fresh folder. [stage_cues](../scripts/stage_cues.py) builds timed geometry. [stage_lettering](../scripts/stage_lettering.py) adds a short Korean lettering exercise. Listen for the response that lasts across the tempo change. [stage_audit](../scripts/stage_audit.py) compares the authored layer with the baseline. The last command needs NumPy. This demonstration contains no playable notes. Check the real incoming notes on each final chart.

For ordinary depth tests, the screen first checks angular overlap, then projects only the scenery up to each note or HUD back face. A hit found only past that face counts as `noteBehind` or `hudBehind`. Set `--overlay` for materials drawn over nearer objects. Tilted shapes are compared by their real outline, not by the upright frame around it.

**`judged` is `all` when every shape and wall in the interval was read. With `part`, nothing listed in `unread` was looked at.** The check follows shapes without a track, parent tracks, rotations, easings, tempo changes and wall paths [as the game does](../scripts/stage_shapes.py). It cannot read Vivify objects, built-in structures that were switched on or moved, decorative notes, or keys the game works out while playing. For Vivify bundles, [stage_backdrop.py](stage-focus.md#fix-empty-background-or-built-in-lights-only-under-these-conditions) looks at the notes and the scenery together. `unread` gives the kind, reason, count, a few names and the time range. Report them as unverified and never as a pass. Exit code 3 means no shape could be read. In `findings`, a track with equal `noteOcclusion` and `preJumpOcclusion` counts covers notes only before their jump, as distant backdrops usually do.

Add `--motion` for anything that moves or grows sideways. `edgePasses` then lists when a left or right edge crossed an incoming cue in front of it, also between two samples. One row joins all five viewpoints. Crossings during the jump come first, and `preJump` marks those that happen only before it. A long list keeps one row for each of its first 15 tracks and `notShown` counts the rest. Narrow it with `--prefix` or print every row with `--all`. [stage_variants](../scripts/stage_variants.py) `--span` runs the same check on every difficulty and keeps 5 tracks each.

`--near` and `--far` select the note approach. `cameraDepth.boundsM` gives the forward depth range of sampled stage boxes. With known camera planes, add `--camera-clip NEAR_M FAR_M` to locate affected tracks and times. `Outside` marks a whole box beyond a plane, `Crossing` a partial intersection. Unknown planes leave `checked` false. Compare stereo depth after enlarging and moving scenery back. Check Vivify meshes, shaders and runtime camera changes separately.

## Functions and audit conditions

Use this table instead of opening the source. Times are seconds of the recording, lengths are meters and colors are `(r, g, b)` from 0 to 1. A motion ends at the second you gave even across a tempo change.

| Call | Use |
| --- | --- |
| `Clock(bpm, changes=(), zero=0)` | `changes` lists `{"b", "m"}` like `bpmEvents`. Convert with `beat(second)` and `second(beat)`. For motion you write yourself use the start beat and `duration` from `span(start second, end second)`. The game measures length by the tempo at the start, so across a change it differs from the distance in beats. `reach(start beat, duration)` gives the beat where it ends. |
| `light(sec, group, rgb=None, intensity=1)` | Groups 0 to 4. Without `rgb` the group turns off. |
| `spin(sec, side, speed=0, clockwise=True)` | `side` is 2 or 3, speed 0 to 4. 0 stops it. |
| `shape(name, pos, size, rgb, envelope, roll=0, path=None, primitive="Cube", *, anchor=(0.5, 0.5))` | `envelope` rows are `(second, scale)` or `(second, x, y, z scale)`, 0 at both ends. `path` rows are `(second, x, y, z)` and start at `pos`. `primitive` is `Cube` or `Sphere`. |
| `ribbon(name, pos, size, rgb, envelope, roll=0, offsets=None)` | `envelope` rows are `(second, 0 to 1)`, 0 at both ends. Start at beat 6 or later. `offsets` rows are `(second, dx, dy, dz)`. |
| `prefab(name, asset, start, end, position=(0, 0, 0))` | `asset` is an `assets/….prefab` entry of the bundle. |
| `surface(asset, start, end, curves)` | Changes Float properties of an `assets/….mat`. `curves` is `{"_Name": [(second, value), …]}`, 0 at both ends. |
| `lettering(stage, label, line, start, end, rgb, …)` | From `stage_lettering`. Split a line when total width × `height` exceeds 28. |
| `layer()`, `requirements()`, `merge(chart)` | Return the authored part, the needed mods and a new merged chart. |

`stage_audit.py before.dat after.dat` needs the same filename in two folders, each with an `Info.dat`. **When chart and stage are made side by side, give the chart worker's folder first, as it is, with `--draft-info`.** Its Info.dat has a temporary environment and preview, which stop the audit without that option. Difficulty, NJS, jump offset, tempo and audio must still match, and every other difference is listed under `infoChanges`. The audit checks that

- notes, walls, BPM events and existing effects are unchanged
- lights (including fades and transitions) and laser spins are off at the end, and shapes and prefabs disappear. Ring rotations (`et=8`) are individual triggers with no off command. Check each entry in `unverifiedLights` separately by type (`et`), value (`i`) and beat (`b`).
- used mods are declared in `Info.dat` and occupied light groups stay untouched
- `_songTimeOffset` is 0. Otherwise compare the beats separately
- with Vivify, the [`bundle-check.json`](#build-a-vivify-bundle-in-linear-color) given with `--proof` belongs to that bundle, and every material shows and hides

Errors starting with `Unsupported …` or `Review …` mean that **this tool cannot check that form**. They are no verdict of a defect. Do not change the stage just to pass. Check parts made without `Stage` with `stage_review.py` and on the picture, and leave what you did not see as unverified.

**Before saving `ready`** do the following.

1. Build a trial ZIP in a new folder and get it through `python -B scripts/stage_review.py DIR --inspect 7 --packages THAT_FOLDER` (song 7). A role that is not `ready` yet and a star estimate that belongs to the merged file only appear in `waiting` and block nothing. If there is no chart yet, write `--inspect` in `--next` and the lead runs it first, right after merging.
2. Look at moving objects and lyrics of two or more lines at full size. Fix whatever pokes through, floats or smears, and lettering that the game's structures cover or the color behind it swallows. Look at things with an edge, such as light shafts, bands and star fields, with `--vfov 100` too. A headset shows more than the usual picture and the end can look cut with a knife. Fade it out or extend it beyond the view.
3. Remove spinning rings, lights in front and people that are still there, or note the reason. For rings and lights that do not cover [a stage of lyrics or objects](stage-review.md#choose-what-carries-the-song), “the game's environment stays as it is” is enough. Compare every passage you covered once more with the view without that picture.

## Build a Vivify bundle in linear color

The game renders in linear color. Colors chosen in a Gamma project can look brighter and washed out in game.

- In a new project set `PlayerSettings.colorSpace = ColorSpace.Linear` before importing assets. Read it again right before building and stop if it differs.
- For an existing tool or bundle, read `m_ActiveColorSpace` in `ProjectSettings/ProjectSettings.asset` (0 Gamma, 1 Linear). If it is Gamma, fix the project, rebuild every bundle made with it and set the colors again. Colors of a bundle with unknown settings are unverified.
- Choose colors from a linear render. Unity converts material Color properties and sRGB textures. Colors written in shaders, vectors, global colors and vertex colors may pass through unchanged. Convert only those, once.
- `--final` does not check the color space. Record it as `colorSpace` in the report below.

**Put only [the chosen center](stage-review.md#choose-what-carries-the-song) into the bundle.** When lyrics or objects carry the song, build no sky, ground or room.

**After building, let the script reopen the bundle with its CRC and write what it confirmed to `bundle-check.json`.** Use this one file for the [handoff](handoffs.md#divide-the-work) and for `stage_audit.py --proof`.

```json
{"sha256":"SHA-256 of the bundle file","crc":305419896,"colorSpace":"Linear","platform":"StandaloneWindows64","loaded":true,"supported":true,"materialsLinked":true,"resets":true,"floatProperties":["_Clock","_Presence"],"entries":["assets/lantern/stage.prefab","assets/lantern/world.mat","assets/lantern/letter.mat"]}
```

```text
python -B scripts/stage_audit.py "A/chart/ExpertPlusStandard.dat" "A/ExpertPlusStandard.dat" --draft-info --proof "A/bundle-check.json" --end 130
```

**Write `true` only for what Unity confirmed.** `entries` lists every path of the reopened bundle, `floatProperties` the Float properties the chart changes. `loaded` means it reopened with the CRC, `supported` that every shader is supported, `materialsLinked` that the prefab uses the very materials in `entries`, and `resets` that those properties default to 0. More fields are fine.

The audit covers one prefab and materials changed through Float properties that start and end at 0. Each material in `entries` must show and hide with `_Presence`. Check other structures separately.

## Align the source and check the exported stage

```sh
python -B scripts/stage_sync.py song.egg authorized.mp4 --anchors
python -B scripts/vivify_review.py Map.zip ExpertPlusStandard.dat
```

At normal speed, add `videoMinusAudio` to the song time. The video clock retains a late audio start and timestamp gaps. Automatic comparisons use each measured interval from its start up to, but excluding, its end. Check the beginning, middle and end by eye and ear. Repeated loops can match the wrong occurrence. Distinguish a constant lead-in from drift and local cuts. The second command applies to a finished Vivify map. Review the [package findings](../scripts/vivify_review.py) against the intended characteristic, dependencies, bundle and game version.

When changing the environment, first validate the switch against the original. Save a copy using the new environment **before** adding effects. Then use that copy as the baseline for `--span`. Keep both comparisons. Separate checks for [light wiring](stage-focus.md#keep-the-lights-and-lasers), [per-difficulty depth](stage-readability.md), projected obstructions and the rendered game answer different questions.
