"""Automatic staging: plan.json (beats: line, place, marks, actions, optional shots) -> animated segments.

A clip folder with plan.json gets this story.py (make_video.py writes it):

    import os, sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
    import plan_story
    FPS, SEGMENTS, frames_of, build = plan_story.load(os.path.dirname(os.path.abspath(__file__)))

plan.json
{
  "cast": {"leo": "red", "mia": "mia"},                 role -> avatar (assets/avatars_classic/<avatar> preferred)
  "beats": [
    {"text": "In this world, when you fall for someone, you literally fall.",   exact script words, in order
     "set": "school_front",                                                     render/sets.py, sets_school, setlib
     "place": {"leo": [-7, 0.5, -90], "mia": [9, -1.5, 90]},                    x, y, yaw (yaw 0 faces the camera +y)
     "do": [{"who": "leo", "do": "run", "to": [-0.5, 0.5], "at": "w0"},
            {"who": "leo", "do": "face", "face": "love", "at": "w5"},
            {"who": "leo", "do": "fall", "at": "w9"}],                          fall: the IMPACT lands at that word
     "shots": [{"at": "w0", "on": "leo", "size": "medium", "height": "chest", "az": 45, "follow": true}],  optional
     "life": [4, 2],            extras: walkers, idle groups (default from the set; [0, 0] = nobody)
     "bus": "w2",               a school bus passes behind (school_front)
     "sfx": [["sparkle", "w5", 0.5]],
     "look": "hall_night"}      optional look override
  ]
}

"at": "wN" = start of the beat's N-th word (0-based), "wN+0.3" / "wN-0.2" offsets, or seconds from the beat start.
Verbs: walk run scurry carry (to [x,y], "stop": false keeps walking), fall (face, direction), fall_back,
drop (height: falls out of the sky, impact at "at"), sink (to/by, slam), pop (out of the floor), slide (dist, after a fall), backwards (dist, dur), get_up,
help_up (target), jump (dx, dy, height), hop, pose (pose, face), look (turn, nod), nod, shock, wave (side),
point (xy), face (face), turn (yaw), alive (until), hide, show, sfx (name, gain), hold (item), sit (on), stand,
lie, sleep (on: bed), eat (item, until), ride (to, until), give (to, item). See STORY_PIPELINE "Using the set".
Actors with no actions in a beat stay alive (breathing). Shots: omitted -> automatic coverage (a cut every
<= 2.2 s, size/angle variety, follow on walkers, a low kick shot on every fall, a punch on reactions).
"""
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
B = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(B, "core"), os.path.join(B, "moves"), os.path.join(B, "camera")]
import anim  # noqa: E402
import walk as W  # noqa: E402
import jump as J  # noqa: E402
import fall as FL  # noqa: E402
import sit as SI  # noqa: E402
import act as A  # noqa: E402
import shots as C  # noqa: E402
import crowd  # noqa: E402
import setinfo  # noqa: E402
import propinfo  # noqa: E402
import use as U  # noqa: E402

# Thin facade: implementation lives in plan_cues (word timing/cues), plan_verbs + plan_interact
# (verb handlers), plan_extras (creatures/followers/sink/fly/bug/extras), plan_shots (coverage) and plan_beat.
if __package__:
    from .plan_cues import F, FPS, Plan, _at, _norm, _words, frames_of
    from .plan_verbs import backwards, drop_from, fall_now, reach_down, slide, straighten
    from .plan_extras import (BELLY, CHEAT, GIRTH_AT, _contact, _depth_at, _fly_layer, _sink_layer, _turkey_keys,
                              add_followers, add_turkeys, bug_to, bus_pass, fly_to, girth_to, hold_item, sink_to)
    from .plan_shots import AUTO, _auto_shots, _blocked
    from .plan_beat import build_beat
else:
    from plan_cues import F, FPS, Plan, _at, _norm, _words, frames_of
    from plan_verbs import backwards, drop_from, fall_now, reach_down, slide, straighten
    from plan_extras import (BELLY, CHEAT, GIRTH_AT, _contact, _depth_at, _fly_layer, _sink_layer, _turkey_keys,
                             add_followers, add_turkeys, bug_to, bus_pass, fly_to, girth_to, hold_item, sink_to)
    from plan_shots import AUTO, _auto_shots, _blocked
    from plan_beat import build_beat


# ------------------------------------------------------------------ module interface for story_render / run.py

def load(clip):
    plan = Plan(clip)
    segs = plan.segments()

    def build(index=None):
        i = int(os.environ.get("SEG", "0")) if index is None else index
        return build_beat(plan, i)

    return FPS, segs, frames_of, build
