"""Compose a full-view backdrop and project one object at a cue. Bounds are in degrees."""
import argparse
import json
from math import atan, degrees, isfinite, radians, tan
from pathlib import Path
import sys


def preset():
    path = Path(__file__).resolve().parents[1] / "references" / "stage-preset.json"
    return json.loads(path.read_text(encoding="utf-8"))


def slope(angle):
    if not -90 < angle < 90:
        raise ValueError("The angular extent must stay in front of the observer")
    return tan(radians(angle))


def axis(center, size, travel, zoom, ratio, scale=1, portion=(0, 1)):
    # A ray through each edge defines a flat billboard perpendicular to the forward axis.
    # Move the anchor in degrees, keep its physical size, scale about its midpoint.
    half = size/2
    lo, hi = slope(center-half), slope(center+half)
    # A focal region away from the pivot can reach its extreme at either scale.
    low, high = [(hi-lo)*(u-.5) for u in portion]
    def midpoint(a):
        return (slope(a-half)+slope(a+half))/2
    minimum = (midpoint(center-travel)+min(low,low*zoom))*scale
    maximum = (midpoint(center+travel)+max(high,high*zoom))*scale
    # Peripheral particles approach along Z at fixed X,Y. Include both depth extrema.
    # Report the largest movement of the physical center on the new starting plane.
    shift = max(abs(degrees(atan(midpoint(center+step)*scale) -
                            atan(midpoint(center)*scale))) for step in (-travel, travel))
    return (lo*scale, hi*scale, degrees(atan(min(minimum, minimum/ratio))),
            degrees(atan(max(maximum, maximum/ratio))), minimum, shift)


def conflicts(a, b, pad):
    return not (a[2]+pad < b[0] or b[2]+pad < a[0] or
                a[3]+pad < b[1] or b[3]+pad < a[1])


def front_panels(bounds_m, z_near, z_far, panels, hud_depth):
    """Return possible frontal overlaps. No HUD padding, no blocking of rear art.
    For fixed XY extrusions intersect each panel's projection cone with the actual
    portion of the path at or in front of the panel. Coordinates are eye-relative.
    """
    if hud_depth is None:
        return None
    x0,y0,x1,y1 = bounds_m
    hits = []
    for i, panel in enumerate(panels):
        lo, hi = z_near, min(z_far, hud_depth)
        left, bottom, right, top = map(slope, panel)
        # At one common depth, all four separating half-spaces must hold.
        for m, n in ((left,x1),(-right,-x0),(bottom,y1),(-top,-y0)):
            if m > 0:
                hi = min(hi,n/m)
            elif m < 0:
                lo = max(lo,n/m)
            elif n < 0:
                lo, hi = 1, 0
                break
        if lo <= hi:
            hits.append(i)
    return hits


def box(items):
    if not (-90 < items[0] < items[2] < 90 and -90 < items[1] < items[3] < 90):
        raise ValueError("Expected left bottom right top within (-90,90) degrees")
    return items


def rounded(values):
    return [round(x, 4) for x in values]


def landscape_band(bounds, depth, drift, seconds, *, eye=1.5):
    """Minimum plane covering an angular band throughout a linear horizontal pan.

    drift is signed total world displacement in metres, independent of scale.
    Keep terrain, skyline and near detail on separate planes. This gives scenery
    coverage only. Test individual visible edges against incoming cues separately.
    """
    if len(bounds) != 4 or not all(isfinite(v) for v in (*bounds, depth, drift, seconds, eye)):
        raise ValueError("Use four finite angles and finite distances, time and eye height")
    if min(depth, seconds, eye) <= 0:
        raise ValueError("Use positive depth, duration and eye height")
    left, bottom, right, top = (depth*slope(v) for v in box(bounds))
    # The trailing edge must still cover the requested band at the end of the pan.
    width = right-left + abs(drift)
    x, y = (left+right-drift)/2, eye+(bottom+top)/2
    return dict(size_m=[width, top-bottom],
                path_m=[[x,y,depth], [x+drift,y,depth]], seconds=seconds,
                speed_at_center_deg_s=degrees(abs(drift)/(seconds*depth)),
                extends_below_floor=eye+bottom < 0)


def core_axis(lo, hi, portions):
    """Resting bounds of a detail on the flat artwork, before travel and zoom."""
    # Interpolate on the physical plane. A fraction of its height need not span
    # the same fraction of the vertical angle, especially high above the lane.
    low, high = (degrees(atan(lo + (hi-lo)*u)) for u in portions)
    return (low+high)/2, high-low


