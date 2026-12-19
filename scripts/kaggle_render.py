#!/usr/bin/env python3
"""Kaggle orchestrator: validate, setup /kaggle/tmp, symlink base, install Blender 4.5 LTS,
check + render with live text progress, copy out.mp4 to /kaggle/working."""
import argparse, importlib.util, json, os, re, shutil, subprocess, sys, tarfile, time, urllib.request, zipfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path: sys.path.insert(0, ROOT)
import make_video  # noqa: E402
from scripts._progress import ProgressBar, read_gpu_stats, read_ram_gb  # noqa: E402
REPO_URL = "https://github.com/Killersumit/town-story-engine-clean"
BLENDER_URL = os.environ.get(
    "TSE_BLENDER_URL", "https://download.blender.org/release/Blender4.5/blender-4.5.3-linux-x64.tar.xz")

def die(msg): print("ERROR: " + msg, file=sys.stderr, flush=True); sys.exit(2)
def warn(msg): print("WARNING: " + msg, flush=True)

def fmt_size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return ("%d %s" % (n, unit)) if unit == "B" else ("%.1f %s" % (n, unit))
        n /= 1024.0

def validate(a):
    try: make_video.clip_dir(a.story)
    except SystemExit as e: die("invalid story name: %s" % e)
    base = os.path.abspath(a.base); mpath = os.path.join(base, "manifest.json")
    if not os.path.isfile(mpath): die("base manifest not found: %s" % mpath)
    try:
        with open(mpath, encoding="utf8") as f: manifest = json.load(f)
    except (OSError, ValueError) as e: die("cannot read base manifest %s: %s" % (mpath, e))
    files = [str(x["path"]) for x in manifest.get("files", []) if x.get("path")]
    if not files: die("base manifest lists no files: %s" % mpath)
    zpath = os.path.abspath(a.story_zip)
    if not os.path.isfile(zpath): die("story zip not found: %s" % zpath)
    try:
        with zipfile.ZipFile(zpath) as zf: names = [n.replace("\\", "/") for n in zf.namelist()]
    except zipfile.BadZipFile as e: die("invalid story zip %s: %s" % (zpath, e))
    if "plan.json" not in names: die("story zip has no plan.json: %s" % zpath)
    if "audio/vo.wav" not in names: warn("story zip has no audio/vo.wav (render needs voice)")
    return base, files, zpath, names

def extract_base(base, files, repo, link=True):
    rels = [p.replace("\\", "/") for p in files]
    tops = sorted({r.split("/")[0] for r in rels
                   if r.split("/")[0] in ("assets", "assets_ext") and "/" in r})
    per_file = [r for r in rels if r.split("/")[0] not in tops]
    for top in tops:
        src, dst = os.path.join(base, top), os.path.join(repo, top)
        if not os.path.isdir(src): continue
        if link:
            if os.path.islink(dst) or os.path.isfile(dst): os.unlink(dst)
            elif os.path.isdir(dst): shutil.rmtree(dst)
            os.makedirs(os.path.dirname(dst), exist_ok=True); os.symlink(src, dst)
        else:
            if os.path.islink(dst): os.unlink(dst)
            os.makedirs(dst, exist_ok=True); shutil.copytree(src, dst, dirs_exist_ok=True)
    for rel in per_file:
        src, dst = os.path.join(base, rel), os.path.join(repo, rel)
        if not os.path.isfile(src): continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if os.path.lexists(dst): os.unlink(dst)
        if link: os.symlink(src, dst)
        else: shutil.copy2(src, dst)
    return len(files)

def extract_story(zip_path, dest):
    os.makedirs(dest, exist_ok=True); count = 0
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            if info.is_dir(): continue
            name = info.filename.replace("\\", "/")
            if name.startswith("/") or ".." in name.split("/"): die("unsafe path in story zip: %s" % name)
            out = os.path.join(dest, *name.split("/"))
            os.makedirs(os.path.dirname(out), exist_ok=True)
            with zf.open(info) as src, open(out, "wb") as dst: shutil.copyfileobj(src, dst)
            count += 1
    return count

def find_blender(root):
    if os.path.isfile(root) and os.access(root, os.X_OK): return root
    for dirpath, _, files in (os.walk(root) if os.path.isdir(root) else []):
        cand = os.path.join(dirpath, "blender")
        if "blender" in files and os.access(cand, os.X_OK): return cand
    return None

