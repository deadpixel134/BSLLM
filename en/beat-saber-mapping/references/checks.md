# Verify the build

1. **Format.** Match [Info.dat](https://bsmg.wiki/mapping/map-format/info.html) and the [difficulty format](https://bsmg.wiki/mapping/map-format/beatmap.html) to the game and editor. Parse every JSON document. Check finite values, chart references, audio duration, BPM events, preview window, filenames, color schemes and required mods. For v4 include the audio analysis and referenced lightshows. Use v3 review helpers only on compatible input.
2. **Timing.** Compare the packaged audio to the chart at the lead-in, first hit, each tempo boundary, a dense passage and the outro. Check the first playable approach and recovery time after the last cut.
3. **Gameplay.** Compare all intended difficulty files. The final check rejects unknown arrow values, and required notes before or after the recording. Notes overlapping in the same cell and lane at the same beat appear only in `warnings`. Keep them if intended. Inspect duplicate placements, stacks, collisions, reversals, ambiguous dots, simultaneous hits, bombs, walls and arc endpoints. Review same-hand transitions around edits and protected hits. Verify every planned guide arc against the final file.
4. **Stage.** Check lighting, tracks and asset lifetimes. **Start the game in flat mode (FPFC) for a visual check only when the user asks.** Otherwise skip it without asking and report the game picture as unverified. `--final` only blocks changes of the player's height. Trace other viewpoint motion yourself. Use the normal key-passage review to check transitions, performance and note readability. Record what remains unverified.
5. **Package.** Place the actual files at ZIP root. Include the cover, audio, metadata, difficulties, required lighting, custom icons and applicable bundles. Exclude tools, editor backups, receipts and private paths. Test CRCs and re-open the archive. Record its SHA-256. Install only within the requested scope.
6. **Destination.** Local use, uploading, publishing and applying for ranking are separate steps. Consult current [BeatSaver terms](https://beatsaver.com/policy/tos), [BeatLeader criteria](https://beatleader.wiki/en/ranking/rules/criteria) or [ScoreSaber](https://scoresaber.com/) as applicable. Confirm distribution rights for all included media and disclose AI-generated notes accurately. List mods, platform limitations, flashing lights and a verified preview if available. Check the public page and downloadable files after publication.

## Verify every stage against its plan

For unattended work, reconcile every assigned reference, including alternative edits, with verified video and audio. Report any failed source by song ID. Continue reviewing accessible songs and retry with `python -B scripts/stage_review.py DIR --fetch`. Keep affected songs incomplete until verified. Plan checks, final checks and installation never download media.

For new charts and stages [review the merged build](quality.md). For new stages and major redesigns, keep the [stage review](stage-review.md) files beside the ZIPs and outside the archives. Run `python -B scripts/stage_review.py DIR --final` before delivery, including ZIP-only requests. For a separate chart-only review use `--final --packages ZIP_DIR`. Resolve missing or pending entries and any mismatch between the plan and the packaged Cinema settings. Check playback, synchronization and the fallback in game when possible. Report which checks you ran.

Group the results by `use`, `reference`, `skip`, `na` and `defer`. Give counts, song IDs and reasons. For each deferral, name the blocker and fallback. Honor explicit playback requests. Otherwise a fully reviewed batch can omit Cinema entirely.

## Difficulty labels

Keep the credited artist, title and mapper in their own fields. Use the song's real subtitle only where appropriate. A characteristic is a selectable mode. A difficulty is a slot inside that mode. Tech is a play style. For v2 metadata use a valid base slot such as `ExpertPlus` with its correct rank, then set `_customData._difficultyLabel` to `Tech` on the difficulty. When a characteristic exclusively contains that chart, its own `_customData` can hold `_characteristicLabel` and `_characteristicIconImageFilename`. Include the named icon and check [SongCore](https://github.com/Kylemc1413/SongCore) support and settings. The hover hint, tab icon and difficulty button are distinct. Web and unmodded clients may show the base slot. Document how to find Tech in the description.

## Required limits and forecasts

Record hard user constraints separately from forecasts. Only when requested, add limits keyed by final display names in [the original request](stage-review.md). These values are examples, not defaults.

```json
{"variants":["Expert+","Expert++","Tech"],"requirements":{"Expert++":{"minNps":5,"stars":[7.4,10]}}}
```

[Chart checks](../scripts/chart_checks.py) match each characteristic, slot, display name and actual file in the final ZIP. For `minNps` or an average forecast, ffprobe measures the main recording and the checker divides playable color notes by its duration. For a required star range, supply `ratings` on the corresponding review row. Use the SHA-256 of the final difficulty file, its metadata NJS and a model/version or comparison basis. Repeat a point estimate at both ends. Reassess when the file or NJS changes.

```json
{"ratings":{"Expert++":{"estimate":[7.8,8.4],"basis":"Model version or comparable charts","sha256":"SHA-256 of final chart bytes","njs":16}}}
```

```text
python -B scripts/difficulty_gap.py --actual-average 820 150 --min-nps 5 --stars 7.4 10 --required-stars 7.4 10 --estimate 6.2 7.5 --json
```

`requirementsMet` answers only the hard limits. **When a star estimate only partly overlaps the request (`uncertain`, with `borderline` true), finish and install the map** and tell the user both ranges. `--final` passes it with an entry in `warnings`. Never widen an estimate to create an overlap. No estimate (`unknown`) and unmet limits (`missed`) stay unresolved. `confirmationRequired` reports a forecast gap of at least 10% before rounding. A successful calculation can still require a decision. `--stars` is the agreed forecast, `--required-stars` the range the user insists on and `--estimate` the estimate of the finished chart. Use `--actual-average NOTES SECONDS` only without an average forecast. During unattended work, leave unresolved charts open while continuing the other songs. Delegating preferences does not approve unrequested changes.

### Record only agreed forecasts

In `request-scope.json` key each forecast by song ID and variant. Include only agreed metrics. This example uses average NPS, the sliding five-second peak NPS and estimated stars.

```json
{"forecasts":{"1":{"Expert++":{"average":[5,6],"peak":[8,10],"stars":[7.4,10]}}}}
```

`--final` measures the full audio for an average and uses the chart’s tempo changes for a peak, excluding the right endpoint of each window. Resolve unsupported legacy tempo data first. A missing star estimate stays `unknown` and blocks a hard star requirement.

For gaps of 10% or more follow the decision procedure below. **Only after an explicit decision to keep that difference**, add `{"approvedGaps":{"Expert++":{"keep":"value reported by the checker","basis":"where the user accepted this gap"}}}` to that song’s review row. Reuse it for the same gap. Never infer consent from the generated value or delegated recommendations.

## Compare the finished chart

Use compatible definitions for the estimate and the final count. For each difficulty, count playable notes in the agreed duration, then find the busiest sliding five seconds and record its timestamp. Describe grouping and exclusions. Compare a new BeatLeader estimate only when supported by evidence. Label estimates, model output and official ratings separately.

```sh
python -B scripts/difficulty_gap.py --average 4 5 900 200 --peak 7 9 41 --stars 6 7 --estimate 6.2 6.9
```

The [range comparison](../scripts/difficulty_gap.py) reads numeric inputs. A completed estimate overlapping the agreed interval has zero gap. For an outside result, measure the distance to the nearest boundary as a percentage of that boundary. A gap of **10% or more** on either side calls for a choice to keep, raise or lower the difficulty. Recommend keeping natural movement first. Never fill a rest or force a wrist turn to meet a number. If a revision is chosen, offer two or three feasible options where possible, showing the retained signature, changed movement and expected range. Apply the selected scope and check it again. Do not repeat a settled decision.

## Stage and sound

For each binding, compare [pre-jump and jump paths](stage-readability.md) to synchronized moving bounds across the song. Inspect [environment selectors and light routing](stage-focus.md#keep-the-lights-and-lasers) and look closer if brightness obscures a cue. Compare the package with its baseline. Inspect the [audio](audio-levels.md) in the actual ZIP. For a stage-only change verify the original audio hash. Reopen each chart after export and record what still needs a game or headset check.
