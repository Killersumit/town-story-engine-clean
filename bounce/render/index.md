# bounce/render — index

- `blender_render.py` — drives Blender: builds the scene from segments, renders frames, encodes video.
- `sets.py` — thin facade re-exporting the built-in set API (looks, materials, builders, props, effects).
- `sets_common.py` — shared `LOOKS`/`SET_LOOK`/`look_for` + mesh/material basics (`mat`, `box`, `Batch`).
- `sets_materials.py` — baseplate texture and procedural ground materials (`grass_mat`, `concrete_mat`, ...).
- `sets_lighting.py` — sky world, sun/point lights and distance haze.
- `sets_builtin.py` — dressing helpers + built-in baseplate/driveway set builders.
- `sets_visibility.py` — cutaway groups, occluders, movers and per-shot hiding.
- `sets_load.py` — set dispatch/setlib autoloader + `build`/`finish`/`prop` entrypoints.
- `sets_effects.py` — keyed frame effects (dust, sparkle, impact).
- `sets_school.py` — school-specific set geometry (757 lines).
- `setlib/` — saved sets as `name.py` + `name.json` pairs (rooms, mazes, playground, north pole).
- `proplib.py` — prop meshes and materials.
- `creatures.py` — creature/extras models used as background life.
- `maze_kit.py` — reusable maze pieces for maze sets.

Engine: `blender_render.py` picks `BLENDER_EEVEE_NEXT` via `bounce/core/render_compat.py` (fallback `BLENDER_EEVEE` on 5.x); Cycles only with `USE_CYCLES_GPU=1` or `--cycles`. Frames are JPEG q93 by default (`TSE_FRAME_EXT=png` for PNG).