def check_blender(exe):
    if not exe or not os.path.isfile(exe):
        die("Blender binary not found: %r (set TSE_BLENDER_BIN or --work-dir)" % exe)
    try:
        r = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=30)
        m = re.search(r"Blender\s+([\d.]+)", (r.stdout or "") + (r.stderr or ""))
    except Exception as e: die("cannot run Blender %s: %s" % (exe, e))
    ver = m.group(1) if m else ""
    if not ver: die("Blender at %s did not report a version" % exe)
    if not ver.startswith("4.5"): die("Blender 4.5 LTS required, found %s at %s" % (ver, exe))
    return ver

def install_blender(work):
    root = os.path.join(work, "blender"); exe = find_blender(root)
    if exe: print("Blender %s detected at %s" % (check_blender(exe), exe), flush=True); return exe
    env_bin = os.environ.get("TSE_BLENDER_BIN") or os.environ.get("BLENDER_BIN")
    if env_bin and os.path.isfile(env_bin): print("Blender %s at %s" % (check_blender(env_bin), env_bin), flush=True); return env_bin
    os.makedirs(root, exist_ok=True); tar_path = os.path.join(work, "blender.tar.xz")
    print("Installing Blender 4.5 LTS from %s" % BLENDER_URL, flush=True)
    bar = ProgressBar(label="Installing Blender 4.5 LTS", total=None, unit="MB")
    t0 = last = time.time(); got = 0
    try:
        with urllib.request.urlopen(BLENDER_URL, timeout=60) as resp, open(tar_path, "wb") as out:
            size = resp.headers.get("Content-Length")
            if size: bar.total = float(size) / 1048576.0
            while True:
                chunk = resp.read(1024 * 1024)
                if not chunk: break
                out.write(chunk); got += len(chunk); now = time.time()
                if now - last >= 1.0:
                    speed = (got / 1048576.0) / max(1e-6, now - t0)
                    bar.update(got / 1048576.0, extra="download %.0fMB/s" % speed); last = now
        bar.finish(extra="download complete")
        with tarfile.open(tar_path, "r:xz") as tf: tf.extractall(root)
    except Exception as e: die("Blender download/install failed: %s" % e)
    finally:
        if os.path.isfile(tar_path): os.remove(tar_path)
    exe = find_blender(root)
    if not exe: die("Blender binary not found after extracting into %s" % root)
    print("Blender %s installed at %s" % (check_blender(exe), exe), flush=True)
    return exe

def expected_frames(clip):
    try:
        sp = os.path.join(clip, "story.py")
        spec = importlib.util.spec_from_file_location("tse_story_" + os.path.basename(clip), sp)
        mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); out = []
        for seg in mod.SEGMENTS:
            f0, f1 = mod.frames_of(seg[1], seg[2]); out.append(max(0, f1 - f0))
        return out or None
    except Exception as e:
        warn("cannot precompute expected frames from story.py (%s); using bake.json" % e)
        return None

def scan(clip, expected):
    segroot = os.path.join(clip, "segs"); counts = {}
    if os.path.isdir(segroot):
        for name in os.listdir(segroot):
            if name.isdigit():
                fdir = os.path.join(segroot, name, "frames"); n = 0
                if os.path.isdir(fdir):
                    n = sum(1 for fn in os.listdir(fdir) if fn.lower().endswith((".jpg", ".jpeg", ".png")))
                counts[int(name)] = n
    exp = list(expected or [])
    for i in sorted(counts):
        try:
            with open(os.path.join(segroot, str(i), "bake.json"), encoding="utf8") as f:
                baked = len(json.load(f).get("frames", []))
        except Exception: baked = 0
        if baked:
            while len(exp) <= i: exp.append(0)
            exp[i] = baked
    total_segs = len(expected) if expected else (max(counts) + 1 if counts else 0)
    done_frames = sum(counts.values()); total_frames = sum(exp) if any(exp) else done_frames
    segs_done, incomplete = 0, []
    for i in range(total_segs):
        c, e = counts.get(i, 0), (exp[i] if i < len(exp) else 0)
        if e and c >= e: segs_done += 1
        else: incomplete.append(i)
    cur = next((i for i in incomplete if counts.get(i, 0) > 0), incomplete[0] if incomplete else 0)
    cur_tot = exp[cur] if cur < len(exp) else 0; cur_fr = min(counts.get(cur, 0), cur_tot) if cur_tot else counts.get(cur, 0)
    return dict(segs_done=segs_done, total_segs=total_segs, cur_idx=cur + 1, cur_fr=cur_fr,
                cur_tot=cur_tot, frames_done=done_frames, total_frames=total_frames, counts=counts)

