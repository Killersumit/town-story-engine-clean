"""Pack one story clip into a small patch zip for Kaggle (base assets come from tse-base).

    python3 tools/pack_story.py <clip_name> [--clip-root bounce/clips] [--out dist/]
                                [--base dist/tse-base] [--verify-only] [--strict]

Validates the clip name with make_video.clip_dir (no duplicated validator). Packs the clip folder
contents into dist/story_<clip_name>.zip, excluding regenerated outputs: frames/, segs/,
silent.mp4, out.mp4, bake.json, *.log, __pycache__/. Writes dist/story_<clip_name>/story_manifest.json.

If --base is given, or dist/tse-base exists by default, every avatar referenced by plan.json
cast (and extras) is checked against <base>/manifest.json under assets/avatars_classic/<avatar>/.
Missing referenced avatars: with --strict exit 2 before writing anything; otherwise warn and continue.
--verify-only runs the checks and prints the report without creating the zip or manifest.
"""
import argparse
import hashlib
import json
import os
import sys
import zipfile
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import make_video  # noqa: E402  (reuse clip_dir validation)

EXCLUDE_TOP_DIRS = {"frames", "segs"}
EXCLUDE_DIRS = {"__pycache__"}
EXCLUDE_NAMES = {"silent.mp4", "out.mp4", "bake.json"}
MAX_ZIP_BYTES = 30 * 1024 * 1024


def fmt_size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return "%.1f %s" % (n, unit) if unit != "B" else "%d B" % n
        n /= 1024.0


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def keep_file(rel):
    parts = rel.replace("\\", "/").split("/")
    if parts[0] in EXCLUDE_TOP_DIRS:
        return False
    if any(p in EXCLUDE_DIRS for p in parts[:-1]):
        return False
    name = parts[-1]
    if name in EXCLUDE_NAMES or name.endswith(".log"):
        return False
    return True


def clip_files(clip_dir):
    found = []
    for dirpath, dirnames, filenames in os.walk(clip_dir):
        dirnames[:] = sorted(d for d in dirnames if d not in EXCLUDE_DIRS and d not in EXCLUDE_TOP_DIRS)
        for name in sorted(filenames):
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, clip_dir).replace(os.sep, "/")
            if keep_file(rel):
                found.append(rel)
    found.sort()
    return found


def _avatar_names(value, out):
    """Accept role->avatar dicts, lists of names/dicts, or single entries with avatar/name."""
    if isinstance(value, str):
        if value.strip():
            out.append(value.strip())
    elif isinstance(value, dict):
        if isinstance(value.get("avatar"), str):
            out.append(value["avatar"].strip())
        else:
            for v in value.values():
                _avatar_names(v, out)
    elif isinstance(value, (list, tuple)):
        for v in value:
            _avatar_names(v, out)


def load_plan(clip_dir):
    pp = os.path.join(clip_dir, "plan.json")
    if not os.path.isfile(pp):
        return {}
    with open(pp, encoding="utf8") as f:
        return json.load(f)


def referenced_avatars(plan):
    seen, out = set(), []
    names = []
    _avatar_names(plan.get("cast", {}), names)
    _avatar_names(plan.get("extras", []), names)
    for n in names:
        if n not in seen:
            seen.add(n)
            out.append(n)
    return out


def resolve_base(base_arg):
    if base_arg:
        p = base_arg if os.path.isabs(base_arg) else os.path.join(ROOT, base_arg)
        return p
    cand = os.path.join(ROOT, "dist", "tse-base")
    return cand if os.path.isdir(cand) else None


def verify_against_base(base_dir, avatars):
    """Returns (base_checked, missing, error_message). Missing manifest is a hard error if base was chosen."""
    manifest_path = os.path.join(base_dir, "manifest.json") if base_dir else None
    if not base_dir or not os.path.isfile(manifest_path):
        return False, [], None
    try:
        with open(manifest_path, encoding="utf8") as f:
            manifest = json.load(f)
    except (OSError, ValueError) as e:
        return False, [], "cannot read base manifest %s: %s" % (manifest_path, e)
    paths = [str(entry.get("path", "")) for entry in manifest.get("files", [])]
    missing = []
    for av in avatars:
        prefix = "assets/avatars_classic/%s/" % av
        if not any(p.startswith(prefix) for p in paths):
            missing.append(av)
    return True, missing, None


