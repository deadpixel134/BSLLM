"""Compare two local previews or captures at the same moments of the actual song."""
import argparse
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


def compare(audio, videos, seconds, output, offsets):
    if output.exists() or output.is_symlink() or not output.parent.is_dir():
        raise ValueError("Choose a new comparison folder under an existing directory")
    if not seconds or any(not math.isfinite(t) or t < 0 for t in seconds):
        raise ValueError("Use non-negative song seconds")
    clock = sync.fingerprint(audio)
    report = dict(inputs=[], frames=[])
    for path in (audio, *videos):
        with path.open("rb") as f:
            report["inputs"].append(dict(name=path.name, sha256=hashlib.file_digest(f, "sha256").hexdigest()))
    for i, clip in enumerate(videos):
        if offsets[i] is not None:
            if not math.isfinite(offsets[i]):
                raise ValueError("Use a verified finite video-minus-audio offset")
            link = dict(state="single", videoMinusAudio=offsets[i], videoSeconds=float("inf"),
                        audioSeconds=clock.shape[1]/100)
            report["inputs"][i+1].update(explicitOffset=offsets[i])
        else:
            link = sync.match(clock, sync.fingerprint(clip))
            report["inputs"][i+1].update(alignment=link["state"])
        for j, t in enumerate(seconds):
            report["frames"].append(dict(song=t, clip=i, video=offset_at(link, t), name=f"{j:03d}-{'AB'[i]}.png"))
    with TemporaryDirectory(dir=output.parent) as scratch:
        dest = Path(scratch)/"comparison"
        dest.mkdir()
        for shot in report["frames"]:
            raw = still(videos[shot["clip"]], shot["video"])
            (dest/shot["name"]).write_bytes(raw)
            shot["sha256"] = hashlib.sha256(raw).hexdigest()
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
    ap = argparse.ArgumentParser(description=__doc__)
    for field in ("audio", "a", "b", "output"):
        ap.add_argument(field)
    ap.add_argument("--seconds", nargs="+", type=float, required=True)
    for letter in "ab":
        ap.add_argument("--offset-"+letter, type=float, help="Verified clip seconds minus song seconds")
    opts = ap.parse_args()
    try:
        clips = (sync.local(opts.a), sync.local(opts.b))
        compare(sync.local(opts.audio), clips, opts.seconds, Path(opts.output), (opts.offset_a, opts.offset_b))
        print(Path(opts.output)/"index.html")
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        ap.error(str(exc))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    main()
