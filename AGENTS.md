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

## Where to look
- `docs/rebuild_state.md` — commit hash, phases, current phase.
- `docs/render_eevee.md` — engine-ID helper, EEVEE Next settings, env vars, Kaggle test notes.
- `bounce/core/index.md`, `bounce/render/index.md`, `bounce/tools/index.md`,
  `bounce/moves/index.md`, `bounce/camera/index.md`, `audio_tools/index.md`,
  `rbx/index.md` — file maps (pure-Python baseline; no Rust engine upstream).
- `bounce/STORY_PIPELINE.md` — house staging rules (read before touching staging).
- `CLAUDE.md` — original user-facing tone rules.

## Reporting
State what changed, which files, which commands ran, and what still fails.
