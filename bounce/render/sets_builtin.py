"""Dressing helpers and built-in baseplate/driveway set builders (Blender side)."""
import math
import os
import random
import sys

import bpy

if __package__:
    from .sets_common import Batch, ROOT, _link, box, emit_mat, mat, plane
    from .sets_materials import (baseplate, grass_mat, concrete_mat, asphalt_mat, _noise_mat, _brick_mat)
    from .sets_lighting import point
else:
    from sets_common import Batch, ROOT, _link, box, emit_mat, mat, plane
    from sets_materials import (baseplate, grass_mat, concrete_mat, asphalt_mat, _noise_mat, _brick_mat)
    from sets_lighting import point

# ------------------------------------------------------------------ dressing


def voxel_pine(B, x, y, s, leaf, trunk, steps=5, rot=0.0):
    """Blocky stepped pine (slap video): a square trunk and 5 stacked square slabs getting narrower."""
    B.box((x, y, 2.0 * s), (1.6 * s, 1.6 * s, 4.0 * s), trunk, rot)
    w0, hstep = 9.0, 2.2
    for i in range(steps):
        w = w0 * (1 - i / (steps + 0.6))
        B.box((x, y, (3.2 + hstep * (i + 0.5)) * s), (w * s, w * s, hstep * s), leaf, rot)
    B.box((x, y, (3.2 + hstep * steps + 0.8) * s), (1.4 * s, 1.4 * s, 1.6 * s), leaf, rot)


def lowpoly_pine(B, x, y, s, leaf, trunk, rot=0.0):
    """Low-poly suburban pine (groceries video): 3 stacked 7-sided cones on a short trunk."""
    B.cone((x, y, 0), 0.45 * s, 0.38 * s, 2.0 * s, trunk, 6, rot)
    for i, (r, z0, h) in enumerate(((2.9, 1.6, 4.2), (2.3, 3.8, 3.8), (1.6, 5.9, 3.6))):
        B.cone((x, y, z0 * s), r * s, 0.0, h * s, leaf, 7, rot + i * 0.4)


def stepped_wall(B, x0, y, length, base_h, material, depth=4.0, yaw=0.0, rng=None, w=(2.5, 4.5)):
    """Row of tall blocks of varying height side by side (the lavender pillars in the slap video)."""
    rng = rng or random.Random(1)
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    u = 0.0
    while u < length:
        bw = rng.uniform(*w)
        h = base_h * rng.uniform(0.55, 1.25)
        cx, cy = x0 + c * (u + bw / 2), y + s * (u + bw / 2)
        B.box((cx, cy, h / 2), (bw, depth * rng.uniform(0.8, 1.2), h), material, yaw)
        u += bw


def ring(rng, r0, r1, n, fn, a0=0.0, a1=2 * math.pi):
    for i in range(n):
        a = rng.uniform(a0, a1)
        r = rng.uniform(r0, r1)
        fn(math.cos(a) * r, math.sin(a) * r, i)


def _clear(x, y, r=14.0):
    """Keep the acting area (origin) free."""
    return math.hypot(x, y) > r


def _behind_ok(x, y):
    """Near dressing must not stand between the default camera (+y, up to ~40 studs out) and the actors."""
    return _lane_ok(x, y, 16.0, 22.0)


def _lane_ok(x, y, half=9.0, r0=22.0):
    """Outside the action radius and outside a lane toward the default camera (+y, az 0)."""
    if math.hypot(x, y) < r0:
        return False
    return not (y > 0 and abs(x) < half + 0.15 * y)


