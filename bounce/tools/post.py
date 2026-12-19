"""After the Blender render: burn flashes + captions, contact sheets, MP4.

Caption look measured on the references (groceries f150, shower f60, at 540x960):
  title  white semibold (Builder Sans-like; we use Segoe UI Variable Semibold Display, tracked -3.5 %), black
         stroke 3 px, faint soft shadow; cap height 22.5 px (4.17 % of width), first baseline at 20 % of height,
         line pitch 39 px, wrapped at 72 % of width. Never animates.
  sub    speaker line "Name: two words": same style at 0.7x cap height, baseline 33.5 px under the title's last
         baseline (or at the single-line position when there is no title). Hard cuts.
  voice  spoken-word caption (slap video): bold grotesk (Arial Bold), white, pop-in 0.78 -> 1.0 in 3 frames
  scream same, red #e8303a
  big    large centre-low text (legacy)
Flash effects (S.effect(t, "flash", color="#ffffff", half=3, peak=1.0)): one full frame at t, then an exponential
fade with a half-life of `half` 30-fps frames (slap f278: 170 -> 157 -> 147 -> 131 ...).
"""
import math
import os
import subprocess
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_CORE = os.path.join(ROOT, "bounce", "core")
if _CORE not in sys.path:
    sys.path.insert(0, _CORE)
import render_compat  # noqa: E402
WINF = os.environ.get("WINDIR", r"C:\Windows") + r"\Fonts"
TITLE_FONTS = [(os.path.join(WINF, "SegUIVar.ttf"), "Semibold Display"), (os.path.join(WINF, "seguisb.ttf"), None),
               (os.path.join(ROOT, "assets", "fonts", "Montserrat-800.ttf"), None)]
VOICE_FONTS = [(os.path.join(WINF, "arialbd.ttf"), None)] + TITLE_FONTS
# sizes relative to frame width (W) / height (H), from the 540x960 measurements
STYLES = {
    "title": dict(fonts=TITLE_FONTS, cap=22.5 / 540, base=192.5 / 960, pitch=39 / 960, stroke=3 / 540,
                  track=-0.035, wrap=0.72, color=(255, 255, 255)),
    "sub": dict(fonts=TITLE_FONTS, cap=16.0 / 540, base=226.0 / 960, below=33.5 / 960, pitch=30 / 960,
                stroke=2.6 / 540, track=-0.03, wrap=0.8, color=(255, 255, 255)),
    "voice": dict(fonts=VOICE_FONTS, cap=30.0 / 540, base=228 / 960, pitch=50 / 960, stroke=2.5 / 540, track=0.0,
                  wrap=0.8, color=(255, 255, 255), pop=True),
    "scream": dict(fonts=VOICE_FONTS, cap=34.0 / 540, base=230 / 960, pitch=54 / 960, stroke=2.5 / 540,
                   track=0.0, wrap=0.8, color=(232, 48, 58), pop=True),
    "big": dict(fonts=TITLE_FONTS, cap=30.0 / 540, base=0.64, pitch=56 / 960, stroke=4 / 540, track=-0.02,
                wrap=0.85, color=(255, 255, 255)),
}
# "word": one spoken word at a time, lowercase, rounded heavy (user reference "nobody", 2026-11-18):
# Fredoka Bold, white, thick black stroke, soft drop shadow, pops in.
WORD_FONTS = [(os.path.join(ROOT, "assets", "fonts", "Fredoka-var.ttf"), (700, 100))] + TITLE_FONTS
STYLES["word"] = dict(fonts=WORD_FONTS, cap=34.0 / 540, base=0.61, pitch=56 / 960, stroke=5.0 / 540, track=0.0,
                      wrap=0.9, color=(255, 255, 255), pop=True)
STYLES["pill"] = dict(fonts=WORD_FONTS, cap=25.0 / 720, base=0.84, pitch=44 / 720, stroke=2.5 / 720, track=0.0,
                      wrap=0.84, color=(255, 255, 255), pop=True, pill=True)
_font_cache = {}


def group_captions(words, times, duration, min_words=2, max_words=4, style="pill", pause_split=0.28):
    """Group spoken words into readable 2-4 word lower-third caption chunks (never single center words)."""
    items = []
    for k, raw in enumerate(words):
        txt = raw.strip('".,!?;:¿¡—').strip()
        if not txt:
            continue
        t0 = times[k][0]
        t1 = times[k][1]
        punct_end = any(raw.rstrip('"\'').endswith(ch) for ch in ".!?;:,—")
        gap = (times[k + 1][0] - t1) if k + 1 < len(times) else 1.0
        items.append((txt, t0, t1, punct_end or gap >= pause_split))
    groups = []
    cur = []
    for idx, it in enumerate(items):
        cur.append(it)
        if len(cur) >= max_words or (it[3] and len(cur) >= min_words):
            groups.append(cur)
            cur = []
    if cur:
        if groups and len(cur) == 1 and len(groups[-1]) < max_words:
            groups[-1].extend(cur)
        else:
            groups.append(cur)
    caps = []
    for g_i, g in enumerate(groups):
        t0 = g[0][1]
        t1 = groups[g_i + 1][0][1] if g_i + 1 < len(groups) else duration
        caps.append([t0, max(t0 + 0.12, t1), " ".join(x[0] for x in g), style])
    return caps


