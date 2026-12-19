"""Transitions and event hooks (on, whip, fly) for bounce/camera/shots.py."""
import math

import anim

if __package__:
    from .shots_presets import ASPECT, F, P
    from .shots_math import _fr, _orbit_of, _profile, _u, project
    from .shots_frame import frame, points, prepare, rig
    from .shots_builders import shot
else:
    from shots_presets import ASPECT, F, P
    from shots_math import _fr, _orbit_of, _profile, _u, project
    from shots_frame import frame, points, prepare, rig
    from shots_builders import shot


# ====================================================================================== events

def on(S, name, fn, *args, actor=None, after=None, before=None, offset=0.0, first=False, **kw):
    """Attach a beat to recorded move events: for each S.events(name) (optionally only `actor`'s, inside
    [after, before]) call fn(camera active at that time, event time + offset, *args, **kw).
    e.g. C.on(S, "land", C.kick); C.on(S, "sit", C.punch, 0.15, style="spring"). Returns the list of end times."""
    out = []
    for e in S.events(name):
        tt = e["t"] + offset
        if actor is not None and e["actor"] != getattr(actor, "name", actor):
            continue
        if (after is not None and tt < after) or (before is not None and tt > before):
            continue
        out.append(fn(S.camera_at(tt), tt, *args, **kw))
        if first:
            break
    if not out:
        print("shots.on WARNING: no '%s' event matched" % name)
    return out

# ====================================================================================== transitions

def whip(S, t, subject, direction="auto", peak=None, ramp=None, land=None, **shot_kw):
    """Whip transition with the cut inside the fastest frame (V2 S5->S6 f306-310, 0.13 s; V2 f237-239).
    The outgoing camera accelerates over its last 3 frames (0.25, 0.70, 1.0 x `peak` frame heights/fr = 45, 125,
    180 px at 480 high), the edit lands at t, and the new shot (`shot(**shot_kw)`) shows one more landing step of
    0.33 x peak, then stops dead. No blur, no overshoot. direction: auto | up | down | left | right (the way the
    camera turns). auto = toward the new subject as seen from the old camera; tilting UP is only used when the old
    camera looks down > 20 deg (the ref case, across the road) - otherwise it sweeps sideways (no sky frames).
    Returns the new Camera."""
    peak = P["whip_peak"] if peak is None else peak
    ramp = P["whip_ramp"] if ramp is None else ramp
    land = P["whip_land"] if land is None else land
    prepare(S)
    old = S.camera_at(t - 1e-4)
    oc = old.sample(t - 1e-4)
    o_el = math.degrees(math.asin(max(-1, min(1, (oc["pos"][2] - oc["target"][2])
                                              / max(1e-6, math.dist(oc["pos"], oc["target"]))))))
    if direction == "auto":
        subs = subject if isinstance(subject, (list, tuple)) else [subject]
        u, v, depth = project(oc, points(subs[0], t)[1])
        dx, dy = (u - 0.5) * ASPECT, 0.5 - v
        if depth <= 0:
            dx, dy = 1.0, 0.0
        if abs(dy) > abs(dx) * 1.5:
            direction = "up" if dy > 0 else "down"
        else:
            direction = "right" if dx >= 0 else "left"
    if direction == "up" and o_el < 20:
        direction = "right"
        print("shots.whip: old camera looks %s (el %.0f): whipping right instead of up (no sky frames)"
              % ("up" if o_el < 0 else "level", o_el))
    key, sg = {"up": ("tilt", 1), "down": ("tilt", -1), "right": ("pan", -1), "left": ("pan", 1)}[direction]
    w_old = peak * oc["fov"]
    prof = _profile(ramp)
    ts = t - (len(ramp) + 1) * F

    def o_old(tt):
        if tt >= t or tt <= ts:
            return {}
        return {key: sg * w_old * sum(ramp) * prof(_fr(tt, ts))}
    rig(old).off(o_old)
    cam = shot(S, t, subject, **shot_kw)
    w_new = peak * cam.sample(t)["fov"]
    lprof = _profile(land)

    def o_new(tt):
        n = _fr(tt, t)
        if n >= len(land):
            return {}
        return {key: -sg * w_new * sum(land) * (1 - lprof(max(0.0, n)))}
    rig(cam).off(o_new)
    cam.info["whip"] = direction
    return cam

