# From the music and video to a stage decision

Use this review for a new stage or a major redesign. For advice alone, explain the observations and choice in the response. Preserve the existing stage on unrelated edits. When the user delegates recommendations, skip the preference questions and still analyze each song.

## Collect the assigned videos before analysis

For a new stage or major redesign use a dedicated ZIP directory `DIR`. For new chart-only work, or to verify multiple charts without redesigning the stage, set `task` to `chart` and use a separate materials directory for `DIR`. A request for a critique or concept alone ends with the analysis.

### Record the request independently

Keep the original numbered table separate from the working roster. [Capture](../scripts/request_scope.py) a UTF-8 TSV or Markdown table with a number, title and sources. Put each local file in a separate column. Relative paths are read from the table’s directory. Copy the resulting paths relative to `DIR` into the roster. A link in a description can carry the full recording or another edit. Use `#`, `ID` or `번호` as the first header. Give the tool the table alone and compare its IDs and link counts to the original.

```text
python -B scripts/stage_review.py DIR --capture songs.txt --mode unattended --delivery zip --exclude 3 --variants "Expert+" Tech
```

Change options to match the request. Use `--mode interactive` for interactive work, `--delivery install` for local installation and `--task chart` for chart-only work. Use `--forbid-downloads` only for an explicit restriction. Omit optional exclusions and variant names when unspecified.

For a single song, prose or mixed sources, write `request-scope.json` directly from the original request or agreement. Retain excluded IDs in `items`. Complete a captured table with any extra assignments in the request.

```json
{
  "mode":"unattended", "delivery":"zip", "task":"stage",
  "items":{"1":["short.mp4","full.ogg","alternate.mp4"], "2":["track.ogg"], "3":[]},
  "exclude":["3"], "audio":{"1":"full.ogg"},
  "videos":{"1":["short.mp4","alternate.mp4"],"2":[]},
  "variants":["Expert+","Tech"], "delegated":["stage"]
}
```

