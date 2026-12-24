# Read the recording on the map clock

## Whole track and passage detail

Follow the [personal listening rule](arrangement.md). Any worker can use these tools. Run from the skill directory with FFmpeg, NumPy and SciPy. Share results for identical inputs. Zoom in where needed. All numbers below are examples.

~~~sh
python -B scripts/music_analysis.py song.egg --bpm 160
python -B scripts/music_analysis.py song.egg --bpm 160 --origin 4.62 --span 4 --seconds 9 13 --stem voice vocals.ogg --stem kit drums.ogg
~~~

- Use map seconds including padding. Both commands for music and lyrics take `--zero`, the time of beat zero. Avoid adding padding again when beats already start at file time zero. For tempo changes use base `--bpm` with `--events Expert.dat` for v3 bpmEvents. Alternatively use `--grid anchors.json` with increasing `[[seconds, beat], ...]` covering both ends and every tempo break. Interpolation is linear. Check that bar starts actually correspond to map beats.
- If tempo is unknown, omit the clock options. Compare `pulseCandidates` (BPM and phase in seconds) against half and double time, pickups and late drift. Treat inferred beats as provisional. Weak pulse can yield seconds alone. `--origin` sets a window boundary and `--span` its width in beats, or seconds without a pulse. These groupings need not be musical bars.
- Compare adjacent and returning `windows`. Read levels in `dbOrder` (dB relative to peak mix frame), attack count, a local contrast candidate `change` in seconds and a similar earlier window `similar` (seconds and similarity). Narrow the span to locate entrances, breaths, tails, timbre shifts and changes of accompaniment. Different melodies can share a rhythm.
- `--seconds` adds local tempo suggestions in `localBpmCandidates` and onsets as [map seconds, beat, within-part strength, prominent band]. The label `mix` means indistinct. Use `--bands` for individual bands. Low-frequency energy alone cannot identify kick or bass. Add aligned parts of the same duration with `--stem NAME FILE`. Check the origin, separation bleed, sustained tones and faint consonants. Corroborate instrument names with stems, performance footage or a score. Describe the sound when uncertain.
- In the existing [bar plan](arrangement.md), a riff in a vocal gap might invite one answering hand. Silence in both parts may prepare the next cut. Decide whether the [stage](stage.md) should clear the foreground or carry that reply. Avoid converting every onset to a hit or flash.

## Find and time lyrics

Start from the text. Take the wording from a lyrics site first, as original text or synchronized lyrics, and check it against the recording. Only when no lyrics site has it, fetch the captions of another video you found while searching or read the words on its screen. Use times only after confirming their offset to the map audio. **Save the text you found as it is to `DIR/lyrics/<ZIP name without .zip>.source.txt` and name it in `source` below.** LRC, VTT, SRT and plain text all work with one lyric line per row. If readings or translations are mixed in, keep only the original lines. Also compare official lyrics, the video description, lettering on screen and captions for this edit. Keep auto-captions, translations and rolling duplicates apart. Write one line per sung line, in order, returns and short replies included. **Never print full lyrics in chat or the terminal.** Send the output of commands such as `lyric_sync.py` to a file.

**Take the time from the first source that works**, and pass only unresolved lines to the next. If you can hear, fit every line by ear.

1. **Captions or synchronized lyrics** for this edit, moved by a confirmed constant offset.
2. **Speech recognition or forced alignment** on the map mix or aligned vocals. Keep the wording of the text and take only the times.
3. **Spectrogram of separated vocals** in ten-second pieces. If `ffmpeg` is not found, use its full path, such as `C:/ffmpeg/bin/ffmpeg.exe`. Stacked horizontal lines switch on where a line starts, last as long as a held note and break at a breath. If you cannot tell whether a faint sound is a voice or an instrument that leaked into the separation, line up the official instrumental and compare the same spot. Hearing it on the instrumental alone does not rule out singing. If you hear words, check whether they are an announcement or backing vocals left in the instrumental. Include sung backing vocals in the lyrics.
4. **Spectrogram of the full mix** only when vocals cannot be separated. It is less reliable, so use quiet accompaniment and returning choruses as anchors.

A spectrogram cannot tell you the words. Without a text, leave the line as `null` instead of inventing it. **Only lines fitted by ear are confirmed.** List the others in `estimated`, name the method in `lyrics.reason` and give their times in the final message. At the end, go through the whole recording and look for a line wherever a voice is heard or seen. **Shouts and interjections that read as words are lyrics too.** Leave out only humming without words. The code compares only the lines the source has, so find lines it lacks and repeats it shortens here. Note rhymes, stressed words and breaks by line number and time as well, only where you hear them. Most lines have nothing to note. [Moving the lettering](lyric-transitions.md#put-lettering-in-motion) uses them.

~~~sh
yt-dlp --ignore-config --no-playlist --skip-download --no-overwrites --write-description --write-subs --write-auto-subs --sub-langs "ja,ja-orig" --sub-format vtt --retries 2 -o "work/%(id)s.%(ext)s" -- URL
python -B scripts/stage_sync.py song.egg video.mp4 > sync.json
python -B scripts/lyric_sync.py song.ja.vtt --sync sync.json --bpm 160 --seconds 9 16 > work/lines.json
python -B scripts/lyric_sync.py song.lrc --shift 2 --bpm 160 > work/lines.json
python -B scripts/lyric_sync.py words.json --shift 0 --words --text performed.txt --bpm 160 > work/lines.json
ffmpeg -ss 30 -t 10 -i vocals.ogg -lavfi showspectrumpic=s=1600x800:stop=5000 work/voice-30.png
~~~

- Use UTF-8 VTT, SRT or synchronized lyrics (LRC). With [video timing](stage-tools.md), cues crossing a cut or outside a single verified interval stay unresolved. Use `--shift` (map minus source seconds) only for a confirmed constant offset. Positive LRC offset advances display. Check sign and edit.
- For missing or loose timing, try available speech recognition or forced alignment on the map mix or aligned vocals. For example, with local Whisper ready, use `whisper vocals.ogg --word_timestamps True --output_format json --output_dir work`. Respect installation and download limits. ASR JSON uses start/end/text in `segments`. With `--words`, supply words entries with word/start/end or [word, start, end, …].
- `--text` matches performed lines in order against timed cues. Include each reprise and short answer on its own line. This is text matching. Check pronunciation separately. Inspect gaps between zero-based `cueRange` indices, partial matches, repeated lines and overlapping harmonies. Omit `--seconds` to see unresolved lines. Even with zero `unresolved`, wording and time remain estimates.
- Check wording separately from vocal onset, sustain and breath. Without direct listening, compare separated vocal attacks and levels, word estimates and visible articulation. Captions may lead the voice. Avoid invented words or beats. Convert seconds to map beats and save the lines as `DIR/lyrics/<ZIP name without .zip>.sung.json`, with `estimated` as line numbers, `"all"` or `[]`. Add `"source":{"from":"lyrics site and number","leftOut":[[1,2,"credits"]]}`. `leftOut` lists `[first row, last row, reason]` for source rows this recording does not sing. Omit it when there are none. If you found no text, write `"source":{"from":null,"searched":"where you looked"}`. The [comparison with the finished stage](stage-review.md#check-every-sung-line) uses this file. Keep source text and working files out of review records and the map ZIP.
