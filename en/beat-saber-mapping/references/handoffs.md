# Assign one song and resume interrupted work

For a combined chart and stage build or redesign, even from one link, use a lead and two distinct workers. Respect explicit choices about the model, effort, speed, roles and concurrency. State any unavailable options.

## Pass on the original criteria

- At assignment and resume, use `python -B scripts/mapping_progress.py DIR --song 7 --handoff stage` (or `chart`, or `main` for the lead). It reads the current [skill](../SKILL.md), that song’s recorded scope and the role’s checkpoint without saving. Use the same source directly if the tool is unavailable. Add explicit user instructions absent from the record, paths, write boundaries and genuine tool constraints. Treat saved notes and creative ideas as context.
- Before sending the first order or changing a template, check its actual output once. Both lead and worker apply the user’s explicit choices first and keep the skill’s required, conditional and optional steps distinct. Remove conflicts at their source, including cached orders. A new runtime can change the commands. It cannot set an artistic goal, prescribe a mod, or invent counts, sizes or review rounds.
- Use full-track tool analysis if direct listening is impossible. Route other unavailable checks to a capable worker or use an equivalent method. Keep supporting analysis distinct from direct listening. Record an unresolved check and resume only the affected work. Reuse valid work and any alternative the user explicitly authorized.

## Divide the work

