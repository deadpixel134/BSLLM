# Layout and cue timing

Use the [preset](stage-preset.json) for an initial estimate, then replace its eye height, lane, HUD depth, note spawn depth and headset limits with measurements. Angular rectangles use left, bottom, right, top. Depth and eye height are in metres. The fallback lane and HUD are examples. Projection alone cannot establish stereo visibility.

```sh
python -B scripts/stage_layout.py subject --lane -12 -12 12 6 --view -48 -28 48 29 --flat-view -29 -18 29 20
python -B scripts/stage_layout.py response --left --lane -12 -12 12 6 --notes -3 -2 3 3
python -B scripts/stage_layout.py center --notes -9 -3 -6 3 --notes 6 -3 9 3
python -B scripts/stage_layout.py far --spawn-depth 12 --notes -2 5 2 9
```

Choose a subject above the lane, a nearby response on one or both sides, a headline for short text or a center accent for an open beat. Compare the whole animated extent, its important inner detail and the player's view during the cue. Examine collisions with upcoming arrows first. Keep essential detail in the primary view even when an outer glow extends beyond the flat capture. Avoid weakening a paired cue by pushing both halves into the periphery.

Copy the [scene example](stage-example.json) to the project. Give tracks a unique prefix. Record the origin and view settings, then divide the passage into beat windows. Supply the notes and excluded regions actually visible in each window. List each cue's start, peak, end, zone, shape, size and color. Trial a mirrored answer with a small delay. Confirm that the first half and its echo can share a placement.

```sh
python -B scripts/stage_scene.py references/stage-example.json
python -B scripts/stage_scene.py Scene.json --chart ExpertPlus.dat --out Staged.dat
```

Inspect rejected placements before export. Adjust timing or shape, then rerun the calculation. Generate supported v3 Chroma geometry in a new file. Inspect the exported tracks, environment lookups, mod requirements and lifecycle. Keep the original chart for comparison. Test any additional shaders, animated walls or camera transforms separately.
