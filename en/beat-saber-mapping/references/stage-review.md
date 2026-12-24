# From the music and video to a stage decision

Use this review for a new stage or a major redesign. For advice alone, explain the observations and choice in the response. Preserve the existing stage on unrelated edits. When the user delegates recommendations, skip the preference questions and still analyze each song.

## Collect the assigned videos before analysis

For a new stage or major redesign use a dedicated ZIP directory `DIR`. For new chart-only work, or to verify multiple charts without redesigning the stage, set `task` to `chart` and use a separate materials directory for `DIR`. A request for a critique or concept alone ends with the analysis.

### Record the request independently

Keep the original numbered table separate from the working roster. [Capture](../scripts/request_scope.py) a UTF-8 TSV or Markdown table with a number, title and sources. Put each local file in a separate column. Relative paths are read from the table’s directory. Copy the resulting paths relative to `DIR` into the roster. A link in a description can carry the full recording or another edit. Use `#`, `ID` or `번호` as the first header. Give the tool the table alone and compare its IDs and link counts to the original.

```text
python -B scripts/stage_review.py DIR --capture songs.txt --mode unattended --delivery zip --exclude 3 --variants "Expert+" Tech
```

Change options to match the request. The example is for a user who asked for unattended work. Without that, use `--mode interactive`. Use `--delivery install` for local installation and `--task chart` for chart-only work. Use `--forbid-downloads` only for an explicit restriction. Omit optional exclusions and variant names when unspecified.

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

- Keep the run `mode` separate from `delegated` choices. Use `"downloads":"forbid"` only when instructed. If the user requires direct playback on specific songs, list those IDs in `playback` and mark them `"required":true` in the roster. No other song can choose `use`. List songs whose lyrics the user asked to leave out in `omitLyrics`. Record spans where the user asked to move the player up or down as map seconds, for example `"playerHeight":{"1":[[72,80]]}`. Set `"separateWorkers":true` only if the user required different workers. Never fill these fields on your own judgment. Reference acquisition grants no playback or distribution permission.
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

Use a URL, YouTube ID or local path relative to `DIR` for `video`. Put additional references in `videos`. Set the kind to `mv`, `lyrics`, `visualizer`, `live`, `still` or `other`. Use `still` for one album cover or an almost motionless picture. Open pictures from the start, middle and end of a fetched video and check that the kind fits. If one link has uncertain content, start with `other` and the same link for audio and video. Reserve `audio` with `null` for a confirmed audio-only source. A failed fetch does not establish that a source is audio-only. Do not add a music video you found later, because this list takes only what was assigned and stops otherwise. Put its address and what you took from it in `reason` of `stage-review.json`. The `decision` may be `reference` even for a `still`.

1. For unattended work run `python -B scripts/stage_review.py DIR --init --unattended` before analysis. The [checker](../scripts/stage_review.py) verifies IDs, links, exclusions and mode. It reuses verified local copies or fetches every assigned video with sound into `stage-media` beside `DIR`. See [tools](stage-tools.md) for dependencies.
2. For interactive work or explicit download prohibition use `python -B scripts/stage_review.py DIR --init`. This works offline. An unattended run with downloads prohibited still verifies the supplied local clips and their sound. Resolve open download decisions using the [recording guide](arrangement.md). **Once the user gave the link as the video or allowed the download, run `--fetch` next.** It prints the paths and lengths. YouTube may refuse a direct `yt-dlp` call. The tool switches on the JavaScript runtime that it needs.
3. Record actual failures and keep analyzing the other songs. Resolve the cause and run `python -B scripts/stage_review.py DIR --fetch` to retry. An unavailable assigned source keeps that unattended song open.
4. On resume, check the original request. Use `--refresh` in place of `--init` for a changed roster or older review, keeping `--unattended` when applicable. This preserves a backup and reopens changed entries. After replacing local files, use `--fetch` for normal unattended work or `--refresh` alone when downloads are prohibited. Review changed footage again.

## Describe a moment, then choose the tools