def missing_segments(clip, expected):
    if not expected: return None
    counts = scan(clip, expected)["counts"]
    return [i for i, e in enumerate(expected) if counts.get(i, 0) < e]

def build_cmd(kind, repo, clip, a, expected):
    mv = os.path.join(repo, "make_video.py"); sr = os.path.join(repo, "bounce", "tools", "story_render.py")
    if kind == "final" and a.samples is None and not a.resume:
        return [sys.executable, mv, "final", a.story, "--jobs", str(a.jobs)]
    if kind == "preview" and a.samples is None and not a.resume:
        return [sys.executable, mv, "preview", a.story]
    if kind == "preview":
        return [sys.executable, sr, clip, "--res", "540x960", "--samples",
                str(a.samples or 8), "--quality", "preview", "--jobs", str(a.jobs)]
    if a.resume:
        missing = missing_segments(clip, expected)
        if missing == []: return [sys.executable, mv, "post", a.story]
        cmd = [sys.executable, sr, clip, "--res", "1080x1920", "--samples", str(a.samples or 24), "--quality", "final", "--jobs", str(a.jobs)]
        if missing: cmd += ["--segs", ",".join(str(i) for i in missing)]
        return cmd
    return [sys.executable, sr, clip, "--res", "1080x1920", "--samples", str(a.samples), "--quality", "final", "--jobs", str(a.jobs)]

def track(cmd, cwd, env, clip, expected, peaks):
    bar = ProgressBar(label="", total=len(expected) if expected else None, unit="seg")
    proc = subprocess.Popen(cmd, cwd=cwd, env=env)  # inherit stdout/stderr: live stream
    t0, phases = time.time(), set(); st = scan(clip, expected)
    while proc.poll() is None:
        st = scan(clip, expected)
        if st["total_segs"]: bar.total = st["total_segs"]
        elapsed = time.time() - t0; fd, tf = st["frames_done"], st["total_frames"]
        rate = (elapsed / fd) if fd else None; eta = (max(0, tf - fd) * rate) if (rate is not None and tf) else None
        bar.update(st["segs_done"], extra="%d/%d fr" % (st["cur_fr"], st["cur_tot"]),
                   rate=rate if rate is not None else 0.0, eta=eta)
        for g in read_gpu_stats(): peaks["vram"] = max(peaks["vram"], g[1])
        peaks["ram"] = max(peaks["ram"], read_ram_gb()[0])
        if "Post-processing" not in phases and st["total_segs"] and st["segs_done"] >= st["total_segs"]:
            phases.add("Post-processing"); print("\nPost-processing", flush=True)
        if "Encoding audio" not in phases and os.path.exists(os.path.join(clip, "audio", "final_audio.wav")):
            phases.add("Encoding audio"); print("\nEncoding audio", flush=True)
        time.sleep(2)
    rc = proc.wait(); st = scan(clip, expected)
    bar.finish(extra="done" if rc == 0 else "failed"); print(); return rc, time.time() - t0, st

def dry_plan(a, base, files, names, link):
    work = os.path.abspath(a.work_dir); repo = os.path.join(work, "repo"); os.makedirs(repo, exist_ok=True)
    bexe = os.environ.get("TSE_BLENDER_BIN") or os.environ.get("BLENDER_BIN") or "<work>/blender"
    kinds = ["preview", "final"] if a.preview_first else (["preview"] if a.fast_preview else ["final"])
    clip = os.path.join(repo, "bounce", "clips", a.story)
    steps = [
        ("setup", "work-dir %s (repo %s)" % (work, repo)),
        ("clone", "clone %s if .git missing, else git pull --ff-only" % REPO_URL),
        ("pip", "install -q -r %s" % os.path.join(repo, "requirements.txt")),
        ("extract base", "%d files from %s (%s)" % (len(files), base, "symlink" if link else "copy")),
        ("extract story", "%d files -> %s" % (len(names), clip)),
        ("install", "skip (use %s)" % bexe if a.skip_blender_install
         else "detect/install Blender 4.5 LTS at %s" % os.path.join(work, "blender")),
        ("check", "make_video.py check %s" % a.story),
    ]
    for kind in kinds: steps.append((kind, " ".join(build_cmd(kind, repo, clip, a, [1]))))
    steps.append(("output", os.path.abspath(a.output)))
    bar = ProgressBar(label="plan", total=len(steps), unit="steps", show_stats=False)
    for i, (key, val) in enumerate(steps, 1):
        print("[dry-run %d/%d] %-14s %s" % (i, len(steps), key, val), flush=True); bar.update(i, extra=key)
    print(); bar.finish(extra="no changes"); return 0

