"""Camera helpers (round 2): say what the reference camera does; get keyed `anim.Camera` channels + one layer.

Measured source: bounce/analysis/camera_look.md, curves.md section 5, critique_camera_r1.md. Timings in the
docstrings are 30 fps reference frames (fr); the API takes seconds like the rest of the engine.

    import shots as C
    cam = C.shot(S, t, red, size="medium", height="chest", move="push", amount=0.4, drift=0.35)  # -> Camera
    t1 = C.punch(cam, t + 0.5)            # every beat helper returns its END TIME (seconds)
    C.on(S, "land", C.kick)               # hook beats to move events (actor.event / S.events)
    cam = C.ots(S, t, red, over=ben)      # over-the-shoulder, ben's head/shoulder as foreground
    cam = C.shot(S, t, [red, ben], size="group", fov=32)   # two-shot / flat group wide
    cam = C.whip(S, t, ben, size="medium")                 # direction auto; never tilts up into sky
    cam = C.fly(S, t, red, ben, size="medium", height="ground")   # approach -> wrap -> release, 11 fr
    C.check(S)                            # prints caption-band heads, empty frames, >40 deg/fr turns, sky

Framing model
- The camera TARGET is the subject's posed head centre (`actor.bounds`, so sitting / lying / jumping bodies
  frame right). The head is placed on screen with the LENS SHIFT (head top at 34-35 % from the top at settle),
  so every zoom (FOV and dolly) scales about the face: heads stay at 30-35 % from the top through drifts,
  punches and shouts (the reference zoom fixed points sit on the subject's head).
- Size = projected body span (head top incl. hair -> lowest point, along the camera's up axis) as a fraction
  of frame height. Wides (< 0.4) put the body centre at 60 % from the top. Groups (list of actors / box props)
  span `width` (default 0.9) of the frame width.
- "zoom %" = image scale change of the subject, split between dolly (dist) and lens (FOV) by `dolly` (0..1).
  Reference near/far check: punches are pure lens (0), shot moves mostly lens (0.15), kicks partly physical (0.6).

Units: amounts are FRACTIONS (0.25 = +25 %), drifts are PERCENT PER FRAME (0.35 = 0.35 %/fr, as in the
analysis tables), angles degrees, rates per 30 fps frame, times seconds. Bad units raise ValueError.
Sign conventions (verified on renders): zoom + = push in; pan + = camera turns left (content moves right);
tilt + = camera looks up (content moves down); roll + = tracker roll +; lens shift: Blender units (1.0 = frame
height in portrait), content moves opposite to the shift.
`shot`, `ots`, `whip`, `fly` cut to a new camera and return it (with cam.rig, cam.info); all others return a time.
"""
import math
import os
import random
import sys

_B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(_B, "core"), os.path.join(_B, "analysis")]
import anim  # noqa: E402


if __package__:
    from .shots_presets import ASPECT, F, P
    from .shots_math import (_backing_az, _basis, _check_amount, _check_drift, _cross, _dot, _extent, _fr, _ls,
                             _norm, _orbit_of, _profile, _sub, _top_y, _u, project)
    from .shots_frame import Rig, _is_actor, _sig, _yaw, frame, points, prepare, rig
    from .shots_checks import _check_clear, _sky, check
    from .shots_builders import _cut, _follow, _install_move, ots, shot
    from .shots_beats import (_BE, _anchor, counter, crash, dutch, handheld, jerk, jolt, kick, punch, shake,
                              shout, slap)
    from .shots_transitions import fly, on, whip
else:
    from shots_presets import ASPECT, F, P
    from shots_math import (_backing_az, _basis, _check_amount, _check_drift, _cross, _dot, _extent, _fr, _ls,
                            _norm, _orbit_of, _profile, _sub, _top_y, _u, project)
    from shots_frame import Rig, _is_actor, _sig, _yaw, frame, points, prepare, rig
    from shots_checks import _check_clear, _sky, check
    from shots_builders import _cut, _follow, _install_move, ots, shot
    from shots_beats import (_BE, _anchor, counter, crash, dutch, handheld, jerk, jolt, kick, punch, shake,
                             shout, slap)
    from shots_transitions import fly, on, whip