def _midground(B, rng, night):
    """Small Roblox builds between the action and the tree wall: little block houses with pyramid roofs, crate
    stacks, low walls, lamp posts, a spawn pad."""
    if night:
        wallc = [mat("mg_wall%d" % i, c, 0.7) for i, c in enumerate(("#8e88c4", "#7a76a8", "#a69ee0"))]
        roofc = [mat("mg_roof%d" % i, c, 0.7) for i, c in enumerate(("#5a3a6a", "#3a4a6a"))]
    else:
        wallc = [mat("mg_wall%d" % i, c, 0.7) for i, c in enumerate(("#f5f0e6", "#f2c14e", "#7cc3e8", "#e8a0b4",
                                                                      "#b9b5d9"))]
        roofc = [mat("mg_roof%d" % i, c, 0.7) for i, c in enumerate(("#c4473a", "#3b6fb6", "#6b4630"))]
    crate = mat("mg_crate", "#a8743e" if not night else "#7a5a3e", 0.8)
    stone = mat("mg_stone", "#a3a2a5" if not night else "#6e6c88", 0.75)
    lamp = emit_mat("mg_lamp", "#ffe2a0" if not night else "#ff9ae8", 4.0)
    placed = []

    def spot(r0, r1, pad):
        for _ in range(60):
            a = rng.uniform(0, 2 * math.pi)
            r = rng.uniform(r0, r1)
            x, y = math.cos(a) * r, math.sin(a) * r
            if not _lane_ok(x, y):
                continue
            if 0 < x < 50 and -40 < y < -22:
                continue
            if all(math.hypot(x - px, y - py) > pad + pp for px, py, pp in placed):
                placed.append((x, y, pad))
                return x, y
        return None

    for i in range(7):                      # block houses
        p = spot(28, 58, 7)
        if not p:
            continue
        x, y = p
        w, d, h = rng.uniform(7, 11), rng.uniform(7, 10), rng.uniform(5, 7)
        yaw = rng.choice((0, 15, 30, 45, 60, 90))
        B.box((x, y, h / 2), (w, d, h), rng.choice(wallc), yaw)
        B.cone((x, y, h), max(w, d) * 0.78, 0.0, rng.uniform(3, 4.5), rng.choice(roofc), 4,
               math.radians(yaw + 45))
        B.box((x, y, 1.6), (1.8, d + 0.1, 3.2), stone, yaw)          # door strip
    for i in range(8):                      # crate stacks
        p = spot(23, 50, 3)
        if not p:
            continue
        x, y = p
        for k in range(rng.randint(2, 4)):
            B.box((x + rng.uniform(-1.2, 1.2), y + rng.uniform(-1.2, 1.2), 1.0 + 2.0 * (k // 2)), (2, 2, 2), crate,
                  rng.uniform(0, 90))
    for i in range(6):                      # low walls
        p = spot(24, 55, 5)
        if not p:
            continue
        x, y = p
        B.box((x, y, 1.0), (rng.uniform(7, 12), 1.0, 2.0), stone, rng.uniform(0, 180))
    for i in range(8):                      # lamp posts
        p = spot(23, 55, 2)
        if not p:
            continue
        x, y = p
        B.box((x, y, 4.0), (0.45, 0.45, 8.0), stone)
        B.box((x, y, 8.4), (1.0, 1.0, 1.0), lamp)
    p = spot(24, 40, 5)                     # spawn pad
    if p:
        B.box((p[0], p[1], 0.2), (6, 6, 0.4), stone)


def _models():
    sys.path.insert(0, os.path.join(ROOT, "blender"))
    import props as rbx_props   # blender/props.py: converted Roblox models (reused, not modified)
    return rbx_props


# ------------------------------------------------------------------ sets


def _baseplate_set(rng, night):
    bp = baseplate()
    if night:
        bp.data.materials[0]["no_haze"] = True     # slap: the lime floor stays bright to the horizon
    B = Batch("set")
    if night:
        leaf, trunk = mat("leaf", "#2c3e37", 0.85), mat("trunk", "#6a1c24", 0.8)
        pillar, pillar2 = mat("pillar", "#a69ee0", 0.7), mat("pillar2", "#8e88c4", 0.7)
    else:
        leaf, trunk = mat("leaf", "#3f9c3c", 0.8), mat("trunk", "#6b4630", 0.8)
        pillar, pillar2 = mat("pillar", "#b9b5d9", 0.7), mat("pillar2", "#a3a2a5", 0.7)
    # a wall of stepped pillars on screen-left (+x) and behind-left, like the slap arena
    stepped_wall(B, 9.0, -30.0, 34.0, 16.0, pillar, depth=6.0, yaw=0, rng=rng, w=(4.0, 8.0))
    stepped_wall(B, 44.0, -30.0, 40.0, 18.0, pillar2, depth=6.0, yaw=90, rng=rng, w=(4.0, 8.0))
    stepped_wall(B, -40.0, 60.0, 50.0, 18.0, pillar, depth=6.0, yaw=-60, rng=rng, w=(4.0, 8.0))
    stepped_wall(B, -70.0, -50.0, 40.0, 22.0, pillar2, depth=6.0, yaw=20, rng=rng, w=(4.0, 8.0))
    # mid-ground 24-60 studs (clear 22-stud radius around the action, a narrow lane toward the default camera):
    # voxel pines + small Roblox builds, so wides and cameras 30-45 studs out never see bare floor
    for i in range(46):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(26, 60) if i < 30 else rng.uniform(60, 92)
        x, y = math.cos(a) * r, math.sin(a) * r
        if 0 < x < 50 and -40 < y < -6:
            continue            # leave the pillar wall readable (screen-left of the default camera)
        if not _lane_ok(x, y, 11.0):
            continue
        voxel_pine(B, x, y, rng.uniform(1.1, 1.9), leaf, trunk, rot=rng.uniform(-0.3, 0.3))
    _midground(B, rng, night)
    for i in range(90):         # far ring (hazed): fills the horizon everywhere
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(95, 220)
        voxel_pine(B, math.cos(a) * r, math.sin(a) * r, rng.uniform(2.0, 3.6), leaf, trunk)
    if not night:
        cols = ["#f2c14e", "#e86a5c", "#7cc3e8", "#b58be0", "#f5f0e6", "#8fd18b"]
        cm = [mat("bldg%d" % i, c, 0.7) for i, c in enumerate(cols)]
        for i in range(26):
            a = rng.uniform(0, 2 * math.pi)
            r = rng.uniform(140, 260)
            B.box((math.cos(a) * r, math.sin(a) * r, 0), (rng.uniform(12, 26), rng.uniform(12, 26),
                                                          2 * rng.uniform(14, 40)), rng.choice(cm), rng.uniform(0, 90))
    B.build()
    if night:
        # neon glows: a pink gem + magenta lamps that tint the floor (Future-style local lights)
        gem = emit_mat("gem", "#ff4fd8", 6.0)
        for (x, y) in ((-14.0, -16.0), (18.0, 22.0), (-26.0, 10.0)):
            g = box("gem", (x, y, 1.4), (0.9, 0.9, 1.3), gem, yaw=45, bevel=0)
            g.rotation_euler[0] = math.radians(45)
            g.visible_shadow = False
            point((x, y, 1.6), "#ff5ae0", 900.0, 0.3)


def _driveway_set(rng):
    """Suburban driveway. Actors around the origin on the driveway, facing +y (camera side). The house is behind
    them (-y), the street in front (+y)."""
    Bm = Batch("ground")
    lawn = grass_mat("lawn")
    concrete = concrete_mat("concrete", "#bdb6c0")
    asphalt = asphalt_mat("asphalt")
    sidewalk = concrete_mat("sidewalk", "#d0cdd4")
    mulch = _noise_mat("mulch", "#6a3626", "#7d4430", scale=90.0, rough=0.95, bump=0.4)
    yellow = mat("yline", "#f2c230", 0.6)
    white = mat("white", "#f4f4f2", 0.55)
    plane("lawn", -900, -900, 900, 900, 0.0, lawn)
    # driveway: from the garage (y=-26) to the road (y=26), x -8..8
    Bm.box((0.0, 0.0, 0.04), (17.0, 54.0, 0.08), concrete)
    # walk to the front door
    Bm.box((16.0, -18.0, 0.04), (3.0, 12.0, 0.08), concrete)
    # sidewalk, curb, road (double yellow), far sidewalk
    Bm.box((0.0, 24.0, 0.06), (900.0, 5.0, 0.12), sidewalk)
    Bm.box((0.0, 37.0, 0.03), (900.0, 21.0, 0.06), asphalt)
    Bm.box((0.0, 36.75, 0.07), (900.0, 0.25, 0.02), yellow)
    Bm.box((0.0, 37.25, 0.07), (900.0, 0.25, 0.02), yellow)
    Bm.box((0.0, 26.75, 0.07), (900.0, 0.3, 0.02), white)
    Bm.box((0.0, 47.25, 0.07), (900.0, 0.3, 0.02), white)
    Bm.box((0.0, 50.0, 0.06), (900.0, 5.0, 0.12), sidewalk)
    # mulch beds along the house front
    Bm.box((25.5, -27.5, 0.05), (30.0, 3.0, 0.1), mulch)
    Bm.box((-14.0, -30.0, 0.05), (6.0, 8.0, 0.1), mulch)
    Bm.build()
    # ---- the house: a garage block with a front-facing brick gable (groceries f91) + a living wing on screen-left
    brick = _brick_mat()
    trim = mat("trim", "#f2f0ec", 0.6)
    roofm = _noise_mat("roof", "#4f4a52", "#5d5860", scale=120.0, rough=0.9, bump=0.3)
    door = mat("door", "#7a3a2a", 0.6)
    glass = mat("glass", "#9cc8e8", 0.12, emit=0.15, spec=0.8)
    y0 = -26.0
    H = Batch("house")
    gw, gd, gh, pitch = 21.0, 26.0, 11.0, math.radians(32)
    H.box((0.0, y0 - gd / 2, gh / 2), (gw, gd, gh), brick)
    ww, wd, wh = 30.0, 22.0, 10.0                     # wing: x 10.5 .. 40.5, set back 3 studs
    H.box((gw / 2 + ww / 2, y0 - 3 - wd / 2, wh / 2), (ww, wd, wh), brick)
    H.build()
    # garage gable (front + back) and its roof (ridge along y)
    rise = gw / 2 * math.tan(pitch)
    for yy in (y0 + 0.01, y0 - gd - 0.01):
        me = bpy.data.meshes.new("gable")
        me.from_pydata([(gw / 2, yy, gh), (-gw / 2, yy, gh), (0.0, yy, gh + rise)], [], [(0, 1, 2)])
        me.materials.append(brick)
        _link(bpy.data.objects.new("gable", me))
    slab = gw / 2 / math.cos(pitch) + 1.0
    for side in (-1, 1):
        r = box("roof", (side * (gw / 4 + 0.25), y0 - gd / 2, gh + rise / 2 + 0.45), (slab, gd + 1.6, 0.6), roofm, bevel=0)
        r.rotation_euler[1] = side * pitch
    # wing roof (ridge along x, slopes front/back)
    wrise = wd / 2 * math.tan(math.radians(26))
    wslab = wd / 2 / math.cos(math.radians(26)) + 1.0
    for side in (-1, 1):
        r = box("roof", (gw / 2 + ww / 2 + 0.5, y0 - 3 - wd / 2 + side * (wd / 4 + 0.2), wh + wrise / 2 + 0.4),
                (ww + 1.0, wslab, 0.6), roofm, bevel=0)
        r.rotation_euler[0] = -side * math.radians(26)
    for xx in (gw / 2 + ww + 0.01,):
        me = bpy.data.meshes.new("gable")
        me.from_pydata([(xx, y0 - 3, wh), (xx, y0 - 3 - wd, wh), (xx, y0 - 3 - wd / 2, wh + wrise)], [], [(0, 1, 2)])
        me.materials.append(brick)
        _link(bpy.data.objects.new("gable", me))
    # garage door: white panels in a trim frame, a row of small windows, white fascia along the gable
    G = Batch("garage")
    G.box((0.0, y0 + 0.15, 4.45), (17.2, 0.3, 8.9), trim)
    gdoor = mat("garage_door", "#ececea", 0.45)
    for k in range(4):
        G.box((0.0, y0 + 0.35, 0.95 + k * 2.05), (16.0, 0.25, 1.85), gdoor)
    for k in range(4):
        G.box((-5.7 + k * 3.8, y0 + 0.5, 7.0), (3.0, 0.12, 0.85), glass)
    G.box((0.0, y0 + 0.2, gh + 0.2), (gw + 0.4, 0.4, 0.4), trim)
    # wing: front door, two windows with sills
    wy = y0 - 3 + 0.01
    G.box((16.0, wy + 0.2, 3.6), (4.2, 0.3, 7.4), trim)
    G.box((16.0, wy + 0.35, 3.4), (3.4, 0.3, 6.8), door)
    for wx in (24.0, 34.0):
        G.box((wx, wy + 0.2, 5.6), (6.4, 0.3, 4.8), trim)
        G.box((wx, wy + 0.4, 5.6), (5.6, 0.25, 4.0), glass)
        G.box((wx, wy + 0.55, 5.6), (0.3, 0.12, 4.0), trim)
        G.box((wx, wy + 0.3, 3.0), (7.0, 0.8, 0.4), trim)
    G.build()
    # ---- models: bushes on the mulch, houses next door / across the street / far rows, lamps
    P = _models()
    BUSH, BUSH2, LAMP = "1353190583", "5003870763", "15077974482"
    HOUSES = ["8881398029", "9870718323", "8990504731"]
    for bx in (20, 29, 38):
        P.place(BUSH if bx % 2 else BUSH2, (bx, -27.5, 0.1), yaw=bx * 17, scale=0.42)
    P.place(BUSH2, (-14.0, -29.0, 0.1), yaw=40, scale=0.5)

    def house_row(y, yaw, xs, scale=1.0, cheap=False):
        for i, x in enumerate(xs):
            mid = HOUSES[(i + int(abs(y))) % len(HOUSES)]
            r = P.place(mid, (x, y, 0), yaw=yaw, scale=scale)
            if cheap:
                for o in [r] + list(r.children_recursive):
                    try:
                        o.visible_shadow = False
                    except Exception:
                        pass

    house_row(-46.0, 0, (-75.0, 70.0, -130.0, 125.0))                       # next door (beside our house)
    house_row(78.0, 180, (-60.0, -10.0, 40.0, 90.0, -110.0, 140.0))          # across the street
    house_row(-120.0, 0, (-160.0, -100.0, -40.0, 20.0, 80.0, 140.0, 200.0), 1.1, cheap=True)
    house_row(170.0, 180, (-170.0, -100.0, -30.0, 40.0, 110.0, 180.0), 1.1, cheap=True)
    for lx in (-40.0, 30.0, 95.0, -105.0):
        P.place(LAMP, (lx, 22.0, 0.12), yaw=180, scale=0.9)
    for lx in (-70.0, 0.0, 65.0):
        P.place(LAMP, (lx, 52.0, 0.12), yaw=0, scale=0.9)
    # ---- pines: yard edges, behind the houses, far rings (all hazed with distance)
    T = Batch("pines")
    leaf, trunk = mat("pine", "#2f6b48", 0.85), mat("pine_trunk", "#5a3a28", 0.9)
    for (x, y, s) in ((-40.0, -12.0, 1.6), (38.0, -8.0, 1.5), (-52.0, 14.0, 1.3), (46.0, 12.0, 1.4),
                      (-8.0, 64.0, 1.5), (34.0, 62.0, 1.3), (-48.0, 63.0, 1.6), (-20.0, -66.0, 2.2),
                      (24.0, -70.0, 2.4), (60.0, -64.0, 2.0), (-60.0, -70.0, 2.3)):
        lowpoly_pine(T, x, y, s, leaf, trunk, rot=rng.uniform(0, 1))
    for i in range(120):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(110, 320)
        lowpoly_pine(T, math.cos(a) * r, math.sin(a) * r, rng.uniform(2.0, 3.6), leaf, trunk, rot=rng.uniform(0, 1))
    T.build()
