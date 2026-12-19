"""Small camera maths, projection and framing-span helpers for bounce/camera/shots.py."""
import math

if __package__:
    from .shots_presets import ASPECT, F, P
else:
    from shots_presets import ASPECT, F, P


# ====================================================================================== small maths

def _u(az, el):
    """Unit vector from target to camera for orbit angles (deg), matching anim.Camera.sample."""
    a, e = math.radians(az), math.radians(el)
    return (-math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e))


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _norm(a):
    n = math.sqrt(_dot(a, a)) or 1e-9
    return (a[0] / n, a[1] / n, a[2] / n)


def _basis(pos, target, roll=0.0):
    """Camera basis like Blender's to_track_quat('-Z', 'Y') + roll: forward, right, up."""
    f = _norm(_sub(target, pos))
    r = _cross(f, (0, 0, 1))
    if _dot(r, r) < 1e-9:
        r = (1, 0, 0)
    r = _norm(r)
    up = _cross(r, f)
    if roll:
        c, s = math.cos(math.radians(roll)), math.sin(math.radians(roll))
        r, up = (tuple(c * r[i] + s * up[i] for i in range(3)), tuple(-s * r[i] + c * up[i] for i in range(3)))
    return f, r, up


def project(c, p):
    """Camera sample dict (pos, target, roll, fov, sx, sy) + world point -> (u, v, depth): u 0..1 left->right,
    v 0..1 TOP->bottom of the frame (portrait). depth <= 0 = behind the camera."""
    f, r, up = _basis(c["pos"], c["target"], c["roll"])
    d = _sub(p, c["pos"])
    z = _dot(d, f)
    if z <= 1e-6:
        return (0.5, 0.5, z)
    k = 1.0 / (2 * math.tan(math.radians(c["fov"]) / 2) * z)
    xh = _dot(d, r) * k - c["sx"]          # frame heights from the centre (lens shift moves content back)
    yh = _dot(d, up) * k - c["sy"]
    return (0.5 + xh / ASPECT, 0.5 - yh, z)


def _profile(vel):
    """Per-frame velocity table -> cumulative progress function of frames (piecewise-linear, = 1 at the end)."""
    tot = float(sum(vel))
    cum = [0.0]
    for v in vel:
        cum.append(cum[-1] + v / tot)

    def f(n):
        if n <= 0:
            return 0.0
        if n >= len(vel):
            return 1.0
        i = int(n)
        return cum[i] + (cum[i + 1] - cum[i]) * (n - i)
    return f


def _ls(amount):
    """Signed image scale change (0.25 = +25 %, -0.15 = -15 %) -> log scale."""
    return math.log(1 + amount)


def _fr(t, t0):
    return (t - t0) / F


def _check_amount(name, v, lo=-0.9, hi=3.0):
    if v is not None and not (lo < v < hi):
        raise ValueError("%s=%r: amounts are fractions (0.25 = +25 %%), expected %g..%g" % (name, v, lo, hi))


def _check_drift(name, v):
    if v is None or v == 0:
        return
    if abs(v) > 3.0 or abs(v) < 0.02:
        raise ValueError("%s=%r: drifts are PERCENT per frame (0.35 = 0.35 %%/fr), expected 0.02..3" % (name, v))


# ====================================================================================== framing helpers

def _top_y(frac, size):
    T = P["top_y"]
    if isinstance(size, str) and size in T:
        return T[size]
    if frac <= 0.6:
        return T["medium"]
    if frac <= 1.0:
        return T["medium"] + (T["close"] - T["medium"]) * (frac - 0.6) / 0.4
    return T["xclose"]


def _extent(pts, az, el):
    """Projected spans (studs) of world points on a camera's up and right axes (orthographic approx)."""
    f = tuple(-x for x in _u(az, el))
    _, r, up = _basis((0, 0, 0), f)
    us = [_dot(p, up) for p in pts]
    rs = [_dot(p, r) for p in pts]
    return max(us) - min(us), max(rs) - min(rs), (max(us) + min(us)) / 2, (max(rs) + min(rs)) / 2


def _backing_az(S, centre, caz, fov):
    """Az within +-backing_az of caz that puts the nearest box prop 5-25 studs BEHIND the subject in view."""
    lo, hi = P["backing_range"]
    hf = math.atan(math.tan(math.radians(fov) / 2) * ASPECT)
    best = None
    for k in range(-int(P["backing_az"]), int(P["backing_az"]) + 1, 5):
        a = caz + k
        d = tuple(-x for x in _u(a, 0))             # view direction (camera -> subject), horizontal
        for p in S.props:
            if "size" not in p:
                continue
            (x, y, _), (sx, sy, _) = p["pos"], p["size"]
            v = (x - centre[0], y - centre[1], 0)
            along = _dot(v, d)
            lat = abs(v[0] * d[1] - v[1] * d[0])
            if lo <= along <= hi and lat < along * math.tan(hf) + max(sx, sy) / 2:
                score = along + 0.15 * abs(k)
                if best is None or score < best[0]:
                    best = (score, a)
    return best[1] if best else caz


def _orbit_of(pos, target):
    d = [pos[i] - target[i] for i in range(3)]
    dist = math.sqrt(sum(x * x for x in d)) or 1e-6
    el = math.degrees(math.asin(max(-1, min(1, d[2] / dist))))
    az = math.degrees(math.atan2(-d[0], d[1]))
    return dist, az, el
