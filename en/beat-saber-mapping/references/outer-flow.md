# Plan a route for both hands

Start at the player's current position. Mark one lead-in, the phrase and its return. Write the left and right columns together, numbered 1–4 from the player's left. A `23` grouping can move to `13` and `12`, settle, and return through `23`. A later response can travel through `24` and `34`. Mirror the weight of the answer where the music supports it. Allow different pitches, hand roles and timings. Keep one deliberate `14` double for a strong accent if the next motion can recover.

## Compare two treatments

Hold the rhythm and audio fixed. Try one version where both hands follow the lead toward the side and another where one hand reaches outward once. Review how the shoulders can turn, how high the other hand needs to be and how the next stroke starts. A centered run that repeatedly sends opposite arms to both edges often costs more reach than the editor suggests. A side phrase should have an entrance, a reason to stay and a way home.

A pair records two hands near one another in **time**. A player's actual weight shift, torso angle and reach need observation. A head position in a replay is only a clue. Avoid fixed torso rotation targets and strict left/right quotas.

```sh
python -B scripts/outer_flow.py Map.zip --member ExpertPlusStandard.dat --bpm 150 --examples 2
python -B scripts/outer_flow.py Draft.dat --bpm 150 --start 32 --end 48 --pair-ms 0
```

Read `manual_flags` first. The [inspector](../scripts/outer_flow.py) groups doubles and adjacent opposite-hand singles within 250 ms by default. Use `--pair-ms 0` for doubles alone. Look at `hand_columns`, `side_groups` and `side_changes`. Compare each side's first pair to locate entries. The switch report measures from the previous side's **last** pair. Check the music between distant groups. Review `routes` for inner-to-edge returns and repeated outer positions. In six-attack windows, distinguish a single stretch from repeated wide doubles, edge-only runs and sustained one-sided motion. Overlapping windows may describe one gesture.

## Reference material

The [100 public chart records](outer-patterns.jsonl) correspond to the [general and Tech collections](pattern-library.md). Fifteen had placement or other complications, so their filtered comparisons are null. The remaining charts supply 50 general and 50 Tech excerpts. `examples[].path` records beat, elapsed milliseconds, hand, position and arrow. The six example families cover a return, holding an edge, hand-height separation, a reply on the other side, a single wide accent and repeated edges. Inspect adjacent music on an authorized copy.

Among charts with at least 20 eligible pairs, the median share of `12` or `34` was 34.2% across 39 general charts and 31.8% across 46 Tech charts. These figures help select comparisons. Decide positions from the current music, then check [angles and recovery](diagonal-context.md).
