# Trace the swing

Use the [BSMG glossary](https://bsmg.wiki/mapping/glossary.html), [basic mapping](https://bsmg.wiki/mapping/basic-mapping.html) and [intermediate mapping](https://bsmg.wiki/mapping/intermediate-mapping.html) for terminology and examples.

| Term | Practical test |
| --- | --- |
| Swing | Group notes that share one continuous cut. Count distinct swings per hand as well as notes per second (NPS). |
| Parity | Track forehand and backhand for each hand. Decide which stance is physically available at the next cut. |
| Flow | Follow through from the end of the previous cut. Check reach, wrist rotation, recovery time and what comes next. |
| Reset | Identify the cue and time for the hand to return before repeating a swing. A dot alone gives no clear return cue. |
| Vision block | Project the earlier object onto a later arrow or dodge cue over the actual approach. Check both eyes and head movement where possible. |
| Handclap | Check whether the hands, wrists or controllers meet. Saber tips crossing alone is insufficient evidence. |
| NJS | Note jump speed controls approach speed. Use the actual half jump duration (HJD) in beats when screening overlapping approaches. |

Separate ordinary 4×3 notes from deliberate extensions, transformed tracks, stacks and unusual movement. Identify a swing's entry, cut, follow-through and available next stance. Trace both sequences independently. Combine them to inspect doubles, crossovers, hand collisions, occlusion by walls and recovery from leans. Check the path to the next stable accent.

**Build the height on the bottom and middle rows and widen the up-down distance where the music hits.** The farther the hands travel, the more energy the player feels. It makes a point on a strong beat, in a highlight or where notes are sparse, and so does the top row. This does not mean every strong beat. When the melody climbs or the phrase grows, lift one-handed upward cuts to the middle of the outer lanes first. A chart that stays at the bottom throughout keeps the hands still while the sound changes.

**No note may hide the next one.** A middle-row note sits near eye level and covers what follows in its own lane and the next lane outward until it is cut. In runs this is usually bottom ↓, middle ↑, bottom ↓ in one lane. Keep all three at the bottom, move the ↑ one lane outward, or lift it to the top where force is wanted. A top note does not hide a bottom one behind it. **If nothing is hidden, large moves up and down are fine.** `hidden` in `flow_review.py` finds the places.

**Keep both hands within three lanes.** Doubles start from lanes 2 and 3, both ↓ side by side at the bottom, both ↑ at the bottom or the top. Cut two touching notes in the same direction or in opposite ones that slide past each other (`↓↓`, `↗↙`), never spreading `↖↗` or closing `→←`. Lanes 1–2 or 3–4 after a shift to one side and 1–3 or 2–4 slightly open are fine too. **Lanes 1 and 4 together stretch the arms too far and cannot be taken in at a glance.** Save them for a rare big accent where notes are sparse. In alternation too, do not leave the left hand on lane 1 and the right on lane 4.

**Start from ↑ and ↓, and use a diagonal where the hand has somewhere to go.** Slant it toward the lane the hand moves to and return along the same slant, for the left hand ↖ out to lane 1 and ↘ back to lane 2. Keep the height change small when the hand crosses in half a beat. **Do not put a single diagonal between ↑ and ↓ that stay in place, and do not slant against the hand's way.** A player expects a run to keep the direction of its first two cuts, so do not slant only its middle or its two ends either. Avoid left ↗ on lane 1 and right ↖ on lane 4, and where you use one link it on the same slant, like `↙ ↗`. This is not a call for fewer diagonals. When in doubt see the [examples and exceptions](diagonal-context.md).

**Keep a run in one place for a bar and move it when the bar changes.** Shifting note by note is hard to read, and staying put for long is dull. If the place stays, change the rhythm. Cut alternating runs in matching directions, `L↓ R↓ L↑ R↑`. If the cut before does not lead into the run, rest one beat first. Half a beat is too short.

```sh
python -B scripts/flow_review.py Song.zip --member ExpertPlus.dat --start 32 --end 64 --gimmick 40:52 --hjd 2 --examples 4
```

If a parity model flags a reset, match its grouped swings to each hand, including stacks and continuations. Trace a sideways cut from the last clear stance to the next one. Check the actual recovery time, wrist path and opposite hand before keeping the turn or revising it.

Use `--cuts` over a short passage to check every block on the beat before describing a swing. Read `arrow` as the base direction, `offset` as the extra rotation and `heading` as their combined angle. Right is 0°, up is 90° and dots have no direction. `color` is the original color index. Check mirroring and animated notes against the rendered view.

**`otherCharts` compares with the other difficulties in the same Info.dat.** `sameHands` is the share of this chart's hits that the other also plays on the same beat with the same hand. `longestSame` lists where that goes on for longest. Listen to those stretches again and decide whether the two may be alike there. The share is only for reference. Never move notes to lower it.

**`rows` shows how high the notes sit.** The three numbers are the percent in the bottom, middle and top row. `upCuts` counts upward cuts alone, `beats` goes in steps of 32. There is no pass mark, so never move notes to reach a number. Listen again where the sound rises or grows but the height stays as before, and where upward cuts never leave the bottom. Hold those places against the height rule above. Leave them low if low fits the sound.

**`width` shows how far apart the hands are.** `doubles` counts how many lanes a two-hand hit spans. `2` is two neighbors, `4` is lanes 1 and 4. Charts made by people have more than half at `2` and about one in ten at `4`. Do not aim for that share. But if `4` is the most common, the chart turns the three-lane rule around, so place the doubles again. `outside` is the longest passage with the left hand only on lane 1 and the right only on lane 4.

**`diagonals` lists slanted cuts that stick out.** `alone` is a single slant between vertical cuts that stays in its lane or points against the hand's way, `inRun` a run that stays in place and slants only in the middle or at both ends, `inward` left ↗ on lane 1 and right ↖ on lane 4 without the same slant before or after. For each kind, eight in ten charts made by people or more have none. Try ↑ or ↓ on each beat listed and keep the slant only where it links both neighbors and feels more natural.

**`hidden` lists notes that stay behind an earlier note of another row until just before their hit.** `cells` names the covering cell and the covered one, `left` the seconds that remain once the note is free. Charts made by people have hardly any, so fix the passages one by one. Runs on one cell are not counted. It needs `Info.dat` beside the chart. Moving notes are not judged, `moving` gives their number.

Replace the example HJD with the value for the target difficulty and modifiers. The angle filter flags candidates. Resolve each by playing or inspecting the actual phrase. Preserve deliberate choreography and document exceptions. No count from this tool proves ranking eligibility or estimates stars.

## Compare the entire movement

If the next cut appears late, [compare the final opening with earlier visible intervals](stage-readability.md#when-one-block-hides-the-next-cut).

Use [body routes](outer-flow.md) to compare both hands across a side phrase and [diagonal context](diagonal-context.md) to inspect its entries and exits in milliseconds. Include the next phrase and the first recovery after a repeated run. A stable vertical axis helps a player read a rapid burst. When reviewing a successful replay, keep its timing and center of movement while testing a smaller directional correction.
