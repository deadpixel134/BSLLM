# From the music and video to a stage decision

Use this review for a new stage or a major redesign. For advice alone, explain the observations and choice in the response. Preserve the existing stage on unrelated edits. When the user delegates recommendations, skip the preference questions and still analyze each song.

## Collect the assigned videos before listening

For production, create `stage-sources.json` from the original brief in a dedicated directory (`DIR`) for the individual map ZIPs. Check IDs, counts, links and exclusions against the request. Deriving the list from completed ZIPs can hide missing songs. Replace these sample names with the actual sources.

```json
{
  "1": {"audio":"full-mix", "kind":"mv", "video":"short-cut.mp4", "videos":["alternate.mp4"], "zip":"01.zip"},
  "2": {"audio":"track-b", "kind":"audio", "video":null, "zip":"02.zip"},
  "3": {"exclude":"User requested the existing map be left alone"}
}
```

- Keep the chosen recording in `audio`. Put the primary reference in `video` and any other assigned edits in the `videos` array. Use URLs, 11-character YouTube IDs or attached local paths. Relative paths start at `DIR`. Preserve a short video's link even if the map uses a different full-length recording.
- Use `mv`, `lyrics`, `visualizer`, `live` or `other`. Inspect a directly supplied song video of unknown type as `other`. Reserve `"kind":"audio"` and `"video":null` for audio-only sources with no visual reference. Set `zip` to the planned filename. Use `"required":true` only for an explicit request to include playback.
- If the only link supplies both an unknown video and the recording, use it for both `audio` and `video` with `kind` set to `other`. An access error or audio-only download does not establish that the source lacks video. Only reclassify after confirmation from the user or the original edition's source information. Preserve the earlier review, document the evidence and initialize the corrected roster. Prepare map audio separately.
- Exclude audio-only links, omitted songs and unrelated search results from automatic downloads. Explicit download restrictions take precedence. For a no-download job use plain `--init` and work from supplied files. Keep restricted URLs out of automatic fetches. Respect [source permissions](arrangement.md).

**Unattended work.** Run `python -B scripts/stage_review.py DIR --init --unattended` from the skill folder. Fetch every assigned reference without prompting. The [media tools](stage-tools.md) verify moving video and sound, reuse exact verified downloads or attached files and save downloads in `stage-media` beside `DIR`. Keep these files outside the map ZIPs. Acquisition alone grants no permission to install software, bundle footage or publish.

Report the affected song, source and actual failure. Continue with accessible songs and retry with `python -B scripts/stage_review.py DIR --fetch`. Leave each affected song incomplete until all its assigned references pass. Never replace a failed video with an audio extract or mark it as waiting for download permission.

**Interactive work.** Run `python -B scripts/stage_review.py DIR --init` and confirm open download permissions before listening.

Both modes create `stage-review.json` once. Preserve the generated `source`, `unattended` and `media` fields when present. A retry returns songs with changed media to `pending`. If the assigned sources change, keep prior records and review the affected songs against a fresh roster.

## Describe a moment, then choose the tools

Listen through the recording and watch each assigned edit. Revisit transitions and compare the first and final repetitions. Identify the sound, gesture, change of color or cut, and locate them on both clocks. A title or thumbnail cannot establish what happens in the scene. If asked to plan from supplied observations alone, credit the observer in `scene` and identify the limits. Check the actual edit before confirming playback. Before naming a mod, describe what the player should perceive while facing forward.

Compare direct playback, an original interpretation of the footage and an audio-led stage for the **same phrase**. Respect explicit choices. Use judgment without scores, quotas or priority based on the presence or type of video. A reviewed batch can use no Cinema at all.

| Evidence | Compare |
| --- | --- |
| Musical relationship | Does the peak of a gesture or cut carry the accent? Could the instrumentation guide it better? |
| Unique expression | What would be lost from a face, story, dance or graphic style if only color and rhythm survived? |
| Space | Can the horizon or movement continue into the stage? Is depth itself the main idea? |
| Attention | Can the player read the subject, approaching notes and HUD together? Look for small captions, duplicated lyrics and fast cuts. |
| Roles | Give each layer a sound, a location and a time to recede. Remove layers that compete with the focus. |
| Alignment | Check lead-in, dialogue, missing verses, speed changes and the boundaries of any constant offset against the final audio. |

A held expression may work with Cinema and restrained lighting. Chroma can carry a cut's color into the sides on a separate drum fill. Noodle Extensions can continue a gesture beyond the screen using non-playable props. A changing horizon might benefit from Vivify scenery with Noodle movement. Add Chroma if a distinct accent calls for it. Compare a simpler version. A short edit can lend its colors to a full-length lightshow without playing the footage.

Check the chosen [stage combination](stage.md) in the target environment. Inspect screen size, placement, depth, lighting, stereo legibility and frame time. Keep Cinema optional for players and preserve the musical cues without video. State what still needs a runtime check.

## Compare each decision with the request

After analysis fill in `decision`, `stage` (scene and roles), and `reason` on every row. For `use`, `reference`, `skip` and unattended `defer`, also record `at` (video seconds), `scene` (what happened and the corresponding audio cue and time), `edit` (`same`, `different` or `excerpt`) and `comparison` (how playback compares with another treatment).

| Decision | Evidence |
| --- | --- |
| `use` | Identify what playback preserves, a no-video `fallback` and the sync evidence below. |
| `reference` | Describe the observed motif translated into original effects. |
| `skip` | Explain why a stage independent of the footage works better. |
| `na` | Use the music as evidence when there is no video source. |
| `defer` | Give a concrete `blocker` and a no-video `fallback`. Resolve required playback before delivery. A deferral cannot clear an unattended download failure. |
| `pending` | An unanswered decision stops plan and delivery checks. |

For the first entry, keep `source` and add fields like these.

```json
{
  "at":43, "scene":"I saw the horizon turn amber on the cymbal at 45 seconds in the audio.",
  "edit":"different", "comparison":"The cut jumps to credits. Lights can follow the later choruses.",
  "decision":"reference", "stage":"Chroma opens an amber wash to the sides on each cymbal.",
  "reason":"Keep the color change and follow the full recording."
}
```

For `use`, record at least the start, middle and end of the playback section in `sync` as pairs of map seconds and video seconds. For `[[2,0],[32,30],[62,60]]`, `offsetMs` is `-2000`. The checker flags normal-speed pairs more than 100 ms from the planned offset. Inspect [transitions between samples](stage-tools.md#align-the-source-and-check-the-exported-stage) yourself. Resolve different edits before playback. For an aligned excerpt set `edit` to `excerpt` and use `coverage` to document boundaries and treatment of the remaining music.

The following checks and installation never download media.

1. Run [the checker](../scripts/stage_review.py) with `python -B scripts/stage_review.py DIR` before implementation. Resolve missing, duplicate, stale or unanswered entries.
2. Run `python -B scripts/stage_review.py DIR --final` on the delivered ZIPs, including ZIP-only jobs. Keep both review files outside the archives. Only `use` carries a root [cinema-video.json](https://github.com/Kevga/BeatSaberCinema#basic-settings) with the chosen `videoID` or `videoUrl` and `offset` in ms. For authorized local-only video, match `videoFile` to the included file. Keep footage out of public uploads.
3. Correct failures and run the checks again before [installing with --stage-review](install.md). Reconcile song counts and report IDs, reasons, unresolved checks and alternatives. The tool checks records and packaging. It cannot establish that someone watched the footage, made a sound artistic choice or verified the game in motion.
