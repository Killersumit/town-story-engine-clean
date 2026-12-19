# bounce/render — index

- `blender_render.py` — drives Blender: builds the scene from segments, renders frames, encodes video.
- `sets.py` — built-in set geometry (1460 lines; split in Phase 2).
- `sets_school.py` — school-specific set geometry (757 lines).
- `setlib/` — saved sets as `name.py` + `name.json` pairs (rooms, mazes, playground, north pole).
- `proplib.py` — prop meshes and materials.
- `creatures.py` — creature/extras models used as background life.
- `maze_kit.py` — reusable maze pieces for maze sets.

Engine note: current code sets `BLENDER_EEVEE`; target is `BLENDER_EEVEE_NEXT` (Phase 3).
