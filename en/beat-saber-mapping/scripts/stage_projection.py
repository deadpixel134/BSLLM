"""Overlay v3 note approaches on a matching, fixed forward stage render at its actual frame time.

For a centred, unrotated, square-pixel camera at (0, eye, 0). This is a visibility
diagnostic, not an in-game render. Unknown areas outside a recorded crop stay grey.
"""
import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw
import stage_sight as sight
from stage_audit import KEYS
from stage_cues import Clock, require
from stage_media import binary
from stage_motion import map_jump
from stage_variants import bindings, package


COLORS = ("#ff5670", "#47bcff", "#c9bfa4")


def camera(size, vfov, eye, crop=None):
    w, h = size
    x, bottom, cw, ch = crop if crop is not None else (0, 0, w, h)
    require(all(type(n) is int for n in (w, h, x, bottom, cw, ch))
            and 0 < w*h <= 33_554_432 and w <= 16384 and h <= 16384
            and x >= 0 and bottom >= 0 and 0 < cw <= w-x and 0 < ch <= h-bottom,
            "Check the render target and its crop in native pixels, origin bottom left")
    require(0 < vfov < 180 and math.isfinite(eye), "Check vertical field of view and eye height")
    return dict(size=[w, h], rect=[x, h-bottom-ch, cw, ch], verticalFov=vfov, eye=eye,
                focal=h/(2*math.tan(math.radians(vfov)/2)))


def restore(image, view):
    x, top, cw, ch = view["rect"]
    require(image.size == (cw, ch), "Frame size differs from crop. Undo scaling, borders or rotation first.")
    base = Image.new("RGB", view["size"], "#262c34")
    base.paste(image, (x, top))
    return base


def sample(clip, sec):
    require(math.isfinite(sec) and sec >= 0, "Choose an instant inside the clip")
    args = [binary("ffmpeg") or "ffmpeg", "-nostdin", "-hide_banner", "-protocol_whitelist", "file,pipe",
            "-ss", f"{sec:.6f}", "-copyts", "-start_at_zero", "-i", str(clip.resolve(strict=True)),
            "-map", "0:v:0", "-an", "-frames:v", "1", "-vf", "showinfo", "-c:v", "png",
            "-f", "image2pipe", "pipe:1"]
    r = subprocess.run(args, capture_output=True, check=True, timeout=60)
    row = re.search(rb"\[Parsed_showinfo_[^\]]+\]\s+n:\s*0\s+.*?pts_time:\s*(\S+).*?sar:(\d+)/(\d+)", r.stderr)
    require(r.stdout.startswith(b"\x89PNG") and row, "No timestamped video frame at the requested time")
    require(int(row[2]) in (0, int(row[3])), "Use a square-pixel render")
    pts = float(row[1])
    require(math.isfinite(pts) and pts >= sec-.001, "Check clip timestamps and offset")
    return Image.open(io.BytesIO(r.stdout)).convert("RGB"), pts


def overlay(base, view, song, info, entry, chart, *, symbols=False):
    require(song >= 0 and str(chart.get("version", "")).startswith("3."), "Check song time and v3 chart")
    jump = map_jump(info, entry, chart)
    clock = Clock(info["_beatsPerMinute"], chart.get("bpmEvents", []))
    tick = round(song*1000)
    times, xyz, _, labels = sight.approach(chart, clock, jump["njs"], ((tick-.5)/1000, (tick+.5)/1000),
                                         1000, 2.7, jump["approachStartM"], identify=True, profile=jump)
    out = base.copy()
    pen = ImageDraw.Draw(out, "RGBA")
    points = []
    for stamp, (x, y, z), label in sorted(zip(times, xyz, labels), key=lambda p: -p[1][2]):
        if stamp != tick or not label.startswith(("colorNotes[", "bombNotes[")):
            continue
        name, i = label.split("[")
        note = chart[name][int(i[:-1])]
        scale = view["focal"]/z
        px, py = base.width/2+x*scale, base.height/2-(y-view["eye"])*scale
        half = .235*scale
        col = COLORS[note.get("c", 2)]
        point = dict(note=str(label), xy=[float(px), float(py)], depth=float(z))
        if symbols and name == "colorNotes":
            from stage_contrast import marker
            point["cutDegrees"] = marker(pen, px, py, half, col, note)
        else:
            pen.rectangle((px-half, py-half, px+half, py+half), fill=col+"b0", outline="#ffffffcc")
        points.append(point)
    return out, dict(jump=jump, noteSeconds=tick/1000, points=points)


