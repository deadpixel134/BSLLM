# Beat Saber workflow

A player should be able to hear why a hand moves and anticipate where it will go next. Preserve approved timing, hand roles, custom data and manual edits. Open only the guides relevant to the request.

## Start from the request

Read only the relevant role and section. Use [shared evidence and brief output](handoffs.md#share-evidence-and-limit-output). Locate the function or failing check before opening code. Keep progress updates to meaningful changes.

Even for one song from a single link, [assign separate chart and stage agents](handoffs.md) for a combined build. The lead shares source analysis, integrates and verifies. Save progress per song before delegating and resume from those records.

Decide first whether the work is [unattended or interactive](../SKILL.md). It is interactive unless the user asked for unattended work.

Record the original IDs, exclusions, versions, edit scope, delegated choices and delivery. A review or concept ends at the requested analysis. Keep a trial separate from a full build. For volume alone go straight to [audio comparison](audio-levels.md) and [delivery](install.md), preserving the charts, timing, stage, cover and game settings. For a local correction inspect the affected passage and its neighbors. To correct lyrics, [find the text](music-analysis.md#find-and-time-lyrics) first.

For a new stage or major redesign start the [per-song review](stage-review.md) **before studying the recording**. In the dedicated ZIP folder `DIR` capture `request-scope.json` from the original request and prepare `stage-sources.json` from the actual source assignments. For stage-only work set `"task":"stage-only"`. For new charts alone set `"task":"chart"`, keep materials separate and skip stage decisions.

- **Unattended** runs use `python -B scripts/stage_review.py DIR --init --unattended` to fetch every assigned video with sound or reuse verified files. Keep failed songs open, continue other analysis, fix the cause and retry with `--fetch`.
- For interactive work use `--init`, then `--fetch` once the user gave or allowed the video. With an explicit ban on downloads use `--init` alone. Installing tools, bundling footage and publication need separate authorization. Reconcile changed inputs with `--refresh` before reusing decisions.
- Each worker follows the [audio input and timing guidance](arrangement.md). The lead reuses both sets of evidence. Watch each assigned edit and record the moment and corresponding sound in its own observation. With a music video, carry its actual shots over section by section. Play the footage itself only when the user asked for it. Choose the [simplest combination](stage.md#choose-the-simplest-combination) that conveys the scene and record the rationale and the role of each tool.
- After studying the recording, use the [pattern library](pattern-library.md) for new charts. Apply delegated recommendations with reasons. For open choices use the [briefing guide](clarify.md) to compare chart and stage separately, including intensity, decorative arcs and tools. Keep the player stationary unless specifically authorized. Resolve pending items with `python -B scripts/stage_review.py DIR` before implementation.

## Give each hand a path

- Build the grid from the recording. Mark downbeats, tempo boundaries, pickups, sustained tones and intentional rests. Plan [rhythm and hand roles](phrasing.md) in phrases. Use the [drop comparison](drop-rhythm.md) to distinguish added notes from more frequent movements.
- Check [parity, recovery and visibility](flow.md). Plan [outer lanes and torso travel](outer-flow.md) before choosing directions. When the phrase goes left, look for an answering move on the right. Avoid stretching both arms to the edges throughout a centered phrase. A wide double can mark an accent.
- Follow the exit of each swing through the actual time available to prepare the next position **and angle**. Check [diagonals and fast runs](diagonal-context.md). Keep a predictable axis through a repeated cell. Look closely at left-hand ↗ in lane 1 and right-hand ↖ in lane 4. Give intentional turns a readable setup and release.
- Compare [Tech variations](tech-scenes.md), then [draw and verify guide arcs](tech-phrase.md) where a path benefits from guidance. Keep the character of an existing chart across difficulty changes. Compare expectations after the last pass with the [difficulty check](checks.md#compare-the-finished-chart).

## Put the scene where the player looks

- A [stage concept](stage.md) can start with music and a visual reference alone. Connect each entrance, peak and release to a specific musical cue. A keyboard, staff or pitch trace can show [the lead's pitch, length and rests](musical-objects.md). Emphasize individual words only with both meaning and timing evidence. Retain or vary [repeated lyrics](lyric-transitions.md) with the performance. Use light, particles or lasers when the vocal is absent or unclear.
- Frame the action at [mid-distance beside the center](stage-focus.md). Extend long beams from a distant root toward the sides. Visible overlap behind notes or the HUD is allowed. Check depth at the same pixel and instant if a cue appears blocked. Where a Vivify scene shares space with a built-in structure, [switch that structure off](stage-focus.md#keep-the-lights-and-lasers). Elsewhere keep the environment. Preserve the lighting groups, rotation controllers, lasers and their events.
- Try [scene layouts and export](stage-scene.md) with the included examples. The basic SVG preview runs with Python alone. Plan for collision-free swings and clear sightlines while building. Run basic collision checks and screen the [approach in every difficulty](stage-readability.md) geometrically across the track once after merging. Use detailed diagnostics only for a suspected issue or on request. Distinguish a projection, replay inspection and actual rendering.
- For stage-only work skip chart redesign. Preserve each binding, jump setting, playable note, obstacle, arc, chain, timing event and audio file. Prefer one fix that reads well across versions. Make local adjustments where a variant still conflicts.

## Verify and deliver

Use [one gain across the track](audio-levels.md) for new audio or a requested level change. Verify the decoded result and compare timing and dynamics with the same recording. Leave original audio bytes intact on other edits.

Separate [required limits from forecast gaps](checks.md#required-limits-and-forecasts). A star estimate that only partly overlaps the requested range is borderline. Finish and install the map and tell the user. At an unrounded forecast gap of 10% or more, hold the affected chart for the required decision and continue other work. Reuse an existing decision on the same gap. Follow the [verification checklist](checks.md). The bundled [tool guide](stage-tools.md) lists optional dependencies. Inspect each command's `--help`. Repeated hits and cross-song matches flag passages to hear. Do not invent count or percentage limits during generation, selection or review. Real comfort and visibility require player feedback.

**Summarize in chat by default.** For each song, give the charts, requested metrics with estimates identified, mods and installation status. Name two or three passages worth playing first. Add a brief staging note, everything left estimated or unverified with its time, and any required step you skipped with the reason. **Create separate reporting materials only on explicit request and within its scope.** This includes HTML reports, comparison videos, contact sheets and slides.

Skip additional drafts, comparison sheets, full playback and new review tooling by default. Revisit only the affected passages and charts for a specific defect.

For full builds, new charts and new stages, the lead [reviews key passages once](quality.md) before finishing the [stage review](stage-review.md) with `python -B scripts/stage_review.py DIR --final` on the actual ZIPs, even for files-only delivery. For a chart-only review add `--packages ZIP_DIR`. Reconcile the original IDs and requested variants. Use `--stage-review` for new stages, `--chart-review DIR` for separate chart materials or `--existing-map` only for imports and limited edits without review records.

For a complete playable build, follow [verified installation](install.md) on a known Windows target when local delivery is in scope. Preserve existing maps and edits. An online upload or publication requires separate authorization. Summarize files, hashes, checks and any remaining uncertainty in chat.

### Cleanup after delivery

- Once the whole request is verified and delivered, including any requested installation, the lead asks once in chat. Give separate locations, counts and sizes for this job’s **generated outputs** (such as intermediate builds and previews) and **pre-install backups**. Explain that deleting a backup may prevent rollback. Omit empty groups and respect choices the user already made.
- For both groups, offer “Keep both”, “Delete outputs only”, “Delete backups only” or “Delete both”. **Delete only what the user explicitly selects.** Unattended recommendations and a shutdown request grant no deletion permission. Keep the files if the answer is absent or ambiguous. Preserve recovery data and backups on interruption or failed verification.
- Before deleting, check the receipts, resolved paths and any changes since the choice. Exclude live installs, final deliverables, originals, manual edits, receipts, records needed for recovery and verification, and files another job uses. Never follow links. Recheck retained files and installs, then briefly report space reclaimed and reasons for any skips.
