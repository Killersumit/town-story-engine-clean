"""Posed-body bounds, the Rig camera layer and framing for bounce/camera/shots.py."""
import math

if __package__:
    from .shots_presets import ASPECT, P
    from .shots_math import _backing_az, _basis, _dot, _extent, _top_y, _u
else:
    from shots_presets import ASPECT, P
    from shots_math import _backing_az, _basis, _dot, _extent, _top_y, _u


# ====================================================================================== posed bodies

def _sig(S):
    return tuple((len(a.layers), sum(len(c.keys) for c in a.ch.values()), repr(sorted(a.spring.items()))[:200],
                  len(getattr(a, "spring_switch", []) or [])) for a in S.actors)


def prepare(S):
    """S.prepare() only when the actors' keys/layers/springs changed since the last call (bounds need it)."""
    sig = _sig(S)
    if getattr(S, "_shots_sig", None) != sig or any(not a._sim and any(c.keys for c in a.ch.values())
                                                   for a in S.actors):
        S.prepare()
        S._shots_sig = sig


def _is_actor(x):
    return hasattr(x, "bounds")


def points(subject, t):
    """World points that bound a subject at t: actor (posed box corners + head top) or box prop dict."""
    if _is_actor(subject):
        b = subject.bounds(t)
        (x0, y0, z0), (x1, y1, z1) = b["min"], b["max"]
        # sunk below the floor: frame the visible part, but never tighter than a 3.2-stud span (a head alone
        # framed "close" would fill the lens with hair), so a buried kid keeps some floor around him
        z1 = max(z1, 0.1)
        z0 = min(max(z0, 0.0), z1 - 3.2)
        pts = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
        hx, hy, _ = b["head"]
        pts.append((hx, hy, b["top"]))
        return pts, b["head"]
    (x, y, z), (sx, sy, sz) = subject["pos"], subject["size"]
    pts = [(x + i * sx / 2, y + j * sy / 2, z + k * sz) for i in (-1, 1) for j in (-1, 1) for k in (0, 1)]
    return pts, (x, y, z + sz * 0.8)


def _yaw(subject, t):
    if _is_actor(subject):
        return math.degrees(subject.world(t)["yaw"])
    return subject.get("yaw", 0.0)


# ====================================================================================== the rig layer

class Rig:
    """All camera events of one Camera, evaluated together as ONE additive layer.

    zooms: (fn(t) -> log scale (+ = push in), dolly share 0..1)
    offs:  fn(t) -> dict of: roll, az, el (orbit about the target, deg), pan, tilt (rotate about the camera
           position, deg), dx, dy, dz (world translation of camera AND target), sx, sy (shake, fraction of
           frame width / height), shx, shy (lens shift, Blender units)."""

    def __init__(self, cam):
        self.cam = cam
        self.zooms = []
        self.offs = []
        cam.layer(self.layer)
        cam.rig = self

    def zoom(self, fn, dolly=0.0):
        self.zooms.append((fn, dolly))

    def off(self, fn):
        self.offs.append(fn)

    def base(self, t):
        cam = self.cam
        v = {n: cam.ch[n].sample(t) for n in cam.NAMES}
        for f in cam.follows:
            if f["start"] <= t <= f["end"]:
                a, tt = f["actor"], t - f["lag"]
                for ax in "xyz":
                    if ax in f["axes"]:
                        v["t" + ax] += f["weight"] * a.value("root." + ax, tt)
        return v

    def layer(self, t):
        if not self.zooms and not self.offs:
            return {}
        b = self.base(t)
        zd = zf = 0.0
        for fn, k in self.zooms:
            z = fn(t)
            zd += k * z
            zf += (1 - k) * z
        o = dict(roll=0.0, az=0.0, el=0.0, pan=0.0, tilt=0.0, dx=0.0, dy=0.0, dz=0.0, sx=0.0, sy=0.0, shx=0.0,
                 shy=0.0)
        for fn in self.offs:
            for k, v in (fn(t) or {}).items():
                o[k] += v
        dist = b["dist"] * math.exp(-zd)
        fov = math.degrees(2 * math.atan(math.tan(math.radians(b["fov"]) / 2) * math.exp(-zf)))
        az, el = b["az"] + o["az"], b["el"] + o["el"]
        T = (b["tx"] + o["dx"], b["ty"] + o["dy"], b["tz"] + o["dz"])
        if o["pan"] or o["tilt"]:
            u = _u(az, el)
            pos = tuple(T[i] + dist * u[i] for i in range(3))
            az, el = az + o["pan"], el - o["tilt"]
            u = _u(az, el)
            T = tuple(pos[i] - dist * u[i] for i in range(3))
        return dict(tx=T[0] - b["tx"], ty=T[1] - b["ty"], tz=T[2] - b["tz"], dist=dist - b["dist"],
                    az=az - b["az"], el=el - b["el"], fov=fov - b["fov"], roll=o["roll"],
                    sx=o["sx"] * ASPECT + o["shx"], sy=o["sy"] + o["shy"])


