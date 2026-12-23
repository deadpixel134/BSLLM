"""Find moments worth rewatching between the chosen stage cues. No artistic pass/fail.

Feed a continuous, already aligned stage render without playing notes or HUD. A one
second sample can miss or alias rhythmic motion. Review the surrounding passage
with music and the playable charts before deciding what to keep.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageDraw, ImageOps
from stage_media import binary


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def source(path):
    return [binary("ffmpeg") or "ffmpeg", "-nostdin", "-hide_banner", "-protocol_whitelist",
            "file,pipe", "-copyts", "-start_at_zero", "-i", str(path.resolve(strict=True))]


def sound(path):
    cmd = source(path)+["-v", "error", "-map", "0:a:0", "-vn", "-ac", "1", "-ar", "8000",
                        "-f", "f32le", "pipe:1"]
    samples = np.frombuffer(subprocess.check_output(cmd, timeout=180), dtype="<f4")
    if not len(samples) or not np.isfinite(samples).all():
        raise ValueError("Use a nonempty, decodable song")
    return samples


def render(path, offset, *, rate=1, parent=None):
    """First decoded frame in each time bin, keeping its actual PTS."""
    if not math.isfinite(offset) or rate not in (1, 8):
        raise ValueError("Check video-minus-song offset in seconds")
    # Select in the song clock, but retain presentation times in the video clock.
    select = (f"select='gte(t,{offset})*(isnan(prev_selected_t)+"
              f"gt(floor((t-({offset}))*{rate}),floor((prev_selected_t-({offset}))*{rate})))',scale=256:-2,showinfo")
    cmd = source(path)+["-map", "0:v:0", "-an", "-vf", select, "-fps_mode", "passthrough",
                        "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1"]
    with TemporaryDirectory(dir=parent) as tmp:
        raw = Path(tmp)/"frames.rgb"
        with raw.open("wb") as out:
            log = subprocess.run(cmd, stdout=out, stderr=subprocess.PIPE, timeout=600, check=True).stderr
        pattern = rb"\[Parsed_showinfo_\S+\s+@\s+[^]]+\]\s+n:\s*\d+.*?pts_time:\s*(\S+).*?\ss:(\d+)x(\d+)"
        with raw.open("rb") as f:
            for pt, w, h in re.findall(pattern, log):
                size = int(w), int(h)
                data = f.read(3*size[0]*size[1])
                sec = float(pt)-offset
                yield (0. if abs(sec) < .00001 else sec), Image.frombytes("RGB", size, data)
            if f.read(1):
                raise ValueError("Could not match FFmpeg timestamps to frames")


def measure(samples, frames, *, layouts=None):
    rows, stills = [], []
    prior = None
    for sec, image in frames:
        if not math.isfinite(sec) or sec < 0 or rows and sec <= rows[-1]["time"]:
            raise ValueError("Expected strictly increasing song seconds")
        if sec >= len(samples)/8000:
            continue
        v = np.asarray(image.convert("RGB").resize((160, 90), Image.Resampling.BOX), dtype=float)
        # Independent of a constant colour cast. Thin bright edges still count.
        edges = np.maximum(np.abs(np.diff(v, axis=0, append=v[-1:])),
                           np.abs(np.diff(v, axis=1, append=v[:, -1:]))).max(axis=2)
        if layouts is not None:
            # Normalized edge distribution ignores a uniform shift in brightness.
            field = np.sqrt(edges.reshape(9, 10, 20, 8).mean(axis=(1, 3))).ravel()
            norm = np.linalg.norm(field)
            layouts.append(np.r_[field / (norm or 1.), float(not norm)])
        vertical = edges.sum(axis=1)
        lo, hi = (np.searchsorted(vertical.cumsum(), [.05*vertical.sum(), .95*vertical.sum()])
                  if vertical.sum() else [0, 0])
        start = max(0, int(8000*(sec-.5)))
        energy = np.mean(np.square(samples[start:int(8000*(sec+.5))], dtype=float))
        change = None if prior is None or sec-rows[-1]["time"] > 1.5 else float(np.abs(v-prior).mean())
        rows.append(dict(time=sec, db=10*math.log10(max(energy, 1e-12)), detail=float(edges.mean()),
                         spread=float((hi-lo)/90), motion=change))
        stills.append(image.convert("RGB").copy())
        prior = v
    if not rows:
        raise ValueError("No aligned stage frames inside the song")
    return rows, stills


def windows(rows, seconds):
    if not math.isfinite(seconds) or seconds <= 0:
        raise ValueError("Choose a positive review window in seconds")
    for i, row in enumerate(rows):
        end = i+1
        while end < len(rows) and rows[end]["time"] < row["time"]+seconds:
            if rows[end]["motion"] is None:
                break
            end += 1
        batch = rows[i:end]
        if len(batch) < 2 or batch[-1]["time"]-row["time"] < seconds-1.1:
            continue
        yield dict(first=i, last=end-1, start=row["time"], stop=batch[-1]["time"],
                   **{k: float(np.mean([r[k] for r in batch if r[k] is not None]))
                      for k in ("db", "spread", "detail", "motion")})


def louder(rows, seconds):
    # Relative ordering within this take only. Exclude silent heads and tails.
    audible = [g for g in windows(rows, seconds) if g["db"] > -100]
    if not audible:
        return [], []
    pivot = np.median([x["db"] for x in audible])
    return audible, [g for g in audible if g["db"] >= pivot]


def portions(rows, seconds, layouts=None):
    audible, strong = louder(rows, seconds)
    if not audible:
        return {}
    picks = dict(loudest=max(audible, key=lambda x: x["db"]),
                 narrow=min(strong, key=lambda x: x["spread"]),
                 sparse=min(strong, key=lambda x: x["detail"]),
                 leastChange=min(strong, key=lambda x: x["motion"]),
                 still=min(audible, key=lambda x: x["motion"]))
    if layouts is not None:
        if len(layouts) != len(rows):
            raise ValueError("Match each sampled frame with its layout")
        # Pulses can conceal a long hold. Compare the whole span, not successive flashes.
        _, long = louder(rows, seconds*2)
        for g in long:
            mean = np.mean(layouts[g["first"]:g["last"]+1], axis=0)
            g["layoutVariance"] = float(max(0., 1.-np.dot(mean, mean)))
        if long:
            picks["heldLayout"] = min(long, key=lambda x: x["layoutVariance"])
    return picks


def sheet(stills, rows, selected):
    spans = selected or {"sample": {"first": 0, "last": len(stills)-1}}
    canvas = Image.new("RGB", (1232, 18+174*len(spans)), "#0c1019")
    pen = ImageDraw.Draw(canvas)
    for i, (name, group) in enumerate(spans.items()):
        start, end = group["first"], group["last"]
        y = 12+i*174
        pen.text((16, y), f"{name}     {rows[start]['time']:.2f} - {rows[end]['time']:.2f} s", fill="#91eddb")
        for col, idx in enumerate(np.linspace(start, end, 5).round().astype(int)):
            picture = stills[idx].copy()
            picture.thumbnail((234, 125), Image.Resampling.LANCZOS)
            left = 15+col*242
            canvas.paste(picture, (left+(234-picture.width)//2, y+20+(125-picture.height)//2))
            pen.text((left, y+146), f"{rows[idx]['time']:.2f} s", fill="#d0d9ef")
    return canvas


def timeline(stills, rows, output):
    """Show all samples in chronological order. No ranking or movement threshold."""
    if not rows or len(rows) != len(stills):
        raise ValueError("Supply the matching frames and time samples")
    pages = []
    width, height, columns = 192, 108, 8
    for first in range(0, len(rows), 64):
        end = min(first+64, len(rows))
        target = output / f"timeline-{len(pages)+1:03d}.jpg"
        if target.exists() or target.is_symlink():
            raise ValueError("Choose a fresh directory for the timeline")
        size = (columns*width, math.ceil((end-first)/columns)*(height+22))
        canvas = Image.new("RGB", size, "#0c1019")
        pen = ImageDraw.Draw(canvas)
        for i in range(first, end):
            y, x = divmod(i-first, columns)
            top, left = y*(height+22), x*width
            frame = stills[i].copy()
            frame.thumbnail((width-2, height), Image.Resampling.LANCZOS)
            canvas.paste(frame, (left+(width-frame.width)//2, top+(height-frame.height)//2))
            s = rows[i]
            gap = "  gap" if i and s["motion"] is None else ""
            pen.text((left+5, top+height+4), f"{s['time']:.2f} s    {s['db']:.1f} dB{gap}",
                     fill="#ffbd76" if gap else "#9ce7da")
        canvas.save(target, quality=92, subsampling=0)
        pages.append(dict(file=target.name, sha256=digest(target), first=first, last=end-1,
                          start=rows[first]["time"], stop=rows[end-1]["time"]))
    return pages


def change_map(pictures):
    """Preserve framing. Cyan and amber show earlier and later local changes."""
    if len(pictures) < 2:
        raise ValueError("Need at least one pair of pictures")
    def rgb(im):
        return np.asarray(ImageOps.contain(im.convert("RGB"), (192, 108), Image.Resampling.BOX),
                          dtype=np.float32)
    prior = rgb(pictures[0])
    layers = np.zeros((2, *prior.shape[:2]), dtype=np.float32)
    count = np.zeros(2)
    for i, im in enumerate(pictures[1:]):
        cur = rgb(im)
        if cur.shape != prior.shape:
            raise ValueError("Keep the same framing throughout each passage")
        change = cur-prior
        # Reduce a uniform screen tint, not local light changes.
        change -= np.median(change, axis=(0, 1))
        part = int(i >= len(pictures)//2)
        layers[part] += np.maximum(np.abs(change).max(axis=-1)-3, 0)
        count[part] += 1
        prior = cur
    early, late = np.clip(np.sqrt(layers / np.maximum(count, 1)[:, None, None] / 80), 0, 1)
    if not count[1]:
        late = early
    ink = np.stack((.06*early+late, .87*early+.58*late, early+.18*late), axis=-1)
    midpoint = rgb(pictures[len(pictures)//2])
    heat = Image.fromarray(np.clip(midpoint*.14 + 255*ink, 0, 255).astype(np.uint8))
    return Image.fromarray(midpoint.astype(np.uint8)), heat


def activity(stills, rows, output, seconds=8):
    """Show every adjacent comparison once. Never join gaps or grade a hold."""
    if len(stills) != len(rows) or not math.isfinite(seconds) or seconds <= 0:
        raise ValueError("Supply matching samples and a positive interval")
    spans = []
    start = 0
    while start < len(rows)-1:
        end = start
        while (end+1 < len(rows) and rows[end+1]["motion"] is not None
               and rows[end]["time"] < rows[start]["time"]+seconds):
            end += 1
        if end > start:
            spans.append((start, end))
        start = max(start+1, end)
    pages = []
    for first in range(0, len(spans), 18):
        batch = spans[first:first+18]
        target = output / f"activity-{len(pages)+1:03d}.jpg"
        canvas = Image.new("RGB", (1224, 44+math.ceil(len(batch)/3)*145), "#0c1019")
        pen = ImageDraw.Draw(canvas)
        for x, title, colour in [(14, "MIDPOINT   /   LOCAL CHANGE", "#e7efef"),
                                 (250, "EARLY", "#47e5ff"), (313, "LATE", "#ffac52"),
                                 (368, "BOTH  OR  SINGLE PAIR", "#fffdfc")]:
            pen.text((x, 11), title, fill=colour)
        groups = []
        for i, (start, end) in enumerate(batch):
            y, x = divmod(i, 3)
            left, top = x*404+14, y*145+35
            a, b = rows[start]["time"], rows[end]["time"]
            for col, image in enumerate(change_map(stills[start:end+1])):
                canvas.paste(image, (left+col*196+(192-image.width)//2, top+19+(108-image.height)//2))
            pen.text((left, top), f"{a:.2f} - {b:.2f} s", fill="#b7d7de")
            groups.append(dict(first=start, last=end, reference=(start+end+1)//2))
        with target.open("xb") as f:
            canvas.save(f, format="JPEG", quality=94, subsampling=0)
        pages.append(dict(file=target.name, sha256=digest(target), groups=groups))
    return pages


def inspect(audio, frames, output, *, seconds=8, provenance=None):
    if output.exists() or output.is_symlink() or not output.parent.is_dir():
        raise ValueError("Choose a new review folder in an existing directory")
    if not math.isfinite(seconds) or seconds <= 0:
        raise ValueError("Check review time")
    track = sound(audio)
    layouts = []
    rows, stills = measure(track, frames, layouts=layouts)
    selected = portions(rows, seconds, layouts)
    duration = len(track)/8000
    report = dict(audio=digest(audio), duration=duration, source=provenance,
                  extent=[rows[0]["time"], rows[-1]["time"]],
                  window=seconds, samples=rows, revisit=selected,
                  gaps=[[a["time"], b["time"]] for a, b in zip(rows, rows[1:]) if b["motion"] is None],
                  limits="Sampled prompts only. Check timing, visible layers, camera framing and full-speed motion.")
    picture = sheet(stills, rows, selected)
    output.mkdir()
    picture.save(output/"passages.jpg", quality=94, subsampling=0)
    report["sheet"] = digest(output/"passages.jpg")
    report["timeline"] = timeline(stills, rows, output)
    report["activity"] = activity(stills, rows, output, seconds)
    (output/"spans.json").write_text(json.dumps(report, allow_nan=False, indent=2), encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audio", type=Path)
    parser.add_argument("stage", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--offset", type=float, default=0, help="verified video seconds minus song seconds")
    parser.add_argument("--window", type=float, default=8, help="length of a passage to revisit in seconds")
    args = parser.parse_args()
    report = inspect(args.audio, render(args.stage, args.offset), args.output, seconds=args.window,
                     provenance=dict(video=digest(args.stage), videoMinusSong=args.offset))
    print(json.dumps(report["revisit"], indent=2))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    main()