def self_test():
    import tempfile
    tmp = tempfile.mkdtemp(prefix="tse_selftest_", dir="/tmp")
    def put(p, t):
        os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "w", encoding="utf8").write(t)
    try:
        base = os.path.join(tmp, "base"); put(os.path.join(base, "assets/avatars_classic/ben/avatar.json"), '{"name": "ben"}'); put(os.path.join(base, "bounce/core/sets.json"), "{}")
        files = [{"path": "assets/avatars_classic/ben/avatar.json", "size": 16}, {"path": "bounce/core/sets.json", "size": 2}]
        put(os.path.join(base, "manifest.json"), json.dumps({"version": 1, "files": files}))
        zpath = os.path.join(tmp, "story_demo", "story_demo.zip"); os.makedirs(os.path.dirname(zpath), exist_ok=True)
        with zipfile.ZipFile(zpath, "w") as zf:
            zf.writestr("plan.json", json.dumps({"cast": {"ben": "ben"}, "beats": []})); zf.writestr("audio/vo.wav", b"RIFF0000")
            zf.writestr("story.py", "FPS=24\nSEGMENTS=[]\ndef frames_of(a, b):\n    return 0, 0\n")
        work = os.path.join(tmp, "work"); os.makedirs(os.path.join(work, "repo"))
        ns = argparse.Namespace(story="demo_fake", base=base, story_zip=zpath, work_dir=work,
                                output=None, samples=None, jobs=2, resume=False, fast_preview=False,
                                preview_first=False, dry_run=False, skip_blender_install=False,
                                no_symlink=False, self_test=True)
        base_p, pfiles, szp, names = validate(ns)
        assert pfiles == [x["path"] for x in files] and "plan.json" in names and "audio/vo.wav" in names
        repo = os.path.join(work, "repo"); extract_base(base_p, pfiles, repo, link=True)
        assert os.path.islink(os.path.join(repo, "assets")) and os.path.islink(os.path.join(repo, "bounce/core/sets.json"))
        assert not os.path.islink(os.path.join(repo, "bounce/core"))
        clip = os.path.join(repo, "bounce/clips/demo_fake")
        assert extract_story(szp, clip) == 3 and os.path.isfile(os.path.join(clip, "plan.json"))
        repo2 = os.path.join(tmp, "repo2"); os.makedirs(repo2); extract_base(base_p, pfiles, repo2, link=False)
        assert not os.path.islink(os.path.join(repo2, "assets")) and os.path.isfile(os.path.join(repo2, "assets/avatars_classic/ben/avatar.json"))
        print("PASS"); return 0
    except Exception as e:
        print("FAIL: %s" % e); return 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

