# EEVEE Next render core

Target: **Blender 4.5 LTS**, engine ID **BLENDER_EEVEE_NEXT**. A local dev box may have Blender 5.x.

## Engine helper (`bounce/core/render_compat.py`)
- `eevee_engine_id()` lists the `RenderSettings.engine` enum; returns `BLENDER_EEVEE_NEXT` when present
  (Blender 4.2-4.5 LTS), else `BLENDER_EEVEE` (Blender 5.x renamed EEVEE Next back to EEVEE), else the first
  available engine.
- Used by `bounce/render/blender_render.py`, `bounce/tools/thumb_blender.py`, `bounce/tools/model_preview.py`.
- Cycles is never chosen unless `USE_CYCLES_GPU=1` or `--cycles` / `--hero` is passed to `blender_render.py`
  (explicit single-frame / hero mode only).

## EEVEE settings (`apply_eevee_premium`, all defensive `hasattr`/`getattr`)
- `taa_render_samples`: max of CLI samples and 24 final / 16 preview.
- Soft shadows: `use_shadows`, `shadow_ray_count` 4 final / 2 preview, `shadow_step_count` 16 / 8,
  shadow jitter flags, `shadow_resolution_scale` 1.0 / 0.5.
- Raytracing: `use_raytracing=True`; `ray_tracing_options.resolution_scale` "1" / "2", denoise flags on,
  `screen_trace_quality` 0.35 / 0.2, thickness 0.2, max roughness 0.5.
- Screen-space GI: `use_fast_gi=True`, `fast_gi_distance=6.0`, `fast_gi_resolution`, `fast_gi_ray_count`,
  `gi_diffuse_bounces=2`, `bokeh_max_size=60`.
- Volumetric haze/fog: `use_volumetric_shadows=True`, `volumetric_samples` 32 / 24,
  `volumetric_shadow_samples` 32 / 16, `volumetric_tile_size` "4" / "8".
- Tuned after measured Cycles data (mountain_trail 7.68 s/frame); volumetric 96->32 and TAA 32->24 target ~25-35% render speedup without visible quality loss on stylized R6 scenes.
- Motion blur: `scene.render.use_motion_blur=True`, `motion_blur_shutter=0.5` (`--blur`, `run.py` default 0.5),
  `motion_blur_position="CENTER"`, `eevee.motion_blur_steps` 3 final / 2 preview.
- Compositor (unchanged and still applied): exposure -> glare bloom ("Bloom") -> sRGB convert ->
  saturation / contrast / lift -> linear (`build_compositor`).
- Depth of field: unchanged automatic f-stop from the set's LOOK.

## Frame format
- Animation frames default to JPEG quality 93 (`TSE_FRAME_EXT=jpg`, `TSE_JPEG_QUALITY=93`).
- `bounce/tools/story_render.py` sets those defaults when unset; `bounce/run.py`, `post.py`, `grade.py`,
  `compare.py`, `measure_cam.py` accept `.jpg`, `.jpeg` and `.png` frames.
- `TSE_FRAME_EXT=png` restores lossless RGBA PNG frames.
- `post.encode` builds the ffmpeg image2 pattern from the frames actually present (e.g. `%04d.jpg`).

## Environment variables
| var | default | meaning |
|---|---|---|
| `USE_CYCLES_GPU` | unset | `1` = explicit Cycles hero mode (never animation default) |
| `CYCLES_SAMPLES` | `64` | hero mode only |
| `CYCLES_DEVICE` | `GPU` | `GPU` or `CPU`, hero mode only |
| `TSE_FRAME_EXT` | `jpg` | `jpg` (or `jpeg`) or `png` |
| `TSE_JPEG_QUALITY` | `93` | 1-100 JPEG quality |

## Testing on Kaggle later (not built yet)
- Install Blender 4.5 LTS, run headless: `blender -b --python bounce/render/blender_render.py -- ...`.
- EEVEE needs a GL/EGL context: run two processes on two GPUs, one worker each:
  `CUDA_VISIBLE_DEVICES=0 EGL_DEVICE_ID=0 ...` and `CUDA_VISIBLE_DEVICES=1 EGL_DEVICE_ID=1 ...`.
- Check stdout for `LOOK ... engine BLENDER_EEVEE_NEXT format jpg` and `RENDERED ...`.