def rig(cam):
    return getattr(cam, "rig", None) or Rig(cam)


# ====================================================================================== framing



def frame(S, subject, t, size="medium", height="chest", az=0.0, fov=None, side=0.0, el=None, face_y=None,
          backing=False, width=None, world_az=False, top_y=None):
    """Camera channel values framing `subject` (actor, box prop dict, or a LIST of them) at t, from the posed
    bodies (actor.bounds). size: wide | medium | close | xclose | group | a number (projected span / frame
    height). height: chest | ground | high | top | shoulder | studs. az: degrees around the first subject from
    its front (world_az=True: absolute). side: head x offset, fraction of frame width (-0.17 = left third).
    top_y: head top (incl. hair) from the top at settle (medium 0.34, close 0.35); face_y: or give the head
    centre directly. Wides put the body centre at 0.60 (head top never above 31 %).
    backing: turn up to +-60 deg to get a prop 5-25 studs behind the subject. width: group span (0.9)."""
    prepare(S)
    subs = subject if isinstance(subject, (list, tuple)) else [subject]
    group = len(subs) > 1 or size == "group"
    pts, heads = [], []
    for s in subs:
        p, h = points(s, t)
        pts += p
        if _is_actor(s):
            heads.append(h)
    if not heads:
        heads = [points(subs[0], t)[1]]
    if group:
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        tgt = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, sum(h[2] for h in heads) / len(heads))
    else:
        tgt = heads[0]
    frac = None
    if size != "group":
        frac = P["size"].get(size, size) if isinstance(size, str) else float(size)
        if not 0.05 < frac < 3:
            raise ValueError("size=%r: wide|medium|close|xclose|group or a fraction 0.05..3" % (size,))
    if fov is None:
        fov = P["fov_ground"] if height == "ground" else P["fov"]
    caz = (az if world_az else _yaw(subs[0], t) + az)
    if backing:
        caz = _backing_az(S, tgt, caz, fov)
    tanh_ = math.tan(math.radians(fov) / 2)
    e = {"high": P["high_el"], "top": P["top_el"], "ground": -12.0}.get(height, 0.0) if el is None else el
    for _ in range(3):                                  # el and distance depend on each other: iterate
        ev, eh, cu, cr = _extent(pts, caz, e)
        if group:
            dist = eh / ((width or P["group_width"]) * ASPECT * 2 * tanh_)
            if frac:
                dist = max(dist, ev / (frac * 2 * tanh_))
        else:
            dist = ev / (frac * 2 * tanh_)
        if el is None and height not in ("high", "top"):
            h = P["height"].get(height) if isinstance(height, str) else float(height)
            e = math.degrees(math.asin(max(-0.95, min(0.95, (h - tgt[2]) / dist))))
            if height == "ground":
                lo, hi = P["ground_el_sky"] if getattr(S, "skybox", False) else P["ground_el"]
                e = max(-hi, min(-lo, e))
            elif height in P["level_el"]:          # chest/shoulder read as LEVEL: the camera rises with the aim
                lo, hi = P["level_el"][height]
                e = max(lo, min(hi, e))
    vh = 2 * dist * tanh_
    ev, eh, cu, cr = _extent(pts, caz, e)
    _, _, up = _basis((0, 0, 0), tuple(-x for x in _u(caz, e)))
    head_u = _dot(tgt, up)                              # target's position on the up axis
    top_u = max(_dot((h[0], h[1], h[2] + 1.2), up) for h in heads)   # head top incl. hair (bounds: +0.6+0.6)
    if face_y is not None:
        v_head = face_y
    elif group or (frac is not None and frac < 0.4):
        v_head = P["wide_centre"] - (head_u - cu) / vh  # span centre at 60 % from the top
        v_head = max(v_head, 0.31 + (top_u - head_u) / vh)   # ... but never a head top above 31 %
    else:
        v_head = top_y + (top_u - head_u) / vh if top_y is not None else             _top_y(frac, size) + (top_u - head_u) / vh
    return dict(tx=tgt[0], ty=tgt[1], tz=tgt[2], dist=dist, az=caz, el=e, fov=fov, roll=0.0,
                sx=-side * ASPECT, sy=v_head - 0.5)

