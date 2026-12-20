"""Small, dependency-free framing tools. Coordinates are metres with +Z forward."""
from math import atan2, degrees, dist, hypot, isfinite, radians, tan


def _vec(values, n):
    values = tuple(values)
    if len(values) != n or not all(isfinite(v) for v in values):
        raise ValueError(f"Expected {n} finite coordinates")
    return values


def direction(point, eye=(0, 1.5, 0)):
    """Projected slopes, not degrees. Compare slopes at the SAME camera pose."""
    x, y, z = (v - e for v, e in zip(_vec(point, 3), _vec(eye, 3)))
    if z <= 0:
        raise ValueError("Point is behind the eye")
    return x/z, y/z


def aim(slopes, depth, eye=(0, 1.5, 0)):
    u, v = _vec(slopes, 2)
    x, y, z = _vec(eye, 3)
    if not isfinite(depth) or depth <= z:
        raise ValueError("Use forward world depth beyond the eye")
    return [x+u*(depth-z), y+v*(depth-z), depth]


def screen_fit(source, target, origin, reference, depth, eye=(0, 1.5, 0)):
    """Measure two boxes in ONE unwarped camera frame. Use the original
    object's known world centre to infer a camera slope, never depth from pixels.
    origin is the forward vanishing point, not necessarily the image centre.
    Assumes square pixels and a rectified, front-facing image.
    """
    def box(b):
        l, t, r, bottom = _vec(b, 4)
        if l >= r or t >= bottom:
            raise ValueError("Supply left, top, right, bottom in pixels")
        return (l+r)/2, (t+bottom)/2, r-l, bottom-t
    x, y = _vec(origin, 2)
    a, _, w, h = box(source)
    b, c, width, height = box(target)
    u, _ = direction(reference, eye)
    if not u or (a-x)/u <= 0:
        raise ValueError("Use a known off-axis reference on the correct side")
    focal = (a-x)/u
    centre = aim(((b-x)/focal, (y-c)/focal), depth, eye)
    factor = min(width/w, height/h) * (depth-eye[2])/(reference[2]-eye[2])
    return dict(center_m=centre, scale=factor, focal_px=focal, shift_ratio=(b-x)/(a-x))


def transform(point, source, target, scale):
    """Rigid-group translation with uniform scale. Apply to root positions
    and multiply root scales once. Preserve all subordinate local coordinates.
    """
    if not isfinite(scale) or scale <= 0:
        raise ValueError("Use a positive scale")
    return [b+scale*(p-a) for p, a, b in zip(_vec(point,3), _vec(source,3), _vec(target,3))]


def beam(start, end, width):
    """An oriented Unity cube along local +X, exactly spanning two world points.
    Unity applies Euler rotations Z, X, Y. Both endpoints must be in front.
    """
    a, b = _vec(start, 3), _vec(end, 3)
    length = dist(a, b)
    if not isfinite(width) or min(width, length, a[2], b[2]) <= 0:
        raise ValueError("Use a visible beam with nonzero length and width")
    dx, dy, dz = (j-i for i, j in zip(a,b))
    return dict(position=[(i+j)*.5 for i,j in zip(a,b)],
                rotation=[0, degrees(atan2(-dz,dx)), degrees(atan2(dy,hypot(dx,dz)))],
                scale=[length, width, width])


def ray_points(root, tip, side, eye=1.5):
    """(horizontal degrees, vertical degrees, world z) at each endpoint.
    Unlike a travelling streak, the far end and the near end coexist.
    """
    def point(values):
        x, y, z = _vec(values, 3)
        if not 0 <= x < 89 or not -89 < y < 89 or side not in ("left", "right"):
            raise ValueError("Use unsigned horizontal magnitude and a side")
        sign = 1 if side == "right" else -1
        return aim((sign*tan(radians(x)), tan(radians(y))), z, (0, eye, 0))
    a, b = point(root), point(tip)
    if a[2] <= b[2] or root[0] >= tip[0]:
        raise ValueError("The inner root must be deeper than the outer tip")
    return a, b


def crosses(start, end, width, rect, face=None, eye=(0, 1.5, 0)):
    """Clip a finite beam to an angular rectangle and an optional depth.
    One common section must satisfy all inequalities. Use a conservative
    bounding radius for its square cross-section. A hit is a candidate.
    """
    l, b, r, t = _vec(rect, 4)
    if not -90 < l < r < 90 or not -90 < b < t < 90:
        raise ValueError("Use an ordered angular rectangle")
    a, z = _vec(start, 3), _vec(end, 3)
    ex, ey, ez = _vec(eye, 3)
    if not isfinite(width) or width <= 0 or min(a[2], z[2]) <= ez:
        raise ValueError("Use finite front geometry")
    radius = width / (2**.5)
    def distances(pt):
        x, y, d = pt[0]-ex, pt[1]-ey, pt[2]-ez
        for n, angle, sign in ((x,l,1),(x,r,-1),(y,b,1),(y,t,-1)):
            s = tan(radians(angle))
            yield (n-d*s)*sign + radius*hypot(1,s)
        if face is not None:
            if not isfinite(face) or face <= 0:
                raise ValueError("Invalid eye-relative face depth")
            yield face - d + radius
    low, high = 0., 1.
    for left, right in zip(distances(a), distances(z)):
        if max(left, right) < 0:
            return False
        if left < 0:
            low = max(low, left/(left-right))
        elif right < 0:
            high = min(high, left/(left-right))
    return low <= high


def focus_sample(point, panel, *, eye=(0,1.5,0), environment_z=None, note_z=None,
                 hud_z=None, overlay=False):
    """One sampled point of a feature, with depths in metres along eye +Z
    at THIS pixel. Supply +inf for measured background with no occluder,
    None if unknown. Panel is a landmark, not an exclusion zone.
    """
    x, y = direction(point, eye)
    px, _ = direction(panel, eye)
    if not px:
        raise ValueError("Panel landmark must be off axis")
    z = point[2] - eye[2]
    for value in (environment_z, note_z, hud_z):
        if value is not None and not (value > 0):
            raise ValueError("Invalid sampled depth")
    flags = []
    if environment_z is None:
        flags.append("environment_unverified")
    elif environment_z <= z:
        flags.append("environment_in_front")
    for kind, face in (("note",note_z), ("hud",hud_z)):
        if face is not None and isfinite(face):
            flags.append(kind + ("_overlay" if overlay else "_behind" if z > face else "_front_or_crossing"))
    return dict(panel_fraction=x/px, angles_deg=[degrees(atan2(u,1)) for u in (x,y)], depth_m=z, flags=flags)
