"""Compare two local previews or captures at the same moments of the actual song.

Either side may also be a picture folder of stage_backdrop.py --look or --lines. Its seconds are used unless --seconds names some.
pairs-*.jpg shows both sides of four moments at once, index.html has them all in full size.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

if __package__:
    from . import stage_sync as sync
else:
    import stage_sync as sync


def offset_at(report, t):
    # Only explicit offsets lack a measured interval. A single verified run
    # may still have an unverified introduction or tail.
    if report["state"] == "single" and "intervals" not in report:
        offset = report["videoMinusAudio"]
    else:
        hits = [p for p in report["intervals"] if p["audio"][0] <= t < p["audio"][1]]
        if len(hits) != 1:
            raise ValueError(f"Unconfirmed or edited passage at {t}s. Check the local alignment.")
        offset = hits[0]["videoMinusAudio"]
    if not math.isfinite(offset) or not 0 <= t < report["audioSeconds"] or not 0 <= t+offset < report["videoSeconds"]:
        raise ValueError(f"Time outside recording or clip at {t}s")
    return t+offset


def still(video, t):
    exe = sync.binary("ffmpeg") or "ffmpeg"
    cmd = [exe, "-nostdin", "-v", "error", "-protocol_whitelist", "file,pipe",
           "-ss", f"{t:.6f}", "-i", str(video), "-frames:v", "1", "-an",
           "-c:v", "png", "-f", "image2pipe", "pipe:1"]
    frame = subprocess.check_output(cmd, timeout=60)
    if not frame.startswith(b"\x89PNG"):
        raise ValueError(f"No video frame near {t:.3f}s")
    return frame


def pictures(folder):
    """The drawn moments of stage_backdrop.py by song second."""
    try:
        rows = json.loads((folder/"pictures.json").read_text("utf-8"))["moments"]
        return {float(r["second"]): folder/Path(r["file"]).name for r in rows}
    except (OSError, KeyError, TypeError, ValueError):
        raise ValueError(f"{folder.name} is no picture folder of stage_backdrop.py --look or --lines") from None


def drawn_at(drawn, t):
    near = min(drawn, key=lambda s: abs(s-t), default=math.inf)
    if abs(near-t) > .05:
        raise ValueError(f"No picture at {t}s. Draw it with stage_backdrop.py --look {t:g}")
    return near


def sheets(dest, seconds, frames):
    """Four moments to a sheet, both sides next to each other, so one look shows how close they are."""
    from PIL import Image, ImageDraw, ImageFont, ImageOps
    w, h, bar, font, names = 640, 360, 24, ImageFont.load_default(16), []
    for s in range(0, len(seconds), 4):
        block = range(s, min(s+4, len(seconds)))
        page = Image.new("RGB", (2*w+8, len(block)*(h+bar)), "#101318")
        pen = ImageDraw.Draw(page)
        for y, j in enumerate(block):
            for i, f in enumerate(frames[j::len(seconds)]):
                with Image.open(dest/f["name"]) as shot:
                    fit = ImageOps.contain(shot.convert("RGB"), (w, h))
                x = i*(w+8)
                page.paste(fit, (x+(w-fit.width)//2, y*(h+bar)+bar+(h-fit.height)//2))
                pen.text((x+6, y*(h+bar)+3), f"{'AB'[i]}   song {seconds[j]:.2f} s", "#90dacf", font=font)
        names.append(f"pairs-{s//4+1}.jpg")
        page.save(dest/names[-1], quality=90)
    return names


def compare(audio, videos, seconds, output, offsets):
    if output.exists() or output.is_symlink() or not output.parent.is_dir():
        raise ValueError("Choose a new comparison folder under an existing directory")
    drawn = [pictures(p) if p.is_dir() else None for p in videos]
    asked = bool(seconds)
    if not asked:
        seconds = sorted(next((d for d in drawn if d), ()))
    if not seconds:
        raise ValueError("Name the song seconds to compare with --seconds")
    if any(not math.isfinite(t) or t < 0 for t in seconds):
        raise ValueError("Use non-negative song seconds")
    clock = sync.fingerprint(audio)
    report = dict(inputs=[], frames=[])
    for path in (audio, *videos):
        with (path/"pictures.json" if path.is_dir() else path).open("rb") as f:
            report["inputs"].append(dict(name=path.name, sha256=hashlib.file_digest(f, "sha256").hexdigest()))
    links = []
    for i, clip in enumerate(videos):
        if drawn[i] is not None:
            if offsets[i] is not None:
                raise ValueError("Drawn pictures carry song seconds already, leave out their offset")
            links.append(None)
            continue
        if offsets[i] is not None:
            if not math.isfinite(offsets[i]):
                raise ValueError("Use a verified finite video-minus-audio offset")
            link = dict(state="single", videoMinusAudio=offsets[i], videoSeconds=float("inf"),
                        audioSeconds=clock.shape[1]/100)
            report["inputs"][i+1].update(explicitOffset=offsets[i])
        else:
            link = sync.match(clock, sync.fingerprint(clip))
            report["inputs"][i+1].update(alignment=link["state"])
        links.append(link)
    rows, skipped = [], []
    for t in seconds:
        try:
            rows.append((t, [offset_at(link, t) if link else drawn_at(own, t) for link, own in zip(links, drawn)]))
        except ValueError as exc:
            if asked:  # Seconds taken from a folder may lie in a passage the video lacks. Asked ones have to be there.
                raise
            skipped.append(dict(song=t, reason=str(exc)))
    if not rows:
        raise ValueError(skipped[0]["reason"])
    if skipped:
        report["skipped"] = skipped
    seconds = [t for t, _ in rows]
    for i in range(len(videos)):
        for j, (t, at) in enumerate(rows):
            kind = drawn[i][at[i]].suffix if drawn[i] else ".png"
            report["frames"].append(dict(song=t, clip=i, video=at[i], name=f"{j:03d}-{'AB'[i]}{kind}"))
    with TemporaryDirectory(dir=output.parent) as scratch:
        dest = Path(scratch)/"comparison"
        dest.mkdir()
        def fetch(shot):
            own = drawn[shot["clip"]]
            raw = own[shot["video"]].read_bytes() if own else still(videos[shot["clip"]], shot["video"])
            (dest/shot["name"]).write_bytes(raw)
            return hashlib.sha256(raw).hexdigest()

        with ThreadPoolExecutor(4) as pool:
            for shot, code in zip(report["frames"], pool.map(fetch, report["frames"])):
                shot["sha256"] = code
        report["sheets"] = sheets(dest, seconds, report["frames"])
        html = ('<!doctype html><meta charset="utf-8"><title>Stage comparison</title>'
                '<style>body{font:16px system-ui;background:#101318;color:#ebf4fc;margin:2vw}'
                'article{display:grid;grid-template-columns:1fr 1fr;gap:1vw}img{width:100%;height:auto}'
                'figure{margin:0}h2{font-variant-numeric:tabular-nums}figcaption{color:#90dacf}</style>'
                '<h1>Stage comparison</h1><p>Song time · A and B show requested video times.</p>')
        for i, t in enumerate(seconds):
            html += f"<h2>{t:.3f} s</h2><article>"
            for f in report["frames"][i::len(seconds)]:
                html += (f'<figure><img src="{f["name"]}" alt="{"AB"[f["clip"]]} at {t:.3f}s">'
                         f'<figcaption>{"AB"[f["clip"]]} · {f["video"]:.3f} s</figcaption></figure>')
            html += "</article>"
        (dest/"index.html").write_text(html, encoding="utf-8")
        (dest/"times.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        if output.exists() or output.is_symlink():
            raise ValueError("Comparison destination changed")
        # Create the result in its final parent so the private scratch ACL does not follow it.
        output.mkdir()
        for p in sorted(dest.iterdir(), key=lambda f: f.name == "index.html"):
            with p.open("rb") as src, (output/p.name).open("xb") as end:
                shutil.copyfileobj(src, end)
    return report


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for field in ("audio", "a", "b", "output"):
        ap.add_argument(field)
    ap.add_argument("--seconds", nargs="+", type=float, help="Song seconds, needed when neither side is a picture folder")
    for letter in "ab":
        ap.add_argument("--offset-"+letter, type=float, help="Verified clip seconds minus song seconds")
    opts = ap.parse_args()
    try:
        clips = [Path(p).resolve() if Path(p).is_dir() and not p.startswith(("\\\\", "//")) else sync.local(p) for p in (opts.a, opts.b)]
        report = compare(sync.local(opts.audio), clips, opts.seconds, Path(opts.output), (opts.offset_a, opts.offset_b))
        print(Path(opts.output)/"index.html")
        print("Both sides at once:", *report["sheets"])
        for gap in report.get("skipped", ()):
            print("Left out:", gap["reason"])
    except (OSError, ValueError, ImportError, subprocess.SubprocessError) as exc:
        ap.error(str(exc))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    main()
