"""Verb dispatch for plan_story: story helpers + locomotion, reaction and pose verb handlers (see plan_interact for prop/partner/creature verbs)."""
import math
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_B = os.path.dirname(_HERE)
if os.path.join(_B, "core") not in sys.path:
    sys.path[:0] = [os.path.join(_B, "core"), os.path.join(_B, "moves"), os.path.join(_B, "camera")]

import walk as W  # noqa: E402
import jump as J  # noqa: E402
import fall as FL  # noqa: E402
import sit as SI  # noqa: E402
import act as A  # noqa: E402
import propinfo  # noqa: E402
import use as U  # noqa: E402

if __package__:
    from .plan_cues import F
    from .plan_extras import _contact, hold_item
    from .plan_interact import INTERACT_VERBS
else:
    from plan_cues import F
    from plan_extras import _contact, hold_item
    from plan_interact import INTERACT_VERBS


# ------------------------------------------------------------------ story helpers (segment-local times)

def fall_now(S, a, t, face="love", direction=1):
    t0 = t - 5 * F
    if face:
        a.face(t0 - F, face)
    W.release(a, t0 - F)
    FL.trip_fall(a, t0, direction=direction, scene=S)


def drop_from(a, s, e, h):
    @a.layer
    def fn(actor, t):
        if t <= s:
            return {"root.z": h}
        if t >= e:
            return {}
        u = (t - s) / (e - s)
        return {"root.z": h * (1 - u * u)}


def slide(a, s, dist, dur=0.45):
    @a.layer
    def fn(actor, t):
        if t <= s:
            return {}
        u = min(1.0, (t - s) / dur)
        d = dist * (1 - (1 - u) ** 3)
        yaw = math.radians(actor.value("root.yaw", t))
        return {"root.x": -math.sin(yaw) * d, "root.y": math.cos(yaw) * d}


def backwards(a, s, e, dist):
    yaw = math.radians(a.value("root.yaw", s))
    x0, y0 = a.value("root.x", s), a.value("root.y", s)
    a.hold(s, ["root.x", "root.y"])
    a.ch["root.x"].key(e, x0 + math.sin(yaw) * dist, "linear")
    a.ch["root.y"].key(e, y0 - math.cos(yaw) * dist, "linear")

    @a.layer
    def fn(actor, t):
        if t < s or t > e:
            return {}
        k = math.sin(2 * math.pi * (t - s) / (10 * F))
        return {"lleg.swing": 26 * k, "rleg.swing": -26 * k, "larm.swing": -22 * k, "rarm.swing": 22 * k,
                "root.z": 0.05 * abs(k), "torso.pitch": -6}


def reach_down(a, t):
    W.release(a, t - F)
    A.pose(a, t, {"torso.pitch": 42, "head.nod": 18, "rarm.swing": 75, "larm.swing": 20, "rarm.raise": 6}, dur=2 * F)


def straighten(a, t, face=None):
    A.pose(a, t, {"torso.pitch": 0, "head.nod": 0, "rarm.swing": 0, "larm.swing": 0, "rarm.raise": 0}, dur=2 * F,
           face=face)


# ------------------------------------------------------------------ verb handlers (uniform: ctx, actor, verb dict, time)

class _Ctx:
    """Per-beat state shared by every verb handler (what build_beat used to close over)."""

    def __init__(self, S, b, actors, at, dur, busy, falls, walkers, reactions, i):
        self.S, self.b, self.actors, self.at = S, b, actors, at
        self.dur, self.busy, self.falls = dur, busy, falls
        self.walkers, self.reactions, self.i = walkers, reactions, i


def _walk(c, a, d, t):
    S = c.S
    verb = d["do"]
    gait = "walk" if verb == "walk" else verb
    W.walk(a, t, d["to"][0], d["to"][1], scene=S, gait=gait, stop_at_end=d.get("stop", verb != "run"))
    c.walkers.append((t, a))
    if d.get("plow"):                        # sunk and moving: floor chunks and dust kick up along the path
        px, py = a.value("root.x", t), a.value("root.y", t)
        tt = t + 0.15
        while tt < c.dur - 0.1:
            qx, qy = a.value("root.x", tt), a.value("root.y", tt)
            if math.hypot(qx - px, qy - py) > 0.9:
                S.effect(tt, "dust", pos=(qx, qy, 0.0), n=6, spread=1.6, size=0.5)
                px, py = qx, qy
            tt += 0.3
        S.effect(t + 0.1, "sfx", name="whoosh", gain=0.35)


