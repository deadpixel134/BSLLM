"""Inspect a local mix and optional aligned stems on the map clock. All cues are estimates."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from scipy import signal, ndimage

if __package__:
    from .stage_cues import Clock
    from .audio_features import BANDS, FPS, SR, attack_bands, decode, features, peaks
else:
    from stage_cues import Clock
    from audio_features import BANDS, FPS, SR, attack_bands, decode, features, peaks


def clock_options(parser):
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--bpm", type=float, help="Constant map tempo")
    group.add_argument("--grid", type=Path, help="Increasing JSON pairs [map seconds, map beat]")
    parser.add_argument("--events", type=Path, help="v3 difficulty with bpmEvents, use with --bpm")
    parser.add_argument("--zero", type=float, help="Map seconds at beat zero with --bpm (default 0)")


def clock(args):
    if (args.zero is not None or args.events) and args.bpm is None:
        raise ValueError("Use --zero or --events with --bpm")
    if args.grid:
        pairs = np.asarray(json.loads(args.grid.read_text(encoding="utf-8-sig")), dtype=float)
        if (pairs.ndim != 2 or pairs.shape[1] != 2 or len(pairs) < 2 or
                not np.isfinite(pairs).all() or np.any(np.diff(pairs, axis=0) <= 0)):
            raise ValueError("Supply two or more increasing [seconds, beat] anchors")
        return lambda t: np.interp(t, *pairs.T, left=np.nan, right=np.nan)
    if args.bpm is not None:
        zero = args.zero or 0
        changes = json.loads(args.events.read_text(encoding="utf-8-sig"))["bpmEvents"] if args.events else []
        timeline = Clock(args.bpm, changes, zero)

        def to_beat(t):
            i = np.maximum(0, np.searchsorted(timeline.t, t, side="right") - 1)
            return np.asarray(timeline.b)[i] + (t - np.asarray(timeline.t)[i]) * np.asarray(timeline.r)[i]

        return to_beat
    return None


def pulses(flux):
    # Autocorrelation can favor a multiple of the pulse. Keep alternatives.
    x = np.maximum(0, flux - ndimage.uniform_filter1d(flux, 41))
    corr = signal.correlate(x, x, mode="full", method="fft")[len(x)-1:]
    if corr[0] <= 1e-6:
        return []
    lags = signal.find_peaks(corr, height=.1*corr[0])[0]
    lags = lags[(lags >= FPS*60/240) & (lags <= FPS*60/50) & (lags*3 < len(x))]
    result = []
    for lag in sorted(lags, key=lambda i: -corr[i])[:3]:
        # Refine the period over longer lags to reduce cumulative rounding drift.
        multiples = []
        for n in range(1, min(33, (len(x)-4)//lag + 1)):
            i = lag*n
            peak = i - 3 + np.argmax(corr[i-3:i+4])
            if corr[peak] > .4*corr[lag]:
                multiples.append(peak/n)
        period = float(np.median(multiples))
        phase = np.rint(np.arange(len(x)) % period).astype(int) % round(period)
        best = np.argmax(ndimage.gaussian_filter1d(np.bincount(phase, weights=x), 1, mode="wrap"))
        result.append(dict(bpm=round(60*FPS/period, 3), phase=round(float(best/FPS), 3)))
    return result


def windows(times, beat, span, origin):
    if not np.isfinite([span, origin]).all() or span <= 0:
        raise ValueError("Choose a finite origin and positive window size")
    positions = np.floor((beat(times) - origin) / span) if beat else np.floor(times / span)
    if not np.isfinite(positions).all():
        raise ValueError("Extend --grid to cover all map seconds including padding and tail")
    return np.r_[0, np.flatnonzero(np.diff(positions)) + 1, len(times)]


def relative_db(level):
    return 20*np.log10(np.maximum(1e-5, level))


def frame_rms(pcm):
    # Time-domain blocks keep the first hit out of a preceding silent window.
    hop = SR // FPS
    audio = np.pad(pcm, ((0, 0), (0, -pcm.shape[1] % hop)))
    return np.sqrt(np.mean(audio.reshape(2, -1, hop)**2, axis=(0, 2)))


def analyze(args):
    pcm = decode(args.audio, args.ffmpeg)
    duration = pcm.shape[1] / SR
    mix = features(pcm)
    rms = {"mix": frame_rms(pcm)}
    del pcm
    times = np.arange(mix.shape[-1]) / FPS
    times = times[times < duration]
    mix = mix[:, :, :len(times)]
    lanes = dict(zip(BANDS, mix))
    for name, path in args.stem:
        if name in lanes:
            raise ValueError(f"Duplicate or reserved stem name: {name}")
        part = decode(path, args.ffmpeg)
        if abs(part.shape[1]/SR - duration) > .05:
            raise ValueError(f"Check stem duration and origin: {name}")
        row = features(part, bands=False)[0]
        lanes[name] = np.pad(row, ((0, 0), (0, max(0, len(times)-row.shape[1]))))[:, :len(times)]
        power = frame_rms(part)
        rms[name] = np.pad(power, (0, max(0, len(times)-len(power))))[:len(times)]
        del part
    tempo = pulses(mix[0, 0])
    beat = clock(args)
    basis = "grid" if args.grid else "events" if args.events else "constant"
    if beat is None:
        basis = "provisional pulse" if tempo else "seconds only"
        if tempo:
            beat = lambda t: (np.asarray(t)-tempo[0]["phase"])*tempo[0]["bpm"]/60
    if beat and not np.isfinite(beat(duration)):
        raise ValueError("Extend --grid through the audio end")
    edges = windows(times, beat, args.span, args.origin)
    lo, hi = args.seconds or (0, duration)
    if not 0 <= lo < hi or lo >= duration or not np.isfinite(hi):
        raise ValueError("Choose a nonempty range in map seconds")
    frames = {name: peaks(row) for name, row in lanes.items()}
    colors = dict(zip(frames["mix"], attack_bands(mix, frames["mix"])))
    levels = np.stack([row[1] for row in lanes.values()])
    # Match one-sided spectral levels (2/N, Hann mean square 3/8) to RMS.
    levels[1:4] /= np.sqrt(.75)
    for i, name in enumerate(lanes):
        if name in rms:
            levels[i] = rms[name]
    reference = max(1e-5, float(levels[0].max()))
    db = relative_db(levels / reference)
    # Compare the pulse shape and spectral balance of equally long windows.
    signature = np.vstack([mix[:, 0] / np.maximum(.01, np.percentile(mix[:, 0], 98, axis=1)[:, None]),
                           levels[1:4] / reference])
    vectors = np.zeros((len(edges)-1, signature.shape[0]*64), dtype="f")
    rows = []
    for a, b in zip(edges, edges[1:]):
        # Pool attacks before reducing the time resolution so short hits survive.
        section = signature[:, a:b]
        pooled = np.maximum.reduceat(section, np.arange(64)*(b-a)//64, axis=1)
        # A shared loud bed should not make unrelated phrases look like returns.
        v = (pooled - pooled.mean(axis=1, keepdims=True)).ravel()
        v /= max(float(np.linalg.norm(v)), 1e-6)
        start = float(times[a])
        end = float(times[b]) if b < len(times) else duration
        row = dict(sec=round(start, 3), end=round(end, 3),
                   db=np.rint(relative_db(np.sqrt((levels[:, a:b]**2).mean(1))/reference)).astype(int).tolist(),
                   attacks=int(np.diff(np.searchsorted(frames["mix"], [a, b]))[0]))
        if beat:
            row["beat"] = round(float(beat(start)), 3)
        if rows and b-a >= 12 and row["db"][0] > -60:
            similarity = np.einsum("ij,j->i", vectors[:len(rows)], v)
            lengths = np.diff(edges[:len(rows)+1])
            similarity[np.abs(lengths/(b-a)-1) > .1] = 0
            i = int(similarity.argmax())
            if similarity[i] > .5:
                row["similar"] = [rows[i]["sec"], round(float(similarity[i]), 3)]
        vectors[len(rows)] = v
        rows.append(row)
    # Local contrast across the boundary catches both a build and a sudden rest.
    context = max(1, round(FPS*.6))
    smoothed = ndimage.uniform_filter1d(np.maximum(db, -55), context, axis=1)
    change = np.linalg.norm(smoothed[:, context:]-smoothed[:, :-context], axis=0)
    points = signal.find_peaks(change, distance=FPS, prominence=3)[0] + context//2
    for row in rows:
        local = points[(times[points] >= row["sec"]) & (times[points] < row["end"])]
        if len(local):
            at = max(local, key=lambda i: change[i-context//2])
            row["change"] = round(float(times[at]), 3)
    result = dict(evidence="signal estimates", duration=round(duration, 6), clock=basis,
                  pulseCandidates=tempo, dbOrder=list(lanes),
                  windows=[r for r in rows if r["end"] > lo and r["sec"] < hi])
    if args.seconds:
        first, last = np.searchsorted(times, [lo, hi])
        local_pulses = pulses(mix[0, 0, first:last]) if last-first >= FPS else []
        result["localBpmCandidates"] = [p["bpm"] for p in local_pulses]
        detail = {}
        for name, indices in frames.items():
            scale = max(1e-5, float(np.percentile(lanes[name][0], 98)))
            if name in BANDS[1:] and not args.bands:
                continue
            detail[name] = [[round(float(times[i]), 3), round(float(beat(times[i])), 4) if beat else None,
                             round(float(lanes[name][0, i]/scale), 2),
                             BANDS[colors[i]] if name == "mix" else name]
                            for i in indices if lo <= times[i] < hi]
        result["onsets"] = detail
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audio", type=Path)
    clock_options(parser)
    parser.add_argument("--ffmpeg")
    parser.add_argument("--stem", nargs=2, action="append", default=[], metavar=("NAME", "FILE"))
    parser.add_argument("--span", type=float, default=16, help="Window in beats, or seconds without pulse")
    parser.add_argument("--origin", type=float, default=0, help="Beat at a window boundary")
    parser.add_argument("--seconds", nargs=2, type=float, help="Zoom in for [second, beat, strength, band]")
    parser.add_argument("--bands", action="store_true", help="Include individual band attacks in zoom")
    args = parser.parse_args()
    try:
        print(json.dumps(analyze(args), allow_nan=False, separators=(",", ":")))
    except (ValueError, TypeError, KeyError, OSError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    main()
