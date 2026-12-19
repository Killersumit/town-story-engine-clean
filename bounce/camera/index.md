# bounce/camera — index

- `shots.py` — thin facade re-exporting the camera shot API (63 lines).
- `shots_presets.py` — F/ASPECT constants and P framing/move/beat preset tables (58 lines).
- `shots_math.py` — small vector/orbit maths, projection, curve profiles and framing spans (150 lines).
- `shots_frame.py` — posed-body bounds, the Rig additive camera layer and `frame()` (195 lines).
- `shots_checks.py` — prop-clear warning, sky fraction and `check()` pre-render report (146 lines).
- `shots_builders.py` — opening move install, cut, `shot()`, `ots()` and damped follow (170 lines).
- `shots_beats.py` — beat moves: punch, shout, kick, slap, jolt, counter, crash, dutch, jerk, shake, handheld (251 lines).
- `shots_transitions.py` — event hooks `on()`, whip and fly-through transitions (183 lines).
- `measure_cam.py` — measures framing: back-of-head, blocked, tiny, edge, inside-geometry.

Camera rules: no shot over 3 s, no back-of-head, nothing blocked or tiny (see `bounce/STORY_PIPELINE.md`).
