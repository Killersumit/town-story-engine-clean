# Rebuild state

- Repo: https://github.com/CocajolaOffical/town-story-engine
- Commit: `709befbdfc002d8065014fffa1e86fe174f5b930` (2026-11-27, clean upstream clone)
- Worktree: `town-story-engine-clean/` (only rules/index docs added; no code changed)
- Blender target: **4.5 LTS** (exact)
- Target engine ID: **BLENDER_EEVEE_NEXT**
- Current phase: **Phase 1 — clean bootstrap complete**

## Planned phases

1. Clean bootstrap: fresh clone, `AGENTS.md`, per-folder indexes, this state file. (done)
2. Oversized-module split to <= 400 lines (core/anim, render/sets*, camera/shots, tools/plan_story, moves/*).
3. Blender 4.5 LTS + `BLENDER_EEVEE_NEXT` migration (current code hardcodes `BLENDER_EEVEE` in
   `bounce/render/blender_render.py`, `bounce/tools/thumb_blender.py`; `model_preview.py` already picks NEXT when present).
4. Moves and camera modular rebuild against the indexes.
5. Audio, captions, grading and post pipeline cleanup.
6. Rust engine (`rust_engine/`, absent upstream) + Kaggle notebook.

## Out of bounds

Do not touch `bounce/clips/`, `dist/`, `assets/cache/` without explicit request. Renders only on request.

## Known gaps at bootstrap

- Upstream has no `rust_engine/` or `Cargo.toml`; `cargo check` not runnable.
- Local Blender is 5.3.0, not 4.5 LTS; no 4.5 LTS install detected.
- `settings.json` not created (only `settings.example.json` is tracked).
