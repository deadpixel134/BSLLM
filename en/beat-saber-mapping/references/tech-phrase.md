# Plan and verify Tech arcs

Sketch the last two same-hand onsets before the turn and the first two after it. Mark fixed accents. Compare the entry and exit together. Change one variable at a time, such as lane, cut direction, offbeat placement or recovery. Check both wrists with the surrounding notes restored.

For a left-hand synth that alternates down-left and down-right, let the right hand answer between pulses. Try these chronological orders.

| Four hits in time | Left hand alone | Right hand alone | What to inspect |
| --- | --- | --- | --- |
| L↙ R↘ L↘ R↙ | ↙ ↘ | ↘ ↙ | Outward pair then inward pair. Check the space between controllers. |
| L↙ R↙ L↘ R↘ | ↙ ↘ | ↙ ↘ | Both hands lean the same way. Check whether the answer catches the first wrist on its return. |

The two cuts per hand both point downward. Preserve that twist when intended. Check the available forehand or backhand, angle and return path in context. Switching models at a repeat can give the right hand two successive ↙ cuts. Recheck from the preceding answer through the next strong beat. Slow the phrase down and inspect full-speed reach before recommending it.

## Choose the path before drawing the arc

**A Tech chart made beside an Expert+ is not that Expert+ with other angles.** For each phrase choose again which sound it follows and which hand takes it. Keep the same hits where they suit the phrase best. `otherCharts` in the [quick check](flow.md) shows where the two match.

```sh
python -B scripts/tech_phrase.py ExpertPlus.dat --start 8 --end 12 --bpm 120 --context 3
python -B scripts/tech_phrase.py ExpertPlus.dat --start 8 --end 12 --bpm 120 --option "L:8:2 R:9:1:3:0" --lock L:9
python -B scripts/tech_arc.py Draft.dat --arc L:8:10:cw:1:0.8 --arc L:10:11 --output Guided.dat
python -B scripts/tech_arc.py Guided.dat --arc L:8:10:cw:1:0.8 --arc L:10:11 --check
```

Use beats, coordinates and directions from the actual file. `--probe L:8` compares eight candidate directions when both neighboring swings are clear. Options are read-only. Protect hand-edited notes with `--lock`.

A v3 arc is a curve in `sliders`. A chain in `burstSliders` has slices to cut. Use a guide arc to show the route between adjacent swings of one hand. Check the head and tail colors, beats, lanes, arrows, multipliers and mid-anchor mode. At an intermediate hit, one arc can end as the next begins. Use cw or ccw in the helper only with matching or opposite arrows in the same column. Distinguish intended guidance from decorative lines. Review chains, ambiguous groups, transformed endpoints and conflicting arcs manually. The helper writes a fresh file and can recheck an exported ZIP with `--member`. Inspect the final curve from the player's position.

## Vary the response

The [22 Tech comparisons](tech-scenes.md) show how the same attack spacing can support different hand roles. Before adding a guide, read the previous stroke and the exit after the proposed end. Check that both endpoints belong to the intended playable hand. Inspect the complete curve, following note and opposite forearm at speed. Keep decorative lines separate from playable guidance.
