# Animate a line and its reply

When using lyrics, [map every sung occurrence](stage-review.md#check-the-complete-vocal-sequence-when-showing-lyrics), including the last chorus. Keep each whole line legible even when a single word drives the prop. Treat a held vowel as one occurrence.

Start with what the whole line means. Mark the exact recording, vocal onset, stable reading time and release. A complete line with no highlighted words is a valid default. Add a word accent only when it changes the meaning or role of the line **and** the delivery provides a distinct, timed cue. A line break, a long word, the first or last syllable and a spare beat are weak reasons on their own.

For example, a line connecting an ending to another beginning can unfold as one thought. Keep it together through the turn. If a later chorus answers a question with a clearly isolated shout, highlight that reply during the shout. Preserve the original language. Distinguish transcribed words, plausible readings and indistinct fragments. Light, particles or a laser response can carry an uncertain sample.

## Design the transition

Write the first entrance, each swap and the final exit. For a recurring hook, keep repeated or mirrored prop movements that fit the sound and leave the next line legible. Preserve the reading direction of the text. Rework a transition when it interferes with the phrase. Clear remnants that compete with the next line. Compare a stroke being written, a card rotating on its edge and a phrase breaking into particles. Changing a label in a plan does not prove that the visible path changed.

Use [stage_lyrics](../scripts/stage_lyrics.py) for supported lettering and [stage_transitions](../scripts/stage_transitions.py) for projected point paths. In the following `scripts` directory examples, two transitions deliberately lack frames. Read the unresolved list and supply measured paths before making a claim about the final scene.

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

Read accent positions and peak times from the finished scene. A span uses the start position and exclusive end in the same unit as the planned length. Keep splitting and whitespace consistent. The check compares your evidence with observed placements. It cannot decide whether the words deserve emphasis. Verify [visibility](stage-readability.md) of the backing, ink, first and last characters, both side responses and the entrance through release.
