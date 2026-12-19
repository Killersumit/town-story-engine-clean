# bounce/tools — index

- `plan_story.py` — `plan.json` format (docstring) → animated segments; the staging entry point.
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

Note: `plan_story.py` is 975 lines, over the 400-line rule; split in Phase 2.
