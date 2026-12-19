"""Pre-render framing checks (camera clear of props, sky coverage, check()) for bounce/camera/shots.py."""
import math

if __package__:
    from .shots_presets import ASPECT, P
    from .shots_math import _basis, _dot, project
    from .shots_frame import _is_actor, points, prepare
else:
    from shots_presets import ASPECT, P
    from shots_math import _basis, _dot, project
    from shots_frame import _is_actor, points, prepare


# ====================================================================================== checks

def _check_clear(S, cam, t):
    """Warn when the camera sits inside a box prop."""
    pos = cam.sample(t)["pos"]
    for p in S.props:
        if p.get("kind", "box") != "box" or "size" not in p:
            continue
        (x, y, z), (sx, sy, sz) = p["pos"], p["size"]
        if abs(pos[0] - x) < sx / 2 + 0.5 and abs(pos[1] - y) < sy / 2 + 0.5 and z - 0.5 < pos[2] < z + sz + 0.5:
            print("shots.py WARNING: camera at t=%.2f is inside prop at %s" % (t, (x, y)))


def _sky(S, c, nx=9, ny=16):
    """Fraction of the frame that sees open sky (rays above the horizon with no box prop hit)."""
    f, r, up = _basis(c["pos"], c["target"], c["roll"])
    th = math.tan(math.radians(c["fov"]) / 2)
    sky = 0
    boxes = [p for p in S.props if "size" in p]
    for i in range(nx):
        for j in range(ny):
            xh = ((i + 0.5) / nx - 0.5) * ASPECT + c["sx"]
            yh = (0.5 - (j + 0.5) / ny) + c["sy"]
            d = tuple(f[k] + 2 * th * (xh * r[k] + yh * up[k]) for k in range(3))
            if d[2] <= 0:
                continue
            hit = False
            for p in boxes:
                (x, y, z), (sx, sy, sz) = p["pos"], p["size"]
                lo = (x - sx / 2, y - sy / 2, z)
                hi = (x + sx / 2, y + sy / 2, z + sz)
                t0, t1 = 0.0, 1e9
                for k in range(3):
                    if abs(d[k]) < 1e-9:
                        if not lo[k] <= c["pos"][k] <= hi[k]:
                            t0, t1 = 1, 0
                        continue
                    a, b = (lo[k] - c["pos"][k]) / d[k], (hi[k] - c["pos"][k]) / d[k]
                    t0, t1 = max(t0, min(a, b)), min(t1, max(a, b))
                if t0 <= t1:
                    hit = True
                    break
            sky += not hit
    return sky / float(nx * ny)


def check(S, fps=30, verbose=True):
    """Pre-render framing check over every frame: head top in the caption band (15-28 % from the top) or above
    it, subjects out of frame, no subject in frame, camera turning > 40 deg/fr inside a shot, > 50 % open sky,
    requested foreground (fg/ots) missing or > 60 % of the frame. Prints one line per run of frames
    ("f45-60 red head top 19-22 %") and returns the list of (kind, f0, f1, text). Also returns per-shot head-top
    stats in check.stats."""
    prepare(S)
    n = int(round(S.duration * fps))
    runs, stats = {}, {}
    prev = None
    lo_b, hi_b = P["caption_band"]
    for i in range(n):
        t = i / float(fps)
        cam = S.camera_at(t)
        c = cam.sample(t)
        info = getattr(cam, "info", {}) or {}
        subs = info.get("subjects") or [a for a in S.actors if a.visible_at(t)]
        key_shot = id(cam)
        st = stats.setdefault(key_shot, dict(f0=i + 1, kind=info.get("kind", "?"), tops=[], names=[
            s.name for s in subs]))
        inframe = 0
        for a in subs:
            if not a.visible_at(t):
                continue
            b = a.bounds(t)
            hu, hv, hd = project(c, b["head"])
            tu, tv, _ = project(c, (b["head"][0], b["head"][1], b["top"]))
            if hd > 0 and 0 <= hu <= 1 and 0 <= hv <= 1:
                inframe += 1
                st["tops"].append(tv)
                if tv < hi_b:
                    runs.setdefault(("band", a.name), []).append((i + 1, tv))
            else:
                runs.setdefault(("out", a.name), []).append((i + 1, hv))
        if subs and not inframe:
            runs.setdefault(("empty", ""), []).append((i + 1, 0))
        f, _, _ = _basis(c["pos"], c["target"])
        if prev is not None and prev[0] is cam:
            ang = math.degrees(math.acos(max(-1, min(1, _dot(f, prev[1])))))
            if ang > P["max_turn"]:
                runs.setdefault(("turn", ""), []).append((i + 1, ang))
        prev = (cam, f)
        if i % 3 == 0:
            sk = _sky(S, c)
            if sk > P["max_sky"]:
                runs.setdefault(("sky", ""), []).append((i + 1, sk))
        fg = info.get("fg")
        if fg is not None and _is_actor(fg):
            pts, _ = points(fg, t)
            pr = [project(c, p) for p in pts]
            pr = [p for p in pr if p[2] > 0]
            if pr:
                u0, u1 = max(0, min(p[0] for p in pr)), min(1, max(p[0] for p in pr))
                v0, v1 = max(0, min(p[1] for p in pr)), min(1, max(p[1] for p in pr))
                cov = max(0, u1 - u0) * max(0, v1 - v0)
            else:
                cov = 0
            if cov < 0.12 or cov > 0.6:
                runs.setdefault(("fg", fg.name), []).append((i + 1, cov))
    out = []
    names = dict(band="head top in/above the caption band", out="out of frame", empty="no subject in frame",
                 turn="camera turns > %d deg/fr" % P["max_turn"], sky="open sky > %d %%" % (P["max_sky"] * 100),
                 fg="foreground coverage outside 12-60 %")
    for (kind, who), lst in runs.items():
        seg = [lst[0]]
        for fr in lst[1:] + [(None, None)]:
            if fr[0] is not None and fr[0] - seg[-1][0] <= (3 if kind == "sky" else 1):
                seg.append(fr)
                continue
            vals = [v for _, v in seg]
            fmt = "%.0f-%.0f %%" % (100 * min(vals), 100 * max(vals)) if kind in ("band", "sky", "fg") else (
                "%.0f deg/fr" % max(vals) if kind == "turn" else "")
            out.append((kind, seg[0][0], seg[-1][0], "f%d-%d %s %s %s" % (seg[0][0], seg[-1][0], who,
                                                                       names[kind], fmt)))
            if fr[0] is not None:
                seg = [fr]
    out.sort(key=lambda x: x[1])
    if verbose:
        for o in out:
            print("check:", o[3])
        for st in sorted(stats.values(), key=lambda s: s["f0"]):
            if st["tops"]:
                tp = sorted(st["tops"])
                print("check: shot f%d %-5s %-12s head top %2.0f-%2.0f %% (median %2.0f)" % (
                    st["f0"], st["kind"], ",".join(st["names"]), 100 * tp[0], 100 * tp[-1], 100 * tp[len(tp) // 2]))
    check.stats = stats
    return out
