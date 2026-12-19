"""Interaction verbs for plan_story: props, partners and creature state (turkey, sink, hold, selfie, hug, bug, fly...)."""
import math
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_B = os.path.dirname(_HERE)
if os.path.join(_B, "core") not in sys.path:
    sys.path[:0] = [os.path.join(_B, "core"), os.path.join(_B, "moves"), os.path.join(_B, "camera")]

import walk as W  # noqa: E402
import jump as J  # noqa: E402
import act as A  # noqa: E402
import use as U  # noqa: E402

if __package__:
    from .plan_extras import (CHEAT, _contact, _depth_at, bug_to, fly_to, hold_item, sink_to)
else:
    from plan_extras import (CHEAT, _contact, _depth_at, bug_to, fly_to, hold_item, sink_to)


def _turkey(c, a, d, t):                       # the person poofs into turkey `id` (its show time = t)
    S = c.S
    a.show(t, False)
    S.effect(t, "sparkle", pos=(a.value("root.x", t), a.value("root.y", t), 2.5), n=4, area=1.2)
    S.effect(t, "dust", pos=(a.value("root.x", t), a.value("root.y", t), 0.0), n=9, spread=2.2)
    S.effect(t, "sfx", name="ui_pop", gain=0.6)
    S.effect(t, "sfx", name="sparkle", gain=0.4)
    c.reactions.append((t, a))


def _unturkey(c, a, d, t):                     # the person pops back (turkey `id` hides at t)
    S = c.S
    a.visible = [(0.0, False), (t, True)]
    S.effect(t, "sparkle", pos=(a.value("root.x", t), a.value("root.y", t), 2.5), n=5, area=1.5)
    S.effect(t, "sfx", name="sparkle", gain=0.6)
    c.reactions.append((t, a))


def _sink(c, a, d, t):                         # {"to": depth studs (0 = standing on the floor), "dur"}
    S = c.S
    sink_to(a, t, d.get("to", _depth_at(a, t) + d.get("by", 0.3)), d.get("dur", 0.35))
    if d.get("slam"):                        # "slam": true = a hard drop: thud, dust ring, floor impact
        px, py = a.value("root.x", t), a.value("root.y", t)
        S.effect(t + 0.05, "sfx", name="thud", gain=0.9)
        S.effect(t + 0.05, "dust", pos=(px, py, 0.0), n=9, spread=2.0)
        S.effect(t + 0.05, "impact", pos=(px, py, 0.05), style="ground", radius=2.0)
        c.reactions.append((t, a))
    else:
        S.effect(t, "sfx", name="hit_soft_light", gain=0.4)


def _pop(c, a, d, t):                          # pop out of the floor like a cork: fast rise + hop + dust
    S = c.S
    sink_to(a, t, 0.0, d.get("dur", 0.22))
    J.hop(a, t + d.get("dur", 0.22), scene=S)
    px, py = a.value("root.x", t), a.value("root.y", t)
    S.effect(t, "dust", pos=(px, py, 0.0), n=8, spread=1.8)
    S.effect(t, "sfx", name="boing", gain=0.6)
    S.effect(t + 0.1, "sparkle", pos=(px, py, 4.5), n=2, area=1.0)
    c.reactions.append((t, a))


def _hold(c, a, d, t):                         # {"item": any propinfo.HAND item, "until", "arm": "down"}
    S = c.S
    t_end = c.at(d["until"]) if "until" in d else c.dur
    item = d.get("item", "phone")
    hold_item(a, item, t, t_end)
    if item not in ("phone", "camera") and d.get("arm") != "down":   # classic Roblox tool hold
        A.pose(a, t, {"rarm.swing": 88, "rarm.raise": -4}, face=d.get("face"))
        if t_end < c.dur - 0.2:
            A.pose(a, t_end, {"rarm.swing": 0, "rarm.raise": 0})


