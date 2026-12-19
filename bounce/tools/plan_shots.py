"""Shot coverage for plan_story: explicit beat["shots"] (with lens-block rotation) and automatic _auto_shots."""
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_B = os.path.dirname(_HERE)
if os.path.join(_B, "core") not in sys.path:
    sys.path[:0] = [os.path.join(_B, "core"), os.path.join(_B, "moves"), os.path.join(_B, "camera")]

import sit as SI  # noqa: E402
import shots as C  # noqa: E402

AUTO = [("medium", "chest", 20), ("wide", "chest", -35), ("close", "chest", 10), ("medium", "high", 55),
        ("medium", "ground", -50), ("wide", "high", 120), ("close", "chest", -25)]


def add_shots(S, b, actors, at, dur, i, falls, walkers, reactions):
    """Frame a beat: explicit beat["shots"] if given, else automatic coverage."""
    group = list(actors.values())
    if b.get("shots"):
        for sh in b["shots"]:
            on = sh.get("on")
            if isinstance(on, dict):                 # frame a spot (e.g. a turkey): invisible stand-in actor there
                px = S.actor("_spot%d" % len(S.actors), avatar="red", x=on["x"], y=on["y"], yaw=on.get("yaw", 0))
                px.visible = [(0.0, False)]
                px.extra = False
                SI.hold(px, 0.0, dur, kind="dead")
                subj = px
                # a spot is usually a small creature: frame it wide from chest height (never inside it)
                sh = dict(sh, size="medium" if sh.get("size") in ("close", None) else sh["size"],
                          height="chest" if sh.get("height") == "ground" else sh.get("height", "chest"))
            else:
                def _res(n):                          # "prop:<name>" frames a prop (pos + size) like an actor
                    if isinstance(n, str) and n.startswith("prop:"):
                        pn = n[5:].lower()
                        for pr in S.props:
                            if pn in ((pr.get("name") or "").lower(), (pr.get("prop") or "").lower()):
                                return dict(pos=pr["pos"], size=pr["size"], yaw=pr.get("yaw", 0))
                        raise ValueError("beat %d: shot on unknown prop %r" % (i, n))
                    return actors[n]
                subj = [_res(n) for n in on] if isinstance(on, list) else (_res(on) if on else group)
            t = at(sh.get("at", 0.0))
            t = 0.0 if t < 0.06 else t
            subj_list = subj if isinstance(subj, list) else [subj]
            others = [x for x in actors.values() if x not in subj_list]
            c = None
            base_az = sh.get("az", 0)
            extra_kw = {}
            for key in ("ease", "handheld", "fov", "drift", "dolly", "side", "roll"):
                if key in sh:
                    extra_kw[key] = sh[key]
            if "impact" in sh:
                extra_kw["impact"] = at(sh["impact"])
            for daz in (0, 45, -45, 90, -90, 135, -135):      # auto-rotate until no cast member blocks the lens
                c = C.shot(S, t, subj, size=sh.get("size", "medium"), height=sh.get("height", "chest"),
                           az=base_az + daz, move=sh.get("move", "push"), amount=sh.get("amount", 0.25),
                           follow=sh.get("follow", False), pose_t=at(sh["pose_at"]) if "pose_at" in sh else None,
                           world_az=sh.get("world_az", False), **extra_kw)
                if not others or not _blocked(S, t, others):
                    break
                S.cuts.pop()
                c = None
            if c is None:
                c = C.shot(S, t, subj, size=sh.get("size", "medium"), height=sh.get("height", "chest"),
                           az=base_az, move=sh.get("move", "push"), amount=sh.get("amount", 0.25),
                           follow=sh.get("follow", False), world_az=sh.get("world_az", False), **extra_kw)
            if "kick" in sh:
                C.kick(c, at(sh["kick"]))
            if "punch" in sh:
                C.punch(c, at(sh["punch"]), sh.get("punch_amount", 0.13))
    else:
        _auto_shots(S, i, group, falls, walkers, reactions, dur)


def _blocked(S, t, others, samples=(0.05, 0.5)):
    """True when another character stands between the camera and the shot's target (start or 0.5 s in)."""
    for dt in samples:
        try:
            cam = S.camera_at(t + dt).sample(t + dt)
        except Exception:
            return False
        c, tg = cam["pos"], cam.get("target")
        if tg is None:
            continue
        d = [tg[k] - c[k] for k in range(3)]
        L2 = sum(v * v for v in d) or 1e-9
        for o in others:
            if not o.visible_at(t + dt):
                continue
            p = (o.value("root.x", t + dt), o.value("root.y", t + dt), 2.6 - getattr(o, "sink_start", 0.0))
            u = sum((p[k] - c[k]) * d[k] for k in range(3)) / L2
            if not 0.05 < u < 0.9:
                continue
            q = [c[k] + d[k] * u for k in range(3)]
            if sum((p[k] - q[k]) ** 2 for k in range(3)) ** 0.5 < 1.5:
                return True
    return False


def _auto_shots(S, i, group, falls, walkers, reactions, dur):
    """Coverage with a cut every <= 2.2 s. Hook beat (i == 0): punchy push + follow from frame 1."""
    cuts = [0.0]
    for t, a in falls:                       # a low kick shot 0.35 s before every impact
        cuts.append(max(0.0, t - 0.35))
    for t, a in reactions:
        cuts.append(max(0.0, t - 0.05))
    cuts = sorted(set(round(c, 2) for c in cuts if c < dur - 0.4))
    filled = []
    for k, c in enumerate(cuts):
        nxt = cuts[k + 1] if k + 1 < len(cuts) else dur
        filled.append(c)
        while nxt - filled[-1] > 2.2:
            filled.append(filled[-1] + min(2.0, (nxt - filled[-1]) / 2))
    out = []
    for c in filled:
        if not out or c - out[-1] > 0.45:
            out.append(c)
    for k, c in enumerate(out):
        fall = next(((t, a) for t, a in falls if c <= t < c + 1.0), None)
        walker = next((a for t, a in walkers if t <= c + 0.3), None)
        if fall:
            sh = C.shot(S, c, fall[1], size="wide", height="ground", az=50 if k % 2 else -50, move="hold",
                        pose_t=fall[0] + 0.3)
            C.kick(sh, fall[0])
            continue
        size, height, az = AUTO[(i * 3 + k) % len(AUTO)]
        subj = walker or (group if len(group) > 1 and size != "close" else (group[0] if group else None))
        if subj is None:
            continue
        hook = i == 0 and k == 0
        sh = C.shot(S, c, subj, size="medium" if hook else size, height=height, az=az,
                    move="push", amount=0.45 if hook else 0.25, follow=bool(walker))
        r = next((t for t, a in reactions if c <= t < c + 1.0), None)
        if r is not None:
            C.punch(sh, r, 0.13)
