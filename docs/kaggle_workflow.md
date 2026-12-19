# Kaggle workflow — base dataset + small story zip

Shared assets live in one base dataset; each story is a small patch zip. Rendering runs on
Kaggle with Blender 4.5 LTS / EEVEE Next on dual T4, all intermediates in `/kaggle/tmp`
(fast disk), final `out.mp4` copied to `/kaggle/working` for download.

## 1. Build the base dataset once (laptop)

```bash
python3 tools/pack_base.py --dry-run     # preview entries + total size
python3 tools/pack_base.py               # writes dist/tse-base/ + manifest.json
```

Packed layout keeps repo-relative paths: `assets/`, `assets_ext/`, `bounce/render/setlib/`,
`bounce/core/sets.json`, `bounce/core/props.json`. Idempotent (size+sha256 skip); missing
optional entries go in `manifest.json` `missing_optional`.

## 2. Upload the base dataset to Kaggle

Create a Kaggle Dataset named **`tse-base`** and upload the contents of `dist/tse-base/`
(~750-770 MB raw). It mounts read-only at `/kaggle/input/tse-base/`.

## 3. Author and pack each story (laptop)

```bash
python3 make_video.py new my_story --script my_script.txt
# stage plan.json, then generate narration:
python3 make_video.py voice my_story
python3 tools/pack_story.py my_story --base dist/tse-base
```

`pack_story.py` validates the clip name via `make_video.clip_dir` and packs only the clip
(plan.json, story.py, timings.json, audio/vo.wav, music/captions if present). Excluded:
`frames/`, `segs/`, `silent.mp4`, `out.mp4`, `bake.json`, `*.log`, `__pycache__/`.
Outputs: `dist/story_<name>.zip` (target <30 MB) and `dist/story_<name>/story_manifest.json`.
Add `--strict` to exit 2 if a referenced avatar is missing from the base manifest.

## 4. Upload the story zip to Kaggle

Create a Dataset named `story-<name>` containing `story_<name>.zip`.
Attach both `tse-base` and `story-<name>` to the notebook.

## 5. Run the notebook

1. Open `kaggle_render.ipynb`.
2. Set `STORY = "<name>"` (adjust `BASE` / `STORY_ZIP` if needed).
3. Run All. The notebook clones the repo into `/kaggle/tmp/tse/repo`, installs requirements,
   and calls `scripts/kaggle_render.py`.
4. The orchestrator validates paths, extracts base assets via dir-level symlinks (no 750 MB
   copy), extracts the story zip, installs Blender 4.5 LTS if missing, runs `make_video.py
   check` (must report 0 problems), then renders with `make_video.py final` on EEVEE Next
   with dual-T4 parallel segments.
5. A plain-text progress bar updates every ~2s:
   `[TSE 3/24 seg | 45/112 fr | 0.62 s/fr | ETA 12:34 | el 01:23 | GPU 78%/82% | RAM 6.1/12.7G | tmp 12.3/60.0G]`
   (no HTML, no ipywidgets; `clear_output(wait=True)+print` in Jupyter, `\r` in a terminal).
6. On completion `out_<name>.mp4` is copied to `/kaggle/working/` and shown in cell 3.

## Environment variables

| var | default | meaning |
|---|---|---|
| `TSE_WORK_DIR` | `/kaggle/tmp/tse` | fast intermediate work dir (repo, blender, frames) |
| `TSE_BLENDER_BIN` | unset | existing Blender 4.5 LTS binary (used by `--skip-blender-install`) |
| `TSE_LINK_BASE` | `1` | `1` = dir-level symlink base assets, `0` = copy (`--no-symlink` forces copy) |
| `KAGGLE_GPUS` | `0,1` | comma list of GPUs passed to child render processes |
| `TSE_BLENDER_URL` | official 4.5.3 tarball | override Blender download URL |

## Expected times

- Setup (clone, pip, extract/symlink, Blender install/check): ~3 min.
- Render: 25-40 min for a 115s 1080p story on T4×2 with EEVEE Next (TAA 24, volumetric 32).
- First real Kaggle render will confirm actual seconds/frame.

## What cannot be tested locally

- Blender 4.5 LTS download/install (needs internet + `/kaggle/tmp` writable).
- Actual Blender/EEVEE render (needs GPU + Blender 4.5).
- `nvidia-smi` GPU monitoring (needs GPU; `read_gpu_stats()` returns `[]` gracefully).
- `/kaggle/input` and `/kaggle/working` mounts (need Kaggle runtime).

Local checks that do run: `python3 -m py_compile scripts/_progress.py scripts/kaggle_render.py`,
`python3 scripts/_progress.py --test`, `python3 scripts/kaggle_render.py --self-test`,
`python3 scripts/kaggle_render.py --dry-run ...` with fake base/zip fixtures.