def _fall(c, a, d, t):
    S = c.S
    fall_now(S, a, t, face=d.get("face", "love"), direction=d.get("direction", 1))
    S.effect(t, "sfx", name="thud", gain=d.get("gain", 0.8))
    c.falls.append((t, a))


def _drop(c, a, d, t):
    S = c.S
    h = d.get("height", 8.0)
    drop_from(a, max(0.0, t - d.get("time", 0.7)), t, h)
    fall_now(S, a, t, face=d.get("face", "love"))
    S.effect(t, "sfx", name="thud", gain=1.0)
    S.effect(t, "impact", pos=(a.value("root.x", t), a.value("root.y", t), 0.3))
    c.falls.append((t, a))


def _fall_back(c, a, d, t):
    FL.fall_back(a, t, scene=c.S)
    c.S.effect(t + 0.2, "sfx", name="thud", gain=0.8)
    c.falls.append((t + 0.2, a))


def _slide(c, a, d, t):
    slide(a, t, d.get("dist", 6.0), d.get("dur", 0.55))
    c.S.effect(t + 0.1, "sfx", name="whoosh", gain=0.5)


def _backwards(c, a, d, t):
    backwards(a, t, t + d.get("dur", 1.4), d.get("dist", 5.0))


def _get_up(c, a, d, t):
    FL.get_up(a, t, scene=c.S)


def _help_up(c, a, d, t):
    S = c.S
    tg = c.actors[d["target"]]
    reach_down(a, t)
    FL.get_up(tg, t + 0.6, scene=S)
    straighten(a, t + 0.8)
    S.effect(t + 0.7, "sfx", name="boing", gain=0.4)


def _jump(c, a, d, t):
    J.jump(a, t, dx=d.get("dx", 0.0), dy=d.get("dy", 0.0), height=d.get("height"), scene=c.S)


def _hop(c, a, d, t):
    J.hop(a, t, scene=c.S)


def _pose(c, a, d, t):
    A.pose(a, t, d["pose"], face=_face_name(d.get("face")))
    c.reactions.append((t, a))


def _look(c, a, d, t):
    A.look(a, t, turn=d.get("turn", 0.0), nod=d.get("nod", 0.0))


def _nod(c, a, d, t):
    A.nod(a, t)


def _shock(c, a, d, t):
    A.shock(a, t)
    c.reactions.append((t, a))


def _wave(c, a, d, t):
    A.wave(a, t, side=d.get("side", "r"), face=d.get("face", "happy"))


def _point(c, a, d, t):
    A.point(a, t, at_xy=tuple(d.get("xy", (0.0, 8.0))), face=d.get("face"))


FACE_ALIASES = {"nervous": "worried", "uneasy": "worried", "scared": "terror", "afraid": "terror",
                "whisper": "talk", "whispering": "talk"}


def _face_name(name):
    return FACE_ALIASES.get(str(name).lower(), name) if name else name


def _face(c, a, d, t):
    a.face(t, _face_name(d["face"]))


def _turn(c, a, d, t):
    W.turn(a, t, d.get("yaw", 0.0), scene=c.S)


def _alive(c, a, d, t):
    SI.hold(a, t, c.at(d["until"]) if "until" in d else c.dur, kind="alive")


def _loop(c, a, d, t):                         # repeated arm motion: scrub / stir / sharpen
    A.loop(a, t, c.at(d["until"]) if "until" in d else c.dur, kind=d.get("kind", "scrub"))


def _sit(c, a, d, t):                          # {"on": "chair2" | "bench1" | "bed" | "swing1" | "floor", "h"}
    S = c.S
    on = d.get("on", "floor")
    if on == "floor":
        st_ = dict(h=0.0)
    else:
        st_ = propinfo.seat(c.b.get("set", "baseplate"), on, S.props)
    st_["box"] = False
    done = SI.sit(a, t, seat=st_, scene=S, face=d.get("face"))
    if on.startswith("swing"):
        done = U.hold_ropes(a, done)
    SI.sit_idle(a, done, c.at(d["until"]) if "until" in d else c.dur)
    c.reactions.append((t, a))


def _stand(c, a, d, t):
    SI.stand_up(a, t, face=d.get("face"))


