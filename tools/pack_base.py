"""Pack the shared base asset dataset for Kaggle (one upload, mounted read-only).

    python3 tools/pack_base.py [--out dist/tse-base] [--include <dir> ...] [--dry-run]

Copies the curated shared assets into <out>/ preserving repo-relative paths so the notebook can mount
the dataset at /kaggle/input/tse-base/ and read assets/..., assets_ext/..., bounce/render/setlib/...,
bounce/core/sets.json and bounce/core/props.json at the same relative paths the repo uses.

Writes <out>/manifest.json: {version, generated_utc, files:[{path,size,sha256}], total_bytes,
missing_optional}. Missing curated entries are recorded in missing_optional, never fatal.

Idempotent: files already present in <out> with the same size and sha256 are skipped.
--dry-run prints the per-entry file counts/sizes and total estimate without copying or hashing.
"""
import argparse
import hashlib
import json
import os
import shutil
import sys
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DEFAULT_INCLUDES = [
    # shared assets read by the renderer / blender / audio mix
    "assets/avatars_classic",
    "assets/sfx",
    "assets/fonts",
    "assets/textures",
    "assets/models",
    "assets/anims",
    "assets/generated",
    "assets/cache",              # Roblox .bin cache (optional at render time, included when present)
    "assets_ext/public",         # curated CC0 PBR/GLB packs
    # metadata + set library referenced by bounce/core and bounce/render
    "bounce/render/setlib",
    "bounce/core/sets.json",
    "bounce/core/props.json",
]

SKIP_DIRS = {"__pycache__", ".git"}
SKIP_FILES = {".DS_Store"}
SKIP_SUFFIXES = (".pyc", ".pyo")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def fmt_size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return "%.1f %s" % (n, unit) if unit != "B" else "%d B" % n
        n /= 1024.0


def iter_entry(rel_entry):
    """Yield (relative_posix_path, absolute_path) for a curated file or directory (relative to ROOT)."""
    src = os.path.join(ROOT, rel_entry)
    if os.path.isfile(src):
        yield rel_entry.replace(os.sep, "/"), src
        return
    if not os.path.isdir(src):
        return
    for dirpath, dirnames, filenames in os.walk(src):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            if name in SKIP_FILES or name.endswith(SKIP_SUFFIXES):
                continue
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, ROOT).replace(os.sep, "/")
            yield rel, full


def resolve_entries(extra):
    entries = list(DEFAULT_INCLUDES)
    for inc in extra or []:
        inc = inc.replace("\\", "/").strip("/")
        if inc and inc not in entries:
            entries.append(inc)
    return entries


def main():
    ap = argparse.ArgumentParser(description="Pack shared base assets into a Kaggle dataset folder.")
    ap.add_argument("--out", default=os.path.join("dist", "tse-base"),
                    help="output folder (default dist/tse-base)")
    ap.add_argument("--include", action="append", default=[], metavar="DIR",
                    help="extra repo-relative dir/file to include (repeatable)")
    ap.add_argument("--dry-run", action="store_true", help="print what would be packed, copy nothing")
    a = ap.parse_args()

    out = a.out if os.path.isabs(a.out) else os.path.join(ROOT, a.out)
    entries = resolve_entries(a.include)

    missing_optional = []
    planned = []          # (rel_posix, abs_src)
    summary = []          # (entry, count, bytes)
    for entry in entries:
        p = os.path.join(ROOT, entry)
        if not (os.path.isfile(p) or os.path.isdir(p)):
            missing_optional.append(entry)
            summary.append((entry, 0, 0, True))
            continue
        files = list(iter_entry(entry))
        total = sum(os.path.getsize(full) for _, full in files)
        summary.append((entry, len(files), total, False))
        planned.extend(files)

    total_bytes = sum(item[2] for item in summary)

    if a.dry_run:
        print("[dry-run] would pack into %s:" % out)
        for entry, count, size, missing in summary:
            if missing:
                print("  MISSING (optional) %-28s" % entry)
            else:
                print("  %-28s %5d files  %10s" % (entry, count, fmt_size(size)))
        print("\n  total: %d files, %s" % (len(planned), fmt_size(total_bytes)))
        print("  missing_optional: %s" % (", ".join(missing_optional) if missing_optional else "[]"))
        return 0

    os.makedirs(out, exist_ok=True)
    copied = skipped = 0
    manifest_files = []
    for rel, src in planned:
        dst = os.path.join(out, rel.replace("/", os.sep))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        size = os.path.getsize(src)
        digest = sha256_file(src)
        reuse = (os.path.isfile(dst) and os.path.getsize(dst) == size
                 and sha256_file(dst) == digest)
        if reuse:
            skipped += 1
        else:
            shutil.copy2(src, dst)
            copied += 1
        manifest_files.append({"path": rel, "size": size, "sha256": digest})

    manifest = {
        "version": 1,
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "files": manifest_files,
        "total_bytes": sum(f["size"] for f in manifest_files),
        "missing_optional": missing_optional,
    }
    with open(os.path.join(out, "manifest.json"), "w", encoding="utf8") as f:
        json.dump(manifest, f, indent=2)

    print("packed %d files (%s) -> %s" % (len(manifest_files), fmt_size(manifest["total_bytes"]), out))
    print("copied %d, skipped %d unchanged (size+sha256)" % (copied, skipped))
    if missing_optional:
        print("missing_optional: " + ", ".join(missing_optional))
    print("manifest: " + os.path.join(out, "manifest.json"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
