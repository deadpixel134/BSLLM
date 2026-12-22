"""Shared offline audio analysis. Beat/time conversion belongs to the caller."""
from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np
from scipy import fft, ndimage, signal

if __package__:
    from .stage_media import binary
else:
    from stage_media import binary

SR = 44100
HOP = 441
FPS = SR // HOP
BANDS = ("mix", "low", "mid", "high")
STEMS = ("drums", "bass", "other", "vocals")


def decode(source, ffmpeg=None):
    """Return channel-first float stereo. Input is a local file or in-memory bytes."""
    exe = ffmpeg or binary("ffmpeg")
    if not exe:
        try:
            import imageio_ffmpeg
            exe = imageio_ffmpeg.get_ffmpeg_exe()
        except (ImportError, RuntimeError):
            raise ValueError("Specify a local FFmpeg executable with --ffmpeg.") from None
    raw = source if isinstance(source, bytes) else None
    if raw is None:
        path = Path(source)
        if not path.is_file():
            raise ValueError(f"Missing local audio: {path}")
        src = str(path.resolve())
    else:
        src = "pipe:0"
    cmd = [str(exe), "-nostdin", "-hide_banner", "-v", "error", "-xerror",
           "-protocol_whitelist", "file,pipe", "-i", src, "-map", "0:a:0",
           "-ac", "2", "-ar", str(SR), "-f", "f32le", "pipe:1"]
    try:
        out = subprocess.run(cmd, input=raw, capture_output=True, check=False, timeout=180)
    except subprocess.TimeoutExpired:
        raise ValueError("Audio decode timed out after 180 seconds. Check FFmpeg and input.") from None
    if out.returncode:
        raise ValueError("Audio decoding failed: " + out.stderr.decode("utf-8", "replace")[-250:])
    pcm = np.frombuffer(out.stdout, dtype="<f4").reshape(-1, 2).T.copy()
    if pcm.shape[1] < SR // 2 or not np.isfinite(pcm).all():
        raise ValueError("Short or invalid audio.")
    return pcm


def features(x, bands=True):
    """Compute 10 ms positive spectral flux and RMS with centered frames, in chunks.

    Row 0 is broadband followed by low, mid, high. Each row has attack and
    sustained energy. Frequency bands are acoustics, never instrument labels.
    """
    x = np.asarray(x, np.float32)
    if x.ndim == 2:
        x = x.mean(0)
    if x.ndim != 1:
        raise ValueError("Expected mono or channel-first audio.")
    n = 2048
    window = signal.windows.hann(n, sym=False).astype("f")
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(x, n//2), n)[::HOP]
    ranges = [slice(1, 700)]
    if bands:
        ranges.extend([slice(1, 9), slice(9, 111), slice(111, 700)])
    output = np.zeros((len(ranges), 2, len(frames)), dtype="f")
    for i in range(0, len(frames), 512):
        start = max(0, i-1)
        block = frames[start:i+512] * window
        spec = np.abs(fft.rfft(block, axis=-1, workers=1))[:, :700]
        energy = spec[i-start:] ** 2
        d = np.diff(np.sqrt(spec + .01), axis=0)
        if i == 0:
            d = np.pad(d, ((1, 0), (0, 0)))
        np.maximum(d, 0, out=d)
        for j, band in enumerate(ranges):
            output[j, 0, i:i+512] = d[:, band].sum(axis=1)
            output[j, 1, i:i+512] = np.sqrt(energy[:, band].sum(axis=1)) * (2 / n)
    output[:, 0] = ndimage.gaussian_filter1d(output[:, 0], .85, axis=1)
    return output


def peaks(row):
    """Return peak frames, using a local baseline plus a noise guard."""
    flux, level = row
    baseline = ndimage.uniform_filter1d(flux, 41, mode="nearest")
    scale = max(1.e-6, np.percentile(flux, 97))
    p = signal.find_peaks(flux, distance=6, height=.16*scale + .75*baseline,
                          prominence=.15*scale)[0]
    return p[level[p] >= max(.00065, np.percentile(level, 95) * .025)]


def attack_bands(mix,frames):
    """Strongest band RELATIVE to that band's usual attacks. 0 means indistinct.

    Measuring +-20ms accommodates a lagging bass attack. A band is not a source.
    """
    values=mix[1:,0]
    reference=np.maximum(.01,np.percentile(values,98,axis=1))
    values=ndimage.maximum_filter1d(values,size=5,axis=1)[:,frames]/reference[:,None]
    ordered=np.sort(values,axis=0)
    clear=(ordered[-1]>=.30)&(ordered[-1]>=ordered[-2]*1.16)
    return np.where(clear,1+values.argmax(axis=0),0)
