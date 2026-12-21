# Assign one song and resume interrupted work

For a combined chart and stage build or redesign, even from one link, use a lead and two distinct workers. Respect explicit choices about the model, effort, speed, roles and concurrency. State any unavailable options.

## Divide the work

- The **lead** reconciles [sources](stage-review.md), checks the complete recording and shares a brief with audio hash, padding, tempo anchors, vocal and instrumental entrances, rests, requested versions and constraints. Keep that clock across handoffs.
- Hand off the reviewed data under the exact ZIP filenames in separate folders. For example `chart/Expert.dat` and `stage/Expert.dat` may contain only the corresponding fields. The stage worker supplies separate v4 lightshows, any Cinema configuration and new bundles. Include each file with `--file` to catch changes during the merge.
- The **chart worker** builds and checks each rhythm, swing and playable arc. Listen through long stationary runs and near-identical attack times across variants. Preserve intentional phrases without filling quotas or shifting lanes just for variety.
- The **stage worker** owns [scene decisions](stage-review.md), original motion, lettering, lighting and assets. Preserve gameplay and viewpoint. Include [camera and crop data](stage-readability.md#align-a-cropped-render-before-combining-layers) with separate stage renders. Use separate output directories. Neither worker delegates further.
- Analyze in parallel and finish the relevant review before building. Share tools and source material while keeping each song's phrase design independent. Only the lead merges, compares each entrance, peak and release with the music, inspects approach in each variant, [reviews the result and alternative](quality.md), [checks the ZIP](checks.md) and installs when authorized.

Use only relevant roles for limited edits, analysis, volume or single-discipline work. If capacity is limited, run the workers sequentially. Disclose unavailable delegation. If the user requires distinct agents leave the unavailable role pending. Otherwise perform separate passes with the same boundaries.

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
- Reuse unchanged, verified `ready` outputs. Continue `missing`, `working` or `blocked` roles from the last checked passage once the issue clears. For `stale`, recheck changed inputs and their dependents. Preserve valid approvals and manual edits. Use `--reopen` only for an intentional revision of a finished role.
- The lead records `package` after final checks and `install` only after an installation recheck. Include the separate ZIP with `--file` at both steps for chart-only jobs. Records are replaced atomically under `mapping-progress` in DIR. A previous run may have installed before stopping. Reconcile [live files and receipts](install.md) first. File integrity cannot establish listening, comfort or authorization.
