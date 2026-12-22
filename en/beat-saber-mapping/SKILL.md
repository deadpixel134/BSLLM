---
name: beat-saber-mapping
description: "Create, revise and review Beat Saber custom maps, v3 difficulty files and stage effects. Use for timing, hand roles, outer lanes, diagonal cuts, Tech arcs, drops, NPS or difficulty estimates, constant-gain audio matching and verified local installation. Analyze music videos and plan lyrics, pitched props, light beams and readable Cinema, Chroma, Noodle Extensions or Vivify scenes. Check note approach per difficulty, HUD depth, Big Mirror and FitBeat lighting and lasers."
---

# Beat Saber mapping

Read the shared rule and your role. Follow links as needed.

- **Delegation** — Follow explicit user choices and this skill. On assignment or resume, correct conflicting local instructions. Suggestions stay optional. Add no quotas.
- **Lead** — Preserve scope, exclusions, edits and delegated choices. For new work [prepare sources before analysis](references/workflow.md#start-from-the-request). Unattended runs acquire all assigned videos with audio and use recommendations. Share a common clock and use both workers’ evidence. Even for one song, [assign separate chart and stage workers and save progress](references/handoffs.md) when creating both. Use `--handoff chart` or `--handoff stage`.
- **Before building** — For new work or a full rearrangement, each chart and stage worker checks actual audio input. If available, each must personally hear the entire map recording before building. Only if unavailable, state why and [analyze the full track with tools](references/music-analysis.md). Distinguish listening from estimates.
- **Chart** — Choose sounds and rests by phrase in the [bar plan](references/arrangement.md). Preserve [hand flow](references/flow.md) and requested difficulty. Keep musical runs and shared figures without arbitrary caps.
- **Stage** — Link [phrases to finished scenes](references/stage-review.md). Consider [displaying lyrics](references/music-analysis.md#find-and-time-lyrics) first for wordy or vocal-led music. Without an MV, make the words and their emotional arc a primary source for the stage. If used, show every sung line and every reprise in full. Assess music and any matching footage before choosing mods. Let meaning, delivery and images guide accents and repetition. Stage effects may reinforce Cinema lyrics. Keep the next note readable.
- **Limited work** — Follow only the [relevant task](references/workflow.md). Preserve other charts and manual edits.

After merging, check collisions and [visibility geometrically](references/stage-readability.md) once per chart. Review [key passages](references/quality.md). Apply the [required checks and delivery](references/workflow.md#verify-and-deliver), including `stage_review.py DIR --final` for new charts or stages, even for files-only delivery. Reserve deeper inspection for issues or requests. Summarize in chat. Separate reports require a request. The lead [asks once before deleting outputs or backups](references/workflow.md#cleanup-after-delivery). Keep them without consent.

From the skill directory run `python -B scripts/read_section.py checks` for headings and line numbers. Read a range with `python -B scripts/read_section.py checks:10-14`. Reuse earlier results.
