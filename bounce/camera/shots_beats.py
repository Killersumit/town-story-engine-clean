"""Beat camera moves (punch, shout, kick, slap, jolt, counter, crash, dutch, shake...) for shots.py."""
import math
import random

import anim

if __package__:
    from .shots_presets import ASPECT, F, P
    from .shots_math import _check_amount, _fr, _ls, _profile
    from .shots_frame import rig
else:
    from shots_presets import ASPECT, F, P
    from shots_math import _check_amount, _fr, _ls, _profile
    from shots_frame import rig

try:
    import bounce_ease as _BE  # curve-fit presets (cam_punch / cam_counter), optional
except Exception:  # pragma: no cover
    _BE = None


# ====================================================================================== beat moves

def _anchor(cam, t, anchor, zfn):
    """Keep frame point `anchor` (u, v) still while zoom zfn(t) scales about the head (lens-shift compensation)."""
    if anchor is None:
        return
    c = cam.ch
    sx, sy = c["sx"].sample(t), c["sy"].sample(t)
    uh, vh = 0.5 - sx / ASPECT, 0.5 + sy
    ax, ay = (anchor[0] - uh) * ASPECT, -(anchor[1] - vh)
    rig(cam).off(lambda tt: (lambda k: dict(shx=k * ax, shy=k * ay))(math.exp(zfn(tt)) - 1))


def punch(cam, t, amount=None, frames=10, style="bell", dolly=0.0, anchor=None):
    """Beat punch-in that does NOT return. style "bell": ease-in 3 fr, ease-out 6 fr, peak velocity on fr 4
    (profile .03 .08 .16 .21 .17 .14 .11 .08 .04 .01 x total; V3 S12 f314-323 +11 %, V2 S7 +7.5 %).
    style "spring": the curve-fit sit punch (cam_punch, 0.14 s rise, 7 % overshoot; V3 S2 f39-43 +15 %).
    Negative amount = bell pull-out (V2 S3 -6 %). anchor=(u, v): zoom toward that frame point instead of the
    head (V2 S7: toward the speaker at u 0.65). Returns end time."""
    amount = P["punch_amount"] if amount is None else amount
    _check_amount("amount", amount)
    A = _ls(amount)
    if style == "spring" and _BE is not None:
        def z(tt):
            u = tt - t
            return 0.0 if u <= 0 else A * _BE.bounce_ease(u, preset="cam_punch")
        end = t + 0.3
    else:
        prof = _profile(P["bell"])
        s = len(P["bell"]) / float(frames)

        def z(tt):
            return A * prof(_fr(tt, t) * s)
        end = t + frames * F
    rig(cam).zoom(z, dolly)
    _anchor(cam, t, anchor, z)
    return end


def shout(cam, t, amount=None, antic=None, antic_fr=None, dolly=0.0, profile=None, anchor=None):
    """Hard punch-in on a shout, starting at t: +25 % in 3 fr (velocity .45 .40 .15). With antic > 0 it is
    preceded by a pull-back of `antic` over 4 fr (starting at speed) ending 1 fr before t (V3 S3 "PA ...
    PAPA!!!": f75-78 -15 %, f80-82 +27 %; the opening punch f66-69 +23 % = shout(antic=0, profile=(.5,.36,.14))).
    Returns end time."""
    amount = P["shout_amount"] if amount is None else amount
    antic = P["shout_antic"] if antic is None else antic
    _check_amount("amount", amount)
    _check_amount("antic", antic, -1e-9, 0.9)
    n_a = P["shout_antic_fr"] if antic_fr is None else antic_fr
    R = rig(cam)
    prof = _profile(profile or P["shout"])
    A = _ls(amount)
    zs = [lambda tt: A * prof(_fr(tt, t))]
    if antic:
        ta = t - (n_a + P["shout_hold_fr"]) * F
        B = _ls(-antic)
        pa = _profile(P["shout_antic_vel"])
        sa = len(P["shout_antic_vel"]) / float(n_a)
        zs.append(lambda tt: B * pa(_fr(tt, ta) * sa))
    for z in zs:
        R.zoom(z, dolly)
        _anchor(cam, t, anchor, z)
    return t + len(profile or P["shout"]) * F


