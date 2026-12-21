---
name: beat-saber-mapping
description: "Create, revise and review Beat Saber custom maps, v3 difficulty files and stage effects. Use for timing, hand roles, outer lanes, diagonal cuts, Tech arcs, drops, NPS or difficulty estimates, constant-gain audio matching and verified local installation. Analyze music videos and plan lyrics, pitched props, light beams and readable Cinema, Chroma, Noodle Extensions or Vivify scenes. Check note approach per difficulty, HUD depth, Big Mirror and FitBeat lighting and lasers."
---

# Beat Saber mapping

A player should be able to hear why a hand moves and anticipate where it will go next. Preserve approved timing, hand roles, custom data and manual edits. Use the requested scope. A stage-only revision keeps all gameplay and audio intact. A volume-only change keeps the chart, stage, cover and game settings intact.

## Start from the recording

For a new stage or major redesign, start the [stage review](references/stage-review.md) **before listening**. Create `stage-sources.json` from the original request in the dedicated ZIP directory (`DIR`). Preserve song IDs, exclusions and every assigned video link, including alternative edits and unclassified song videos. Keep full map audio separate from short videos.

- **Unattended.** Run `python -B scripts/stage_review.py DIR --init --unattended` to create `stage-review.json` and fetch each assigned video with sound automatically. Honor explicit download restrictions. Reuse verified matches. Report real failures, continue with accessible songs and retry with `python -B scripts/stage_review.py DIR --fetch`. Keep affected songs open until verified.
- **Interactive.** Run `python -B scripts/stage_review.py DIR --init` to create the review file. Ask before downloading when permission is open.

For a concept review alone, explain the analysis in your reply. When the user delegates choices, apply recommendations and skip preference questions. Review every included song. Decide on Cinema after analysis. Obtain separate authorization for software installation, bundling and publication.

1. Confirm the recording and the intended result. Use authorized local media when available. Confirm installing a missing tool separately. Respect choices already made. Follow [listening and timing](references/arrangement.md).
2. For a new chart, hear the entire recording. Compare the video against its own audio clock. Pick a recognizable phrase and a contrasting one, with timestamps. Use the [public pattern library](references/pattern-library.md) and any references the player supplied. Keep listening, data analysis and inference distinct. For a small correction include the lead-in and the following phrase.
3. Use the [briefing guide](references/clarify.md) when a decision is open. Establish who will play, what they should feel, success criteria and constraints. Recommend practical alternatives over the same bars and explain their tradeoffs. Compare the chart and the stage separately. Confirm tools, intensity, decorative arcs and any camera movement independently. The player stays stationary by default.
4. Honor requests for a review, a trial or direct full-song work. Keep a trial separate. State the agreed range of difficulty, scope and exclusions. Check representative passages in the final export.

## Give each hand a path

- Build the grid from the recording. Mark downbeats, tempo boundaries, pickups, sustained tones and intentional rests. Plan [rhythm and hand roles](references/phrasing.md) in phrases. Use the [drop comparison](references/drop-rhythm.md) to distinguish added notes from more frequent movements.
- Check [parity, recovery and visibility](references/flow.md). Plan [outer lanes and torso travel](references/outer-flow.md) before choosing directions. When the phrase goes left, look for an answering move on the right. Avoid stretching both arms to the edges throughout a centered phrase. A wide double can mark an accent.
- Follow the exit of each swing through the actual time available to prepare the next position **and angle**. Check [diagonals and fast runs](references/diagonal-context.md). Keep a predictable axis through a repeated cell. Look closely at left-hand ↗ in lane 1 and right-hand ↖ in lane 4. Give intentional turns a readable setup and release.
- Compare [Tech variations](references/tech-scenes.md), then [draw and verify guide arcs](references/tech-phrase.md) where a path benefits from guidance. Keep the character of an existing chart across difficulty changes. Compare expectations after the last pass with the [difficulty check](references/checks.md#compare-the-finished-chart).

## Put the scene where the player looks

- Listen to the selected recording and watch each assigned video. Describe a timed moment and the scene the player should see. Compare [ways to stage it](references/stage.md), giving each mod a specific role. Give Cinema no automatic priority. For a new stage or major redesign, record the choice and reasons for each song, then run `python -B scripts/stage_review.py DIR` before building. Resolve every pending decision.
- A [stage concept](references/stage.md) can start with music and a visual reference alone. Connect each entrance, peak and release to something heard. A keyboard, staff or pitch trace can show [the lead's pitch, length and rests](references/musical-objects.md). Emphasize individual words only with both meaning and timing evidence. Vary how [repeated lyrics](references/lyric-transitions.md) form and disappear. Use light, particles or lasers when the vocal is absent or unclear.
- Frame the action at [mid-distance beside the center](references/stage-focus.md). Extend long beams from a distant root toward the sides. Visible overlap behind notes or the HUD is allowed. Check depth at the same pixel and instant. If a structural mesh cuts across the subject, test Big Mirror or FitBeat and remove only a confirmed obstruction. Preserve the lighting groups, rotation controllers, lasers and their events.
- Try [scene layouts and export](references/stage-scene.md) with the included examples. The basic SVG preview runs with Python alone. For a shared scene, inspect the [approach in every difficulty](references/stage-readability.md), including the movement before the jump. Distinguish a projection, replay inspection and actual rendering.
- For stage-only work skip chart redesign. Preserve each binding, jump setting, playable note, obstacle, arc, chain, timing event and audio file. Prefer one fix that reads well across versions. Make local adjustments where a variant still conflicts.

## Verify and deliver

Use [one gain across the track](references/audio-levels.md) for new audio or a requested level change. Verify the decoded result and compare timing and dynamics with the same recording. Leave original audio bytes intact on other edits.

Follow the [verification checklist](references/checks.md). The bundled [tool guide](references/stage-tools.md) lists optional dependencies. Inspect each command's `--help`. Numerical flags indicate passages to investigate. Real comfort and visibility require player feedback.

For new stages and major redesigns, finish the [stage review](references/stage-review.md) with `python -B scripts/stage_review.py DIR --final` on the actual ZIPs, even for files-only delivery. Report the outcomes and use `--stage-review` on every installer invocation for these builds.

For a complete playable build, follow [verified installation](references/install.md) on a known Windows target when local delivery is in scope. Preserve existing maps and edits. An online upload or publication requires separate authorization. Report files, hashes, actual tests and remaining uncertainty.
