# Choose the smallest useful check

Run commands from the directory containing SKILL.md, preferably with Python 3.12 or newer. The [example preview](stage-focus.md#preview-a-phrase-without-xr) works with the Python standard library alone. The basic workflow needs no local map collection, headset or XR toolkit. Keep source media and private paths outside the map ZIP. Check availability before installing anything.

| Task | Additional requirements |
| --- | --- |
| [Stage decisions](stage-review.md), [layout and export](stage-scene.md), SVG, environment inspection, [variant inventory](stage-readability.md), chart checks | Python standard library |
| [Practice Lightshow](../scripts/stage_demo.py) and [audio level](audio-levels.md) | FFmpeg on PATH or the `FFMPEG` environment variable. Use a build with libvorbis for encoding and ebur128 for measurement. |
| [Projection](../scripts/stage_sight.py), caption sampling, motion reviews, `stage_variants --span` | NumPy |
| [Local video alignment](../scripts/stage_sync.py), `map_loudness --compare` | FFmpeg, NumPy and SciPy |
| [Map installation](install.md) | Windows and an explicitly selected game directory |

## Try an original 18-second exercise

```sh
python -B scripts/stage_demo.py --out two-shores
python -B scripts/stage_audit.py two-shores/before/ExpertPlusLightshow.dat two-shores/stage/ExpertPlusLightshow.dat --end 16
python -B scripts/stage_sight.py two-shores/before/ExpertPlusLightshow.dat two-shores/stage/ExpertPlusLightshow.dat --span 0 16
```

Use a fresh folder. [stage_cues](../scripts/stage_cues.py) builds timed geometry. [stage_lettering](../scripts/stage_lettering.py) adds a short Korean lettering exercise. Listen for the response that lasts across the tempo change. [stage_audit](../scripts/stage_audit.py) compares the authored layer with the baseline. The last command needs NumPy. This demonstration contains no playable notes. Check the real incoming notes on each final chart.

## Align the source and check the exported stage

```sh
python -B scripts/stage_sync.py song.egg authorized.mp4 --anchors
python -B scripts/vivify_review.py Map.zip ExpertPlusStandard.dat
```

Compare several matching passages at the start, middle and end before transferring screen timings. Repeated loops can match the wrong occurrence. Distinguish a constant lead-in from drift and local cuts. The second command applies to a finished Vivify map. Review the [package findings](../scripts/vivify_review.py) against the intended characteristic, dependencies, bundle and game version.

When changing the environment, first validate the switch against the original. Save a copy using the new environment **before** adding effects. Then use that copy as the baseline for `--span`. Keep both comparisons. Separate checks for [light wiring](stage-focus.md#keep-the-lights-and-lasers), [per-difficulty depth](stage-readability.md), projected obstructions and the rendered game answer different questions.