def digest(p):
    with p.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def project(path, clip, output, seconds, view, offset, selected=None, *, contrast=False):
    require(not output.exists() and not output.is_symlink() and output.parent.is_dir(),
            "Choose a new output folder under an existing directory")
    require(seconds and all(math.isfinite(t) and t >= 0 for t in seconds) and math.isfinite(offset),
            "Check song times and video-minus-song offset")
    records = []
    with package(path) as (info, load):
        rows = bindings(info)
        names = list(rows) if selected is None else list(selected)
        require(names and len(set(names)) == len(names) and set(names) <= rows.keys(), "Check chart filenames")
        variants = {name: json.loads(load(name)) for name in names}
        def stage(name):
            data = variants[name]
            return ({k: v for k, v in data.items() if k not in KEYS}, data.get("bpmEvents", []),
                    rows[name][1].get("_beatmapColorSchemeIdx"), rows[name][1].get("_environmentNameIdx"))
        require(all(stage(n) == stage(names[0]) for n in names[1:]),
                "Select matching variants with --chart and check each different stage against its own render")
        evidence = dict(camera=view, videoMinusSong=offset, infoSHA256=hashlib.sha256(load("Info.dat")).hexdigest(),
                        charts={n: hashlib.sha256(load(n)).hexdigest() for n in names},
                        clipSHA256=digest(clip), frames=records)
        with TemporaryDirectory(dir=output.parent) as d:
            folder = Path(d)/"review"
            folder.mkdir()
            requests = [(t, names, None) for t in seconds]
            if contrast:
                import stage_contrast
                import stage_span
                palette = [list(bytes.fromhex(rgb[1:])) for rgb in COLORS[:2]]
                frames = stage_span.render(clip, offset, rate=8, parent=d)
                review = stage_contrast.assess(frames, view, info, rows, variants, palette)
                evidence["contrast"] = review
                for name, report in review["charts"].items():
                    by_time = {}
                    for probe in report["inspect"]:
                        by_time.setdefault(probe["second"], []).append(probe)
                    requests.extend((t, [name], checks) for t, checks in by_time.items())
            for i, (requested, targets, checks) in enumerate(requests):
                # Avoid seeking just past a frame when showinfo rounded its PTS up.
                seek = requested+offset
                frame, pts = sample(clip, max(0., seek-.0008) if checks else seek)
                base = restore(frame, view)
                if checks:
                    require(abs(pts-seek) < .008, "Check the timestamp of this suggested frame")
                for j, name in enumerate(targets):
                    image, r = overlay(base, view, pts-offset, info, rows[name][1], variants[name],
                                       symbols=contrast)
                    file = folder/f"{i:03}-{j:02}.png"
                    for check in checks or ():
                        check["file"] = file.name
                    image.save(file)
                    records.append(dict(r, file=file.name, sha256=digest(file), chart=name,
                                        requested=requested, clipSeconds=pts))
            (folder/"projection.json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2,
                                                             allow_nan=False), encoding="utf-8")
            folder.rename(output)
    return evidence


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("map", "clip", "output"):
        p.add_argument(arg, type=Path)
    p.add_argument("--size", type=int, nargs=2, required=True, metavar=("WIDTH", "HEIGHT"))
    p.add_argument("--crop", type=int, nargs=4, metavar=("LEFT", "BOTTOM", "WIDTH", "HEIGHT"))
    p.add_argument("--vfov", type=float, required=True, help="Vertical view angle of the full camera in degrees")
    p.add_argument("--eye", type=float, required=True, help="Camera height in metres")
    p.add_argument("--offset", type=float, required=True, help="Verified clip seconds minus song seconds")
    p.add_argument("--seconds", type=float, nargs="+", required=True, help="Map audio seconds")
    p.add_argument("--chart", action="append", help="Exact chart filename, repeat for a shared stage")
    p.add_argument("--contrast", action="store_true", help="Also check bright, busy and similar-colour note edges")
    a = p.parse_args()
    try:
        report = project(a.map, a.clip, a.output, a.seconds, camera(a.size, a.vfov, a.eye, a.crop), a.offset, a.chart,
                         contrast=a.contrast)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        p.error(str(exc))
    print(len(report["frames"]), "sampled frames in", a.output)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    main()
