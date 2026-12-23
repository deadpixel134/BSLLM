# Match volume while keeping the performance intact

For new maps and requested audio replacements, finalize edits, lead-in silence and tail first. Keep the source. Measure the complete game recording, including quiet sections. For chart-only or stage-only work verify that the original audio hash stays unchanged.

## Use one constant gain

The included reference profile follows [YARARARA](https://beatsaver.com/maps/52616). It targets **−8.7 integrated LUFS ±0.5 LU** on the decoded Ogg and allows true peaks up to **+1.4 dBTP**. This is an example listening preference. Playback systems may clip above 0 dBTP. Use the agreed `--target` and `--ceiling` for the intended player, for example `--ceiling -1` for extra headroom. Use the same profile for production and verification.

Matching only the tallest sample can leave tracks with very different perceived levels. Set a single gain for both channels and the entire song. Keep the verse, chorus, transients and fades in their original proportions. Avoid limiting, compression, clipping, section-by-section normalization, trimming and timing changes. If peak headroom runs out, retain the quieter result and state the remaining difference. When retries are needed, start from the original source.

```sh
python -B scripts/map_loudness.py source/aligned.wav
python -B scripts/map_loudness.py source/aligned.wav --out build/song.egg
python -B scripts/map_loudness.py build/song.egg --check
python -B scripts/map_loudness.py Map.zip --check --compare source/aligned.wav
```

For a new map [register the output](handoffs.md#register-the-finished-recording), and register it again after every new export.

Use [map_loudness](../scripts/map_loudness.py) with FFmpeg and a new output file. For `--compare` use NumPy and SciPy. Use the same FFmpeg build throughout. If the last sample count differs, check the stream duration and decoder before changing the audio. Compare the **same edit** before and after gain, including identical silence. A ZIP or directory uses the song named by Info.dat. Inspect channel count, duration, timing and whether gain varies across the track. Do not infer a clean comparison from a level reading alone.

`matched` is within tolerance. `peak_limited` means a lower level was retained because of the ceiling. No peak processor was applied. A check can accept that state, so report it. Review exit 1 for findings and exit 2 for input or tool errors. For a requested level-only update, verify every other installed file against its previous hash and repeat the check on the [installed copy](install.md).