Treat any proposed scene as a starting point. Study the music and scene before committing to a subject or mod. Follow what the player should notice in the phrase. A held scene, darkness or a burst of light can each work. When text, props and lights compete with a note, let the less important layer recede in time, contrast or scale.

The stage worker [studies the entire map recording](arrangement.md) and watches each assigned edit throughout. Revisit transitions and compare the first and final repetitions. Identify the sound, gesture, change of color or cut, and locate them on both clocks. A title or thumbnail cannot establish what happens in the scene. If asked to plan from supplied observations alone, credit the observer in `scene` and identify the limits. Check the actual edit before confirming playback. Before naming a mod, [choose what carries the song](#choose-what-carries-the-song) and describe what the player should perceive while facing forward.

**With a music video, following it is the default. Someone who knows the video should recall the scene in every section.** Find how color, place, subject, transitions and lettering change, and redraw the pictures that stay in mind with a similar shape and color. Use the things or patterns around a person, not the person. **Where a picture is hard to carry over, follow at least the colors and the speed.** This does not mean every cut. Just do not miss the [big changes](#do-not-miss-the-big-changes-of-the-video). The layout need not match, and a place in the video need not be drawn as a whole. A sign or a window of it can be enough. If the assigned video is a still image, look for an official video of the same song. If there is none, take color, texture and mood from that still image or the official artwork of the release, and the changes between sections from the meaning of the lyrics (for an instrumental, from its structure). If the map's cover shows something else, follow that artwork and not the cover. Footage you have not obtained yet is not the same as a song without footage. Fetch it or ask first.

Choose the [simplest combination](stage.md#choose-the-simplest-combination) that conveys that moment. Use the table when the choice is hard. Use no scores or quotas.

| Evidence | Compare |
| --- | --- |
| Musical relationship | Does the peak of a gesture or cut carry the accent? Could the instrumentation guide it better? |
| Unique expression | What would be lost of the story, place or graphic style if only color and rhythm survived? Of a person keep at most one recognizable trait. |
| Attention | Can the player read the subject, approaching notes and HUD together? Look for small captions, duplicated lyrics and fast cuts. |
| Roles | Give each layer a sound, a location and a time to recede. Remove layers that compete with the focus. |
| Alignment | Check lead-in, dialogue, missing verses, speed changes and the boundaries of any constant offset against the final audio. |

On a song where the user asked for playback, a held expression may work with Cinema and restrained lighting. Stage effects can also reinforce lyrics at the very moment they appear. Light could follow a stroke beyond the frame, or the space around a word could dim as it lands. Choose freely from what the recording and image suggest. If a short edit skips a verse, reuse the shots of the section with the same role.

Check the chosen [stage combination](stage.md) in the target environment. Inspect screen size, placement, depth, lighting, stereo legibility and frame time. Keep Cinema optional for players and preserve the musical cues without video. State what still needs a runtime check.

### Choose what carries the song

Pick one **center**, the thing the player should see first. One can serve the whole song, with a few passages that differ. That means one of the three kinds below, not one object on show from start to end. **With a music video the pictures and colors beside it change with the sections.** On one song a plan with nothing but a moon was turned down. Small redrawn pictures from each section of its video, a film strip, a starry night, a door at the end of a path, were welcome.

| Center | Choose it when | On screen | The game's environment |
| --- | --- | --- | --- |
| **Lyrics** | The words drive the song. Start here when in doubt | Clearly readable lettering and its motion, with small drawings that help the meaning close to it | Leave it |
| **A few objects** | A sound or word brings a distinct thing to mind. Start here for an instrumental | Shapes and props beside or above the lane that appear, change and leave with the sound | Leave it |
| **A place** | The song does not come across without the feeling of being there | A landscape, room or corridor made of simple pieces or a picture | Switch off what overlaps |

- **A stage that leaves the background open is finished.** Four of six maps a player named as good enough are built that way. The fullest of them keeps one lyric line in a fixed spot with short replies above it in other colors. A slim frame stands on each side of the lane, and small pixel pictures between them change with the words. Light bars at the sides and a large ring join only at peaks, and quiet passages keep just the frames and a few turning squares. Never draw a sky, ground or wall because a spot looks empty. **Look at the first scene with nothing but the center in a [picture](stage-focus.md#see-notes-and-captions-in-pictures).** If it comes across, stop there. For more force raise the motion of the letters, the size and speed of objects or the light from the sides, not the background. **Leave the game's environment on and light it with the sound, in the colors of the section.** With all of it off and only letters left, the player found it far too plain.
- **Give a reason for every passage you cover.** In `reason` say in one line what the song loses without that picture. If there is nothing to say, leave the game's environment there.
- **Avoid** — Two people argue in the song. The whole room is drawn down to wallpaper, window and furniture, and the words sit small on the wall. At every moment the wallpaper is seen first.
- **Good** — The same song without the room. Both voices come in from the two sides and push each other away. On the last word a door appears and shuts. Behind it is only the game's environment.

## Compare each decision with the request

In `stage-review.json` preserve generated source identities, hashes, `unattended` and `media`. Complete one item in `observations` for each video in original order. Add video seconds `at`, corresponding audio seconds `mapAt`, the observed action and sound in `scene`, including **what moves which way and how fast** and how any lettering appears and leaves, and `edit` (`same`, `different` or `excerpt`). Without a generated receipt, record actual video length `duration` in seconds. Merge the following example into **one existing observation**, retaining its identity.

```json
{"at":43,"mapAt":45,"scene":"The horizon turns amber on a cymbal. This video omits verse two.","edit":"different"}
```

Stop at observations for chart-only work. If downloads are prohibited, describe unavailable remote footage in `blocker` and still inspect local files. For affected stage decisions use `defer`. For each stage, name [what carries the song](#choose-what-carries-the-song), the scene and each layer in `stage`, explain in `reason` which shots became what and why that combination is enough, and set `decision`. A comparison with direct playback is not needed.

| Decision | Evidence |
| --- | --- |
| `use` | Only for songs in the request's `playback`. A no-video `fallback` and the sync evidence below |
| `reference` | Which shots of each section became what. The default for a song with a music video |
| `skip` | Why nothing comes from the footage, such as a still image or another direction chosen by the user |
| `na` | What the album art, lyrics or structure contributed on a confirmed audio-only source |
| `defer` | A concrete `blocker` and `fallback`. Unattended runs still require acquisition and viewing before deferring technical checks. Resolve required playback before delivery. |
| `pending` | Unanswered decisions stop plan and delivery checks. |

For `use` record at least the start, middle and end in `sync` as pairs of map and video seconds for the primary video. For `[[2,0],[32,30],[62,60]]` use `offsetMs` of `-2000`. The checker flags any sync pair or the primary observation more than 100 ms from the configured timing. Inspect [intermediate transitions](stage-tools.md#align-the-source-and-check-the-exported-stage). Do not force a constant offset across different edits. For an aligned `excerpt` use `coverage` to document its boundaries and the remaining music.

Toggle the movie over bright and dark scenes at the same song times. Check faces, text and props. If [color blending](https://github.com/Kevga/BeatSaberCinema/blob/163de5dc8b6167e7a5ab0c2276b3a7c1483f2a6c/BeatSaberCinema/Screen/ScreenController.cs#L262-L285) washes out dark details, compare light placement and contrast. `transparency` controls the backing behind the screen. `colorBlending` controls the mix. For per-song overrides, record the same `true` or `false` values in the review row and config. Omit the keys or leave them null to inherit user preferences. Leave global settings intact.

If the rate differs from 1, set `playbackSpeed` in both the review and the config. [Video seconds](https://github.com/Kevga/BeatSaberCinema/blob/163de5dc8b6167e7a5ab0c2276b3a7c1483f2a6c/BeatSaberCinema/Screen/PlaybackController.cs#L163-L180) equal `map seconds × playbackSpeed + offsetMs / 1000`. Give `endVideoAt` in video seconds and check that the fade leaves the last cue visible.

### Do not miss the big changes of the video

Only for songs with `decision` `reference`. Skip it for a `still`. From the primary video pick only the moments where **place, situation or mood changes greatly**. List them in `mvChanges` and decide whether the stage carries each one over or stays as it is. `at` is in video seconds. Say in `stage` how it is carried over, or give the reason for staying in `keep`. Use only one of the two.

```json
{"mvChanges":[
  {"at":41,"change":"From the alley to a rooftop under an open sky","stage":"The side walls clear and only distant lights stay"},
  {"at":78,"change":"The rooftop turns monochrome for a moment","keep":"The words are fast here and a color change would bury them"}
]}
```

- **Do not match the number of cuts or scenes.** A new angle or framing of the same place is not a big change. When the video returns to an earlier scene, the stage may reuse its own.
- **Carry over the speed inside a scene too.** With the same colors and things but hardly any motion it does not read as that scene. If the landscape rushes past in the video, let lights or pieces of the stage stream the same way. Gather the speed at the highlights of the song and do not spread it evenly. [Compose a phrase](stage.md#compose-a-phrase) shows one way.
- **Set the stage beside the video.** Draw one or two moments per section with [`--look`](stage-focus.md#see-notes-and-captions-in-pictures), then run `python -B -X utf8 scripts/stage_compare.py SONG VIDEO "PICTURE_FOLDER" "NEW_FOLDER"`. `pairs-1.jpg` shows both at the same seconds. If they do not line up by themselves, give `--offset-a` the video second minus the map second. Map 10 s at video 8.4 s is `-1.6`. Do color, things and motion feel like the same scene? Three or four pictures half a second apart show the speed. Layout and letter size need not match.
- A color, a light or one prop can be enough. Replace the whole background only when the change would not come across otherwise. The rule for [the simplest combination](stage.md#choose-the-simplest-combination) still holds.
- Do not carry over a change that makes notes or lyrics hard to read.
- If the change is only what a person does, `keep` may simply say that people are left out.
- If a moving video has no big change, write what you saw instead of a list, such as `"mvChanges":"They dance in the same room to the end"`. One scene may last the whole song.
- The check only looks for an answer. Neither the count nor the share carried over decides anything. Never add scenes to raise a number.

### Link the phrase to the finished scene

Add the following to each stage row. For vocal songs compare the words alone with the words plus a background reaction at one line. If the reaction adds nothing, use the words alone. Then [check every sung line](#check-every-sung-line).

```json
{
  "lyrics":{"mode":"stage","reason":"The singer changes on the answer.","beat":32,
            "wordsOnly":"The question is readable but not who answers.","withReaction":"The frame lights on the side that answers."},
  "development":"A line rests on the sign. On the answer its last stroke becomes a door handle.",
  "scenes":[
    {"beat":32,"sound":"Held vowel at the end of the call","change":"The frame settles around a readable line","target":"track:frame","words":"track:call"},
    {"beat":96,"sound":"Chorus answering the call","change":"The door opens into the space behind the words","target":"track:door","words":"track:answer"}
  ],
  "environment":{"off":["Construction"],"kept":"The side neon tubes do not overlap the door"}
}
```

- Choose `lyrics.mode` from original lettering `stage`, lyrics in requested playback `video` and `instrumental`, which needs [evidence that no voice is present](#check-every-sung-line). Use `omit` only for songs in the request's `omitLyrics`. Use `uncertain` only when not one line could be identified. If some lines are unclear, keep `stage` or `video` and leave just those lines unverified. In `reason` separate listening from estimates, and name the [method behind estimated times](music-analysis.md#find-and-time-lyrics). For `stage` and `video`, compare `wordsOnly` with `withReaction`. As `beat` copy the beat of one of the `scenes` that has `words`. Never invent words.
- **`environment` is required for songs that use Vivify.** List [structures switched off](stage-focus.md#keep-the-lights-and-lasers) because they overlap a scene in `off`, by the names used in the chart's environment `id`. Give what stays and why in `kept`. If nothing overlaps, explain that in `kept`. Only the reason for opaque rings that stay on goes in `rings`. The check fails when a structure in `off` is visible during a Vivify scene in any difficulty, so list only what is off in all of them. **Anything hidden for part of the song goes in `kept` with its span and reason.** Never switch it off for the whole song just to pass.
- Order representative `scenes` by map beat. For vocal songs include a beat with moving lettering. Compare the first appearance with the return. Describe the changed role or intentional continuity in `development`. Follow real bars across tempo shifts. Differences in bar length after conversion to a constant BPM can split a continuous scene by mistake.
- Bind `target` to an active `track:name`, `asset:path`, basic event `light:typeNumber`, event box `group:groupNumber` or `cinema`. Bind `words` in lettering cues to their own track, asset or `cinema`. Pick a beat inside the event or the exact start of a lighting event. A `.prefab` is found only at the beat that creates it. For later beats use a `.mat` whose values change or a `track:name`. Omit this review for chart-only work.
- The [outline check](../scripts/scene_review.py) flags similar shapes despite changes in colour, scale or reflection. Musical reprises and mirrored responses are welcome. Listen locally if a passage seems disconnected. A separate note is optional. If retaining `repetition`, keep its `sha256` and `comparison` current for the final ZIP or remove the obsolete entry.
- `--final` checks the named event evidence in each variant. A track binding or Cinema configuration cannot establish legibility. Inspect sustained images, shaders, sung words and [reading time](stage-readability.md) with the music. Report what was actually checked.

### Check every sung line

For vocal songs show every line actually sung in this recording, [each return and short reply included](lyric-transitions.md). Keep the sentence when accenting a word. If reading time is short, shorten entrances and exits first, then split at natural breaks. Use `video` when requested playback shows every line and `stage` when original lettering carries any of them. Both follow these steps.

1. **Fit the reference lyrics to the map recording.** Write one line per sung line, in order, to `DIR/lyrics/<ZIP name without .zip>.sung.json`. Never copy the lyrics of another edit unchecked. Time them in the [given order](music-analysis.md#find-and-time-lyrics), and list estimated lines in `estimated`. Then **go through the saved source row by row to find missing lines**. Put rows this recording does not sing in `source.leftOut` with the reason. Set `audio` to the SHA-256 of that recording.
2. **Extract the finished lyrics separately, then compare them by eye.** Let a script take beat, phrase, target, the beat the line leaves and the beat it is complete from the data the stage was built with and put them in `.shown.json` in the same folder. Do not copy the reference file. That file only shows that the data agree, so **the stage worker before finishing and the lead after merging look at every line in a picture of the finished stage.** The command below draws one picture per line with its words underneath, for lettering made with Vivify, walls or Chroma shapes. Start with the lines it lists under `look at`, whose letters seem to sink into what lies behind them. Only lettering inside a Cinema video has to be looked at in that video. **Do not write the words out again.** Say in `stage.words` of the review which lines you saw and where, by line number only. It is the order in `.shown.json`, the `#` in the pictures. Fix lines that are wrong or cut off. If a line is missing from its picture or not all there yet, try another moment with `--look SECOND` instead of `--lines`. If you still cannot read it, replace its words in `.shown.json` with `null`.
3. **The checker compares both lists line by line.** It fails on missing lines, single words left from a line, wrong order or no active lettering at that beat. Spacing, case and punctuation are ignored. A line may appear in pieces. The first piece starts within four beats of the vocal, the others within eight beats of the line and before the next one. Split longer lines the same way in both files. **It also follows the source text in the order sung.** A row with hardly any of its words is a missing line and fails. One with fewer than half is reported as other words, and one at the place of a `null` as unread.

```sh
python -B -X utf8 scripts/stage_backdrop.py "MAP_FOLDER" --out "PICTURE_FOLDER" --lines "DIR/lyrics/SONG.shown.json"
```

```json
{"audio":"SHA-256 of the packaged recording","source":{"from":"lyrics site and number","leftOut":[[1,2,"credits"]]},"estimated":[2],"lines":[[32,"Call me when it opens"],[40,null],[96,"Call me when it opens"]]}
```

```json
{"lines":[[31.5,"Call me when it opens","track:call",38,33.5],[40,null,"track:call",46],[96,"Call me when it opens","track:answer",103,98]]}
```

These invented examples show `.sung.json` first, then `.shown.json`, in map beats. In `.shown.json` the fourth value is the beat the line leaves and the fifth the beat its last word is on screen. Both are optional, but only with them do the pictures surely catch the whole line. A line that appears all at once needs no fifth. Enter harmony or decorative copies once and each return at its own beat. Leave out decorative text that is not sung. **Use `null` for a line you could not make out, and in the second file for one you placed but could not read on screen.** Never guess or delete the line. For a line you could not make out, show nothing rather than dots or question marks. Targets are an active `track:name`, `asset:path` or `cinema`.

**Instrumentals need a `.sung.json` too**, with empty `lines` and the range searched for a voice in seconds of the packaged file. Cover it from start to end, not only where notes are. `how` is `listened` or `analyzed`. A short shout that reads as words makes it a vocal song.

```json
{"audio":"SHA-256 of the packaged recording","lines":[],"checked":{"from":0,"to":201,"how":"listened","finding":"Only piano and drums to the end"}}
```

| Result | Meaning |
| --- | --- |
| all N reference lines placed | Both lists agree and the target is active at each beat. **The code cannot tell whether the letters are legible, or find lines the source lacks and repeats it shortens.** Look yourself and pass on the estimated times. If the last lyric ends well before the song, search again |
| partly unverified | `null` lines remain. Report the time of each |
| other words in rows | It passes, but listen to that place again. The numbers count the rows of `.source.txt`, blank ones included |
| source unverified | The song was started before a source was required. Save the text and add `source` to have it compared |
| instrumental not verified | The recording length was unreadable. Make `ffprobe` available and run again |
| failure | A line is missing or different, a lyric file or its source is absent, lyrics were left out without a request, or the chart holds fewer shapes than a line has letters |

Keep lyric text only in the `lyrics` folder. Review records hold line numbers and hashes, and the ZIP must not contain the files.

### Verify delivery

1. Before building, run `python -B scripts/stage_review.py DIR`. Resolve missing, duplicate, stale or unanswered entries.
2. [Check key passages in the finished build](quality.md), then run `python -B scripts/stage_review.py DIR --final` even for ZIP-only delivery. For chart-only work add `--packages ZIP_DIR`. Keep all request, review and backup files outside the archives. The report covers `lyrics`, `visibility`, `height`, `environment`, `mods`, `beatZero`, `listening`, `loudness` and `video` per song. `coverage` gives the first and last note and long spans without notes. **A pass does not mean the whole song is charted.** [Compare it with the bar plan](quality.md). `warnings` lists things to look at again, such as overlapping notes or a borderline star estimate. **Anything marked unverified, estimated or outside has passed without being confirmed.** Tell the user which song and time to look at. With `partial`, deliver only the finished songs and name the ones in `blocked`. Only `use` adds a root [cinema-video.json](https://github.com/Kevga/BeatSaberCinema#basic-settings) with either `videoID` (YouTube ID) or `videoUrl` (full address) and `offset` in ms.
3. [Install](install.md) only when in scope. Reconcile original, excluded, completed and pending IDs and variant counts. Report reasons, unresolved checks and alternatives. File checks cannot certify viewing, artistic decisions or in-game playback.

For an authorized local `videoFile`, matching the packaged file is only the first step. [Cinema 1.7.12](https://github.com/Kevga/BeatSaberCinema/blob/163de5dc8b6167e7a5ab0c2276b3a7c1483f2a6c/BeatSaberCinema/Video/VideoConfig.cs#L173-L196) also checks for an ID or URL to mark a video downloaded. Verify the download state and playback on the target version. Keep footage out of public uploads.

### Recheck an approved map only

Use `python -B scripts/stage_review.py DIR --recheck` for a map approved earlier. The ZIP must match its approval or installation record, and work started with the current tools is refused. The result says that newer checks were not applied, so never report it as a new delivery. A map changed since its approval needs `--final`.
