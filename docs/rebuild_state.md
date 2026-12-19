# Rebuild state

- Repo: https://github.com/CocajolaOffical/town-story-engine
- Upstream commit: `709befbdfc002d8065014fffa1e86fe174f5b930` (2026-11-27)
- Worktree: `town-story-engine-clean/` (pure-Python baseline; upstream has no Rust engine)
- Blender target: **4.5 LTS** (exact)
- Target engine ID: **BLENDER_EEVEE_NEXT** (helper falls back to `BLENDER_EEVEE` on Blender 5.x)
- Phase 1 commit: `94a9eeb` "Phase 1: clean bootstrap docs and indexes"
- Current phase: **Phase 6b done — project rebuild complete**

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
     4c `tools/plan_story.py` split done (thin facade 86 lines + `plan_cues/plan_verbs/plan_interact/
     plan_extras/plan_shots/plan_beat.py`, all <=400; API snapshot equal, demo SEGMENTS + baked beats
     identical, every verb probed before/after; call sites unchanged);
     4d `camera/shots.py` split done (thin facade 63 lines + `shots_presets/shots_math/shots_frame/
     shots_checks/shots_builders/shots_beats/shots_transitions.py`, all <=400; API snapshot equal,
     37 behavior probes identical, call sites unchanged);
     next: bug-fix pass, then Kaggle. (done)
5. Audio / pack: voice, mix, captions, packaging cleanup. (bug-fix pass done; lean story pack done in 6a)
6. Kaggle notebook: two-process EEVEE Next on 4.5 LTS (see `docs/render_eevee.md`). (done: Phase 6b —
   `kaggle_render.ipynb` 3 cells, `scripts/kaggle_render.py` orchestrator, `scripts/_progress.py` text
   progress bar with GPU/RAM/disk stats, dir-level base symlinks, dual-T4 jobs, rewritten `kaggle_workflow.md`)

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
- Phase 4c `tools/plan_story.py` split: `/tmp/plan_api_before.json` vs `/tmp/plan_api_after.json` equal except
  the `__module__` of re-exported functions/classes (now their `plan_*` home); 42 public / 52 total module
  names, signatures, docstrings, constants, demo `load()` SEGMENTS and all 5 demo beat `bake(24)` digests
  identical. 14 synthetic clips covering every verb/option produce identical bakes (or identical errors)
  before/after. No call sites changed (`make_video.py` generated story.py and `bounce/scenes/bugtest.py`
  `P.bug_to`/`P.fly_to` still work through the facade). `BELLY` (mutable module global toggled by
  `plan.json` "belly") now lives in `plan_extras`; nothing outside reads `plan_story.BELLY`.
  Submodules use dual `if __package__:` sibling imports (same pattern as `render/sets*.py`); no circular imports.
  `bounce/tools/` now has no file over 400 lines.
- Phase 4d `bounce/camera/shots.py` split: `/tmp/shots_api_before.json` vs `/tmp/shots_api_after.json` equal
  (31 public + 26 private names, signatures/docstrings, constants incl. full P tables, 37 behavior probes covering all
  plan_shots/plan_story sizes/heights/moves, follow/backing/ots/whip/fly, punch/shout/kick/slap/jolt/counter/
  crash/dutch/jerk/shake/handheld, on and check). `bounce/camera/` has no file over 400 lines. Dependency order
  is acyclic: presets -> math -> frame -> checks -> builders -> beats/transitions -> facade; call sites unchanged.
- Phase 6a lean story pack: `tools/pack_base.py` builds the single shared base dataset (`dist/tse-base/`
  with manifest.json, idempotent size+sha256 skip, optional missing dirs reported, `--dry-run`), and
  `tools/pack_story.py` packs only one clip folder into a small zip with base avatar verification
  (default warn+continue, `--strict` exit 2, `--verify-only` report only) and a story_manifest.json.
  Sees `docs/kaggle_workflow.md`. Next: Phase 6b Kaggle notebook rewrite.
- Phase 6b Kaggle notebook + orchestrator: `scripts/kaggle_render.py` (validate, clone/pull repo, pip install,
  base asset dir-level symlinks for assets/assets_ext and per-file symlinks/copies for bounce/render/setlib and
  bounce/core, story zip extract, Blender 4.5 LTS detect/install, `make_video.py check` parsed for 0 problems,
  final render with live 2s poll of seg frames/bake.json against globbed frame counts, GPU/RAM/disk stats,
  copy out.mp4 to /kaggle/working); `scripts/_progress.py` has 3-arg `--test` self-test; `kaggle_render.ipynb`
  uses subprocess.call for live streaming and displays `/kaggle/working/out_<name>.mp4`. Old `kaggle_render.ipynb`
  was not present in repo/history, so Blender 4.5 install uses the official `download.blender.org` 4.5 LTS tarball
  (env `TSE_BLENDER_URL` overrides) and fails loudly unless version starts 4.5. Local tests pass: py_compile,
  progress `--test`, orchestrator `--self-test`, `--help`, dry-run with fake base/zip fixtures. First real Kaggle
  render will confirm actual seconds/frame; expect 25-40min for 115s. Blender install/render, nvidia-smi, and
  /kaggle mounts cannot be tested locally.
- Phase 5 bug-fix pass: `vo_prep.py` single alignment + single raw decode; `MUSIC_DB` default 21 in `mix.py` and
  `story_render.py`; 16 `json.load/dump(open(...))` patterns converted to `with open` in 5 files (`make_video.py`,
  `build_avatar.py`, `new_character.py`, `bounce/tools/vo_prep.py`, `bounce/tools/dub.py`); `shot_check.py` BACK
  docstring aligned to 70 deg code + `STORY_PIPELINE.md`; clip-name validator rejects path traversal in `clip_dir`;
  `requirements.txt` pinned (optional kokoro-onnx/faster-whisper commented); `audio_tools/tts.py` and `voice.py`
  marked legacy in headers and `audio_tools/index.md`. Verified with `py_compile` on all touched Python files and
  `python3 make_video.py --help` exit 0.