def _aspect_base(W, H, st):
    """Lower-third safe baseline that adapts to 1:1, 9:16, and 16:9 so captions never cover faces."""
    if not st.get("pill"):
        return st["base"] * H
    ratio = W / max(1.0, float(H))
    if ratio < 0.85:          # portrait (e.g. 9:16): clear faces + bottom platform UI
        return 0.80 * H
    if ratio <= 1.15:         # square (e.g. 720x720 / 1080x1080)
        return 0.85 * H
    return 0.87 * H           # landscape


def _setvar(f, var):
    if isinstance(var, (list, tuple)):
        f.set_variation_by_axes(list(var))
    elif var:
        f.set_variation_by_name(var)


def _font(style, cap_px):
    """Font whose capital H is cap_px tall."""
    key = (style, cap_px)
    if key in _font_cache:
        return _font_cache[key]
    for path, var in STYLES[style]["fonts"]:
        if not os.path.exists(path):
            continue
        try:
            f = ImageFont.truetype(path, 100)
            _setvar(f, var)
            b = f.getbbox("H")
            size = max(6, int(round(100 * cap_px / (b[3] - b[1]))))
            f = ImageFont.truetype(path, size)
            _setvar(f, var)
            _font_cache[key] = f
            return f
        except Exception:
            continue
    raise RuntimeError("no caption font found")


def _advances(font, text, track_px):
    """x offset of every character (kerning from prefix lengths) plus tracking."""
    xs = []
    for i in range(len(text)):
        xs.append(font.getlength(text[:i]) + i * track_px)
    width = font.getlength(text) + max(0, len(text) - 1) * track_px
    return xs, width


def _wrap(font, text, track_px, max_w):
    lines = []
    for para in text.split("\n"):
        words, cur = para.split(" "), ""
        for w in words:
            t = (cur + " " + w).strip()
            if cur and _advances(font, t, track_px)[1] > max_w:
                lines.append(cur)
                cur = w
            else:
                cur = t
        lines.append(cur)
    return lines


def _layout(img, text, style, baseline_px=None, scale=1.0):
    """-> list of (line, x, baseline_y, font, track_px, stroke) and the last baseline."""
    W, H = img.size
    st = STYLES[style]
    ref = min(W, H) if st.get("pill") else W
    cap = st["cap"] * ref * scale
    font = _font(style, round(cap * 4) / 4)
    track = st["track"] * font.size
    sw = max(1, int(round(st["stroke"] * ref * scale)))
    lines = _wrap(font, text, track, st["wrap"] * W)
    y = baseline_px if baseline_px is not None else _aspect_base(W, H, st)
    if st.get("pill") and len(lines) > 1:
        y -= (len(lines) - 1) * st["pitch"] * H * 0.85
    out = []
    for i, ln in enumerate(lines):
        w = _advances(font, ln, track)[1]
        out.append((ln, (W - w) / 2, y + i * st["pitch"] * H, font, track, sw))
    return out, out[-1][2] if out else y


def _render(img, items, color, shadow=True, pill=False):
    W, H = img.size
    if pill and items:
        ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        pad_x = max(10, int(round(min(W, H) * 0.028)))
        pad_y = max(6, int(round(min(W, H) * 0.016)))
        boxes = []
        for ln, x, y, font, track, sw in items:
            _, w = _advances(font, ln, track)
            bb = font.getbbox(ln or "H", anchor="ls")
            boxes.append((x + bb[0], y + bb[1], x + w, y + bb[3]))
        x0 = max(6, min(b[0] for b in boxes) - pad_x)
        y0 = max(6, min(b[1] for b in boxes) - pad_y)
        x1 = min(W - 6, max(b[2] for b in boxes) + pad_x)
        y1 = min(H - 6, max(b[3] for b in boxes) + pad_y)
        rad = max(8, int(round((y1 - y0) * 0.42)))
        od.rounded_rectangle([x0, y0, x1, y1], radius=rad, fill=(10, 14, 24, 170),
                             outline=(255, 255, 255, 42), width=1)
        img.alpha_composite(ov)
    if shadow:
        sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(sh)
        for ln, x, y, font, track, sw in items:
            xs, _ = _advances(font, ln, track)
            for ch, cx in zip(ln, xs):
                d.text((x + cx + sw * 0.5, y + sw * 1.2), ch, font=font, anchor="ls", fill=(0, 0, 0, 110),
                       stroke_width=sw, stroke_fill=(0, 0, 0, 110))
        img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(max(1.0, sw * 1.1))))
    d = ImageDraw.Draw(img)
    for pass_ in ("stroke", "fill"):           # all strokes first so neighbouring letters' strokes never cover fills
        for ln, x, y, font, track, sw in items:
            xs, _ = _advances(font, ln, track)
            for ch, cx in zip(ln, xs):
                if pass_ == "stroke":
                    d.text((x + cx, y), ch, font=font, anchor="ls", fill=(0, 0, 0, 255), stroke_width=sw,
                           stroke_fill=(0, 0, 0, 255))
                else:
                    d.text((x + cx, y), ch, font=font, anchor="ls", fill=color + (255,))


