# Compare 22 Tech gestures

Choose one comparison with a similar sound or movement. Watch the setup, action and recovery in [Tibytes' selection](https://www.youtube.com/watch?v=FW64RfVm93o). Locate the matching passage A in the credited map, then listen to B. Sketch a fresh answer for your own music. Distinguish a visible saber trail from an authored Arc.

The scene number opens the video. The map title opens BeatSaver. A and B are **starting beats in the map**. Eight consecutive distinct color-note attacks line up within 1 ms relative to the first. Multiple notes on one beat share an attack time. Check that the music also repeats. B can be earlier than A.

| Clip | Map | Beats A → B | What to try |
| --- | --- | --- | --- |
| [1](https://www.youtube.com/watch?v=FW64RfVm93o&t=52s) | [pineapple](https://beatsaver.com/maps/45910) | 69 → 133 | Add a single-hand answer to horizontal doubles |
| [2](https://www.youtube.com/watch?v=FW64RfVm93o&t=75s) | [Data Loss](https://beatsaver.com/maps/362c5) | 316 → 336 | Establish a direction around a dot |
| [3](https://www.youtube.com/watch?v=FW64RfVm93o&t=100s) | [Cruel Oath](https://beatsaver.com/maps/4421d) | 103.5 → 407.5 | Keep the entrance and exit while changing the wrist turn |
| [4](https://www.youtube.com/watch?v=FW64RfVm93o&t=123s) | [HER](https://beatsaver.com/maps/4019d) | 97.5 → 305.5 | Change positions during a wall |
| [5](https://www.youtube.com/watch?v=FW64RfVm93o&t=147s) | [Everything You Have Done](https://beatsaver.com/maps/3aaeb) | 69 → 320 | Vary height in a low run |
| [6](https://www.youtube.com/watch?v=FW64RfVm93o&t=176s) | [Gangnam Style](https://beatsaver.com/maps/4341d) | 316 → 712 | Carry the direction through a crossover |
| [7](https://www.youtube.com/watch?v=FW64RfVm93o&t=198s) | [911](https://beatsaver.com/maps/44baf) | 269 → 317 | Make one wide reach and return with both hands |
| [8](https://www.youtube.com/watch?v=FW64RfVm93o&t=227s) | [Howl in the Night Sky](https://beatsaver.com/maps/29f79) | 1073 → 177 | Swap the hands' heights in a crossover |
| [9](https://www.youtube.com/watch?v=FW64RfVm93o&t=253s) | [Gleodream](https://beatsaver.com/maps/3aa79) | 144 → 383 | Move from long vertical groups into quick alternation |
| [10](https://www.youtube.com/watch?v=FW64RfVm93o&t=278s) | [The Master](https://beatsaver.com/maps/3db71) | 107.5 → 155.5 | Change the axis and endpoint of a group |
| [11](https://www.youtube.com/watch?v=FW64RfVm93o&t=300s) | [Accelerate](https://beatsaver.com/maps/36bce) | 189.5 → 157.5 | Prepare both hands before a burst |
| [12](https://www.youtube.com/watch?v=FW64RfVm93o&t=322s) | [Hi Hi](https://beatsaver.com/maps/33e6d) | 137.75 → 329.75 | Read staggered arrows and dots in order |
| [13](https://www.youtube.com/watch?v=FW64RfVm93o&t=346s) | [WYNEHOUSE](https://beatsaver.com/maps/9da6) | 139.75 → 395.75 | Recover direction after a passage of dots |
| [14](https://www.youtube.com/watch?v=FW64RfVm93o&t=369s) | [Someone Special](https://beatsaver.com/maps/39f9d) | 136 → 395 | Shift the double accent |
| [15](https://www.youtube.com/watch?v=FW64RfVm93o&t=391s) | [Muñekita](https://beatsaver.com/maps/3b110) | 28 → 181 | Change the starting hand for the same vocal |
| [16](https://www.youtube.com/watch?v=FW64RfVm93o&t=414s) | [white girl manifestation type beat](https://beatsaver.com/maps/38167) | 183.453125 → 221.953125 | Follow through the same cell in two colors |
| [17](https://www.youtube.com/watch?v=FW64RfVm93o&t=437s) | [DAICON V](https://beatsaver.com/maps/3f114) | 140 → 504 | Give one hand a rest after a familiar opening |
| [18](https://www.youtube.com/watch?v=FW64RfVm93o&t=462s) | [Packet Hero](https://beatsaver.com/maps/3b7fa) | 443.5 → 563.5 | Hand off the fast part |
| [19](https://www.youtube.com/watch?v=FW64RfVm93o&t=484s) | [Dystopian Exodus of the Magical Girls](https://beatsaver.com/maps/31b45) | 437 → 13 | Preview a turn with height in the outer lane |
| [20](https://www.youtube.com/watch?v=FW64RfVm93o&t=509s) | [Novablast](https://beatsaver.com/maps/23596) | 497.25 → 598.25 | Switch hands between short doubles |
| [21](https://www.youtube.com/watch?v=FW64RfVm93o&t=535s) | [ANALYS](https://beatsaver.com/maps/367fe) | 257.8125 → 283.8125 | Trace the return from an outer reach |
| [22](https://www.youtube.com/watch?v=FW64RfVm93o&t=557s) | [GENTLEMAN](https://beatsaver.com/maps/43961) | 131 → 19 | Arrive at the same response from a different opening |

## Limits and reproduction

The [data](tech-scenes.jsonl) includes file hashes, mapper credits, timing offsets and evidence for the difficulty. These comparisons use Standard. Rows 9, 17 and 18 use Expert, the rest Expert+. Row 20 could show either Standard or Lawless. The current files in rows 2–4 postdate the video published on 9 May 2025. Treat the exact version and performance identification as estimates.

```sh
python -B scripts/tech_repeats.py ExpertPlusStandard.dat --bpm 128 --start 69 --end 72.25 --target 133
```

This example assumes the file in row 1. Use [tech_repeats](../scripts/tech_repeats.py) on an authorized v3 file. Omit `--target` and set `--limit 6` to explore other entrances. Compare attacks, roles, positions, directions and any added notes. Verify the intended difficulty and any custom transforms. Then test [a guide through the turn](tech-phrase.md) and the next unassisted stroke.
