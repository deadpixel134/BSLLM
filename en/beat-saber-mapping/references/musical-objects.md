# Make a prop perform the music

Give the object one recognizable job. A row of keys can play the lead, a staff can show how it turns, and a ribbon can hold the last tone. Preserve rests, repeated pitches, independent voices and the end of a sustained note. Place the active detail in [the middle of the scene](stage-focus.md). Save motion at the margins for atmosphere.

## Choose what the recording supports

- When pitches are verified, record note names and octaves. Key illumination follows semitones. Staff height follows written letters, with separate accidentals. F4 and F♯4 share a staff position and strike different keys. Check the clef, key signature, naturals and transposition.
- When only the contour is clear, use ordered `level` values. Repeated levels stay at the same height. Use steps or a line without implying a precise keyboard or notation.
- With uncertain pitch, use `pulse=True` for the onset and duration. A noisy vocal chop or instrumental break can light a shape on the attack. Keep the tempo subdivisions relevant to the part.
- Separate simultaneous parts. Compare the transcription to the recording at normal speed, including any silence added for the map. Document whether the evidence came from a score, listening or estimation.

## Exercise

Run this from the `scripts` directory. Each source interval uses seconds. [stage_pitch](../scripts/stage_pitch.py) converts it through the map clock and can compare independently observed cues in key, staff, contour or pulse views.

```python
from stage_cues import Clock
from stage_pitch import plan, audit

phrase = plan([
    {"start": 1.0, "end": 1.2, "note": "E4"},
    {"start": 1.2, "end": 1.4, "note": "F4"},
    {"start": 1.4, "end": 1.8, "note": "F#4"},
], Clock(150), part="practice lead", evidence="three written tones")

observed = [{"on": 1.0, "off": 1.2, "key": 64},
            {"on": 1.2, "off": 1.4, "key": 65},
            {"on": 1.4, "off": 1.8, "key": 66}]
assert not audit(phrase, observed, view="key", tolerance_ms=8)["issues"]
```

For an actual chart, read the exported key positions and visible start and end times independently. Passing the same input twice only tests the example. Check hold lengths, the key-release order at repeated notes, accidentals and the off state during rests. Review legibility through the whole [note approach](stage-readability.md).
