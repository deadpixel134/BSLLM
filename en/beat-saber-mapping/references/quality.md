# Review what the player will see and hit

The lead checks whether the scene carries the character and energy of this music during play. Technical results guide the review. They cannot establish artistic quality.

## Inspect the result

- Combine both [handoffs](handoffs.md). Listen at normal speed and follow the full progression. Revisit changes, peaks and the quietest or most uniform stretch in context. If an explanation could fit any recording, listen again.
- Find where the scene feels weakest. Compare an option that develops a useful layer such as movement, framing, depth, light, contrast or the relationship between lyrics and props. For repetition, long holds or thin passages, render a short alternative or compare an earlier draft. Keep the stronger choice, fix weak sections and watch again. Ease of production alone cannot justify a cut. There is no quota for objects, lyrics, mods or changes between choruses.
- Check the [approach on each chart](stage-readability.md), actual jump settings, eye travel and reading time. If in-game rendering is unavailable, project timed samples from the finished data. When overlaying notes on a render, [check camera alignment and frame times](stage-readability.md#align-a-cropped-render-before-combining-layers). Album covers and concept art cannot show the result. Disclose missing shader, stereo and performance checks.
- Inspect the sound and hand preparation behind a representative hit on each chart. Review [flow](flow.md), guide arcs, long stationary hand runs, attack overlap and the densest five seconds. Shared downbeats may be right. Avoid moving hits to improve a statistic or padding empty beats.

When two videos are available, use the [same-passage comparison](../scripts/stage_compare.py) with two drafts or a game capture. Run `python -B scripts/stage_compare.py song.ogg a.mp4 b.mp4 comparison --seconds 32.5 61` and open the new folder’s `index.html`. Requires FFmpeg, NumPy and SciPy. Check ambiguous edits yourself. Only use `--offset-a` or `--offset-b` for verified video time minus song time in seconds.

## Leave a verifiable record

1. Check each worker's files. For stage work, put representative frames, a contact sheet or video in `DIR/review/<ZIP basename without .zip>/`. Use PNG, JPEG, WebP, SVG, MP4, MOV or WebM. Identify passage times and chart-specific differences. Keep footage and reviews outside the distributable ZIP.
2. Run `python -B scripts/stage_review.py DIR --inspect 7` for song 7. Review actual events, possible recurrences, hand runs and timing overlaps. Add `--packages ZIP_DIR` for chart-only work. Save just the returned `review` object to `saveAs` after comparing any existing record. The command neither replaces nor approves reviews.
3. Describe the viewing conditions, time and limits in `method`. For each file in `play`, give a real note `beat` and a `finding` about musical role and movement. Under `stage`, enter a planned cue `beat`, what you saw in `observed`, the musical `fit` and multi-chart `readability`. If you show text, select a words cue and record reading time and contrast in `words`. Under `comparison`, give an actual scene, note or flagged recurrence beat in the weakest passage, a richer `alternative` and your comparative `judgment`.
4. Leave `decision` at `revise` while issues remain. Send the passage and problem back to the responsible worker. Merge and recheck. For [recurrence candidates](stage-review.md#link-the-phrase-to-the-finished-scene) include the evidence in the song review as well. Set `accept` only after reviewing the result.
5. Run `python -B scripts/stage_review.py DIR --final`, adding the same `--packages` for chart-only builds. If a batch uses separate folders, also compare stage deliveries with `python -B scripts/stage_review.py DIR --compare DIR2 DIR3`. Revisit identical plans, copied reviews or changes driven only by sequence numbers. Shared tools and visual themes are allowed.
6. Recheck changed work and its dependents. Save `package` after verification and `install` after [checking installation](install.md). The program checks consistency of evidence. Report the limits of any offline review.