def hud_region(extent, panels):
    """Horizontal framing only. The HUD is not the edge of the visible field."""
    left = [p for p in panels if p[2] <= 0]
    right = [p for p in panels if p[0] >= 0]
    if not left or not right:
        return "unknown"
    l, _, r, _ = extent
    if l >= max(p[2] for p in left) and r <= min(p[0] for p in right):
        return "inside"
    if r < min(p[0] for p in left) or l > max(p[2] for p in right):
        return "outside"
    return "side"


def backdrop(views, masks, notes, focus, pad):
    """A composition guide, not a physical rectangle that would block the stage."""
    frames = list(views.values())
    bounds = ([min(f[0] for f in frames), min(f[1] for f in frames),
               max(f[2] for f in frames), max(f[3] for f in frames)] if frames else None)
    soften = dict(masks)
    soften.update({f"notes[{i}]": rect for i,rect in enumerate(notes)})
    if focus is not None:
        soften["focus"] = focus
    return dict(coverage="whole_frame", bounds_deg=bounds, frames_deg=views,
                ease_contrast_deg=soften, padding_deg=pad)


def relative_anchor(a, b, side, lane, reference, alignment):
    """Use the stable lane projection for the phrase, not each incoming note."""
    if alignment == "edge":
        edge = 0 if side < 0 else 2
        a += lane[edge]-reference[edge]
    else:
        a += (lane[0]+lane[2]-reference[0]-reference[2])/2
    return a, b+lane[3]-reference[3]