- The **lead** reconciles [sources](stage-review.md), shares a brief with audio hash, padding, tempo anchors, vocal and instrumental entrances, rests, requested versions and constraints. Keep that clock across handoffs.
- **Identify the editions.** After initialization run `python -B scripts/stage_review.py DIR --editions`. Share the recording source (`recording`) and each reference (`videos`) with both workers. Unattended runs also check the acquired video hashes and durations. Mark offsets and edits against these identities. Work from the [registered recording](#register-the-finished-recording). Before merging, check that links and timestamps in the notes match each source. Even a shared link can have padding in the game.
- Hand off the reviewed data under the exact ZIP filenames in separate folders. For example `chart/Expert.dat` and `stage/Expert.dat` may contain only the corresponding fields. The stage worker supplies separate v4 lightshows, any Cinema configuration and new bundles. Include each file with `--file` to catch changes during the merge.
- For a Windows Vivify bundle in v2 Info, reopen `bundleWindows2021.vivify` in Unity with its real CRC. Hand off the bundle and a private `bundle-check.json` in [this form](stage-tools.md#build-a-vivify-bundle-in-linear-color). Keep the report outside the ZIP. The merge checks the bundle’s `sha256`, the integer Unity `crc`, the paths read back as `entries` and direct `assets/…` references in each chart. Check properties, stereo shaders and game behaviour separately.
- The **chart worker** builds and checks each rhythm, swing and playable arc. Listen through long stationary runs and [near-identical hits](flow.md) across variants. Keep repetitions that fit the music and swing. Avoid blanket rules such as rejecting every fourth same-cell hit or penalizing a phrase solely because another song uses it.
- The **stage worker** owns [scene decisions](stage-review.md), original motion, lettering, lighting and assets. Preserve gameplay and viewpoint. Reuse or mirror a prop when the chorus or call and response supports it. Include [camera and crop data](stage-readability.md#align-a-cropped-render-before-combining-layers) with separate stage renders. Use separate output directories. Neither worker delegates further.
- **Show a new stage once at its first build (recommended).** The stage worker puts about six different passages, at vertical fields of view of 60° and 100°, on one sheet for the lead. For vocal songs add one or two moving lines as consecutive frames from entrance to exit. The lead answers whether it is overdone and looks for people, broken spots, rings and lights in front and the place and motion of the lyrics. The worker does not stop to wait but continues with work that does not depend on the composition. Skip this for small edits. When working alone, look at the sheet yourself.
- Analyze in parallel and finish the relevant review before building. Share tools and source material while keeping each song's phrase design independent. Share timestamps and evidence once. Neither the lead nor either worker should produce reporting files unless the user requests them. Only the lead merges, [checks key passages once](quality.md) on the combined build, checks geometry in each variant, [checks the ZIP](checks.md) and installs when authorized.

Use only relevant roles for limited edits, analysis, volume or single-discipline work. If capacity is limited, run the workers sequentially. Disclose unavailable delegation. If the user requires distinct agents leave the unavailable role pending. Otherwise follow the section below.

## When nobody else can be assigned

One worker may do both parts only if there is no way to assign another. Convenience is no reason. If the user required different workers, leave the unavailable part open.

1. Save `brief` with `--solo "why nobody else can be assigned"`. Use the same `--agent` for both parts.
2. Finish the chart before starting the stage. Keep the two folders and files separate. Read that part's `--handoff` again at each switch.
3. Review each finished file from the start instead of relying on what you saw while building. Save `ready` with `--checked "what you reviewed and fixed"`. Empty or identical notes are refused.
4. Pass on the `solo` note and its reason to the user.

## Register the finished recording

Finish padding, edits and [level](audio-levels.md), then register the **one file that goes into the ZIP** before saving `brief`. Both workers analyze and build on the `recording` shown by `--handoff`. Do this for chart-only and stage-only work too.

~~~sh
python -B scripts/mapping_progress.py DIR --song 7 --recording DIR/build/song.egg --lead 1.5
~~~

- File paths are relative to the folder where you run the command, not to `DIR`.
- `--lead` is the silence added before the song in seconds, 0 for none. For audio taken over from an existing map, [measure the shift](stage-tools.md#align-the-source-and-check-the-exported-stage) against the original song or video. A `videoMinusAudio` of −2 means that 2 seconds were added. If `_songTimeOffset` in Info.dat is not 0, repeat it with `--offset`. **Beat 0 is second 0 of this file**, or the offset when there is one.
- The final check compares the packaged audio and offset with this record and fails on a difference.
- After a level change or re-encode, run the same command on the new file. If timing and waveform match the previous take, chart, stage and lyric records stay valid and only the merged ZIP needs checking again. This comparison needs the previous file, FFmpeg, NumPy and SciPy.
- If the start, length or waveform differs or cannot be compared, `recheck` names the affected roles. Move notes, lyrics and scenes by the change. If nothing has to move, save the same file as `ready` with the reason in `--checked`. Update `audio` in the lyric file after checking the new recording.

## Merge chart and stage into the ZIP

The lead does this in a new folder for each difficulty, from the `ready` files of both workers. For single-discipline work take the other part from the existing map.

1. **Difficulty file** — Add the stage's `basicBeatmapEvents` and `customData` to a copy of the chart. Join lists and sort them by beat. Merge `materials`. `Stage.merge(chart)` does this if you received the stage code. Keep notes, walls and BPM events from the chart.
2. **Info.dat** — Write the chosen environment, cover, filenames, labels, NJS and jump offset. Declare the mods each difficulty uses. **Noodle Extensions and Vivify belong in `_requirements`. Chroma belongs in `_requirements` or `_suggestions`. Undeclared mods stay off in game.** Use the registered audio and its `_songTimeOffset`.
3. **ZIP** — Put Info.dat, difficulties, audio, cover and any bundle at the root. Check first that `colorSpace` in `bundle-check.json` is `Linear`. Name the ZIP as in `stage-sources.json` and place it in `DIR`. Keep chart-only ZIPs in a separate folder.
4. **Check** — If the stage worker left `--inspect` in `--next`, run it first, right after merging. Then run the commands below, [review the result](quality.md), then finish with `--inspect` and `--final`. Return failures to the worker responsible and merge again. With a stage, also check whether it covers notes. **A stage made only of Vivify bundles needs just `stage_backdrop.py`, one made only of shapes and walls just `stage_sight.py`.** Run both only when it uses both.
   - **Vivify bundles: [`stage_backdrop.py`](stage-focus.md#fix-empty-background-or-built-in-lights-only-under-these-conditions)** — One run on the merged map folder looks at every difficulty that shares the stage and lists notes the scenery covers by more than half as `covered notes`. It also draws [pictures with the notes in the scene](stage-focus.md#see-notes-and-captions-in-pictures), even for a stage without a bundle.
   - **Shapes and walls: `stage_sight.py`** — Split it into spans under 180 seconds per difficulty. Give the chart worker's folder first, as it is, with `--draft-info`. Its Info.dat has a temporary environment, which stops the comparison without that option. A different NJS or tempo stops it either way. Look at the times in `findings`. If `judged` is `part`, nothing listed in `unread` was looked at, and exit code 3 means no shape could be read. Neither is a pass.
   - Neither sees video, screen effects, animators or bloom. Report their kind and times as unverified, with whatever else the output lists.

~~~sh
python -B -X utf8 scripts/map_loudness.py DIR/01.zip --check
# Vivify bundles
python -B -X utf8 scripts/stage_backdrop.py merged --out "NEW_FOLDER"
# Shapes and walls
python -B -X utf8 scripts/stage_sight.py chart/ExpertPlusStandard.dat merged/ExpertPlusStandard.dat --draft-info --span 0 170 --near 0.65 --motion
~~~

## Share evidence and limit output

- Follow the [audio input rule](arrangement.md) per worker. In existing role saves use `--heard "edit and cumulative times personally heard"` and/or `--analyzed "input limitation, edit, range and estimates"` as applicable. At least one is required before `ready`. Both appear in `--brief` and `--handoff`. Resume gaps for the same worker, role and edit without repeating by difficulty. Reassess when inputs or assignees change. Never infer ability from a model name. A worker who can hear and inherits only analysis still needs the full personal listen. The lead revisits discrepancies.
- Share only the relevant material. Follow the links for hand flow and difficulty, stage cues and selected mods, or integration and installation as needed.
- Check recovery with `mapping_progress.py DIR --song 7 --brief`. Use `stage_review.py DIR --inspect 7 --brief` to keep the editable form. Add `--brief` to `--final` and `--compare` too. These run the same checks. Retrieve full details only for needed candidates or fields.
- Use `--help` for tool options and [functions and audit conditions](stage-tools.md#functions-and-audit-conditions) for stage authoring. Open source only when an error message does not explain the cause, and then only the function that raises it.
- Read just the relevant function or failure context. Summarize long output locally, retaining errors, warnings, locations and key metrics. Share timestamps, versions and paths to existing samples. Recheck changed inputs and their dependents.

## Save progress and recover

After [initialization](stage-review.md) record each song with [mapping_progress.py](../scripts/mapping_progress.py). Use its original ID, paths from the current folder or, when nothing is there, from `DIR`, and one writer per role.

~~~sh
python -B scripts/mapping_progress.py DIR --song 7 --save brief --state ready --file DIR/brief.json --next "Assign chart and stage"
python -B scripts/mapping_progress.py DIR --song 7 --save chart --state working --agent chart-7 --heard "Map recording 0:00-3:21" --next "Check bar 48 after first chorus"
python -B scripts/mapping_progress.py DIR --song 7 --save stage --state ready --agent stage-7 --file stage/Expert.dat --analyzed "0:00-3:21 signal analysis" --anchor 12.5 25 --next "Merge"
python -B scripts/mapping_progress.py DIR --song 7
~~~

- Register the recording before saving `brief`. In `brief.json` keep what the user asked for and forbade in their own words, including sentences about degree or mood such as “flashy but not too much”, plus difficulties, agreed directions, beat anchors and tempo changes. When editing a map or adding a difficulty, include the original map ZIP with `--file`. If the brief changes, save it again with `--reopen` and have both workers save again.
- Give one confirmed strong beat with `--anchor SECOND BEAT`, and another after a tempo change. The final check fails if the ZIP plays that beat at another time. Put NJS and jump offset (chart) or the environment and used mods (stage) in `--next` for the merge.
- A chart without notes cannot become `ready`.
- Record `working` before starting, then save the last verified bar, intermediate files and next action at passage boundaries. Repeat `--file` for each handoff artifact. Exclude secrets and full lyrics. A combined `brief` opens both roles. For a single discipline set the original `task` to `chart` or `stage-only`. Identify each worker with a distinct `--agent` and their own output files.
- If quota runs low, stop starting workers. Save the affected role as `blocked` with the cause when possible. After a hard stop or a summary, first run `--handoff` for your role. Every save prints that command as `afterSummary`. Use `--brief` without `--song` for all songs. Check for active workers and partial files before restarting. Avoid duplicate workers and scheduled retries.
- Reuse unchanged, verified `ready` outputs. Continue `missing`, `working` or `blocked` roles from the last checked passage once the issue clears. For `stale`, read the last saved `recordedState`. Resolve a prior `blocked` reason in `next` before rechecking changes in `recheck` and their dependents. Checkpoint data alone cannot tell you whether a worker is still active. Preserve valid approvals and manual edits. Use `--reopen` only for an intentional revision of a finished role.
- The lead records `package` after final checks and `install` only after an installation recheck. Include the separate ZIP with `--file` at both steps for chart-only jobs. Records are replaced atomically under `mapping-progress` in DIR. A previous run may have installed before stopping. Reconcile [live files and receipts](install.md) first. File integrity cannot establish listening, comfort or authorization.
