# bounce/tools — index

- `plan_story.py` — `plan.json` format (docstring) → animated segments; the staging entry point (thin facade).
- `plan_cues.py` — word timing (`Plan`, `_time_beats`), `frames_of` and cue parsing (`_at`).
- `plan_verbs.py` — verb dispatch (`run_verbs`/`VERBS`) + story helpers and locomotion/reaction/pose verbs.
- `plan_interact.py` — prop/partner/creature verb handlers (turkey, sink, pop, hold, selfie, photo, hug, high_five, draw, scoop, bug, cure, fly, land, hide, vanish, show, give).
- `plan_extras.py` — creature props (turkeys), followers, sink/fly/bug/girth state, contacts/frames/signs/props/life crowds/bus/sfx.
- `plan_shots.py` — explicit `shots` (lens-block rotation), `_blocked`, automatic `_auto_shots` coverage and `AUTO`.
- `plan_beat.py` — `build_beat`: actors, initial state, verbs, extras and shots → `anim.Scene`.
- `story_render.py` — render entry point used by preview/final/post; joins frames (jpg default) and encodes.
- `picture_check.py` — enforces "the picture shows what the line says".
- `shot_check.py` — camera, extras and creature checks.
- `vo_prep.py` — narration prep: word timings from voice audio.
- `dub.py` — translated dubs from `beats_*.json`.
- `post.py` — post pass: grade, captions, sound mix.
- `grade.py` — colour grading.
- `foley.py` — footsteps and action sound effects.
- `build_sfx_lib.py` — builds the sound-effect library index.
- `frame_qc.py` — contact sheets and frame quality checks.
- `compare.py` — compares render variants.
- `plot_curves.py` — plots motion curves for debugging.
- `thumb.py` — thumbnail generation (CLI).
- `thumb_blender.py` — thumbnail render inside Blender.
- `model_preview.py` — previews models/avatars.

Note: `plan_story.py` was split in Phase 4c into the `plan_*.py` modules above; the facade re-exports the full
original API (all modules <=400 lines).