def main():
    ap = argparse.ArgumentParser(description="Pack one story clip into a small patch zip.")
    ap.add_argument("clip_name")
    ap.add_argument("--clip-root", default=os.path.join("bounce", "clips"))
    ap.add_argument("--out", default=os.path.join("dist") + os.sep)
    ap.add_argument("--base", default=None, help="base dataset folder with manifest.json (default dist/tse-base if present)")
    ap.add_argument("--verify-only", action="store_true", help="verify and report only; do not create zip/manifest")
    ap.add_argument("--strict", action="store_true", help="exit 2 if referenced avatars are missing from base")
    a = ap.parse_args()

    validated = make_video.clip_dir(a.clip_name)     # exits with a clear message on bad names
    clip_root = a.clip_root if os.path.isabs(a.clip_root) else os.path.join(ROOT, a.clip_root)
    clip_dir = os.path.join(clip_root, os.path.basename(validated))
    if not os.path.isdir(clip_dir):
        sys.exit("clip folder not found: %s" % clip_dir)

    files = clip_files(clip_dir)
    plan = load_plan(clip_dir)
    avatars = referenced_avatars(plan)
    base_dir = resolve_base(a.base)
    base_checked, missing, err = verify_against_base(base_dir, avatars)
    if err:
        sys.exit(err)
    if a.base and base_dir and not os.path.isfile(os.path.join(base_dir, "manifest.json")):
        sys.exit("base manifest not found: %s" % os.path.join(base_dir, "manifest.json"))

    via = base_dir if base_checked else "skipped (no base manifest found)"
    print("clip: %s" % a.clip_name)
    print("dir:  %s" % clip_dir)
    print("files to pack: %d (%s)" % (len(files), fmt_size(sum(os.path.getsize(os.path.join(clip_dir, r)) for r in files))))
    print("referenced avatars: %s" % (", ".join(avatars) if avatars else "(none)"))
    print("base check: %s" % via)
    if base_checked:
        if missing:
            print("MISSING from base: %s" % ", ".join(missing))
            if a.strict:
                sys.exit(2)
            print("WARNING: referenced avatars missing from base; continuing without --strict")
        else:
            print("all referenced avatars found in base")

    if a.verify_only:
        print("verify-only: no zip or manifest written")
        return 0

    out_dir = a.out if os.path.isabs(a.out) else os.path.join(ROOT, a.out)
    os.makedirs(out_dir, exist_ok=True)
    zname = "story_%s.zip" % a.clip_name
    zpath = os.path.join(out_dir, zname)
    entries = []
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for rel in files:
            full = os.path.join(clip_dir, rel.replace("/", os.sep))
            with open(full, "rb") as f:
                data = f.read()
            zf.writestr(rel, data)
            entries.append({"path": rel, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()})

    zsize = os.path.getsize(zpath)
    total_raw = sum(e["size"] for e in entries)
    manifest = {
        "clip": a.clip_name,
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "zip": zname,
        "zip_size": zsize,
        "total_bytes": total_raw,
        "files": entries,
        "base_checked": base_checked,
        "referenced_assets_found_in_base": bool(base_checked and not missing),
        "missing_referenced_assets": missing,
    }
    mdir = os.path.join(out_dir, "story_%s" % a.clip_name)
    os.makedirs(mdir, exist_ok=True)
    mpath = os.path.join(mdir, "story_manifest.json")
    with open(mpath, "w", encoding="utf8") as f:
        json.dump(manifest, f, indent=2)

    print("zip: %s (%s, %d files, raw %s)" % (zpath, fmt_size(zsize), len(entries), fmt_size(total_raw)))
    if zsize > MAX_ZIP_BYTES:
        print("WARNING: zip is over 30 MB (%s)" % fmt_size(zsize))
        biggest = sorted(entries, key=lambda e: e["size"], reverse=True)[:5]
        print("biggest offenders:")
        for e in biggest:
            print("  %10s  %s" % (fmt_size(e["size"]), e["path"]))
    print("manifest: %s" % mpath)
    return 0


if __name__ == "__main__":
    sys.exit(main())