def _selfie(c, a, d, t):                       # arm up, flash, click, sinks a notch
    S = c.S
    A.pose(a, t - 0.25, {"rarm.swing": 150, "rarm.raise": -12, "head.nod": -12, "larm.swing": 0},
           face=d.get("face", "smug"))
    hold_item(a, "phone", max(0.0, t - 0.45), t + 0.9)
    S.effect(t, "flash", color="#ffffff", half=1.5, peak=d.get("flash", 0.45), frames=5)
    S.effect(t, "sfx", name="ui_toggle", gain=0.6)
    if d.get("sink", 0.3):
        sink_to(a, t + 0.05, _depth_at(a, t) + d.get("sink", 0.3), 0.3)
        S.effect(t + 0.1, "sfx", name="hit_soft_light", gain=0.3)
    c.reactions.append((t, a))


def _photo(c, a, d, t):                        # camera to the eye, flash; the target rises a notch
    S = c.S
    A.pose(a, t - 0.3, {"rarm.swing": 95, "larm.swing": 95, "rarm.raise": 18, "larm.raise": 18,
                        "head.nod": 5}, face=d.get("face", "happy"))
    hold_item(a, d.get("item", "camera"), max(0.0, t - 0.5), t + 1.0)
    S.effect(t, "flash", color="#ffffff", half=2.0, peak=d.get("flash", 0.6), frames=6)
    S.effect(t, "sfx", name="ui_toggle", gain=0.7)
    if d.get("target") in c.actors:
        tg = c.actors[d["target"]]
        sink_to(tg, t + 0.08, max(0.0, _depth_at(tg, t) - d.get("lift", 0.4)), 0.35)
        S.effect(t + 0.1, "sparkle", pos=(tg.value("root.x", t), tg.value("root.y", t), 4.5), n=1)
        S.effect(t + 0.1, "sfx", name="rise", gain=0.4)
    c.reactions.append((t, a))


def _give(c, a, d, t):                         # {"to": "mia", "item": "cookie"}
    U.give(a, c.actors[d["to"]], t, d.get("item", "cookie"),
           hold_to=c.at(d["until"]) if "until" in d else c.dur)
    c.busy.add(d["to"])
    c.reactions.append((t, a))


def _bug(c, a, d, t):                          # {"to": 1 spots | 2 antennae | 3 wings, "dur"}
    S = c.S
    st_ = float(d.get("to", 1))
    bug_to(a, t, st_, d.get("dur", 0.9 if st_ <= 1 else 0.3))
    px, py = a.value("root.x", t), a.value("root.y", t)
    if st_ <= 1:
        S.effect(t, "sfx", name=d.get("sfx", "hit_soft_light"), gain=0.5)
    else:
        S.effect(t, "sfx", name="boing" if st_ < 3 else "whoosh", gain=0.6)
        S.effect(t, "sparkle", pos=(px, py, 5.2 if st_ < 3 else 3.5), n=2, area=0.8)
    c.reactions.append((t, a))


def _cure(c, a, d, t):                         # drawn cootie shot: spots/antennae/wings gone, lands
    S = c.S
    bug_to(a, t, 0.0, 0.15)
    if getattr(a, "fly_keys", None):
        fly_to(a, t, 0.0, 0.45)
    px, py = a.value("root.x", t), a.value("root.y", t)
    S.effect(t, "sparkle", pos=(px, py, 3.0), n=6, area=1.6)
    S.effect(t, "sfx", name="sparkle", gain=0.7)
    c.reactions.append((t, a))


def _hug(c, a, d, t):                          # {"to": "mom", "until"}: both turn in and wrap their arms
    S = c.S
    tg = c.actors[d["to"]]
    c.busy.add(d["to"])
    t_end = c.at(d["until"]) if "until" in d else min(c.dur, t + 1.6)
    hug = {"arms.swing": (88, 88), "arms.raise": (-30, -30), "arms.twist": (0, 0), "head.tilt": 8}
    _contact(S, a, tg, t - 0.4, t_end + 0.4)
    for p_, q_ in ((a, tg), (tg, a)):
        W.face(p_, t - 0.2, q_.value("root.x", t), q_.value("root.y", t) + CHEAT, scene=S)
        A.pose(p_, t, hug, face=d.get("face", "happy"))
        if t_end < c.dur - 0.2:
            A.pose(p_, t_end, "neutral")
    S.effect(t + 0.1, "sfx", name="hit_soft_light", gain=0.35)
    c.reactions.append((t, a))


