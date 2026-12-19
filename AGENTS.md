# AGENTS.md — router

Read this file first. It only points at things; details live in `docs/` and the per-folder `index.md`.

## Environment
- Blender target: **4.5 LTS**. Animation engine ID: **BLENDER_EEVEE_NEXT**.
- Blender draws pictures; Python does everything else. Renders happen only when asked.

## Hard rules
1. No source file may exceed **400 lines**. Split instead of growing.
2. Never read or write `bounce/clips/`, `dist/`, or `assets/cache/` unless the user explicitly asks.
3. One task = one focused change. Do not refactor sideways.
4. Every reply ends with: changed file paths + commands run.
5. Set/prop metadata lives in `bounce/core/sets.json` and `props.json`; do not add new Python metadata tables.

## Where to look
- `docs/rebuild_state.md` — commit hash, phases, current phase.
- `docs/render_eevee.md` — engine-ID helper, EEVEE Next settings, env vars, Kaggle test notes.
- `bounce/core/index.md`, `bounce/render/index.md`, `bounce/tools/index.md`,
  `bounce/moves/index.md`, `bounce/camera/index.md`, `audio_tools/index.md`,
  `rbx/index.md` — file maps (pure-Python baseline; no Rust engine upstream).
- `bounce/STORY_PIPELINE.md` — house staging rules (read before touching staging).
- `CLAUDE.md` — original user-facing tone rules.
- tools/ — `tools/pack_base.py` / `tools/pack_story.py` build the Kaggle base dataset and small
  per-story patch zips (see `docs/kaggle_workflow.md`).
- scripts/ — `scripts/kaggle_render.py` (Kaggle orchestrator) + `scripts/_progress.py` (text progress bar);
  run from `kaggle_render.ipynb` (see `docs/kaggle_workflow.md`).

## Visual Quality Rules
- No flat single-colour default materials: use PBR (Base Color + Roughness + subtle Noise/Bump).
- Buildings and props get a small Bevel (2 segments) for edge highlights.
- Lighting rig per look: warm key + soft cool fill + rim/back light; fog enabled unless the look is exterior-noon.
- Prefer curated CC0 PBR/GLB assets in `assets_ext/public` + procedural detail over downloading new low-poly packs every story.
- Contact shadows go under static props only; dynamic actors rely on EEVEE soft shadows + AO.

## Reporting
State what changed, which files, which commands ran, and what still fails.
