"""Compare visible shapes and their changes in aligned note-free stage renders.

Choose one or two continuous, normal-speed forward views with the same framing.
Rows point to passages to replay. A return may be musically essential.
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw
from stage_span import digest, render


def profile(frames):
    """Compress the spatial distribution of edges, ignoring a constant tint."""
    times, fields, stills = [], [], []
    for stamp, img in frames:
        if not np.isfinite(stamp) or stamp < 0 or times and stamp <= times[-1]:
            raise ValueError("Use increasing song times")
        rgb = img.convert("RGB")
        pix = np.asarray(rgb.resize((160, 96), Image.Resampling.BOX), dtype=np.float32)
        y, x = np.gradient(pix, axis=(0, 1))
        edge = np.hypot(x, y).max(axis=-1)
        fields.append(np.sqrt(edge.reshape(12, 8, 20, 8).mean(axis=(1, 3))))
        times.append(stamp)
        stills.append(rgb.copy())
    if not times:
        raise ValueError("Missing stage frames")
    return np.array(times), np.array(fields), stills


def unit(a):
    a = a.reshape(len(a), -1)
    length = np.linalg.norm(a, axis=1)
    good = length > 1e-5
    a = a / np.where(good, length, 1)[:, None]
    return a, good


def passages(data, width):
    t, x = data[:2]
    if len(t) < width:
        return None
    start = np.arange(len(t)-width+1)
    frames, valid = unit(x)
    changes = np.diff(frames, axis=0)
    gaps = np.abs(np.diff(t)-1) > .28
    valid_spans = np.convolve(valid.astype(int), np.ones(width), "valid") == width
    regular = np.convolve(gaps.astype(int), np.ones(width-1), "valid") == 0
    start = start[valid_spans & regular]
    if not len(start):
        return None
    shape, _ = unit(frames[start[:, None]+np.arange(width)])
    motion, moved = unit(changes[start[:, None]+np.arange(width-1)])
    return start, shape, motion, moved


def compare(first, second=None, width=6):
    """Return each strongest direct and reflected prompt. No absolute score cutoff."""
    if type(width) is not int or width < 2:
        raise ValueError("Choose at least two samples")
    own = second is None
    other = first if own else second
    a = passages(first, width)
    if a is None:
        return []
    ix, shapes, changes, moved = a
    results = []
    right = passages(other, width)
    if right is None:
        return []
    iy, shapes2, changes2, moved2 = right
    def flip(points):
        return points.reshape(len(points), -1, 12, 20)[:, :, :, ::-1].reshape(points.shape)
    flipped = flip(shapes2), flip(changes2)
    # Same-song pairs must not overlap. Bound memory for longer recordings.
    picks = [{}, {}]
    for low in range(0, len(ix), 128):
        sl = slice(low, low+128)
        direct = shapes[sl] @ shapes2.T, changes[sl] @ changes2.T
        reverse = shapes[sl] @ flipped[0].T, changes[sl] @ flipped[1].T
        keep = (iy >= ix[sl, None]+width) if own else np.ones_like(direct[0], dtype=bool)
        both = moved[sl, None] & moved2
        for mirror, (shape, change) in enumerate((direct, reverse)):
            best = picks[mirror]
            for n, (reason, score, mask) in enumerate((("shape", shape, keep), ("motion", change, keep & both))):
                # A tie, e.g. a symmetric stage, is not evidence of a flip.
                mask = mask & ((reverse[n] > direct[n]+1e-5) == bool(mirror))
                if not mask.any():
                    continue
                i, j = np.unravel_index(np.argmax(np.where(mask, score, -np.inf)), score.shape)
                if reason in best and score[i, j] <= best[reason][0]:
                    continue
                start, partner = int(ix[low+i]), int(iy[j])
                best[reason] = (score[i, j], dict(reason=reason, reflected=bool(mirror), first=start,
                    second=partner, samples=width, songSeconds=[float(first[0][start]), float(other[0][partner])],
                    shapeCosine=float(np.clip(shape[i, j], -1., 1.)),
                    motionCosine=float(np.clip(change[i, j], -1., 1.)) if both[i, j] else None))
    for best in picks:
        results.extend(row for _, row in best.values())
    return results


def sheet(first, second, choices):
    """Always show the original orientation, including for a reflected match."""
    if not choices:
        raise ValueError("No comparable windows")
    unique = {}
    for prompt in choices:
        key = (prompt["first"], prompt["second"], prompt["reflected"])
        if key in unique:
            unique[key]["reason"] += " + " + prompt["reason"]
        else:
            unique[key] = prompt.copy()
    canvas = Image.new("RGB", (1232, 352*len(unique)+12), "#0c1019")
    pen = ImageDraw.Draw(canvas)
    for row, result in enumerate(unique.values()):
        top = 10+row*352
        heading = result["reason"] + ("   /   compare reflected" if result["reflected"] else "   /   direct")
        pen.text((16, top), heading, fill="#8af3d1")
        for r, (key, data) in enumerate((("first", first), ("second", second if second is not None else first))):
            y = top+21+r*162
            for col, idx in enumerate(np.linspace(0, result["samples"]-1, 5).round().astype(int)+result[key]):
                frame = data[2][idx].copy()
                frame.thumbnail((234, 132), Image.Resampling.LANCZOS)
                x = 12+col*243
                canvas.paste(frame, (x, y))
                pen.text((x, y+134), f"{data[0][idx]:.3f} s", fill="#c4d3ee")
    return canvas


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("clip", type=Path)
    p.add_argument("--offset", required=True, type=float, help="Video seconds minus song seconds")
    p.add_argument("--compare", type=Path, help="Optional second view. Otherwise compare within one song.")
    p.add_argument("--other-offset", type=float)
    p.add_argument("--sheet", type=Path, help="New .jpg preview file")
    args = p.parse_args()
    if bool(args.compare) != (args.other_offset is not None):
        p.error("Use --compare and --other-offset together")
    if args.sheet and (args.sheet.suffix.lower() != ".jpg" or args.sheet.exists() or args.sheet.is_symlink()):
        p.error("Choose a new JPEG path")
    a = profile(render(args.clip, args.offset))
    b = profile(render(args.compare, args.other_offset)) if args.compare else None
    examples = compare(a, b)
    if args.sheet and examples:
        with args.sheet.open("xb") as f:
            sheet(a, b, examples).save(f, format="JPEG", quality=93)
    print(json.dumps(dict(first=digest(args.clip), videoMinusSong=args.offset,
                          second=digest(args.compare) if args.compare else None,
                          otherVideoMinusSong=args.other_offset, revisit=examples,
                          scope="One sample per second. Recheck music, short loops, shifts and both views."), indent=2))