def layout(args, data):
    cfg = data["zones"][args.zone]
    eye = data["eye_m"] if args.eye is None else args.eye
    depth = cfg["depth_m"] if args.depth is None else args.depth
    ratio = cfg.get("near_ratio", 1)
    end = getattr(args, "end_depth", None)
    if end is not None:
        if args.zone != "tunnel" or not 0 < end < depth:
            raise ValueError("Use 0 < end-depth < depth with tunnel only")
        ratio = end/depth
    if args.zone == "tunnel" and (any(args.travel or ()) or args.zoom not in (None, 1)):
        raise ValueError("Tunnel paths keep X, Y and physical size fixed")
    pad = data["clearance_deg"] if args.pad is None else args.pad
    purpose = getattr(args, "purpose", None) or cfg.get("purpose", "detail")
    source = getattr(args, "from_depth", None)
    spawn = getattr(args, "spawn_depth", None)
    hud_depth = getattr(args, "hud_depth", None)
    if hud_depth is None and not args.hud:
        hud_depth = data["fallback_hud_depth_m"]
    if min(v for v in (source, spawn, hud_depth, depth) if v is not None) <= 0:
        raise ValueError("Depths must be positive")
    # --depth alone preserves the angular composition. A source plane keeps X, Y and size fixed.
    scale = source/depth if source is not None else 1
    nearest = depth*ratio
    behind = spawn is not None and nearest > spawn
    if args.left and not cfg.get("mirror"):
        raise ValueError("--left requires a mirrorable zone such as focus or side")
    lane = getattr(args, "lane", None)
    if lane is not None:
        lane = box(lane)
        if not cfg.get("relative_to") or args.anchor:
            raise ValueError("Use --lane with subject, headline, response or lateral, without --anchor")
    core = getattr(args, "core", None) or cfg.get("core")
    if core and not (0 <= core[0] < core[2] <= 1 and 0 <= core[1] < core[3] <= 1):
        raise ValueError("Use fractions 0..1 for the focal rectangle")
    if core and purpose != "detail":
        raise ValueError("Use a readable focal region with --purpose detail")
    if args.quiet and args.notes:
        raise ValueError("--quiet removes the note mask, so omit --notes")
    notes = [box(mask) for mask in args.notes or []]
    depths = getattr(args, "note_depths", None)
    if depths is None:
        depths = [spawn] * len(notes)
    if len(depths) != len(notes) or any(v is not None and (not isfinite(v) or v <= 0) for v in depths):
        raise ValueError("Supply one positive far-face depth per note rectangle")
    panels = [box(mask) for mask in args.hud or data["fallback_hud_deg"]]
    # HUD panels describe framing. Only explicitly reserved areas block placement.
    masks = [(f"block[{i}]", box(mask)) for i, mask in enumerate(args.block or [])]
    views = {name:box(rect) for name,rect in (
        ("view", args.view), ("flat_view", getattr(args, "flat_view", None))) if rect}
    choices = [args.anchor] if args.anchor else cfg["anchors"]
    candidates = []
    for index, (a,b) in enumerate(choices):
        # A second anchor may raise the same artwork or use a compact side rendition.
        spec = {**cfg, **cfg.get("fallback", {})} if index else cfg
        size = args.size or spec["size"]
        travel = args.travel or spec["travel"]
        zoom = spec["zoom"] if args.zoom is None else args.zoom
        if min(eye, depth, *size) <= 0 or zoom < 1 or min(pad, *travel) < 0:
            raise ValueError("Use positive height, depth and size, zoom >= 1, nonnegative travel and padding")
        if args.left:
            a = -a
        if lane is not None:
            a,b = relative_anchor(a,b,-1 if args.left else 1,lane,data["fallback_notes_deg"],cfg["relative_to"])
        x0,x1,l,r,_,tx = axis(a, size[0], travel[0], zoom, ratio, scale)
        y0,y1,bt,tp,ymin,ty = axis(b, size[1], travel[1], zoom, ratio, scale)
        extent = [l,bt,r,tp]
        focus = extent
        core_anchor = core_size = None
        risks, review = [], []
        if core:
            # Fractions are relative to the object as seen by the viewer, after left/right placement.
            cx,cw = core_axis(x0,x1,core[0::2])
            cy,ch = core_axis(y0,y1,core[1::2])
            core_anchor = rounded([cx,cy])
            core_size = rounded([cw,ch])
            _,_,cl,cr,_,_ = axis(a, size[0], travel[0], zoom, ratio, scale, core[0::2])
            _,_,cb,ct,_,_ = axis(b, size[1], travel[1], zoom, ratio, scale, core[1::2])
            focus = [cl,cb,cr,ct]
            if not getattr(args, "core", None):
                review.append("verify_core_on_art")
        # Screen-space overlap does not imply occlusion or a particular draw order.
        hud_overlaps = [i for i, panel in enumerate(panels) if conflicts(extent, panel, 0)]
        if not any(travel) and zoom == 1:
            hud_front = front_panels([depth*v for v in (x0,y0,x1,y1)], nearest, depth, panels, hud_depth)
        else:
            # A guide without a concrete path can only provide a conservative screen bound.
            hud_front = None if hud_depth is None else (list(hud_overlaps) if nearest <= hud_depth else [])
        if hud_front:
            review.append("check_hud_front")
        elif hud_overlaps and hud_front is None:
            review.append("check_hud_depth")
        risks.extend(name for name, other in masks if conflicts(extent, other, pad))
        if not args.quiet and not notes and conflicts(extent, data["fallback_notes_deg"], pad):
            review.append("check_note_timing")
        contact = []
        for i, (note, far_face) in enumerate(zip(notes, depths)):
            if not conflicts(extent, note, pad):
                continue
            # An angular margin is not an obstruction. Unknown depth requires
            # another look, not an automatic shift to a different anchor.
            tag = f"notes[{i}]"
            if not conflicts(extent, note, 0):
                relation = "margin"
            elif far_face is None:
                relation = "unknown"
                review.append("check_depth_" + tag)
            elif nearest > far_face:
                relation = "behind"
                if purpose == "detail" and conflicts(focus, note, 0):
                    review.append("check_detail_duration_" + tag)
                else:
                    review.append("contrast_with_" + tag)
                if travel[0] or zoom > 1 or ratio != 1:
                    review.append("check_moving_edge_with_" + tag)
            else:
                relation = "possible_obstruction"
                risks.append(tag)
            contact.append(dict(note=i, relation=relation, far_face_m=far_face))
        region = hud_region(focus, panels)
        if region == "unknown":
            review.append("check_hud_framing")
        if region == "outside":
            close = hud_depth is not None and nearest <= hud_depth
            if close and purpose == "detail":
                risks.append("near_outside_hud")
            elif close or not cfg.get("peripheral"):
                review.append("near_outside_hud" if close else "peripheral")
        for name,view in views.items():
            if l < view[0]+pad or bt < view[1]+pad or r > view[2]-pad or tp > view[3]-pad:
                # An accent may depart through the crop, but a readable detail must stay visible.
                if (focus[0] >= view[0]+pad and focus[1] >= view[1]+pad
                        and focus[2] <= view[2]-pad and focus[3] <= view[3]-pad):
                    review.append("check_silhouette_"+name)
                elif purpose == "ambient" and conflicts(extent,view,0):
                    review.append("check_peak_"+name)
                else:
                    risks.append(name)
        if eye+depth*ymin <= 0:
            risks.append("floor")
        left, bottom, right, top = (degrees(atan(v)) for v in (x0,y0,x1,y1))
        candidates.append(dict(anchor_deg=rounded([(left+right)/2,(bottom+top)/2]),
            size_deg=rounded([right-left,top-bottom]),
            travel_deg=rounded([tx,ty]) if source is not None else travel, zoom=zoom,
            hud_region=region, hud_overlaps=hud_overlaps, hud_front_overlaps=hud_front,
            behind_hud_plane=nearest > hud_depth if hud_depth is not None else None,
            review=review, note_contacts=contact, swept_deg=rounded(extent),
            core_anchor_deg=core_anchor, core_size_deg=core_size,
            core_swept_deg=rounded(focus) if core else None,
            plane_center_m=rounded([depth*(x0+x1)/2, eye+depth*(y0+y1)/2, depth]),
            size_m=rounded([depth*(x1-x0), depth*(y1-y0)]),
            end_depth_m=round(depth*ratio,4), conflicts=risks))
    selected = next((i for i,c in enumerate(candidates) if not c["conflicts"]), None)
    focus_guide = None
    if purpose == "detail" and selected is not None:
        chosen = candidates[selected]
        focus_guide = chosen["core_swept_deg"] or chosen["swept_deg"]
    return dict(zone=args.zone, state="adjust" if selected is None else "candidate",
                backdrop=backdrop(views, masks, notes, focus_guide, pad),
                selected=selected, eye_m=eye, padding_deg=pad,
                using_defaults=[k for k,v in (("eye", args.eye is None), ("hud", not args.hud),
                                ("notes", not args.quiet and not args.notes)) if v],
                purpose=purpose, hud_depth_m=hud_depth, from_depth_m=source,
                behind_note_spawn=behind if spawn is not None else None,
                view_supplied="view" in views, flat_view_supplied="flat_view" in views,
                candidates=candidates)