def kick(cam, t, back=None, down=None, roll=None, frames=None, recover=None, decay=None, dolly=None):
    """Impact kick (V3 f118-130): within 2 fr the camera is knocked BACK ~20 % image scale, drops by `down`
    x frame height while still aiming at the face (it looks up: background slides down, ref ty +38/480) and
    rolls 3-6 deg; then it springs back with a critically damped return (velocity x0.82/fr) toward 75 % of the
    kick = ~65 % recovered after 10-11 fr, never past the start. Drop and dutch are held.
    Returns the time the return is ~done (+13 fr)."""
    back = P["kick_back"] if back is None else back
    down = P["kick_down"] if down is None else down
    roll = P["kick_roll"] if roll is None else roll
    nk = P["kick_fr"] if frames is None else frames
    rec = P["kick_recover"] if recover is None else recover
    r = P["kick_decay"] if decay is None else decay
    k = P["kick_dolly"] if dolly is None else dolly
    _check_amount("back", back, -0.9, 0.9)
    K = _ls(-back)
    tr = P["kick_tilt_recover"]
    c = cam.sample(t)
    dist = math.dist(c["pos"], c["target"])
    drop_el = math.degrees(math.atan(down * 2 * math.tan(math.radians(c["fov"]) / 2)))  # same image drop

    def shape(n):          # 0 -> 1 (knocked) -> 1 - rec (asymptote)
        if n <= 0:
            return 0.0
        if n <= nk:
            return n / nk
        return 1.0 - rec * (1 - r ** (n - nk))
    R = rig(cam)
    R.zoom(lambda tt: K * shape(_fr(tt, t)), k)

    def o(tt):
        n = _fr(tt, t)
        if n <= 0:
            return {}
        s = min(1.0, n / nk)
        if n > nk:
            s = 1.0 - tr * (1 - r ** (n - nk))
        return dict(el=-drop_el * s, roll=roll * s)
    if down or roll:
        R.off(o)
    del dist
    return t + (nk + 11) * F


def slap(cam, t, amount=None, dolly=0.0, anchor=None):
    """Slap / hit punch-in AND back out (V3 S1 f11-23, camera_look 0.4): +14 % in 3 fr (.45 .40 .15), then
    eases back to the previous framing over 8 fr (.26 .31 .20 .10 .06 .04 .02 .01). Returns end time."""
    amount = P["slap_amount"] if amount is None else amount
    _check_amount("amount", amount)
    A = _ls(amount)
    pi, po = _profile(P["slap_in"]), _profile(P["slap_out"])
    n_in = len(P["slap_in"])

    def z(tt):
        n = _fr(tt, t)
        return A * (pi(n) - po(n - n_in))
    rig(cam).zoom(z, dolly)
    _anchor(cam, t, anchor, z)
    return t + (n_in + len(P["slap_out"])) * F


def jolt(cam, t, amount=None, back=None, dolly=0.3):
    """Spin jolt (V1 S4 f164-169): -3.9 % in 2 fr, then 30 % of it back over ~4 fr. Returns end time."""
    amount = P["jolt_amount"] if amount is None else amount
    back = P["jolt_back"] if back is None else back
    return kick(cam, t, back=-amount, down=0, roll=0, frames=2, recover=back, decay=0.6, dolly=dolly)


def counter(cam, t, amount=-0.045, dolly=0.0):
    """Camera counter-move on a big story beat (curve fit cam_counter, V3 S12 pillar): first leans ~50 % the
    wrong way for 0.12 s, then glides to `amount` with no overshoot (0.44 s). Returns end time."""
    A = _ls(amount)
    if _BE is None:
        return punch(cam, t, amount)

    def z(tt):
        u = tt - t
        return 0.0 if u <= 0 else A * _BE.bounce_ease(u, preset="cam_counter")
    rig(cam).zoom(z, dolly)
    return t + 0.56


def crash(cam, t, amount=None, frames=None, dolly=0.3, power=2.0):
    """Crash zoom: accelerating push (power 2 = linear velocity ramp ~2 -> 20 %/fr), ending at full speed on
    t + frames (cut or stop there). V3 S10 f254-263 ~+120 %; V3 S4 ease-in push into the drop: amount 0.16,
    frames 9, power 3. Returns end time."""
    amount = P["crash_amount"] if amount is None else amount
    _check_amount("amount", amount)
    n = P["crash_fr"] if frames is None else frames
    A = _ls(amount)
    rig(cam).zoom(lambda tt: A * min(1.0, max(0.0, _fr(tt, t) / n)) ** power, dolly)
    return t + n * F


def dutch(cam, t, deg=8.0, snap=True, frames=None, rate=None):
    """Dutch roll. snap: reach `deg` in 2 fr (sine in-out) and hold, no spring back (V3 f84-85 +7.7 deg).
    snap=False: creep at `rate` deg/fr (0.2 default; V2 S5/S7 0.21-0.25) until `deg` is reached.
    Returns end time."""
    if snap:
        n = P["dutch_fr"] if frames is None else frames
        rig(cam).off(lambda tt: dict(roll=deg * anim.E.smooth(min(1.0, max(0.0, _fr(tt, t) / n)))))
        return t + n * F
    rate = P["dutch_rate"] if rate is None else rate
    n = abs(deg / rate)
    rig(cam).off(lambda tt: dict(roll=deg * min(1.0, max(0.0, _fr(tt, t) / n))))
    return t + n * F