def run_flow(a, base, files, zpath):
    t_start = time.time(); work = os.path.abspath(a.work_dir); repo = os.path.join(work, "repo")
    os.makedirs(repo, exist_ok=True)
    if not os.path.isdir(os.path.join(repo, ".git")):
        print("Cloning %s" % REPO_URL, flush=True); r = subprocess.run(["git", "clone", "--depth", "1", REPO_URL, repo])
    else: r = subprocess.run(["git", "-C", repo, "pull", "--ff-only"])
    if r.returncode != 0: die("repo clone/pull failed (%d)" % r.returncode)
    req = os.path.join(repo, "requirements.txt")
    if os.path.isfile(req):
        print("Installing Python requirements...", flush=True)
        if subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-r", req]).returncode != 0:
            die("pip install failed")
    link = (not a.no_symlink and os.environ.get("TSE_LINK_BASE", "1").strip().lower() not in ("0", "false", "no", "off"))
    print("Extracting base assets (%d files)" % len(files), flush=True)
    extract_base(base, files, repo, link=link)
    clip = os.path.join(repo, "bounce", "clips", a.story)
    print("Extracted story %s (%d files)" % (a.story, extract_story(zpath, clip)), flush=True)
    if a.skip_blender_install:
        bexe = os.environ.get("TSE_BLENDER_BIN") or os.environ.get("BLENDER_BIN"); print("Using Blender %s at %s" % (check_blender(bexe), bexe), flush=True)
    else: bexe = install_blender(work)
    gpus = os.environ.get("KAGGLE_GPUS", ",".join(str(i) for i in range(max(1, a.jobs))))
    env = dict(os.environ, BLENDER=bexe, KAGGLE_GPUS=gpus)
    print("Checking story %s..." % a.story, flush=True)
    r = subprocess.run([sys.executable, os.path.join(repo, "make_video.py"), "check", a.story],
                       cwd=repo, env=env, capture_output=True, text=True)
    sys.stdout.write(r.stdout or ""); sys.stdout.flush()
    m = re.search(r"(\d+)\s+problem\(s\)", r.stdout or "")
    problems = int(m.group(1)) if m else None
    if r.returncode != 0 or problems != 0:
        die("check failed (rc=%s, problems=%s)\n%s" % (
            r.returncode, problems, (r.stderr or "")[-2000:]))
    print("check: 0 problems confirmed", flush=True)
    expected = expected_frames(clip)
    kinds = ["preview", "final"] if a.preview_first else (["preview"] if a.fast_preview else ["final"])
    peaks = {"ram": 0.0, "vram": 0.0}
    render_secs = 0.0; last_st = {"frames_done": 0, "total_frames": sum(expected) if expected else 0}
    for kind in kinds:
        cmd = build_cmd(kind, repo, clip, a, expected)
        print("Running: " + " ".join(cmd), flush=True)
        rc, secs, st = track(cmd, repo, env, clip, expected, peaks)
        if rc != 0: die("%s render failed (exit %d)" % (kind, rc))
        render_secs += secs; last_st = st
    out_src = os.path.join(clip, "out.mp4")
    if not os.path.isfile(out_src): die("render finished but out.mp4 missing: %s" % out_src)
    out_path = os.path.abspath(a.output); os.makedirs(os.path.dirname(out_path), exist_ok=True); shutil.copy2(out_src, out_path)
    frames = last_st["total_frames"] or last_st["frames_done"]
    avg = render_secs / max(1, frames * len(kinds))
    print("Done. out.mp4 = %s" % fmt_size(os.path.getsize(out_path)), flush=True)
    print("summary: total %.1f min | avg %.2f s/frame | peak RAM %.1fG | peak VRAM %.1fG | "
          "%d frames | %s" % ((time.time() - t_start) / 60.0, avg, peaks["ram"], peaks["vram"],
                              frames, out_path), flush=True)
    return 0

def main(argv=None):
    ap = argparse.ArgumentParser(description="Kaggle render orchestrator (EEVEE Next, Blender 4.5 LTS).")
    ap.add_argument("--story", default=None, help="story clip name (required unless --self-test)"); ap.add_argument("--base", default="/kaggle/input/tse-base", help="base dataset dir with manifest.json")
    ap.add_argument("--story-zip", default=None, help="story zip path"); ap.add_argument("--work-dir", default=os.environ.get("TSE_WORK_DIR", "/kaggle/tmp/tse"), help="fast work dir")
    ap.add_argument("--output", default=None, help="final mp4 (default /kaggle/working/out_<name>.mp4)"); ap.add_argument("--samples", type=int, default=None, help="pass --samples N to renderer")
    ap.add_argument("--jobs", type=int, default=2, help="parallel segments/GPUs (default 2)"); ap.add_argument("--resume", action="store_true", help="skip already-baked segments")
    ap.add_argument("--fast-preview", action="store_true", help="run preview instead of final"); ap.add_argument("--preview-first", action="store_true", help="run preview then final")
    ap.add_argument("--dry-run", action="store_true", help="validate paths and print plan only"); ap.add_argument("--skip-blender-install", action="store_true", help="use BLENDER_BIN / TSE_BLENDER_BIN")
    ap.add_argument("--no-symlink", action="store_true", help="copy base assets instead of symlinking"); ap.add_argument("--self-test", action="store_true", help="run validation/extraction self-test")
    a = ap.parse_args(argv)
    if a.self_test: return self_test()
    if not a.story: ap.error("--story is required (unless --self-test)")
    if a.story_zip is None: a.story_zip = "/kaggle/input/story-%s/story_%s.zip" % (a.story, a.story)
    if a.output is None: a.output = "/kaggle/working/out_%s.mp4" % a.story
    base, files, zpath, names = validate(a)
    if a.dry_run:
        link = (not a.no_symlink and os.environ.get("TSE_LINK_BASE", "1").strip().lower() not in ("0", "false", "no", "off"))
        return dry_plan(a, base, files, names, link)
    return run_flow(a, base, files, zpath)

if __name__ == "__main__":
    sys.exit(main())