def finite(value):
    num = float(value)
    if not isfinite(num):
        raise argparse.ArgumentTypeError("Expected a finite number")
    return num


def main():
    data = preset()
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("zone", choices=list(data["zones"]))
    p.add_argument("--left", action="store_true", help="Place a mirrorable zone, including side_caption, on the left")
    p.add_argument("--lane", nargs=4, type=finite, metavar=("L","B","R","T"),
                   help="Stable projected lane bounds in degrees for subject, headline, response or lateral")
    p.add_argument("--core", nargs=4, type=finite, metavar=("L","B","R","T"),
                   help="Readable part of the object, in fractions of its width and height from bottom left")
    p.add_argument("--quiet", action="store_true", help="Confirm no visible notes in this time slice")
    p.add_argument("--purpose", choices=("detail","ambient"), help="Readable detail or atmosphere")
    p.add_argument("--from-depth", type=finite, help="Original plane in metres. Keep world X, Y and physical size")
    p.add_argument("--hud-depth", type=finite, help="Measured side HUD depth in metres")
    p.add_argument("--spawn-depth", type=finite, help="Farthest visible note depth for this time slice, in metres")
    p.add_argument("--note-depth", dest="note_depths", type=finite, action="append",
                   help="Far face in metres, one per --notes rectangle in order. Overrides the common depth.")
    p.add_argument("--flat-view", nargs=4, type=finite, metavar=("L","B","R","T"),
                   help="Visible 2D crop from the same viewpoint, in degrees")
    p.add_argument("--eye", type=finite, help="Eye height in metres")
    p.add_argument("--depth", type=finite, help="Forward distance to plane in metres")
    p.add_argument("--end-depth", type=finite, help="Closest front face of a tunnel cue, in metres")
    p.add_argument("--pad", type=finite, help="Extra angular clearance in degrees")
    p.add_argument("--zoom", type=finite, help="Maximum scale factor about the center")
    for name in ("anchor", "size", "travel"):
        p.add_argument("--"+name, type=finite, nargs=2, metavar=("X","Y"), help="Override in degrees")
    for name, help_text in (
            ("hud", "HUD panels for framing only. Replaces default panels and allows overlap."),
            ("notes", "Visible notes for this time slice. Replaces the default note guide."),
            ("block", "Reserve an area that effects must avoid.")):
        p.add_argument("--"+name, nargs=4, type=finite, action="append", metavar=("L","B","R","T"),
                       help=help_text + " Repeat for each angular rectangle.")
    p.add_argument("--view", nargs=4, type=finite, metavar=("L","B","R","T"),
                   help="Common visible field in degrees, left bottom right top")
    try:
        result=layout(p.parse_args(), data)
    except ValueError as exc:
        p.error(str(exc))
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__=="__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    main()