def _high_five(c, a, d, t):                    # {"to": "red"}: hands meet overhead with a slap
    S = c.S
    tg = c.actors[d["to"]]
    c.busy.add(d["to"])
    _contact(S, a, tg, t - 0.4, t + 0.6)
    for p_, q_, arm in ((a, tg, "rarm"), (tg, a, "larm")):
        W.face(p_, t - 0.25, q_.value("root.x", t), q_.value("root.y", t) + CHEAT, scene=S)
        A.pose(p_, t - 0.2, {arm + ".swing": 150, arm + ".raise": -18}, face=d.get("face", "happy"))
        A.pose(p_, t + 0.45, "neutral")
    mx = (a.value("root.x", t) + tg.value("root.x", t)) / 2
    my = (a.value("root.y", t) + tg.value("root.y", t)) / 2
    S.effect(t, "sfx", name="punch_light", gain=0.8)
    S.effect(t, "sparkle", pos=(mx, my, 6.0), n=2, area=0.6)
    c.reactions.append((t, a))


def _draw(c, a, d, t):                         # {"on": "lily" (optional), "until"}: marker circles
    S = c.S
    t_end = c.at(d["until"]) if "until" in d else min(c.dur, t + 1.2)
    hold_item(a, d.get("item", "marker"), t, t_end)
    if d.get("on") in c.actors:
        tg = c.actors[d["on"]]
        W.face(a, t - 0.2, tg.value("root.x", t), tg.value("root.y", t) + CHEAT, scene=S)
        _contact(S, a, tg, t - 0.2, t_end + 0.3)
        c.busy.add(d["on"])
    A.loop(a, t, t_end, kind="draw")
    if t_end < c.dur - 0.2:
        A.pose(a, t_end, "neutral")
    S.effect(t + 0.1, "sfx", name="ui_pop", gain=0.3)


def _scoop(c, a, d, t):                        # {"who": "dad", "target": "lily"}: lifts them into his arms
    S = c.S
    tg = c.actors[d["target"]]
    c.busy.add(d["target"])
    A.lift(a, t, "hold_forward")
    _contact(S, a, tg, t - 0.2, c.dur)
    yaw = math.radians(a.value("root.yaw", t))
    fx, fy = -math.sin(yaw), math.cos(yaw)
    U.lie(tg, t + 0.1, a.value("root.x", t) + fx * 1.5, a.value("root.y", t) + fy * 1.5, 3.0,
          a.value("root.yaw", t) + 90.0, face=d.get("face"))
    S.effect(t, "sfx", name="whoosh", gain=0.4)
    c.reactions.append((t, a))


def _fly(c, a, d, t):                          # {"h": 5 (studs), "dur"}: hover with a buzz bob
    fly_to(a, t, d.get("h", 5.0), d.get("dur", 0.6))
    c.S.effect(t, "sfx", name="whoosh", gain=0.5)


def _land(c, a, d, t):
    fly_to(a, t, 0.0, d.get("dur", 0.45))


def _hide(c, a, d, t):
    a.show(t, False)


def _vanish(c, a, d, t):                       # gone forever: poof of sparkles and the person disappears
    S = c.S
    a.show(t, False)
    S.effect(t, "sparkle", pos=(a.value("root.x", t), a.value("root.y", t), 2.5), n=6, area=1.6)
    S.effect(t, "sfx", name="ui_pop", gain=0.5)


def _show(c, a, d, t):
    a.visible = [(0.0, False), (t, True)]


INTERACT_VERBS = {
    "turkey": _turkey, "unturkey": _unturkey, "sink": _sink, "pop": _pop,
    "hold": _hold, "selfie": _selfie, "photo": _photo, "give": _give,
    "bug": _bug, "cure": _cure, "hug": _hug, "high_five": _high_five,
    "draw": _draw, "scoop": _scoop, "fly": _fly, "land": _land,
    "hide": _hide, "vanish": _vanish, "show": _show,
}
