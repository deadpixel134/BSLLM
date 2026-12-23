"""Measure a local soundtrack or map ZIP. Make one new level-matched Ogg Vorbis file.

FFmpeg's ebur128 scanner measures programme loudness and oversampled peaks.
Use one gain for the whole track and all channels. Every encode starts from the source.
The example reference profile allows small positive float peaks. Use --ceiling
for a playback chain that requires more headroom.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
import math
from pathlib import Path
import re
import subprocess
import sys
from zipfile import BadZipFile, ZipFile

if __package__:
    from .stage_media import binary
else:
    from stage_media import binary


@dataclass(frozen=True)
class Levels:
    integrated_lufs: float
    true_peak_dbtp: float
    range_lu: float


@dataclass(frozen=True)
class Policy:
    # Example profile measured on a full track. Supply stricter limits when needed.
    target: float = -8.7
    ceiling: float = 1.4
    tolerance: float = 0.5

    def __post_init__(self):
        if not (-70 < self.target < 0 and self.target < self.ceiling <= 1.4 and 0.1 <= self.tolerance <= 3):
            raise ValueError("Use negative target LUFS above -70, a higher ceiling up to +1.4 dBTP and tolerance 0.1..3 LU")

    def gain(self, m: Levels) -> float:
        # Keep a small reserve for the 0.1 dB meter and codec overshoot.
        return round(min(self.target - m.integrated_lufs, self.ceiling - .1 - m.true_peak_dbtp), 3)

    def status(self, m: Levels) -> str:
        if m.true_peak_dbtp > self.ceiling:
            return "over_peak"
        delta = self.target - m.integrated_lufs
        if abs(delta) <= self.tolerance + 1e-6:
            return "matched"
        if delta > self.tolerance and self.ceiling - m.true_peak_dbtp <= .4 + 1e-6:
            return "peak_limited"
        return "adjust"


def ffmpeg_path(executable=None):
    # Use the same system FFmpeg as media preparation before a bundled fallback.
    candidate = executable or binary("ffmpeg")
    if candidate:
        return str(candidate)
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except (ImportError, RuntimeError) as exc:
        raise ValueError("Install FFmpeg with ebur128 true peak and libvorbis, or use --ffmpeg") from exc


def _ffmpeg(source, args, ffmpeg):
    raw = isinstance(source, bytes)
    inp = "pipe:0" if raw else str(Path(source).resolve(strict=True))
    cmd = [ffmpeg_path(ffmpeg), "-hide_banner", "-nostats", "-nostdin", "-xerror",
           "-protocol_whitelist", "pipe" if raw else "file,pipe", "-threads", "1",
           "-i", inp, "-map", "0:a:0", "-vn", "-sn", "-dn", "-filter_threads", "1", *args]
    p = subprocess.run(cmd, input=source if raw else None, capture_output=True, timeout=600)
    log = p.stderr.decode("utf-8", "replace")
    if p.returncode:
        raise ValueError(f"FFmpeg failed ({p.returncode}): " + log.strip()[-750:])
    return p.stdout, log


def measure(source, ffmpeg=None) -> Levels:
    """Scan the entire decoded stream. A mono source is evaluated for stereo playback."""
    _, log = _ffmpeg(source, ["-af", "ebur128=peak=true:dualmono=true:framelog=verbose",
                              "-f", "null", "-"], ffmpeg)
    tail = log.rpartition("Summary:")[2]
    def value(label, unit):
        m = re.search(r"\b" + label + r":\s*([-+0-9.]+)\s+" + unit + r"\b", tail)
        if not m or not math.isfinite(float(m[1])):
            raise ValueError(f"No finite {label} measurement. Check silence, input and FFmpeg true-peak support.")
        return float(m[1])
    result = Levels(value("I", "LUFS"), value("Peak", "dBFS"), value("LRA", "LU"))
    if result.integrated_lufs <= -69.9:
        raise ValueError("No gated programme loudness. Check silence or a recording shorter than 400 ms.")
    return result


def _song(info):
    # Info v2 and v4 use different names. Read the song, never a separate preview.
    name = info.get("_songFilename") or info.get("audio", {}).get("songFilename")
    if not isinstance(name, str) or not name or name in (".", "..") or any(s in name for s in ("/", "\\", ":")):
        raise ValueError("Expected a root-level song filename in Info.dat")
    return name


def song_source(path):
    """Also check the actual packaged stream without extracting the archive."""
    path = Path(path).resolve(strict=True)
    if path.is_dir():
        meta = next((q for q in path.iterdir() if q.name.casefold() == "info.dat"), None)
        if not meta:
            raise ValueError("Missing Info.dat")
        song = (path / _song(json.loads(meta.read_bytes()))).resolve(strict=True)
        if song.parent != path:
            raise ValueError("Song resolves outside the map folder")
        return song
    if path.suffix.lower() != ".zip":
        return path
    with ZipFile(path) as z:
        def entry(name, limit):
            members = [f for f in z.infolist() if f.filename.casefold() == name.casefold()]
            if len(members) != 1 or not 0 < members[0].file_size <= limit:
                raise ValueError(f"Missing, ambiguous, empty or oversized ZIP member: {name}")
            return z.read(members[0])
        name = _song(json.loads(entry("Info.dat", 8 << 20)))
        return entry(name, 512 << 20)


def _vorbis(source):
    if isinstance(source, bytes):
        head = source[:4096]
    else:
        with Path(source).open("rb") as f:
            head = f.read(4096)
    # The first packet starts immediately after the Ogg page's lacing table.
    # A codec name in a comment does not identify the stream.
    return (len(head) >= 28 and head.startswith(b"OggS\x00") and bool(head[5] & 2)
            and head[26] > 0 and head[27] >= 7 and head[27+head[26]:].startswith(b"\x01vorbis"))


def _summary(policy, levels):
    return {**asdict(levels), "status": policy.status(levels),
            "difference_lu": round(levels.integrated_lufs - policy.target, 2)}


def _pcm(source, ffmpeg, np):
    """Decode float samples with their native rate and channel count, including peaks above 0 dBFS."""
    data, _ = _ffmpeg(source, ["-map_metadata", "-1", "-c:a", "pcm_f32le", "-f", "wav", "pipe:1"], ffmpeg)
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ValueError("Expected a PCM comparison stream")
    pos = 12
    channels = rate = 0
    while pos + 8 <= len(data):
        tag = data[pos:pos+4]
        size = int.from_bytes(data[pos+4:pos+8], "little")
        pos += 8
        if tag == b"fmt ":
            channels = int.from_bytes(data[pos+2:pos+4], "little")
            rate = int.from_bytes(data[pos+4:pos+8], "little")
        if tag == b"data" and channels > 0 and rate > 0:
            samples = np.frombuffer(data, "<f4", offset=pos).reshape(-1, channels)
            if not len(samples) or not np.isfinite(samples).all():
                raise ValueError("Missing or non-finite comparison samples")
            return dict(rate_hz=rate, channels=channels, frames=len(samples)), samples
        pos += size + size % 2
    raise ValueError("Missing PCM format or samples")


def compare_gain(original, candidate, ffmpeg=None):
    """Check two aligned editions of the same mix. No resampling, trimming or time alignment."""
    try:
        import numpy as np
        from scipy.signal import correlate
    except ImportError as exc:
        raise ValueError("--compare requires NumPy and SciPy") from exc

    src, a = _pcm(original, ffmpeg, np)
    dst, b = _pcm(candidate, ffmpeg, np)
    reasons = [key for key in src if src[key] != dst[key]]
    out = dict(source=src, candidate=dst, review=reasons)
    if reasons:
        return out

    # Half-second windows, plus an end-anchored window for a partial tail.
    width = min(len(a), max(1, src["rate_hz"] // 2))
    count = len(a)//width
    def energy(samples):
        x = samples[:count*width].reshape(count, width, -1)
        p = np.einsum("ijk,ijk->ik", x, x, dtype=np.float64)
        if len(samples) % width:
            tail = samples[-width:]
            p = np.vstack((p, np.einsum("ij,ij->j", tail, tail, dtype=np.float64)))
        return p

    x, y = energy(a), energy(b)
    # Exclude joint silence only. A newly muted channel or a filled gap must remain visible.
    active = (x > x.max()*1e-5) | (y > y.max()*1e-5)
    if not active.any() or not x.max() or not y.max():
        raise ValueError("No comparable programme material")
    gains = 10*np.log10(np.maximum(y, 1e-30) / np.maximum(x, 1e-30))
    center = float(np.median(gains[active]))
    errors = np.where(active, abs(gains-center), 0.)
    worst = np.unravel_index(errors.argmax(), errors.shape)
    p99 = float(np.percentile(errors[active], 99))
    if p99 > .25 or errors[worst] > .5:
        reasons.append("nonuniform_gain")
    out.update(active_channel_windows=int(active.sum()), median_gain_db=round(center, 4),
               gain_error_p99_db=round(p99, 4), max_gain_error_db=round(float(errors[worst]), 4),
               worst_window_sec=round(min(int(worst[0])*width, len(a)-width)/src["rate_hz"], 4),
               worst_channel=int(worst[1])+1)

    # Normalise each candidate lag by its own energy, especially in fades.
    offsets, similarity = [], []
    margin = min(512, (len(a)-width)//2)
    for ch in range(src["channels"]):
        rows = np.flatnonzero(active[:, ch])
        if not len(rows):
            continue
        probes = rows[np.linspace(0, len(rows)-1, min(17, len(rows)), dtype=int)]
        for i in np.unique(np.r_[probes, x[:, ch].argmax()]):
            start = min(max(int(i)*width, margin), len(a)-width-margin)
            u = a[start:start+width, ch].astype(float)
            v = b[start-margin:start+width+margin, ch].astype(float)
            xy = correlate(v, u, mode="valid", method="fft")
            s = np.r_[0., np.cumsum(v*v)]
            coeff = xy / np.sqrt(np.maximum(np.sum(u*u)*(s[width:] - s[:-width]), 1e-30))
            similarity.append(float(coeff[margin]))
            # A periodic note can have multiple indistinguishable correlation peaks.
            offsets.append(0 if coeff[margin] >= coeff.max()-.0001 else int(coeff.argmax())-margin)
    if any(offsets):
        reasons.append("timing_shift")
    if min(similarity) < .95:
        reasons.append("waveform_change")
    out.update(timing_checks=len(offsets), observed_lags_samples=sorted(set(offsets)),
               min_zero_lag_correlation=round(min(similarity), 6))
    return out


def same_take(before, after, ffmpeg=None):
    """Whether two files hold one performance on one clock, apart from a single gain. Unproven counts as no."""
    try:
        review = compare_gain(Path(before), Path(after), ffmpeg)["review"]
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        return False, str(error)
    return not review, ", ".join(review)


def process(path, out=None, *, policy=Policy(), ffmpeg=None, quality=10, check=False, compare=None):
    """No output path means read-only. Never edit a source, an existing output or an archive."""
    path = Path(path)
    if compare is not None and (not check or out is not None):
        raise ValueError("Use --compare with --check on a finished audio file, map or ZIP")
    if out is not None:
        out = Path(out)
        if path.is_dir() or path.suffix.lower() == ".zip":
            raise ValueError("Use an original local audio file when exporting")
        if out.suffix.lower() not in (".egg", ".ogg") or not 0 <= quality <= 10:
            raise ValueError("Use a new .egg or .ogg path and Vorbis quality 0..10")
        if out.exists() or out.is_symlink():
            raise FileExistsError(f"Refusing to overwrite {out}")
        if not out.parent.is_dir():
            raise ValueError("Create the output folder first")
    original = song_source(path)
    packaged = path.is_dir() or path.suffix.lower() == ".zip"
    vorbis = _vorbis(original)
    if (packaged or (check and path.suffix.lower() in (".egg", ".ogg"))) and not vorbis:
        raise ValueError("Expected Ogg Vorbis for the game song. A renamed audio file is insufficient.")
    m = measure(original, ffmpeg)
    reuse = vorbis and policy.status(m) in ("matched", "peak_limited")
    gain = 0. if reuse else policy.gain(m)
    result = dict(policy=asdict(policy), input=_summary(policy, m), suggested_gain_db=gain)
    if compare is not None:
        result["comparison"] = compare_gain(song_source(compare), original, ffmpeg)
    if out is None:
        return result
    tries = 0
    if reuse:
        data = original.read_bytes()
        encoded = m
    else:
        for _ in range(5):
            tries += 1
            data, _ = _ffmpeg(original, ["-map_metadata", "-1", "-map_chapters", "-1",
                             "-af", f"asettb=1/sr,asetpts=N,volume={gain:.4f}dB:precision=double",
                             "-c:a", "libvorbis", "-q:a", str(quality),
                             "-fflags", "+bitexact", "-f", "ogg", "pipe:1"], ffmpeg)
            if not _vorbis(data):
                raise ValueError("FFmpeg did not return Ogg Vorbis")
            encoded = measure(data, ffmpeg)
            if policy.status(encoded) in ("matched", "peak_limited"):
                break
            gain = round(gain + policy.gain(encoded), 3)
        else:
            raise ValueError(f"Encoded stream still outside policy after {tries} attempts: {encoded}")
    with out.open("xb") as stream:
        stream.write(data)
    result.update(output=_summary(policy, encoded), applied_gain_db=gain, encodes=tries,
                  bytes=len(data), output_path=str(out))
    return result


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path, help="Audio, map directory or final ZIP")
    action = p.add_mutually_exclusive_group()
    action.add_argument("--out", type=Path, help="Write a new .egg/.ogg from the source audio")
    action.add_argument("--check", action="store_true", help="Exit 1 for level or comparison findings")
    p.add_argument("--compare", type=Path, metavar="ORIGINAL",
                   help="With --check, compare timing and uniform gain to the same song before adjustment")
    p.add_argument("--target", type=float, default=Policy.target, help="Integrated LUFS (default -8.7)")
    p.add_argument("--ceiling", type=float, default=Policy.ceiling, help="Maximum decoded true peak (default +1.4 dBTP)")
    p.add_argument("--tolerance", type=float, default=Policy.tolerance, help="Integrated loudness tolerance (LU)")
    p.add_argument("--quality", type=int, default=10)
    p.add_argument("--ffmpeg")
    a = p.parse_args(argv)
    try:
        policy = Policy(a.target, a.ceiling, a.tolerance)
        result = process(a.input, a.out, policy=policy, ffmpeg=a.ffmpeg, quality=a.quality,
                         check=a.check, compare=a.compare)
        print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
        status = result["output" if a.out else "input"]["status"]
        if status == "peak_limited":
            print("Peak-limited. The song is below target with little peak headroom. Report the shortfall.",
                  file=sys.stderr)
        if result.get("comparison", {}).get("review"):
            return 1
        return int(a.check and status not in ("matched", "peak_limited"))
    except (OSError, ValueError, TypeError, AttributeError, BadZipFile, subprocess.SubprocessError) as e:
        print(f"map loudness failed: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    sys.exit(main())
