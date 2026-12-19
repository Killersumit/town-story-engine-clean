"""Shot builders: opening moves, cuts, shot(), ots() and damped follow for bounce/camera/shots.py."""
import math

if __package__:
    from .shots_presets import ASPECT, P
    from .shots_math import _check_amount, _check_drift, _fr, _ls, _norm, _orbit_of
    from .shots_frame import _is_actor, frame, points, prepare, rig
    from .shots_checks import _check_clear
else:
    from shots_presets import ASPECT, P
    from shots_math import _check_amount, _check_drift, _fr, _ls, _norm, _orbit_of
    from shots_frame import _is_actor, frame, points, prepare, rig
    from shots_checks import _check_clear


# ====================================================================================== shots

def _install_move(cam, t0, move, amount, drift, roll, orbit, orbit_drift, pan, tilt, dolly, decay, ease="exp"):
    """Opening move ease-out (default exponential) or cubic ease-in-out, then constant drift."""
    sgn = {"push": 1, "pull": -1, "orbit": -1, "hold": 0}[move]
    amount = P["amount"][move] if amount is None else amount
    drift = P["drift"][move] if drift is None else drift
    _check_amount("amount", amount, -0.9, 3.0)
    _check_drift("drift", drift)
    orbit = P["orbit"].get(move, 0.0) if orbit is None else orbit
    orbit_drift = P["orbit_drift"].get(move, 0.0) if orbit_drift is None else orbit_drift
    r = P["decay"] if decay is None else decay
    k = P["shot_dolly"] if dolly is None else dolly
    R = rig(cam)
    A = _ls(sgn * abs(amount)) if move != "orbit" else _ls(-abs(amount))
    D = _ls(sgn * abs(drift) / 100.0) if move != "hold" else _ls(drift / 100.0)
    use_cubic = str(ease or "exp").lower() in ("cubic", "cubic_inout", "cubicinout")
    lr = -math.log(r)
    # velocity = max(ease-out velocity, drift): geometric until as slow as the drift (V2 S1: x0.875 -> 0.82 %/fr)
    if A and abs(A) * lr > abs(D) and (D == 0 or (A > 0) == (D > 0)):
        n_sw = math.log(abs(A) * lr / abs(D)) / lr if D else 1e9
    else:
        n_sw = 0.0

    def _cubic_io(u):
        u = max(0.0, min(1.0, u))
        return 4.0 * u * u * u if u < 0.5 else 1.0 - ((-2.0 * u + 2.0) ** 3) / 2.0

    def z(tt):
        n = max(0.0, _fr(tt, t0))
        if use_cubic:
            span = 22.0
            if n <= span:
                return -A * (1.0 - _cubic_io(n / span))
            return D * (n - span)
        if n <= n_sw:
            return -A * r ** n
        return -A * r ** n_sw + D * (n - n_sw)
    R.zoom(z, k)
    if orbit or orbit_drift or roll or pan or tilt:
        def o(tt):
            n = max(0.0, _fr(tt, t0))
            e = (1.0 - _cubic_io(n / 22.0)) if use_cubic else r ** n
            return dict(az=-orbit * e + orbit_drift * n, roll=roll * n, pan=-pan * e, tilt=-tilt * e)
        R.off(o)


def _cut(S, t, v, subjects, kind, move="push", amount=None, drift=None, roll=0.0, orbit=None, orbit_drift=None,
         pan=0.0, tilt=0.0, dolly=None, decay=None, follow=None, lead=None, start=None, fg=None,
         ease="exp", handheld=False, impact=None):
    cam = S.cut(t, **v)
    _install_move(cam, t if start is None else start, move, amount, drift, roll, orbit, orbit_drift, pan, tilt,
                  dolly, decay, ease=ease)
    if handheld:
        if __package__:
            from .shots_beats import subtle_handheld
        else:
            from shots_beats import subtle_handheld
        amp = 0.004 if handheld is True else float(handheld)
        subtle_handheld(cam, t, amp=amp, seed=int(round(t * 30)) + 11)
    if impact is not None:
        if __package__:
            from .shots_beats import impact_shake
        else:
            from shots_beats import impact_shake
        impact_shake(cam, float(impact))
    subs = subjects if isinstance(subjects, (list, tuple)) else [subjects]
    if follow:
        actor = next(s for s in subs if _is_actor(s))
        _follow(S, cam, actor, t, alpha=P["follow_alpha"] if follow is True else float(follow), lead=lead)
    cam.info = dict(t=t, kind=kind, subjects=[s for s in subs if _is_actor(s)], frame=v, fg=fg)
    _check_clear(S, cam, t)
    return cam

