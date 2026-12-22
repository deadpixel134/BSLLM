# Assign one song and resume interrupted work

For a combined chart and stage build or redesign, even from one link, use a lead and two distinct workers. Respect explicit choices about the model, effort, speed, roles and concurrency. State any unavailable options.

## Pass on the original criteria

- At assignment and resume, use `python -B scripts/mapping_progress.py DIR --song 7 --handoff stage` (or `chart`). It reads the current [skill](../SKILL.md), that song’s recorded scope and the role’s checkpoint without saving. Use the same source directly if the tool is unavailable. Add explicit user instructions absent from the record, paths, write boundaries and genuine tool constraints. Treat saved notes and creative ideas as context.
- Before sending the first order or changing a template, check its actual output once. Both lead and worker apply the user’s explicit choices first and keep the skill’s required, conditional and optional steps distinct. Remove conflicts at their source, including cached orders. A new runtime can change the commands. It cannot set an artistic goal, prescribe a mod, or invent counts, sizes or review rounds.
- Use full-track tool analysis if direct listening is impossible. Route other unavailable checks to a capable worker or use an equivalent method. Keep supporting analysis distinct from direct listening. Record an unresolved check and resume only the affected work. Reuse valid work and any alternative the user explicitly authorized.

## Divide the work

- The **lead** reconciles [sources](stage-review.md), shares a brief with audio hash, padding, tempo anchors, vocal and instrumental entrances, rests, requested versions and constraints. Keep that clock across handoffs.
- **Identify the editions.** After initialization run `python -B scripts/stage_review.py DIR --editions`. Share the recording source (`recording`) and each reference (`videos`) with both workers. Unattended runs also check the acquired video hashes and durations. Mark offsets and edits against these identities. Before merging, check that links and timestamps in the notes match each source. Even a shared link can have padding in the game.
- Hand off the reviewed data under the exact ZIP filenames in separate folders. For example `chart/Expert.dat` and `stage/Expert.dat` may contain only the corresponding fields. The stage worker supplies separate v4 lightshows, any Cinema configuration and new bundles. Include each file with `--file` to catch changes during the merge.
- For a Windows Vivify bundle in v2 Info, reopen `bundleWindows2021.vivify` in Unity with its real CRC. Hand off the bundle and a private `bundle-check.json` with the bundle’s `sha256`, the integer Unity `crc` and the list of paths read back as `entries`. Keep the report outside the ZIP. The merge checks all three and direct `assets/…` references in each chart. Check properties, stereo shaders and game behaviour separately.
- The **chart worker** builds and checks each rhythm, swing and playable arc. Listen through long stationary runs and near-identical attack times across variants. Keep repetitions that fit the music and swing. Avoid blanket rules such as rejecting every fourth same-cell hit or penalizing a phrase solely because another song uses it.
- The **stage worker** owns [scene decisions](stage-review.md), original motion, lettering, lighting and assets. Preserve gameplay and viewpoint. Reuse or mirror a prop when the chorus or call and response supports it. Include [camera and crop data](stage-readability.md#align-a-cropped-render-before-combining-layers) with separate stage renders. Use separate output directories. Neither worker delegates further.
- Analyze in parallel and finish the relevant review before building. Share tools and source material while keeping each song's phrase design independent. Share timestamps and evidence once. Neither the lead nor either worker should produce reporting files unless the user requests them. Only the lead merges, [checks key passages once](quality.md) on the combined build, checks geometry in each variant, [checks the ZIP](checks.md) and installs when authorized.

Use only relevant roles for limited edits, analysis, volume or single-discipline work. If capacity is limited, run the workers sequentially. Disclose unavailable delegation. If the user requires distinct agents leave the unavailable role pending. Otherwise perform separate passes with the same boundaries.

## Share evidence and limit output

- Follow the [audio input rule](arrangement.md) per worker. In existing role saves use `--heard "edit and cumulative times personally heard"` and/or `--analyzed "input limitation, edit, range and estimates"` as applicable. Both appear in `--brief` and `--handoff`. Resume gaps for the same worker, role and edit without repeating by difficulty. Reassess when inputs or assignees change. Never infer ability from a model name. A worker who can hear and inherits only analysis still needs the full personal listen. The lead revisits discrepancies.
- Share only the relevant material. Follow the links for hand flow and difficulty, stage cues and selected mods, or integration and installation as needed.
- Check recovery with `mapping_progress.py DIR --song 7 --brief`. Use `stage_review.py DIR --inspect 7 --brief` to keep the editable form. Add `--brief` to `--final` and `--compare` too. These run the same checks. Retrieve full details only for needed candidates or fields.
- Read just the relevant function or failure context. Summarize long output locally, retaining errors, warnings, locations and key metrics. Share timestamps, versions and paths to existing samples. Recheck changed inputs and their dependents.

## Recover after a quota limit

After [initialization](stage-review.md) record each song with [mapping_progress.py](../scripts/mapping_progress.py). Use its original ID, paths relative to the working directory and one writer per role.

~~~sh
python -B scripts/mapping_progress.py DIR --song 7 --save brief --state ready --file brief.json --file song.ogg --next "Assign chart and stage"
python -B scripts/mapping_progress.py DIR --song 7 --save chart --state working --agent chart-7 --next "Check bar 48 after first chorus"
python -B scripts/mapping_progress.py DIR --song 7 --save stage --state ready --agent stage-7 --file stage/Expert.dat --next "Check lettering against the second call"
python -B scripts/mapping_progress.py DIR --song 7
~~~

- Record `working` before starting, then save the last verified bar, intermediate files and next action at passage boundaries. Repeat `--file` for each handoff artifact. Exclude secrets and full lyrics. A combined `brief` opens both roles. For a single discipline set the original `task` to `chart` or `stage-only`. Identify each worker with a distinct `--agent` and their own output files.
- If quota runs low, stop starting workers. Save the affected role as `blocked` with the cause when possible. After a hard stop, query the same DIR first. Omit `--song` for all songs. Check for active workers and partial files before restarting. Avoid duplicate workers and scheduled retries.
- Reuse unchanged, verified `ready` outputs. Continue `missing`, `working` or `blocked` roles from the last checked passage once the issue clears. For `stale`, read the last saved `recordedState`. Resolve a prior `blocked` reason in `next` before rechecking changes in `recheck` and their dependents. Checkpoint data alone cannot tell you whether a worker is still active. Preserve valid approvals and manual edits. Use `--reopen` only for an intentional revision of a finished role.
- The lead records `package` after final checks and `install` only after an installation recheck. Include the separate ZIP with `--file` at both steps for chart-only jobs. Records are replaced atomically under `mapping-progress` in DIR. A previous run may have installed before stopping. Reconcile [live files and receipts](install.md) first. File integrity cannot establish listening, comfort or authorization.
