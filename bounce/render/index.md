# bounce/render — index

- `blender_render.py` — drives Blender: builds the scene from segments, renders frames, encodes video.
- `sets.py` — built-in set geometry (1460 lines; split in Phase 2).
- `sets_school.py` — school-specific set geometry (757 lines).
- `setlib/` — saved sets as `name.py` + `name.json` pairs (rooms, mazes, playground, north pole).
- `proplib.py` — prop meshes and materials.
- `creatures.py` — creature/extras models used as background life.
- `maze_kit.py` — reusable maze pieces for maze sets.

Engine: `blender_render.py` picks `BLENDER_EEVEE_NEXT` via `bounce/core/render_compat.py` (fallback `BLENDER_EEVEE` on 5.x); Cycles only with `USE_CYCLES_GPU=1` or `--cycles`. Frames are JPEG q93 by default (`TSE_FRAME_EXT=png` for PNG).