def shot(S, t, subject, size="medium", height="chest", az=0.0, move="push", amount=None, drift=None,
         roll=0.0, fov=None, side=0.0, el=None, face_y=None, backing=False, width=None, world_az=False,
         orbit=None, orbit_drift=None, pan=0.0, tilt=0.0, dolly=None, decay=None, follow=None, lead=None,
         start=None, fg=None, pose_t=None, top_y=None, ease="exp", handheld=False, impact=None):
    """Hard cut at t to a camera on `subject` (actor, box prop or a list = two-shot / group) that opens at FULL
    speed and eases out exponentially (velocity x0.85/fr: 85 % of the move done by fr 12), then drifts at a
    constant rate forever. The framing given (see `frame`) is where the ease-out SETTLES.
    move: push | pull | orbit | hold. amount: ease-out image scale change, fraction (0.6 = +60 %; pull 0.15 =
    -15 %); drift: %/fr after (push 0.35, pull 0.30, orbit 0.22 out). roll: deg/fr creep. orbit: deg of az in
    the ease-out (orbit move 20); orbit_drift: deg/fr. pan/tilt: deg riding the ease-out (ref ratio ~0: keep 0).
    follow: True = damped follow of the first actor (0.15/fr, z 0.35, lead room `lead` 0.12 of frame width).
    fg: an actor/prop that should be foreground (check() warns if it is not in frame).
    pose_t: frame the pose the subject has at this time instead of at t (e.g. the seated pose of a sit that
    starts in the shot).
    Ref: V2 S1 trunk push (8.70, 7.70, 6.87 ... %/fr, x0.885, then 0.82 %/fr), V1 S4 pull -15.5 % in 8 fr.
    Returns the new Camera."""
    v = frame(S, subject, t if pose_t is None else pose_t, size, height, az, fov, side, el, face_y, backing,
              width, world_az, top_y)
    return _cut(S, t, v, subject, "shot", move, amount, drift, roll, orbit, orbit_drift, pan, tilt, dolly, decay,
                follow, lead, start, fg, ease=ease, handheld=handheld, impact=impact)


def ots(S, t, subject, over, side="right", size=0.30, fov=55.0, height=None, move="push", amount=None,
        drift=None, **kw):
    """Over-the-shoulder (V3 S6/S10, V3 S9): the camera sits behind `over`'s shoulder at shoulder height and
    looks at `subject`'s head; `over`'s head and shoulder fill ~25-50 % of the frame on `side` ("right" /
    "left"), the subject sits at `size` in the opposite third. The distance comes from size + fov.
    Returns the new Camera."""
    prepare(S)
    hs = over_head = None
    _, hs = points(subject, t)
    bo = over.bounds(t)
    over_head = bo["head"]
    sgn = 1 if side == "right" else -1
    d = _norm((over_head[0] - hs[0], over_head[1] - hs[1], 0))       # subject -> over (horizontal)
    lat = (d[1], -d[0], 0)                                           # right of the view (camera looks along -d)
    ev = 5.6
    dist = ev / (size * 2 * math.tan(math.radians(fov) / 2))
    so = math.hypot(over_head[0] - hs[0], over_head[1] - hs[1])
    back = max(1.2, dist - so)
    if not 1.0 <= dist - so <= 4.5:
        print("shots.ots WARNING: camera %.1f studs behind %s's head (wants 1.5-2.5); adjust size/fov"
              % (dist - so, over.name))
    hz = (bo["top"] - 1.6) if height is None else height                # shoulder height (~4 studs standing)
    pos = (over_head[0] + d[0] * back - lat[0] * sgn * 0.9, over_head[1] + d[1] * back - lat[1] * sgn * 0.9, hz)
    dist, caz, el = _orbit_of(pos, hs)
    v = dict(tx=hs[0], ty=hs[1], tz=hs[2], dist=dist, az=caz, el=el, fov=fov, roll=0.0,
             sx=-(-0.17 * sgn) * ASPECT, sy=0.40 - 0.5)
    return _cut(S, t, v, subject, "ots", move, amount, drift, fg=over, **kw)

# ====================================================================================== damped follow

def _follow(S, cam, actor, t0, alpha=0.15, lead=None, wz=None, dead=None):
    """Critically damped follow of the actor's posed position (bounds head), evaluated lazily at bake time:
    c += alpha (p - c) per 30 fps frame; z follows at weight wz outside a +-dead zone; lead room in the
    direction of travel (fraction of frame width, saturating at ~2 studs/s)."""
    lead = P["follow_lead"] if lead is None else lead
    wz = P["follow_z"] if wz is None else wz
    dead = P["follow_dead"] if dead is None else dead
    k = -math.log(1 - alpha) * 30.0
    cache = {}
    v0 = cam.info["frame"] if hasattr(cam, "info") else None

    def sim():
        prepare(S)
        dt = 1 / 120.0
        t_end = S.duration + 0.1
        for tt, c in S.cuts:
            if tt > t0 + 1e-6 and c is not cam:
                t_end = tt
                break
        p0 = actor.bounds(t0)["head"]
        c = list(p0)
        vel = [0.0, 0.0]
        arr = []
        n = int((t_end - t0) / dt) + 2
        for i in range(n):
            tt = t0 + i * dt
            p = actor.bounds(tt)["head"] if i % 2 == 0 else p
            prev = list(c)
            a = 1 - math.exp(-k * dt)
            for j in range(3):
                c[j] += a * (p[j] - c[j])
            for j in range(2):
                vel[j] += (1 - math.exp(-6 * dt)) * ((c[j] - prev[j]) / dt - vel[j])
            arr.append((c[0] - p0[0], c[1] - p0[1], c[2] - p0[2], vel[0], vel[1]))
        cache["arr"], cache["dt"] = arr, dt

    def off(tt):
        if tt < t0:
            return {}
        if "arr" not in cache:
            sim()
        arr, dt = cache["arr"], cache["dt"]
        i = min(len(arr) - 1, int((tt - t0) / dt))
        dx, dy, dz, vx, vy = arr[i]
        ez = math.copysign(max(0.0, abs(dz) - dead), dz) * wz
        b = cam.rig.base(tt)
        ra = math.radians(b["az"])
        right = (-math.cos(ra), -math.sin(ra))
        vr = vx * right[0] + vy * right[1]
        vw = 2 * b["dist"] * math.tan(math.radians(b["fov"]) / 2) * ASPECT
        ld = lead * vw * math.tanh(vr / 2.0)
        return dict(dx=dx + ld * right[0], dy=dy + ld * right[1], dz=ez)
    rig(cam).off(off)
