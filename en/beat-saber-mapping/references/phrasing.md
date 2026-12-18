# Phrase, hand roles and difficulty

Pick one audible lead and a supporting pulse. Let either hand carry a complete call and its echo. Switch roles on a breath or the next call. Alternating every syllable can work for a scale, while a stable lead hand often makes a syncopated vocal easier to recognize. A double emphasizes a shared impact. A sustained sound rarely needs every subdivision hit.

For a sixteen-beat example, assign the first call and echo to the right hand at relative beats 0, 0.5, 1, 1.5 and 2.5, repeated four beats later. Keep the left hand on quarter notes. Swap after eight beats. Load the [plan](phrase-example.json) and review where the melody and drums meet. At each boundary trace the last swing by each hand into its next entry.

Keep an existing Expert intact when adding a harder chart. Intensify the phrase that gained a sound, such as fast consonants or offbeat synths. Return to the familiar hook. To simplify, remove supporting subdivisions first, preserve recognizable accents and retest the following parity. An extra rest can expose a repeated forehand. For Tech, spend difficulty on controlled rotation and recovery. For Speed, keep the path economical during the fastest bursts.

## Inspect the exported v3 difficulty

```sh
python -B scripts/bar_review.py ExpertPlus.dat --start 32 --end 48 --bar 4
python -B scripts/phrase_review.py ExpertPlus.dat --start 32 --end 48 --bpm 140 --plan references/phrase-example.json
python -B scripts/phrase_review.py ExpertPlus.dat --start 32 --end 48 --bpm 140 --compare-start 96
```

Ranges include the start and exclude the end. Re-run with a different bar length across meter changes. Bar review groups same-hand notes at one beat. Examine entry gaps, onset positions and changes of spacing. A deliberate pickup can look irregular. Phrase review compares roles, travel and repeated columns. For another difficulty supply `--compare` and, for a ZIP, `--compare-member`. Plan beats are relative to the review window. Hands use L, R, B or a dash. Optional column numbers in the plan start at 1, while v3 note x coordinates start at 0. Verify each reported discrepancy by ear.
