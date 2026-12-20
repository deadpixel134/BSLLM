# Check what actually accelerates at a drop

Listen to equal-length windows in the buildup and the drop. Mark the downbeat, the subdivisions that continue underneath it and the first breath after the impact. Count distinct attack times, then separate each hand. Two blocks at one instant can sound heavier while leaving a longer gap before the next movement.

Try a short two-hand down accent, a single-hand upstroke, another down accent and a lift by the other hand. Compare a continuous series of two-hand vertical rebounds. Preserve the lead-in and the recovery. Choose the one the recording supports. If the buildup already spends every subdivision, try thinning the fill while keeping its distinctive attacks.

```sh
python -B scripts/drop_review.py ExpertPlusStandard.dat --bpm 210 --a 144 160 --b 176 192 --step 0.5
```

The [comparison tool](../scripts/drop_review.py) accepts v3 with BPM events or fixed-tempo v2. Give a ZIP member explicitly with `--member`. Ranges use chart beats and exclude their end. Compare `times`, `times_per_s` and `both` with `notes`, `nps`, `left_times`, `right_times` and `stack_times`. At 210 BPM, half a beat allows about 143 ms. Use `longest_run_times`, `accent_candidates` and `vertical_double_runs` to locate sustained patterns. Inspect overlap at their boundaries.

In [one public Expert+ example](https://beatsaver.com/maps/1c5fd), those two 16-beat windows each have 32 attacks and 52 notes, but the split between the hands changes from 21/31 to 31/21. A single sweep through several blocks changes the count again. Check [hand flow](flow.md) and [difficulty](checks.md) after editing.
