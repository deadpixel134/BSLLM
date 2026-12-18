---
name: beat-saber-mapping
description: "Create, revise or review Beat Saber custom maps. Use for music timing, difficulty spreads, vocal and percussion hand assignments, Tech parity and guide arcs, v3 chart inspection, lighting, Chroma or Noodle Extensions scenes, Vivify planning, player visibility, and packaging or installing validated maps."
---

# Beat Saber mapping

Make the sound behind each swing identifiable. A player should be able to anticipate the next phrase from the previous one. Preserve approved timing, hand roles, custom data and manual edits.

## Establish the brief

1. Check the requested scope. For review, installation or a small correction, start with the supplied files and avoid redesigning the song. For a new arrangement, use [listening and timing](references/arrangement.md). Offer to acquire a reference video with yt-dlp if needed. Confirm installation separately if the tool is missing. Use only authorized sources.
2. Listen through the actual audio before recommending a direction. If a music video is relevant, compare the edit with the audio. Identify two contrasting phrases with timestamps. Consult the [pattern library](references/pattern-library.md) and its two sets of public map statistics for comparable musical decisions.
3. Use the [briefing guide](references/clarify.md) if a missing decision would change the work. Establish who will play, what they should feel, success criteria and constraints. Recommend one option at a time with a concrete sound and movement. Avoid repeating settled questions.
4. Compare chart and stage choices separately over the same bars. Confirm the tools, intensity, decorative arcs and any player movement individually. Keep the player stationary by default. Record agreed scope and exclusions. If the user requested the full song directly, validate representative sections in the finished map.

## Build or revise

- Define the grid from the actual audio. Document lead-in, first downbeat, BPM changes, pickup notes and intentional silences. Work in bars and phrases. Use [rhythm and hands](references/phrasing.md) for call and response, accents, offbeats and differences between difficulties.
- Trace each hand through the boundaries. Review [parity, flow and visibility](references/flow.md). For a twist, compare alternative entrances and exits with [Tech phrases and arcs](references/tech-phrase.md). Connect intended same-hand paths with arcs where appropriate. Recheck the exported file.
- Design backgrounds around the sound and the player's real sightlines. Use [stage design](references/stage.md) to compare palettes, shapes, mod requirements and transitions. Use [layout and timing tools](references/stage-scene.md) for overlapping cues. HUD overlap alone is acceptable for effects behind the interface. Keep incoming arrows and dodge cues readable.
- Treat heuristics as prompts for investigation. Separate ordinary notes from choreographed exceptions. Keep gameplay changes independent from experimental lighting. Never assume an automated pass establishes comfort or ranking eligibility.

## Verify and deliver

Use [format, release and verification checks](references/checks.md). Consult the current documentation for the target game, mods and destination. Keep platform-specific ranking rules separate. Use the eight bundled scripts from this skill directory with Python 3.12+. Most accept standalone v3 difficulty files or a ZIP with `--member`. Check each tool's `--help` before use.

For a complete playable build, follow [verified installation](references/install.md) when a local installation is in scope. Respect requests for files only, analysis, or a preview. Never install on an ambiguous target. Treat an online upload and public release as separate actions requiring authorization. Report delivered files, hashes, actual tests and remaining uncertainties.
