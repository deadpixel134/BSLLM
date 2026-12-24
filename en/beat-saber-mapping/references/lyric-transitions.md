# Animate a line and its reply

[Show every sung occurrence](stage-review.md#check-every-sung-line), including the last chorus. Keep each whole line legible even when a single word drives the prop. Treat a held vowel as one occurrence.

## Put lettering in motion

**Lettering you build must use motion graphics. Do not move every line, though.** Pick the lines the song brings to life and keep the others calm so that these stand out. No number is set. A whole song stays still only when the user asked for it.

**The motion of a line and the accent on a word are different things.** Motion goes to the whole line you picked. That does not mean one rigid block. Letters may land one after another and strokes may draw themselves. A word accent makes one word stand out by enlarging, recoloring or moving it alone.

**A word accent is not a slot to fill in each line. Use it only where the word stands out in the singing.** So most lines have no accented word. A moving line may have none, and a line that holds a rhyming pair may have two. Do not pick a word because it looks important in its line, take the first and last words in turn or zoom at fixed intervals. When you are done, listen to every accented word again and remove the accent where the word does not stand out.

**A small difference is enough for an accent.** If you enlarge the word, stay within 1.5 times the ordinary letters, the peak of a bounce included. A change of color or one small effect works as well. **Change the color between words.** A color that splits a word, or changes with every letter, looks cluttered. Keep to this range even when the letters of the video fill its screen, and never shrink the neighbors to widen the gap. If the letters look small, enlarge all captions together, not one word. One word at three times the size was turned down as far too different.

- **Avoid** — Four lines with one enlarged word each, although the singer passes over all four words evenly.
- **Good** — Three lines stay calm. The singer shouts the whole fourth line, so all of its letters slam in. No word is accented.

Look for lines to move in places like these.

- **Rhymes** — Find them by sound, not spelling. Let the second word take up the motion, shape or place the first one left. When a rhyme runs over several lines, do not enlarge each last word. Let those lines share one movement.
- **Stressed words** — Turn the force, length, pitch or tremor of the syllable into the motion of its letters.
- **Breaks and repeats** — When the words stop, the letters stop. When they return, [stack](#stack-a-repeated-call) or scatter them.
- **Lettering in the video** — Carry over how it appears, sits, moves and is colored as fully as you can. Follow its differences in size only within the range above.

Split the motion into entrance, hold and exit. Build words, letters or strokes that move on their own as separate parts, since a line baked into one picture moves only as a whole. **Bring a split line in along the voice to its end.** One letter first and all the rest at once looks awkward. **A window or plate that holds words comes and goes with them.** Left empty it looks as if the words were forgotten. **The table holds examples, not a menu. Invent the motion from the sound, the meaning and the video of this song.**

| What you hear | Example |
| --- | --- |
| Two rhyming words | The second enters from the side where the first bounced off and stops in the same shape. |
| A long held note or shout | The letters appear at once at their own size and stay, while a light or ring beside them spreads with the sound and dissolves at its end. Do not zoom a shout of a few letters slowly for as long as it lasts. |
| Clipped words, rap | Each syllable stamps one letter. They pile up and all stop at the rest. |
| A short, hard shout | It comes in fast, stops as if it hit something and squashes once. |
| A bent or trembling note | The strokes ripple like a waveform, or the letters tilt and slide. |
| A returning call | Each time the previous copy is pushed back and the row gains depth. Or [stack](#stack-a-repeated-call) one word per shout. |
| A word that suggests a picture | Its strokes come loose and turn into a line drawing of it. |
| Letters fly in the video | They arrive from far away in the same direction and at the same speed, and stop where they can be read. |

Avoid constant speed. Start fast and slow down, or overshoot a little and settle. A small delay from letter to letter helps too.

Before accenting a single word, ask why this word and why at this moment. Without an answer do not accent it. Never leave only the stressed word on screen, and never pair a large word with a small copy of the line. Do not single out letters you could not make out.

**Leave time to read.** Read each moving line at real speed from the last letter in place to the first stroke leaving. Letters that move during the hold must be legible as they move. Keep the path of the notes clear. **Choose the color of the letters together with what will be behind them while they are up.** Pink letters on a pink board or white ones on a yellow moon disappear. Change the color or the outline, or move what is behind. If time is short, shorten the entrance and exit first, then split the line.

Preserve the original language. Distinguish transcribed words, plausible readings and indistinct fragments. Light, particles or a laser response can carry an uncertain sample.

### Stack a repeated call

One way to show a word that is shouted several times in a row. The original video of B.B.K.K.B.K.K. shows “BASS” and “KICK” like this from [0:34](https://youtu.be/XHtQO0aLEKI?t=34). Not every repeat needs it, and it does not suit long sentences.

- **Add one word per shout.** Do not write four shouts on one line in advance. One word enters with the sound and the earlier words stay, so the height of the stack shows how often it was called.
- **Enter fast and stop dead.** Slide in from the side or from below in about 0.1 s, trailing an afterimage. Then hold still until the next shout. That is when the word is read.
- **Let the new word push the stack up.** The moment it lands at the bottom, everything moves up one step. When the space runs out, the top word is cut off first.
- **Keep one font and change only the size.** Mix large and small words and line them up along one edge. The repeats then have a rhythm and still read as one block.
- **Clear a finished set at once.** Build the next set on the other side or in the middle. The change of place alone moves the scene on.
- **Add one thing at a time as the song goes on.** Where it rushes, repeat the word in a tight column. A striped band or a rectangle may enter just before the word to back it. At the next drop change the color or add a small picture.

In the game, stack beside or above and keep the note path and the space in front of the HUD clear. Hide the words that were pushed out so that none remain. Do not carry over the inverted white screen of the video, because it flashes the whole view.

## Design the transition

One line can stay across two calls. A returning hook can reuse a movement. A change of singer or a pause may invite a new treatment. Let the music guide those choices and keep mirrored responses readable. If a recurring effect obscures the next line or ignores a change in the song, adjust that passage. Check separate entrances and exits for variety when the user asks for it.

For a transition that needs closer inspection, use [stage_lyrics](../scripts/stage_lyrics.py) for supported lettering and [stage_transitions](../scripts/stage_transitions.py) for projected point paths. In the following `scripts` directory examples, two transitions deliberately lack frames. Read the unresolved list and supply measured paths before making a claim about the final scene.

```python
from stage_transitions import review

word = [(0, 0), (1, 0), (0, 1), (1, 1)]
edge = [(0, .49), (1, .49), (0, .51), (1, .51)]
rows = [
    {"from": None, "to": 1, "method": "print"},
    {"from": 1, "to": 2, "method": "flip", "frames": [word, edge, word]},
    {"from": 2, "to": None, "method": "scatter"},
]
assert review(rows)["unresolved"] == [0, 2]
```

## Verify the accent independently

```python
from stage_lyrics import audit_accents

lines = [{"id": "verse1", "length": 12},
         {"id": "reply1", "length": 9, "accents": [
             {"span": [3, 5], "role": "answer to the previous question",
              "evidence": "two syllables sung alone after a breath",
              "window": [9.4, 9.8]}]}]
observed = [{"id": "reply1", "span": [3, 5], "peak": 9.62}]
assert not audit_accents(lines, observed)["issues"]
```

Start with an empty accent list and add only words that stand out in the singing. Most lines stay empty. Read accent positions and peak times from the finished scene. A span uses the start position and exclusive end in the same unit as the planned length. Keep splitting and whitespace consistent. The check compares your evidence with observed placements. It cannot decide whether the motion fits the words. Verify [visibility](stage-readability.md) of the backing, ink, first and last characters, both side responses and the entrance through release.
