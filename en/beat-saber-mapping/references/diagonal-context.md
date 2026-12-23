# Give a diagonal a visible reason

Trace the **exit of the last cut → entry into this one → next position and angle** for the same hand. Check two cuts on either side at play speed, then include the other hand, walls and visibility. Estimate how much time remains after follow-through. The distance between blocks in an editor can conceal a short recovery or a long gap.

- For vertical rebounds in the same cell, try a continuous up/down axis first. Review an isolated diagonal hidden halfway through a burst. For a four-hit run, also flag a slanted first and last arrow surrounding two straight cuts. Players often anticipate the axis from the start.
- For the left hand in column 1, review ↗. For the right hand in column 4, review ↖. A return toward the middle alone is weak evidence for either. Compare ↑, a moved starting position and a prepared diagonal pair. A tilted wrist exit should lead somewhere the next note can accept.
- Keep a deliberate turn when the earlier height, lane travel, continuing cut axis or clear pause prepares the player. In a Tech passage, retain the intended rotation and verify the release after the burst. An arc can clarify a path once the swing itself works.
- Compare a same-timing alternative. Keep a successful [body route](outer-flow.md) intact when only one direction is wrong. Check the last hit and first note of the next phrase together.

```sh
python -B scripts/diagonal_context.py Draft.dat --bpm 150 --start 138 --end 146 --examples 4
python -B scripts/diagonal_context.py New.zip --member ExpertPlusStandard.dat --before Old.zip --bpm 150 --examples 0
python -B scripts/swing_time.py Draft.dat --bpm 150 --start 138 --end 146 --hand L
```

Use [diagonal_context](../scripts/diagonal_context.py) to locate the run and [swing_time](../scripts/swing_time.py) to inspect the real intervals. Reports over 120 rows are shortened to a summary with the fastest places. Narrow the range around those beats, or add `--all`. These tools stop when `--bpm` differs from the base BPM in Info.dat and name the value to use. For a supplied v1 local replay, add `--bsor play.bsor` to the last command on the matching v3 DAT beside legacy Info.dat. Verify its level hash, characteristic and difficulty. Limit replay claims to the actual recorded passage. Treat custom trajectories, dots, stacks, angle offsets and obscured turns individually.

## What the comparison suggests

In the [public sample](outer-patterns.jsonl) the inward-upward arrow accounted for 58 of 5,439 eligible outer upward cuts in general charts and 68 of 4,818 in Tech. In same-hand inner → outer → inner passages with each gap between 125 and 700 ms, the corresponding counts were 0 of 1,736 and 1 of 1,231. In the small same-cell four-hit sample, none of 28 general or 23 Tech windows tilted only the endpoints. These counts identify places worth inspecting. Preserve an intentional gesture that reads clearly and fits the timing.
