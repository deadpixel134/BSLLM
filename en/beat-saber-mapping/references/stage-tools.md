# Choose the smallest useful check

Run commands from the directory containing SKILL.md, preferably with Python 3.12 or newer. The [example preview](stage-focus.md#preview-a-phrase-without-xr) works with the Python standard library alone. The basic workflow needs no local map collection, headset or XR toolkit. Keep source media and private paths outside the map ZIP. Check availability before installing anything.

| Task | Additional requirements |
| --- | --- |
| [Stage decisions](stage-review.md) without downloads, [layout and export](stage-scene.md), SVG, environment inspection, [variant inventory](stage-readability.md), chart checks | Python standard library |
| [Review files](quality.md) | Standard library for SVG, Pillow or FFmpeg for raster images, FFmpeg for video |
| Time-ordered frames and scene comparisons | NumPy and Pillow, plus FFmpeg for audio and video files |
| Unattended video acquisition | yt-dlp executable or Python module (`yt_dlp`), ffprobe on PATH or via `FFPROBE`, FFmpeg for merging separate streams |
| [Practice Lightshow](../scripts/stage_demo.py) and [audio level](audio-levels.md) | FFmpeg on PATH or the `FFMPEG` environment variable. Use a build with libvorbis for encoding and ebur128 for measurement. |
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

For ordinary depth tests, the screen first checks angular overlap, then projects only the scenery up to each note or HUD back face. A hit found only past that face counts as `noteBehind` or `hudBehind`. Set `--overlay` for materials drawn over nearer objects. Between-sample `--motion` estimates still use the full bounds.

`--near` and `--far` select the note approach. `cameraDepth.boundsM` gives the forward depth range of sampled stage boxes. With known camera planes, add `--camera-clip NEAR_M FAR_M` to locate affected tracks and times. `Outside` marks a whole box beyond a plane, `Crossing` a partial intersection. Unknown planes leave `checked` false. Compare stereo depth after enlarging and moving scenery back. Check Vivify meshes, shaders and runtime camera changes separately.

## Functions and audit conditions

Use this table instead of opening the source. Times are seconds of the recording, lengths are meters and colors are `(r, g, b)` from 0 to 1.

| Call | Use |
| --- | --- |
| `Clock(bpm, changes=(), zero=0)` | `changes` lists `{"b", "m"}` like `bpmEvents`. Convert with `beat(second)` and `second(beat)`. |
| `light(sec, group, rgb=None, intensity=1)` | Groups 0 to 4. Without `rgb` the group turns off. |
| `spin(sec, side, speed=0, clockwise=True)` | `side` is 2 or 3, speed 0 to 4. 0 stops it. |
| `shape(name, pos, size, rgb, envelope, roll=0, path=None, primitive="Cube", *, anchor=(0.5, 0.5))` | `envelope` rows are `(second, scale)` or `(second, x, y, z scale)`, 0 at both ends. `path` rows are `(second, x, y, z)` and start at `pos`. `primitive` is `Cube` or `Sphere`. |
| `ribbon(name, pos, size, rgb, envelope, roll=0, offsets=None)` | `envelope` rows are `(second, 0 to 1)`, 0 at both ends. Start at beat 6 or later. `offsets` rows are `(second, dx, dy, dz)`. |
| `prefab(name, asset, start, end, position=(0, 0, 0))` | `asset` is an `assets/….prefab` entry of the bundle. |
| `surface(asset, start, end, curves)` | Changes Float properties of an `assets/….mat`. `curves` is `{"_Name": [(second, value), …]}`, 0 at both ends. |
| `lettering(stage, label, line, start, end, rgb, …)` | From `stage_lettering`. Split a line when total width × `height` exceeds 28. |
| `layer()`, `requirements()`, `merge(chart)` | Return the authored part, the needed mods and a new merged chart. |

`stage_audit.py before.dat after.dat` needs the same filename in two folders, each with an `Info.dat`. It checks that

- notes, walls, BPM events and existing effects are unchanged
- lights and rotation are off at the end, and shapes and prefabs disappear
- used mods are declared in `Info.dat` and occupied light groups stay untouched
- `_songTimeOffset` is 0. Otherwise compare the beats separately

Errors starting with `Unsupported …` or `Review …` mean that **this tool cannot check that form**. They are no verdict of a defect. Do not change the stage just to pass. Check parts made without `Stage` with `stage_review.py` and on the picture, and leave what you did not see as unverified.

## Build a Vivify bundle in linear color

The game renders in linear color. Colors chosen in a Gamma project can look brighter and washed out in game.

- In a new project set `PlayerSettings.colorSpace = ColorSpace.Linear` before importing assets. Read it again right before building and stop if it differs.
- For an existing tool or bundle, read `m_ActiveColorSpace` in `ProjectSettings/ProjectSettings.asset` (0 Gamma, 1 Linear). If it is Gamma, fix the project, rebuild every bundle made with it and set the colors again. Colors of a bundle with unknown settings are unverified.
- Choose colors from a linear render. Unity converts material Color properties and sRGB textures. Colors written in shaders, vectors, global colors and vertex colors may pass through unchanged. Convert only those, once.
- Record the setting as `colorSpace` in the [bundle report](handoffs.md#divide-the-work). `--final` does not check it.

## Align the source and check the exported stage

```sh
python -B scripts/stage_sync.py song.egg authorized.mp4 --anchors
python -B scripts/vivify_review.py Map.zip ExpertPlusStandard.dat
```

At normal speed, add `videoMinusAudio` to the song time. The video clock retains a late audio start and timestamp gaps. Automatic comparisons use each measured interval from its start up to, but excluding, its end. Check the beginning, middle and end by eye and ear. Repeated loops can match the wrong occurrence. Distinguish a constant lead-in from drift and local cuts. The second command applies to a finished Vivify map. Review the [package findings](../scripts/vivify_review.py) against the intended characteristic, dependencies, bundle and game version.

When changing the environment, first validate the switch against the original. Save a copy using the new environment **before** adding effects. Then use that copy as the baseline for `--span`. Keep both comparisons. Separate checks for [light wiring](stage-focus.md#keep-the-lights-and-lasers), [per-difficulty depth](stage-readability.md), projected obstructions and the rendered game answer different questions.