def fly(S, t, from_actor, to_actor, frames=None, side=None, **shot_kw):
    """Fly-through from the current camera to a framing on `to_actor` (V2 f158-169), one continuous camera:
      approach  4 fr (+1 per 4 studs over 14): straight line, arc-length, from the current camera to just BEHIND
                the arrival head (fly_r 1.7 + 0.3 up), velocity .10 .30 .35 .25; aim eases onto the head; lens -> 60
      wrap      5 fr: horizontal orbit around the arrival head at r 1.7, constant 27 deg/fr (135 deg), el 0 -> 10,
                aim LOCKED on the head, roll 0: hair fills the frame while the background slides
      release   the remaining az + dolly out to the arrival framing, geometric x0.5/fr (70 % in 2 fr), then the
                arrival shot's drift carries on (no overshoot)
    Face reveal ~fr 9; swap the speaker caption at t + 7 fr (`cam.info["caption_t"]`, head fills the frame).
    side: "left"/"right" = which way round; default = the shorter way from the departure side.
    from_actor: the departure subject (its side picks the default wrap direction). shot_kw = arrival framing
    (size, height, az, move, drift ...; amount defaults to 0). Returns the new Camera."""
    prepare(S)
    oc = S.camera_at(t - 1e-4).sample(t - 1e-4)
    for k in ("amount", "orbit", "pan", "tilt"):
        shot_kw.setdefault(k, 0.0)
    P0 = oc["pos"]
    H = to_actor.bounds(t)["head"]
    # arrival framing (computed at t; the arrival shot itself starts its drift after the fly)
    v_end = frame(S, to_actor, t, **{k: shot_kw[k] for k in ("size", "height", "az", "fov", "side", "el",
                                                             "face_y", "backing", "world_az", "top_y")
                                                    if k in shot_kw})
    az_arr = v_end["az"]
    # wrap: start on the side the camera comes FROM (so the straight approach never crosses a body), orbit
    # toward the arrival az by up to fly_wrap_deg (leaving ~45 deg for the release)
    a_from = math.degrees(math.atan2(-(P0[0] - H[0]), P0[1] - H[1]))
    dd = (a_from - az_arr + 540) % 360 - 180
    if side is not None and abs(dd) > 150:
        dd = abs(dd) * (1 if side == "left" else -1)
    sg = 1 if dd >= 0 else -1
    az_w0 = az_arr + dd
    wrap = min(P["fly_wrap_deg"], max(0.0, abs(dd) - 45.0))
    az_w1 = az_w0 - sg * wrap
    el0, el1 = P["fly_wrap_el"]
    r = P["fly_r"]
    B = tuple(H[i] + r * _u(az_w0, el0)[i] for i in range(3))
    B = (B[0], B[1], B[2] + P["fly_lift"])
    L = math.dist(P0, B)
    n_ap = len(P["fly_approach"]) + max(0, math.ceil((L - P["fly_max_len"]) / 4.0))
    if n_ap > len(P["fly_approach"]):
        print("shots.fly: approach %.1f studs > %.0f: %d approach frames (start the fly from a medium)"
              % (L, P["fly_max_len"], n_ap))
    ap = _profile(P["fly_approach"])
    sap = len(P["fly_approach"]) / float(n_ap)
    n_w = P["fly_wrap_fr"]
    rel = P["fly_release"]
    n_rel = P["fly_settle_fr"]
    t_w, t_r = t + n_ap * F, t + (n_ap + n_w) * F
    t1 = t_r + n_rel * F
    shot_kw2 = dict(shot_kw)
    cam = shot(S, t, to_actor, start=t_r, **shot_kw2)
    end = dict((k, cam.ch[k].sample(t1)) for k in cam.NAMES)
    L0 = oc["target"]
    fov_w = P["fly_fov"]
    keys = []
    for i in range(int(n_ap * 2) + 1):                  # approach
        n = i / 2.0
        s = ap(n * sap)
        pos = tuple(P0[j] + (B[j] - P0[j]) * s for j in range(3))
        sl = anim.E.smooth(min(1.0, n / n_ap))
        tg = tuple(L0[j] + (H[j] - L0[j]) * sl for j in range(3))
        keys.append((t + n * F, pos, tg, oc["fov"] + (fov_w - oc["fov"]) * sl, oc["roll"] * (1 - sl),
                     oc["sx"] * (1 - sl), oc["sy"] * (1 - sl)))
    for i in range(1, n_w * 2 + 1):                     # wrap (constant az rate, aim locked)
        n = i / 2.0
        a = az_w0 - sg * wrap * n / n_w
        e = el0 + (el1 - el0) * n / n_w
        u = _u(a, e)
        pos = (H[0] + r * u[0], H[1] + r * u[1], H[2] + P["fly_lift"] * (1 - n / n_w) + r * u[2])
        keys.append((t_w + n * F, pos, H, fov_w, 0.0, 0.0, 0.0))
    a_rel0 = az_w1
    d_az = (az_arr - a_rel0 + 540) % 360 - 180
    for i in range(1, n_rel * 2 + 1):                   # release + settle (geometric)
        n = i / 2.0
        q = 1 - rel ** n if i < n_rel * 2 else 1.0
        a = a_rel0 + d_az * q
        e = el1 + (end["el"] - el1) * q
        dist = r + (end["dist"] - r) * q
        tg = (H[0] + (end["tx"] - H[0]) * q, H[1] + (end["ty"] - H[1]) * q, H[2] + (end["tz"] - H[2]) * q)
        u = _u(a, e)
        pos = tuple(tg[j] + dist * u[j] for j in range(3))
        keys.append((t_r + n * F, pos, tg, fov_w + (end["fov"] - fov_w) * q, 0.0, end["sx"] * q, end["sy"] * q))
    prev_az = None
    for tt, pos, tg, fv, rl, sx, sy in keys:
        dist, az, el = _orbit_of(pos, tg)
        if prev_az is not None:
            az = prev_az + ((az - prev_az + 180) % 360 - 180)
        prev_az = az
        cam.key(tt, "linear", tx=tg[0], ty=tg[1], tz=tg[2], dist=dist, az=az, el=el, fov=fv, roll=rl, sx=sx, sy=sy)
    cam.info.update(kind="fly", caption_t=t + 7 * F, reveal_t=t + (n_ap + n_w) * F, end_t=t1)
    return cam
