# Kaggle workflow — base dataset + small story patch zips

The old flow uploaded a 220-300 MB zip per story (every shared asset bundled). Now shared assets
live in one base dataset and each story ships only its clip folder (<30 MB target).

## 1. Build the base dataset once (laptop)

```bash
python3 tools/pack_base.py --dry-run     # preview entries + total size
python3 tools/pack_base.py               # writes dist/tse-base/ and dist/tse-base/manifest.json
```

Packed layout keeps repo-relative paths:
`assets/avatars_classic/`, `assets/sfx/`, `assets/fonts/`, `assets/textures/`, `assets/models/`,
`assets/anims/`, `assets/generated/`, `assets/cache/`, `assets_ext/public/`,
`bounce/render/setlib/`, `bounce/core/sets.json`, `bounce/core/props.json`.
Idempotent: unchanged files (size+sha256 match) are skipped. Missing entries are listed in
`manifest.json` `missing_optional` and never fail the run.

## 2. Upload the base dataset to Kaggle

Create a Kaggle Dataset named **`tse-base`** and upload the contents of `dist/tse-base/`
(roughly 750-770 MB raw). It is mounted read-only at `/kaggle/input/tse-base/` in notebooks.

## 3. Author and pack each story (laptop)

```bash
python3 make_video.py new my_story --script my_script.txt
# stage plan.json, then generate narration:
python3 make_video.py voice my_story
python3 tools/pack_story.py my_story --base dist/tse-base
```

`pack_story.py` validates the clip name via `make_video.clip_dir`, packs only the clip contents
(plan.json, story.py, timings.json, audio/vo.wav, audio/music.* if present, captions.json if
present, plus any other non-regenerated file). Excluded: `frames/`, `segs/`, `silent.mp4`,
`out.mp4`, `bake.json`, `*.log`, `__pycache__/`.

Outputs:
- `dist/story_<name>.zip` — upload this to Kaggle (target <30 MB; warns with biggest files over).
- `dist/story_<name>/story_manifest.json` — file hashes/sizes, zip size, base verification result.

Base verification checks every avatar in `plan.json` `cast` (and `extras`) exists under
`assets/avatars_classic/` in the base manifest. Default behavior: warn and continue. Add
`--strict` to exit 2 on missing avatars; add `--verify-only` to check without writing files.

## 4. Upload the story zip to Kaggle

Create a Dataset (or notebook input) named `story-<name>` containing `story_<name>.zip`.
Keep the base dataset attached to the notebook too.

## 5. Run the notebook (Phase 6b)

1. Mount base at `/kaggle/input/tse-base/` and story at `/kaggle/input/story-<name>/`.
2. Extract both into `/kaggle/tmp/` preserving paths (base first, then story over it).
3. Run `python3 make_video.py check <name>`, then `preview`, then `final` on EEVEE Next
   (two-process GPU setup per `docs/render_eevee.md`), producing `out.mp4`.

Quick local sanity check before upload (no Blender): `--verify-only` plus `make_video.py check`.

## Notes

- `assets_ext/public/` is expected at that exact relative path under `/kaggle/tmp/` after the base
  extract; `pack_base.py` preserves it.
- `assets/cache/` holds Roblox `.bin` files. Bundled avatars/sets already use prebuilt files in
  `assets/` and do not need cache entries at render time; only fetching new Roblox ids needs the
  cache (or `ROBLOX_API_KEY`), and reports a clear `NeedKey` error rather than corrupting output.
- Expected sizes: base ~750-770 MB raw (upload once), per-story zip well under 30 MB
  (audio + plan/story/timings dominate), final render outputs are regenerated on Kaggle.
- Never upload `assets_ext/` or `assets/cache/` inside a story zip; they belong to the base only.