def _lie(c, a, d, t):                          # {"x", "y", "z" (bed top 2.5), "yaw"} or {"on": "bed"}
    verb = d["do"]
    if d.get("on") == "bed":
        lx, ly, lz, lyaw = -8.6, -3.6, 2.6, 0.0
    else:
        lx, ly = d.get("x", a.value("root.x", t)), d.get("y", a.value("root.y", t))
        lz, lyaw = d.get("z", 0.0), d.get("yaw", 0.0)
    done = U.lie(a, t, lx, ly, lz, lyaw, face="sleep" if verb == "sleep" else d.get("face"))
    if verb == "sleep":
        U.sleep_layer(a, done, c.dur)


def _eat(c, a, d, t):                          # pair with "hold" of a cookie / pizza_slice
    if d.get("item"):
        hold_item(a, d["item"], t, c.at(d["until"]) if "until" in d else c.dur)
    U.eat(a, t, c.at(d["until"]) if "until" in d else c.dur)
    c.reactions.append((t, a))


def _rock_race(c, a, d, t):                    # {"to": [x, y], "dur": 2.0}: sits in a rocking chair that
    S = c.S
    x0, y0 = a.value("root.x", t), a.value("root.y", t)  # rocks itself along to [x, y] (the maze, 2026-11-20)
    x1, y1 = d["to"]
    yaw = math.degrees(math.atan2(-(x1 - x0), (y1 - y0)))
    ride = d.get("dur", 2.0)
    done = SI.sit(a, t, seat=dict(x=x0, y=y0, yaw=yaw, h=1.6, box=False), scene=S, face=d.get("face"))
    cx, cy = a.value("root.x", done), a.value("root.y", done)
    a.move(done, ride, {"root.x": cx + (x1 - x0), "root.y": cy + (y1 - y0)}, ease="linear")
    n = max(2, int(ride / 0.2))
    for k in range(n):                       # rock back and forth while rolling
        a.move(done + k * ride / n, ride / n, {"torso.pitch": 10 if k % 2 else -8, "head.nod": 6 if k % 2 else -4},
               ease="out")
    fy = math.radians(yaw)
    ox, oy = math.sin(fy) * 0.0, -math.cos(fy) * 0.0
    keys = [(0.0, x0, y0, yaw, 0.0, 0.0), (done, x0, y0, yaw, 0.0, 0.0)]
    for k in range(n + 1):
        tk = done + k * ride / n
        u = k / n
        keys.append((tk, x0 + (x1 - x0) * u + ox, y0 + (y1 - y0) * u + oy, yaw, 0.0, (9 if k % 2 else -9)))
    S.props.append(dict(kind="lib", prop="rocking_chair", name="rocking chair", said=True, pos=(x0, y0, 0.0),
                        yaw=yaw, scale=1.0, size=propinfo.size("rocking_chair"), path=keys))
    c.walkers.append((t, a))


def _ride(c, a, d, t):                         # {"to": [x, y], "until": "w9"}: pedal a bike there
    U.ride(c.S, a, t, c.at(d["until"]) if "until" in d else c.dur, d["to"][0], d["to"][1])
    c.walkers.append((t, a))


VERBS = {
    "walk": _walk, "run": _walk, "scurry": _walk, "carry": _walk,
    "fall": _fall, "drop": _drop, "fall_back": _fall_back, "slide": _slide,
    "backwards": _backwards, "get_up": _get_up, "help_up": _help_up,
    "jump": _jump, "hop": _hop, "pose": _pose, "look": _look, "nod": _nod,
    "shock": _shock, "wave": _wave, "point": _point, "face": _face, "turn": _turn,
    "alive": _alive, "loop": _loop, "sit": _sit, "stand": _stand, "lie": _lie,
    "sleep": _lie, "eat": _eat, "rock_race": _rock_race, "ride": _ride,
}
VERBS.update(INTERACT_VERBS)


def run_verbs(S, b, actors, at, dur, busy, falls, walkers, reactions, i):
    """Run beat["do"] in order through the verb handlers (sfx is handled inline before the actor lookup)."""
    c = _Ctx(S, b, actors, at, dur, busy, falls, walkers, reactions, i)
    for d in b.get("do", []):
        verb = d["do"]
        t = at(d.get("at", 0.0))
        if verb == "sfx":
            S.effect(t, "sfx", name=d["name"], gain=d.get("gain", 0.8), dur=d.get("dur"))
            continue
        a = actors[d["who"]]
        busy.add(d["who"])
        fn = VERBS.get(verb)
        if fn is None:
            raise ValueError("unknown verb %r in beat %d" % (verb, i))
        fn(c, a, d, t)