def _draw_caps(img, live, t, fps):
    """live: [(t0, t1, text, style)] -> draws title(s) first, then subs under the last title line."""
    last_title_base = None
    order = {"title": 0, "big": 1, "voice": 2, "scream": 2, "pill": 2, "word": 2, "sub": 3}
    for t0, t1, text, style in sorted(live, key=lambda c: order.get(c[3], 9)):
        style = style if style in STYLES else "title"
        st = STYLES[style]
        scale = 1.0
        if st.get("pop"):
            k = (t - t0) * 30.0                    # 30-fps frames since the caption appeared
            if k < 3:
                u = min(1.0, max(0.0, k / 3.0))
                scale = 0.78 + 0.22 * (1 - (1 - u) ** 2)
        base = None
        if style == "sub" and last_title_base is not None:
            base = last_title_base + st["below"] * img.size[1]
        items, lb = _layout(img, text, style, base, scale)
        if style == "title":
            last_title_base = lb
        _render(img, items, st["color"], pill=bool(st.get("pill")))


def _flash_alpha(effects, t):
    a, col = 0.0, (255, 255, 255)
    for e in effects:
        if e.get("kind") != "flash":
            continue
        dt = (t - e["t"]) * 30.0
        if dt < -1e-6:
            continue
        v = e.get("peak", 1.0) * 0.5 ** (dt / max(0.1, e.get("half", 3.0)))
        if dt > e.get("frames", 30):
            v = 0.0
        if v > a:
            a, c = v, e.get("color", "#ffffff").lstrip("#")
            col = tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))
    return (a if a >= 0.02 else 0.0), col


def captions(fdir, data):
    """Burn flash effects and captions into the rendered frames (in place)."""
    caps = data.get("captions") or []
    flashes = [e for e in (data.get("effects") or []) if e.get("kind") == "flash"]
    if not caps and not flashes:
        return
    fps = data["fps"]
    for f in render_compat.frame_files(fdir):
        t = (int(os.path.splitext(os.path.basename(f))[0]) - 1) / fps
        live = [c for c in caps if c[0] <= t + 1e-6 < c[1]]
        fa, fcol = _flash_alpha(flashes, t)
        if not live and fa <= 0:
            continue
        img = Image.open(f).convert("RGBA")
        if fa > 0:
            img = Image.blend(img, Image.new("RGBA", img.size, fcol + (255,)), min(1.0, fa))
        if live:
            _draw_caps(img, live, t, fps)
        ext = os.path.splitext(f)[1].lower()
        if ext in (".jpg", ".jpeg"):
            img.convert("RGB").save(f, quality=render_compat.jpeg_quality())
        else:
            img.convert("RGB").save(f)


def sheet(fdir, out, fps, per=None, cols=6, w=180):
    files = render_compat.frame_files(fdir)
    per = per or fps
    for s in range(0, len(files), per):
        chunk = files[s:s + per]
        tiles = []
        for f in chunk:
            im = cv2.imread(f)
            h = int(im.shape[0] * w / im.shape[1])
            im = cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA)
            n = int(os.path.splitext(os.path.basename(f))[0])
            bar = np.zeros((14, w, 3), np.uint8)
            cv2.putText(bar, "%d %.2fs" % (n, (n - 1) / fps), (2, 11), cv2.FONT_HERSHEY_PLAIN, 0.8, (80, 255, 255), 1)
            tiles.append(np.vstack([bar, im]))
        while len(tiles) % cols:
            tiles.append(np.zeros_like(tiles[0]))
        rows = [np.hstack(tiles[i:i + cols]) for i in range(0, len(tiles), cols)]
        cv2.imwrite(os.path.join(out, "sheet_%02d.jpg" % (s // per + 1)), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 85])


def encode(fdir, mp4, fps):
    files = render_compat.frame_files(fdir)
    pattern = render_compat.frame_pattern(fdir, files)
    cmd = ["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), "-i", pattern,
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", "-preset", "medium", mp4]
    if files:
        cmd[cmd.index("-i"):cmd.index("-i")] = ["-start_number", str(int(os.path.splitext(os.path.basename(files[0]))[0]))]
    subprocess.run(cmd, check=True)