def jerk(cam, t, x=0.33, y=0.0, frames=1):
    """Hard sideways jerk held (no return): content jumps by x (fraction of frame width, + = right) in
    `frames` (V3 f84: +90 px at 270 wide = 0.33 w in 1 fr, with a +7.7 deg dutch). A camera pan.
    Returns end time."""
    fov = cam.ch["fov"].sample(t)
    hfov = math.degrees(2 * math.atan(math.tan(math.radians(fov) / 2) * ASPECT))
    ang_x = math.degrees(math.atan(2 * x * math.tan(math.radians(hfov) / 2)))
    ang_y = math.degrees(math.atan(2 * y * math.tan(math.radians(fov) / 2)))
    rig(cam).off(lambda tt: (lambda s: dict(pan=ang_x * s, tilt=-ang_y * s))(
        min(1.0, max(0.0, _fr(tt, t) / frames))))
    return t + frames * F


def shake(cam, t0, t1, amp=None, vamp=None, seed=7):
    """Scream shake from t0 to t1 (V3 f86-102): a NEW random offset every 1-2 fr, |x| spread 0.2-2.4 % of
    frame width (frame-to-frame jumps 0-14 px at 270, mean ~4), +-1.1 % of height vertically, direction flips
    60 % of the time, a 15 % jitter on held frames, no roll, no decay. Lens shift, so the framing does not
    swing. Returns t1."""
    lo, hi = P["shake_x"] if amp is None else (amp * 0.1, amp)
    vamp = P["shake_y"] if vamp is None else vamp
    rnd = random.Random(seed)
    steps, n, sgn = [], 0, rnd.choice((-1, 1))
    total = _fr(t1, t0)
    while n < total:
        hold = rnd.choice((1, 1, 2))
        x, y = sgn * rnd.uniform(lo, hi), rnd.uniform(-vamp, vamp)
        steps.append((n, x, y))
        for h in range(1, hold):
            j = P["shake_jitter"] * hi
            steps.append((n + h, x + rnd.uniform(-j, j), y + rnd.uniform(-j, j) * vamp / hi))
        if rnd.random() < P["shake_flip"]:
            sgn = -sgn
        n += hold

    def o(tt):
        n = _fr(tt, t0)
        if n < 0 or n >= total:
            return {}
        cur = steps[0]
        for s in steps:
            if s[0] <= n + 1e-6:
                cur = s
        return dict(sx=cur[1], sy=cur[2])
    rig(cam).off(o)
    return t1


def handheld(cam, t0, t1=1e9, roll=1.0, period=22, bob=0.011):
    """Calm handheld float (V1 S2): roll +-1 deg sine, period 20-25 fr, with a matching vertical bob of +-1 %
    of frame height (= +-1.5 px/fr at 480 high). Returns t1."""
    def o(tt):
        if tt < t0 or tt > t1:
            return {}
        ph = 2 * math.pi * _fr(tt, t0) / period
        return dict(roll=roll * math.sin(ph), sy=bob * math.sin(ph + 1.3))
    rig(cam).off(o)
    return t1


def subtle_handheld(cam, t0, t1=1e9, amp=0.004, roll=0.45, seed=11):
    """Multi-frequency organic handheld micro-drift (smooth noise, low amplitude)."""
    p1 = (seed * 1.7) % (2 * math.pi)
    p2 = (seed * 2.9) % (2 * math.pi)

    def o(tt):
        if tt < t0 or tt > t1:
            return {}
        dt = tt - t0
        sx = amp * (0.65 * math.sin(2.1 * dt + p1) + 0.35 * math.sin(4.9 * dt + p2))
        sy = amp * (0.60 * math.cos(1.8 * dt + p2) + 0.40 * math.sin(4.1 * dt + p1))
        rl = roll * (0.70 * math.sin(1.3 * dt + p1) + 0.30 * math.cos(3.2 * dt + p2))
        return dict(sx=sx, sy=sy, roll=rl)
    rig(cam).off(o)
    return t1


def impact_shake(cam, t, dur=0.28, amp=0.016, roll=1.1, freq=22.0):
    """Short damped impact shake (door click, thud, sudden shock) via lens shift + roll."""
    def o(tt):
        u = tt - t
        if u < 0 or u > dur:
            return {}
        k = (1.0 - u / dur) ** 3
        return dict(sx=amp * k * math.sin(u * freq * 6.283 + 0.7),
                    sy=amp * 0.7 * k * math.cos(u * freq * 5.3 + 1.4),
                    roll=roll * k * math.sin(u * freq * 4.1 + 0.3))
    rig(cam).off(o)
    return t + dur

