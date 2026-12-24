# Keep the musical action in view

Light, color and space alone can carry a scene. Follow the prop advice below only when you use one. [Clearing the environment](#keep-the-lights-and-lasers) always applies with Vivify.

Pick a sound, its duration and the answering part. Decide what the player should recognize while still looking at the approaching notes. A prop needs a visible action. Ambient fragments can extend well beyond it.

| Musical change | Try this motion | Watch for |
| --- | --- | --- |
| A chord answered by another instrument | Open a flower from its center. Answer on the other side. | Keep the center and petals together between the forward axis and the HUD. |
| Short repeated subdivisions | Open one shutter at a time around a dial. | The multiplier must not hide the moving marks for the whole phrase. |
| A sustained high lead | Spread three beams from a deep root. Release them with the sound. | Keep the inside ends connected and the outer tips long enough to show perspective. |
| A short attack with a tail | Unfold a wing at middle depth. Let sparks leave its hinge. | The silhouette and the hinge should be in view together. |
| A keyed lead or pitch bend | Show the [sounding note and its release](musical-objects.md). | Check that a frame or column does not bisect the staff. |
| A falling melody | Bring a distant sun closer, keep the reflection aligned and leave the water broad. | The sun must remain legible with the HUD on. |

## Preview a phrase without XR

Run these commands from the skill folder with Python 3.12 or later. The `-S` switch keeps site packages out of this example. No game, headset, replay, external toolkit or private library is needed.

```sh
python -B -S scripts/stage_layout.py focus --notes 6 -3 12 2 --note-depth 12
python -B -S scripts/stage_scene.py references/focus-example.json
python -B -S scripts/stage_preview.py references/focus-example.json --beats 33 34.6 35 --out focus.svg
python -B -S scripts/stage_environment.py --environment BigMirrorEnvironment --group structure
python -B -S scripts/stage_environment.py --environment FitBeatEnvironment
```

Open the new SVG in a browser. The [example](focus-example.json) answers across the stage half a beat apart and opens three pairs of beams on beat 35. Compare the cue silhouette, notes, HUD and any marked obstructions over the three instants. Change the output name on a second run. The [preview](../scripts/stage_preview.py) shows the supplied geometry only. Environment meshes, lighting, bloom, motion trails, stereo rendering and judgement remain untested.

## From a marked frame to a position

1. Identify the forward vanishing point and each panel in the same uncropped, rectified frame. Ignore overlay windows, side-by-side captures and drawn annotations. Measure the original prop and the target region separately.
2. In one 3840×2160 example the forward axis was x≈1967, the panel centers x≈1290 and 2640, and the requested centers x≈1653 and 2292. Those centers sit about 46–48% of the way to each panel. This is a starting comparison for that camera. Check the full silhouette and its important moving part.
3. The [preset](stage-preset.json) starts `focus` near ±11.3° horizontally, +2° vertically and 18 m forward. For something too near and wide, move it deeper and reduce the projected angle. A distant, tiny subject may need to come closer. Scaling lateral position in proportion to depth leaves the angle unchanged. Correct the size around each subject's own center. Keep distant scenery broad enough to continue behind the notes.
4. Use [screen_fit](../scripts/stage_focus.py) only with a known off-axis world center, square pixels and a single forward-facing frame. Source and target pixel boxes use left, top, right, bottom. Supply the vanishing point, original world center and new depth in metres. Apply the resulting translation and scale once to the whole group, retaining child offsets. Pixels alone cannot reveal physical depth.

For a long beam, author `root` and `tip` as horizontal angle, vertical angle and depth in metres. Try a root near the incoming notes and a wider, nearer tip. Check the [actual segment](../scripts/stage_focus.py) at peak width. The empty corners of a bounding rectangle are poor reasons to reject a diagonal. A `ray` opens a continuous stroke. A `tunnel` sends lights past the viewer on a straight path. Use [scene export](stage-scene.md) for the chosen effect.

## Test what is in front

At the same instant, eye and pixel, compare the nearest effect surface with the far surface of a note or panel. Rear overlap is allowed. Retain a readable effect behind the lane. Inspect front surfaces, intersections, overlays and low contrast where they actually occur. Treat missing depth as unknown. A tiny target permanently hidden under a multiplier still needs reframing even when it cannot obscure the HUD.

Check the largest opening, entry and exit. Sample both eyes and representative head positions where available. Check the [pre-jump approach for each difficulty](stage-readability.md) and compare the same musical instants before and after the edit.

## Keep the lights and lasers

Keep the environment as it is wherever Vivify is not used. **By default switch off built-in structures that occupy the place of a Vivify scene.** The layout is enough to decide this without seeing the game. If a structure cannot be switched off, move the scene. **Where [only lyrics or objects](stage-review.md#choose-what-carries-the-song) are shown, the game's environment is part of the stage.** Switch off only what actually covers them. Switch the floor off only when the scene continues below it, and the sound-driven `Spectrograms` only when they overlap. **Do not take them for a floor pattern.** In Big Mirror and FitBeat they are rows of columns 6–7 m high on both sides, and other environments differ. Keep the player's platform, lane, HUD and the parents of the lights in use. Keep a structure that belongs to the scene and note why. If the stage covers notes, arrows, walls or HUD, adjust its position, size, timing, then brightness.

- **Spinning rings are structures too.** Opaque rings stand in a row as large frames around the path of the notes and cover the Vivify scene. Switch them off with `--group rings` by default. Keep them only as part of the scene, with the reason in `environment.rings` of `stage-review.json`. Where only lyrics or objects are shown, “the game's environment stays as it is” is reason enough. `--inspect` and `--final` fail when they stay on without one. Rings made of light alone are not affected.
- `active: false` removes a structure for the whole song. If it overlaps only part of it, give the environment object a [`track`](https://heck.aeroluna.dev/environment/environment/), hold `scale` at `[0,0,0]` from creating the scene to destroying it, then restore it. Moving it away leaves it unverified.
- If you do not know the structure or fear losing lights, look at `stage_environment.py --list` first. Without data or a clear answer, build on **Big Mirror** or **FitBeat**. Never copy a removal list from another map.
- Do not switch off the platform, HUD or light controllers, and never remove by `Contains` or a broad pattern. Switch off a light or laser only under the [conditions below](#fix-empty-background-or-built-in-lights-only-under-these-conditions), by its exact name, such as `--group FrontLights`. Work on copies. Leave game assets and global settings alone.

| Optional group | BigMirrorEnvironment | FitBeatEnvironment | When to test |
| --- | --- | --- | --- |
| `structure` | `Construction` | `TrackConstruction` | A confirmed frame blocks the important detail. |
| `floor` | `Floor` | `TrackMirror` | Lower accents or reflections are cut off. |
| `spectrum` | `Spectrograms` | `Spectrograms` | A spectrum competes with the cue. |
| `rings` | `BigTrackLaneRings` | `PanelsLightsTrackLaneRings`, `BigCenterLightsTrackLaneRings` | Off by default under a Vivify scene. |

The [environment inspector](../scripts/stage_environment.py) is read-only at the command line. `--list` shows the structures and rings of an environment that can be switched off and how many lights go dark with each. Repeat `--group` for each overlapping name. The words in the table are short forms for common names. Check `lightsLost`. After `stage_backdrop_env.py` has read that environment from your game once, paths are compared automatically. Otherwise it proposes exact selectors for Big Mirror and FitBeat and returns `environment_unverified`. If `groupedLights` is above 0, basic events light very little there. Add `--chart ExpertPlus.dat` to check v3 routing. Add `--inventory scene.json` only when you have a matching scene inventory with `environment` and a complete `paths` array. A paths-only match means `paths_matched`. Confirm all descendants of a disabled root. Avoid broad matching, including suffixes that also match the player platform.

For optional `controls`, supply the actual component `path` and `type`. A `group` row carries `event` and `group`, `rotation` carries `events`, `tube` carries `group`, and `ring` carries `count` and its per-ring `groups`. Keep signals 0–4, rotations 12 and 13, tubes, controllers, lasers, HUD and the player's platform. The checked profiles for 1.40.7 and 1.40.8 expect four rotor pairs in Big Mirror and eight in FitBeat. Recheck other versions. `connections_preserved` describes the inspected wiring only. It does not verify rendered light.

For a v2 Info and Chroma v3 working copy, `select_info(info, MIRROR)` or `select_info(info, FIT)` returns adjusted metadata. Call `apply(chart, selected_info, groups, inventory=inventory)` on each difficulty copy. Use an empty group list when the environment change suffices. Review unsupported bindings, competing selectors, unknown light IDs and event boxes manually. Keep existing basic events and custom IDs. Only add a slim `accent` with a free ID when its group already receives untargeted on-events.

Compare the quietest phrase, first accent and peak for light on/off, rotation, fog and caption contrast. If a light disappears, restore its parent and narrow the removal or try the other environment. A glowing decorative stroke alone cannot demonstrate that the original lights work.

## Fix empty background or built-in lights only under these conditions

This applies only while a Vivify scene is shown. **If the conditions are not met, or you are not sure, change nothing** and report the time as unverified.

- **Empty background** — Emptiness or a visible game background is no reason to act. Fix it only if **both** hold.<br>(1) The place was built as an enclosure or a continuous sky or ground, and it is broken there.<br>(2) Color from the game's background or lights actually shows through the break.<br>An example is a closed tunnel whose open end shows a flat patch of light. Close only that gap. Leave composition, brightness and other objects alone and add no props to fill space.
- **Built-in lights and lasers** — Keep them by default. Switch one off only when it is confirmed to float over the scene as an unrelated shape or to show through a closed wall. **Its place and shape in `candidates.png` count as confirmation.** Do not leave it unverified because you did not see the game. Only what the tool marks as an estimate or unverified stays that way. Switch off a light reported `in front, where notes come out`, or give the reason to keep it with `--intended`. Lights at the side or above may stay. When you do switch one off, take just that light, just for that passage, and record the span and reason in [`kept`](stage-review.md#link-the-phrase-to-the-finished-scene). If it cannot be limited to a passage, that one light may stay off for the whole song. A color that matches the notes is no reason.

After building, run [stage_backdrop.py](../scripts/stage_backdrop.py). It lists **candidates** for both, and for **notes covered by the bundle**, without starting the game, in `report.json` and `candidates.png`. It looks at vertical fields of view of 60° and 100° and puts the results in `vfov60` and `vfov100`. A headset may see the edge of a sky that a 60° view hides.

```text
python -B -X utf8 scripts/stage_backdrop.py "MAP_FOLDER" --out "NEW_FOLDER"
python -B -X utf8 scripts/stage_backdrop.py "MAP_FOLDER" --out "NEW_FOLDER" --intended "gap@80-95=light outside the window"
```

- **A candidate is not a defect.** The tool cannot know the intent. Do not decide by the name alone. `candidates.png` draws each candidate over the stage, so look at what it covers and in what shape. Hold each one against the conditions and settle on **fixed, intended or unverified**. Settle every one reported `in front, where notes come out`. The last line counts those still undecided. Never edit the rest to reach zero. A map with candidates left can be delivered.
- `gap` uses the empty background condition. Names marked `(body)` are structures, so use the [environment rule](#keep-the-lights-and-lasers). Rings that stay on appear there too, drawn at their starting angle and marked as an estimate. The rest use the light condition.
- Objects that differ only by a number share one candidate. **If you decide to switch it off, give one `--group` for each name in the `names` line**, which is `objects` in `report.json`. The plain name alone leaves `(1)` and `(2)` on.
- `note`, printed as `covered notes`, means the scenery hides more than half of an approaching note. In `0.6~0.2s before the hit` the second number is the last moment it was still covered. A short cover that leaves time to read the arrow may stay. If it lasts until close to the hit, move just that layer behind the notes or fade it for that moment. You can [see that moment](#see-notes-and-captions-in-pictures).
- Use **intended** only when you can state why it was built that way, one scene at a time.
- **Exit code 3 or `NOT JUDGED` is neither a pass nor a defect.** Report that range as unverified. Do not change the environment, tempo or format to satisfy this check. Moments that leave the background open are only listed as a `note`. Where only lyrics or objects are shown there is nothing to do.
- If environment data is missing, run `python -B scripts/stage_backdrop_env.py "GAME_FOLDER" ENVIRONMENT` once. `--all` reads every environment and `--list` shows what you have. Without UnityPy or NumPy, `--list` shows only previously extracted environments. Reading the full list or extracting new data requires both packages. Game files are read-only. Never distribute the extracted data.
- Newer environments with grouped lights, such as Weave, Pyro or Lizzo, are checked for structures and gaps only. Report their grouped lights as unverified.

## See notes and captions in pictures

With `--look` or `--lines`, `stage_backdrop.py` draws pictures instead of checking, for maps without a bundle too. You get single pictures and sheets of twelve, `sheet-1.jpg` and on. Prefabs, walls, Chroma shapes and notes appear with **whatever is left of the game's environment and its lit lights**, which is as close as you get to what the player sees. Look as soon as the first scene stands, not only at the end.

```text
python -B -X utf8 scripts/stage_backdrop.py "MAP_FOLDER" --out "PICTURE_FOLDER" --look 32.5 61
```

- **`--look`** — Puts the notes of `--chart` in their places at each second given. Whatever stands in front of a note covers it in the picture too. To follow a motion, give seconds 0.1 apart.
- **`--lines`** — Draws one picture per line of a caption file with its words underneath, even for hundreds of lines. To see only lines you changed, put their numbers after the file, such as `28 260-263`. Use it for the [lyric comparison](stage-review.md#check-every-sung-line). Lines whose letters seem to sink into the color or picture behind them are listed under `look at` and framed red in the sheets. **See those first at full size.** Leave a line that reads at once or is faint decoration. Otherwise change the letter color, the outline or the place. It is an estimate and can miss lines.
- **`--clip`** — `--clip 64 71` draws those seconds at 24 pictures a second and joins them with the sound of the map as `clip-1.mp4`, for showing motion to a person. Each passage also gets a sheet of twelve moments. Repeat it for more passages, 30 seconds in all. Needs FFmpeg.
- **What to look for** — Do letters and objects catch the eye first over the game's environment? Does a structure or light you left cover them? Then move them or [switch off just that one](#keep-the-lights-and-lasers). **A background that looks empty needs no fixing.**
- Bloom, fog, turning rings, particles, screen effects and Cinema video are missing, and opacity is an estimate. A `note` says where the game's environment is only approximate and needs no action. Report only what is listed as `unverified`.

### Show the user a draft

For asking whether the stage is right. **Never ask with words alone.** It takes a picture to answer.

- **Show it early**, once the scenes stand and before you polish details, with the game's environment, lights and notes in the picture.
- **Stills** — About six different passages with `--look`. With a music video the [side-by-side sheet](stage-review.md#do-not-miss-the-big-changes-of-the-video) is easier to judge.
- **Motion** — Three or four passages of 5 to 8 seconds with `--clip` where lettering and objects change most, from entrance to exit.
- Say which minute and second each one is, what is still missing and what you mean to change, and give the file paths. If the chat cannot play video, post an animated WebP.
- **While you wait** save the stage as `working` with `--next "waiting for the answer to the draft"`. Leave `brief` on `ready` and keep the chart going. `waiting for agreement` would stop the chart as well, so do not use it here.
- Add the answer to `brief.json` **word for word**. Until it arrives do not save the stage as `ready` or install it.

## Compare an unmodified environment with a single removal

Run this small exercise from `scripts`. It tries both environments with identical on-events and laser rotation commands. The examples stay in memory. They need no game or personal files.

```python
from copy import deepcopy
from stage_environment import FIT, MIRROR, apply, select_info

binding = {"_customData": {"_requirements": ["Chroma"]}}
info = {"_version": "2.1.0", "_environmentName": "DefaultEnvironment",
        "_difficultyBeatmapSets": [{"_beatmapCharacteristicName": "Standard",
                                    "_difficultyBeatmaps": [binding]}]}
events = [{"b": i, "et": kind, "i": 1, "f": 1.0}
          for i, kind in enumerate([0, 1, 2, 3, 4, 12, 13])]
for name in (MIRROR, FIT):
    selected = select_info(info, name)
    for groups in ([], ["structure"]):
        chart = {"version": "3.3.0", "basicBeatmapEvents": deepcopy(events)}
        result = apply(chart, selected, groups)
        assert result["state"] in ("paths_matched", "environment_unverified")
        assert result["routing"]["globalOn"] == [0, 1, 2, 3, 4]
        assert result["routing"]["rotations"] == [12, 13]
        assert chart["basicBeatmapEvents"] == events
        assert len(chart["customData"]["environment"]) == len(groups)
```

This checks selector count and preservation of the event data. Wiring and actual light output remain unverified. On a real map, work on copies and inspect all descendants before choosing a removal. Check the [environment switch and the added scene](stage-readability.md) separately.
