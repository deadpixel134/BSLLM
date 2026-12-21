---
name: beat-saber-mapping
description: "Create, revise and review Beat Saber custom maps, v3 difficulty files and stage effects. Use for timing, hand roles, outer lanes, diagonal cuts, Tech arcs, drops, NPS or difficulty estimates, constant-gain audio matching and verified local installation. Analyze music videos and plan lyrics, pitched props, light beams and readable Cinema, Chroma, Noodle Extensions or Vivify scenes. Check note approach per difficulty, HUD depth, Big Mirror and FitBeat lighting and lasers."
---

# Beat Saber mapping

A player should be able to hear why a hand moves and anticipate where it will go next. Preserve approved timing, hand roles, custom data and manual edits. Open only the guides relevant to the request.

## Start from the request

Even for one song from a single link, [assign separate chart and stage agents](references/handoffs.md) for a combined build. The lead shares source analysis, integrates and verifies. Save progress per song before delegating and resume from those records.

Record the original IDs, exclusions, versions, edit scope, delegated choices and delivery. A review or concept ends at the requested analysis. Keep a trial separate from a full build. For volume alone go straight to [audio comparison](references/audio-levels.md) and [delivery](references/install.md), preserving the charts, timing, stage, cover and game settings. For a local correction inspect the affected passage and its neighbors.

For a new stage or major redesign start the [per-song review](references/stage-review.md) **before listening**. In the dedicated ZIP folder `DIR` capture `request-scope.json` from the original request and prepare `stage-sources.json` from the actual source assignments. For stage-only work set `"task":"stage-only"`. For new charts alone set `"task":"chart"`, keep materials separate and skip stage decisions.

- **Unattended** runs use `python -B scripts/stage_review.py DIR --init --unattended` to fetch every assigned video with sound or reuse verified files. Keep failed songs open, continue other analysis, fix the cause and retry with `--fetch`.
- For interactive work or an explicit ban on downloads, use `--init` alone. Respect download decisions. Installing tools, bundling footage and publication need separate authorization. Reconcile changed inputs with `--refresh` before reusing decisions.
- Follow [listening and timing](references/arrangement.md). Hear a new recording end to end. Watch each assigned edit and record the moment and corresponding sound in its own observation. Choose a scene before comparing playback, reinterpretation and a stage independent of footage. Set no quota or priority for Cinema. Record the choice, rationale and role of each tool. Pair Vivify with Noodle Extensions unless a restriction rules that out.
- After listening, use the [pattern library](references/pattern-library.md) for new charts. Apply delegated recommendations with reasons. For open choices use the [briefing guide](references/clarify.md) to compare chart and stage separately, including intensity, decorative arcs and tools. Keep the player stationary unless specifically authorized. Resolve pending items with `python -B scripts/stage_review.py DIR` before implementation.

## Give each hand a path

- Build the grid from the recording. Mark downbeats, tempo boundaries, pickups, sustained tones and intentional rests. Plan [rhythm and hand roles](references/phrasing.md) in phrases. Use the [drop comparison](references/drop-rhythm.md) to distinguish added notes from more frequent movements.
- Check [parity, recovery and visibility](references/flow.md). Plan [outer lanes and torso travel](references/outer-flow.md) before choosing directions. When the phrase goes left, look for an answering move on the right. Avoid stretching both arms to the edges throughout a centered phrase. A wide double can mark an accent.
- Follow the exit of each swing through the actual time available to prepare the next position **and angle**. Check [diagonals and fast runs](references/diagonal-context.md). Keep a predictable axis through a repeated cell. Look closely at left-hand ↗ in lane 1 and right-hand ↖ in lane 4. Give intentional turns a readable setup and release.
- Compare [Tech variations](references/tech-scenes.md), then [draw and verify guide arcs](references/tech-phrase.md) where a path benefits from guidance. Keep the character of an existing chart across difficulty changes. Compare expectations after the last pass with the [difficulty check](references/checks.md#compare-the-finished-chart).

## Put the scene where the player looks

- A [stage concept](references/stage.md) can start with music and a visual reference alone. Connect each entrance, peak and release to something heard. A keyboard, staff or pitch trace can show [the lead's pitch, length and rests](references/musical-objects.md). Emphasize individual words only with both meaning and timing evidence. Vary how [repeated lyrics](references/lyric-transitions.md) form and disappear. Use light, particles or lasers when the vocal is absent or unclear.
- Frame the action at [mid-distance beside the center](references/stage-focus.md). Extend long beams from a distant root toward the sides. Visible overlap behind notes or the HUD is allowed. Check depth at the same pixel and instant if a cue appears blocked. If a structural mesh cuts across the subject, test Big Mirror or FitBeat and remove only a confirmed obstruction. Preserve the lighting groups, rotation controllers, lasers and their events.
- Try [scene layouts and export](references/stage-scene.md) with the included examples. The basic SVG preview runs with Python alone. Plan for collision-free swings and clear sightlines while building. Run basic collision checks and sample the [approach in every difficulty](references/stage-readability.md) once at key passages after merging. Use detailed diagnostics only for a suspected issue or on request. Distinguish a projection, replay inspection and actual rendering.
- For stage-only work skip chart redesign. Preserve each binding, jump setting, playable note, obstacle, arc, chain, timing event and audio file. Prefer one fix that reads well across versions. Make local adjustments where a variant still conflicts.

## Verify and deliver

Use [one gain across the track](references/audio-levels.md) for new audio or a requested level change. Verify the decoded result and compare timing and dynamics with the same recording. Leave original audio bytes intact on other edits.

Separate [required limits from forecast gaps](references/checks.md#required-limits-and-forecasts). At an unrounded forecast gap of 10% or more, hold the affected chart for the required decision and continue other work. Reuse an existing decision on the same gap. Follow the [verification checklist](references/checks.md). The bundled [tool guide](references/stage-tools.md) lists optional dependencies. Inspect each command's `--help`. Repeated hits and cross-song matches flag passages to hear. Do not invent count or percentage limits during generation, selection or review. Real comfort and visibility require player feedback.

**Summarize in chat by default.** For each song, give the charts, requested metrics with estimates identified, mods and installation status. Add a brief staging note and any exceptions. **Create separate reporting materials only on explicit request and within its scope.** This includes HTML reports, comparison videos, contact sheets and slides.

Finish after required checks and delivery. Skip additional drafts, comparison sheets, full playback and new review tooling by default. Revisit only the affected passages and charts for a specific defect.

For full builds, new charts and new stages, the lead [reviews key passages once](references/quality.md) before finishing the [stage review](references/stage-review.md) with `python -B scripts/stage_review.py DIR --final` on the actual ZIPs, even for files-only delivery. For a chart-only review add `--packages ZIP_DIR`. Reconcile the original IDs and requested variants. Use `--stage-review` for new stages, `--chart-review DIR` for separate chart materials or `--existing-map` only for imports and limited edits without review records.

For a complete playable build, follow [verified installation](references/install.md) on a known Windows target when local delivery is in scope. Preserve existing maps and edits. An online upload or publication requires separate authorization. Summarize files, hashes, checks and any remaining uncertainty in chat.
