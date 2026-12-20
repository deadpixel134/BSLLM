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

```sh
python -B scripts/flow_review.py Song.zip --member ExpertPlus.dat --start 32 --end 64 --gimmick 40:52 --hjd 2 --examples 4
```

Replace the example HJD with the value for the target difficulty and modifiers. The angle filter flags candidates. Resolve each by playing or inspecting the actual phrase. Preserve deliberate choreography and document exceptions. No count from this tool proves ranking eligibility or estimates stars.

## Compare the entire movement

Use [body routes](outer-flow.md) to compare both hands across a side phrase and [diagonal context](diagonal-context.md) to inspect its entries and exits in milliseconds. Include the next phrase and the first recovery after a repeated run. A stable vertical axis helps a player read a rapid burst. When reviewing a successful replay, keep its timing and center of movement while testing a smaller directional correction.
