# Rebuild state

- Repo: https://github.com/CocajolaOffical/town-story-engine
- Upstream commit: `709befbdfc002d8065014fffa1e86fe174f5b930` (2026-11-27)
- Worktree: `town-story-engine-clean/` (pure-Python baseline; upstream has no Rust engine)
- Blender target: **4.5 LTS** (exact)
- Target engine ID: **BLENDER_EEVEE_NEXT** (helper falls back to `BLENDER_EEVEE` on Blender 5.x)
- Phase 1 commit: `94a9eeb` "Phase 1: clean bootstrap docs and indexes"
- Current phase: **Phase 4b in progress — `render/sets.py` split done (thin facade + modules, API unchanged); next: split `tools/plan_story.py` and `camera/shots.py`**

## Planned phases

1. Clean bootstrap: fresh clone, `AGENTS.md`, per-folder indexes, `docs/rebuild_state.md`. (done)
2. EEVEE Next core: engine-ID helper, premium EEVEE defaults, JPEG q93 frame default, explicit-only
   Cycles guard, `docs/render_eevee.md`. (done)
3. Visual quality: PBR materials, bevels, contact shadows, lighting rig/fog, env flags, style/docs. (done)
4. Modularization + JSON metadata:
   - 4a JSON metadata: move setinfo/propinfo metadata to `core/sets.json` / `core/props.json`
     with a small loader helper (no behavior change). (done)
   - 4b Split modules over the 400-line cap (`core/anim`, `render/sets*`, `camera/shots`,
     `tools/plan_story`, `moves/*`) following the folder indexes.
     `render/sets.py` split done (thin facade + `sets_common/materials/lighting/builtin/visibility/load/effects.py`,
     API snapshot equal); EEVEE defaults tuned (TAA 24 final / 16 preview, volumetric 32 / 24,
     trace quality 0.35 / 0.2);
     next: `tools/plan_story.py` and `camera/shots.py`. (in progress)
5. Audio / pack: voice, mix, captions, packaging cleanup. (pending)
6. Kaggle notebook: two-process EEVEE Next on 4.5 LTS (see `docs/render_eevee.md`). (pending)

## Out of bounds

Do not touch `bounce/clips/`, `dist/`, `assets/cache/` without explicit request. Renders only on request.

## Notes

- `rust_engine/` placeholder removed: upstream is pure Python (no `Cargo.toml`, no `.rs` files).
- Local Blender is 5.3.0, not 4.5 LTS; no 4.5 LTS install detected locally.
- Task 4 bpy smoke test (no render) passed on Blender 5.3.0: `materials.py` / `lighting.py` runtime paths
  executed successfully, `apply_pbr` proven idempotent; env flags confirmed call-site-only in
  `blender_render.py`; no guard fixes needed. Details in `docs/visual_rules.md`.
- `settings.json` not created (only `settings.example.json` is tracked).
- Frame format defaults to JPEG q93 (`TSE_FRAME_EXT=png` restores PNG).
- Phase 4a metadata JSON extraction verified: typed before/after snapshot diff is empty; `setinfo.SETS`
  has 19 entries (9 literal in `sets.json` + 10 from `render/setlib`), `propinfo` has 56 props / 20 hand /
  4 surface sets / 5 seat sets, tuple types restored by `core/json_meta.py`.
- Phase 4b `render/sets.py` split: facade re-exports identical public API (before/after snapshot diff empty);
  remaining `bounce/render/` files over 400 lines: `sets_school.py` (757), `blender_render.py` (660),
  `proplib.py` (622).