- Keep the run `mode` separate from `delegated` choices. Use `"downloads":"forbid"` only when instructed. If the user requires direct playback on specific songs, list those IDs in `playback` and mark them `"required":true` in the roster. Reference acquisition grants no playback or distribution permission.
- Retain every distinct assigned link. Pin assigned recordings in `audio` and each song’s assigned videos in `videos`. Record shared audio/video sources in both. An empty list means confirmed audio-only. Use `variants` for the requested final display names, including retained charts. Qualify repeated labels such as `Standard/Expert+`. For different sets of variants or [required limits](checks.md#required-limits-and-forecasts), group by common requirements, keep original IDs and reconcile all groups with the full request.

### Identify each recording

Write `stage-sources.json` from the requested sources before analysis. Never infer the list from completed ZIPs.

```json
{
  "1":{"audio":"full.ogg","kind":"mv","video":"short.mp4","videos":["alternate.mp4"],"zip":"01.zip"},
  "2":{"audio":"track.ogg","kind":"audio","video":null,"zip":"02.zip"},
  "3":{"exclude":"Keep the existing map"}
}
```

Use a URL, YouTube ID or local path relative to `DIR` for `video`. Put additional references in `videos`. Set the kind to `mv`, `lyrics`, `visualizer`, `live` or `other`. If one link has uncertain content, start with `other` and the same link for audio and video. Reserve `audio` with `null` for a confirmed audio-only source. A failed fetch does not establish that a source is audio-only.

1. For unattended work run `python -B scripts/stage_review.py DIR --init --unattended` before analysis. The [checker](../scripts/stage_review.py) verifies IDs, links, exclusions and mode. It reuses verified local copies or fetches every assigned video with sound into `stage-media` beside `DIR`. See [tools](stage-tools.md) for dependencies.
2. For interactive work or explicit download prohibition use `python -B scripts/stage_review.py DIR --init`. This works offline. An unattended run with downloads prohibited still verifies the supplied local clips and their sound. Resolve open download decisions using the [recording guide](arrangement.md).
3. Record actual failures and keep analyzing the other songs. Resolve the cause and run `python -B scripts/stage_review.py DIR --fetch` to retry. An unavailable assigned source keeps that unattended song open.
4. On resume, check the original request. Use `--refresh` in place of `--init` for a changed roster or older review, keeping `--unattended` when applicable. This preserves a backup and reopens changed entries. After replacing local files, use `--fetch` for normal unattended work or `--refresh` alone when downloads are prohibited. Review changed footage again.

## Describe a moment, then choose the tools

Treat any proposed scene as a starting point. Study the music and scene before committing to a subject or mod. Follow what the player should notice in the phrase. A held scene, darkness or a burst of light can each work. When text, props and lights compete with a note, let the less important layer recede in time, contrast or scale.

The stage worker [studies the entire map recording](arrangement.md) and watches each assigned edit throughout. Revisit transitions and compare the first and final repetitions. Identify the sound, gesture, change of color or cut, and locate them on both clocks. A title or thumbnail cannot establish what happens in the scene. If asked to plan from supplied observations alone, credit the observer in `scene` and identify the limits. Check the actual edit before confirming playback. Before naming a mod, describe what the player should perceive while facing forward.

Compare direct playback, an original interpretation of the footage and an audio-led stage for the **same phrase**. Respect explicit choices. Use judgment without scores, quotas or priority based on the presence or type of video. A reviewed batch can use no Cinema at all.

| Evidence | Compare |
| --- | --- |
| Musical relationship | Does the peak of a gesture or cut carry the accent? Could the instrumentation guide it better? |
| Unique expression | What would be lost from a face, story, dance or graphic style if only color and rhythm survived? |
| Space | Can the horizon or movement continue into the stage? Is depth itself the main idea? |
| Attention | Can the player read the subject, approaching notes and HUD together? Look for small captions, duplicated lyrics and fast cuts. |
| Roles | Give each layer a sound, a location and a time to recede. Remove layers that compete with the focus. |
| Alignment | Check lead-in, dialogue, missing verses, speed changes and the boundaries of any constant offset against the final audio. |

A held expression may work with Cinema and restrained lighting. Stage effects can also reinforce lyrics at the very moment they appear. Light could follow a stroke beyond the frame, or the space around a word could dim as it lands. Choose freely from what the recording and image suggest. A short edit can inspire a stage without playing the footage.

Check the chosen [stage combination](stage.md) in the target environment. Inspect screen size, placement, depth, lighting, stereo legibility and frame time. Keep Cinema optional for players and preserve the musical cues without video. State what still needs a runtime check.

## Compare each decision with the request

In `stage-review.json` preserve generated source identities, hashes, `unattended` and `media`. Complete one item in `observations` for each video in original order. Add video seconds `at`, corresponding audio seconds `mapAt`, the observed action and sound in `scene`, and `edit` (`same`, `different` or `excerpt`). Without a generated receipt, record actual video length `duration` in seconds. Merge the following example into **one existing observation**, retaining its identity.

```json
{"at":43,"mapAt":45,"scene":"The horizon turns amber on a cymbal. This video omits verse two.","edit":"different"}
```

Stop at observations for chart-only work. If downloads are prohibited, describe unavailable remote footage in `blocker` and still inspect local files. For affected stage decisions use `defer`. For each stage, describe the scene and each layer in `stage`, explain the recommendation in `reason` and set `decision`. For observed footage record a song-level `comparison` of playback, reinterpretation and an independent stage at the same cue.

| Decision | Evidence |
| --- | --- |
| `use` | What playback preserves, a no-video `fallback` and the sync evidence below |
| `reference` | The observed motif translated into original effects |
| `skip` | Why an independent stage works better |
| `na` | Musical evidence for a confirmed audio-only source |
| `defer` | A concrete `blocker` and `fallback`. Unattended runs still require acquisition and viewing before deferring technical checks. Resolve required playback before delivery. |
| `pending` | Unanswered decisions stop plan and delivery checks. |

For `use` record at least the start, middle and end in `sync` as pairs of map and video seconds for the primary video. For `[[2,0],[32,30],[62,60]]` use `offsetMs` of `-2000`. The checker flags any sync pair or the primary observation more than 100 ms from the configured timing. Inspect [intermediate transitions](stage-tools.md#align-the-source-and-check-the-exported-stage). Do not force a constant offset across different edits. For an aligned `excerpt` use `coverage` to document its boundaries and the remaining music.

Toggle the movie over bright and dark scenes at the same song times. Check faces, text and props. If [color blending](https://github.com/Kevga/BeatSaberCinema/blob/163de5dc8b6167e7a5ab0c2276b3a7c1483f2a6c/BeatSaberCinema/Screen/ScreenController.cs#L262-L285) washes out dark details, compare light placement and contrast. `transparency` controls the backing behind the screen. `colorBlending` controls the mix. For per-song overrides, record the same `true` or `false` values in the review row and config. Omit the keys or leave them null to inherit user preferences. Leave global settings intact.

If the rate differs from 1, set `playbackSpeed` in both the review and the config. [Video seconds](https://github.com/Kevga/BeatSaberCinema/blob/163de5dc8b6167e7a5ab0c2276b3a7c1483f2a6c/BeatSaberCinema/Screen/PlaybackController.cs#L163-L180) equal `map seconds × playbackSpeed + offsetMs / 1000`. Give `endVideoAt` in video seconds and check that the fade leaves the last cue visible.

### Link the phrase to the finished scene

Add the following to each stage row. Compare a complete sung line with a prop against the same passage without lettering. Use this sample to decide whether to show lyrics. If selected, [cover every line](#check-the-complete-vocal-sequence-when-showing-lyrics).

```json
{
  "lyrics":{"mode":"stage","reason":"The singer changes on the answer.","beat":32,
            "withWords":"The sign spells the question.","withoutWords":"The frame alone obscures the handoff."},
  "development":"A line rests on the sign. On the answer its last stroke becomes a door handle.",
  "scenes":[
    {"beat":32,"sound":"Held vowel at the end of the call","change":"The frame settles around a readable line","target":"track:frame","words":"track:call"},
    {"beat":96,"sound":"Chorus answering the call","change":"The door opens into the space behind the words","target":"track:door","words":"track:answer"}
  ]
}
```

- Choose `lyrics.mode` from original lettering `stage`, lyrics in playback `video`, vocals with a deliberate `omit`, `instrumental` or `uncertain`. Consider [displaying lyrics](music-analysis.md#find-and-time-lyrics) first for a dense lyric or vocal-led track. The stage worker decides. Distinguish listening from estimates in `reason` and explain the choice. Except for instrumental music, compare words and props (`withWords`) with a text-free treatment (`withoutWords`) at a real cue `beat`. When showing words, choose a cue that displays them. Avoid guessing words.
- Order representative `scenes` by map beat. Compare the first appearance with the return. Describe the changed role or intentional continuity in `development`. Follow real bars across tempo shifts. Differences in bar length after conversion to a constant BPM can split a continuous scene by mistake.
- Bind `target` to an active `track:name`, `asset:path`, basic event `light:typeNumber`, event box `group:groupNumber` or `cinema`. Bind `words` in lettering cues to their own track, asset or `cinema`. Pick a beat inside the event or the exact start of a lighting event. Omit this review for chart-only work.
- The [outline check](../scripts/scene_review.py) flags similar shapes despite changes in colour, scale or reflection. Musical reprises and mirrored responses are welcome. Listen locally if a passage seems disconnected. A separate note is optional. If retaining `repetition`, keep its `sha256` and `comparison` current for the final ZIP or remove the obsolete entry.
- `--final` checks the named event evidence in each variant. A track binding or Cinema configuration cannot establish legibility. Inspect sustained images, shaders, sung words and [reading time](stage-readability.md) with the music. Report what was actually checked.

### Check the complete vocal sequence when showing lyrics

Use the lyrics sung in the mapped cut. Include the first line through the last, [each return and every response](lyric-transitions.md). Keep the sentence visible when accenting a word. Shorten motion or split at natural breaks for reading time. Cinema lettering and stage motion can work together. Adjust timing, contrast or placement if they compete for attention. Recheck unclear passages against the source. Use `uncertain` if unresolved. Never approve excerpts as full coverage.

`lyrics.mode` describes where the player reads each line. When the video supplies every line, use `video` even with stage effects. A cue can pair `"words":"cinema"` with `"target":"track:rim"` at the same beat. Use `stage` if original lettering carries any lines. Both use the [review helpers](../scripts/scene_review.py). Prepare the two inputs independently. Use the same map beat and phrase boundaries for each line. Count simultaneous harmony or decorative copies once and each sung return at its own beat.

```python
from scene_review import lyric_reference, lyric_output
# Before building, use (map beat, complete phrase) from the verified vocal sequence.
row["lyrics"]["coverage"] = lyric_reference(vocals)
# After layout, read (map beat, displayed phrase, words target) from the output or video.
row["lyrics"]["coverage"].update(lyric_output(placements))
```

Bind each phrase to an active `track:name`, `asset:path` or `cinema`. Keep the input and output independent. Store no lyric text in the review. Keep `scenes` representative. Stage completion and integration check wording, order, repeat timing and bindings in every variant. Check reading time and on-screen video text during the existing preview.

### Verify delivery

1. Before building, run `python -B scripts/stage_review.py DIR`. Resolve missing, duplicate, stale or unanswered entries.
2. [Check key passages in the finished build](quality.md), then run `python -B scripts/stage_review.py DIR --final` even for ZIP-only delivery. For chart-only work add `--packages ZIP_DIR`. Keep all request, review and backup files outside the archives. Only `use` adds a root [cinema-video.json](https://github.com/Kevga/BeatSaberCinema#basic-settings) with either `videoID` (YouTube ID) or `videoUrl` (full address) and `offset` in ms.
3. [Install](install.md) only when in scope. Reconcile original, excluded, completed and pending IDs and variant counts. Report reasons, unresolved checks and alternatives. File checks cannot certify viewing, artistic decisions or in-game playback.

For an authorized local `videoFile`, matching the packaged file is only the first step. [Cinema 1.7.12](https://github.com/Kevga/BeatSaberCinema/blob/163de5dc8b6167e7a5ab0c2276b3a7c1483f2a6c/BeatSaberCinema/Video/VideoConfig.cs#L173-L196) also checks for an ID or URL to mark a video downloaded. Verify the download state and playback on the target version. Keep footage out of public uploads.
