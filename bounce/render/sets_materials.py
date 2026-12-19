"""Baseplate texture and procedural ground materials for sets (Blender side)."""
import os

import bpy

if __package__:
    from .sets_common import ROOT, plane, hexcol
else:
    from sets_common import ROOT, plane, hexcol

# ------------------------------------------------------------------ baseplate texture

STUD_PITCH = 1.36  # studs between square centres: slap f10 floor rows give pitch/camera-height 0.38 with h 3.6


def _stud_images(px=256):
    """Colour + height for one tile of the Roblox 2022 baseplate: a lime plate with one inset rounded square
    (48 % of the pitch, corner radius 30 % of its half size), a dark-green groove ring around it, the square
    floor a touch lighter. Measured from slap f10/f45: plate (82,184,72), square (90,199,72), groove ~#2e8f2c."""
    import numpy as np
    y, x = np.mgrid[0:px, 0:px].astype(np.float32) / px
    cx, cy = x - 0.5, y - 0.5
    half, rad = 0.235, 0.075
    qx, qy = np.abs(cx) - (half - rad), np.abs(cy) - (half - rad)
    d = np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2) + np.minimum(np.maximum(qx, qy), 0) - rad
    plate = np.array(hexcol("#58bb47")[:3], np.float32)
    floor = np.array(hexcol("#5fc44c")[:3], np.float32)
    groove = np.array(hexcol("#17681a")[:3], np.float32)
    inside = np.clip(0.5 - d / 0.006, 0, 1)[..., None]
    col = floor * inside + plate * (1 - inside)
    ring = np.exp(-((d + 0.011) / 0.019) ** 2)[..., None]          # groove just inside the edge
    col = col * (1 - ring) + groove * ring
    halo = (np.exp(-np.maximum(d, 0) / 0.03) * (d > 0))[..., None]  # soft shade on the plate around the edge
    col = col * (1 - 0.12 * halo)
    # height: plate 1, recess 0 with a short rounded wall
    h = np.clip((d + 0.012) / 0.024, 0, 1)
    h = h * h * (3 - 2 * h)
    rgba = np.concatenate([col, np.ones_like(col[..., :1])], -1)
    img = bpy.data.images.new("stud_col", px, px, alpha=False, float_buffer=True)
    img.pixels.foreach_set(rgba.astype(np.float32).ravel())
    himg = bpy.data.images.new("stud_h", px, px, alpha=False, float_buffer=True)
    hh = np.repeat(h[..., None], 3, -1)
    himg.pixels.foreach_set(np.concatenate([hh, np.ones_like(hh[..., :1])], -1).astype(np.float32).ravel())
    try:
        himg.colorspace_settings.name = "Non-Color"
    except Exception:
        pass
    img.update()
    himg.update()
    return img, himg


def baseplate(size=1600.0, pitch=STUD_PITCH):
    ob = plane("baseplate", -size / 2, -size / 2, size / 2, size / 2, 0, bpy.data.materials.new("baseplate"))
    m = ob.data.materials[0]
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.62
    try:
        b.inputs["Specular IOR Level"].default_value = 0.3
    except KeyError:
        pass
    col, hgt = _stud_images()
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / pitch, 1 / pitch, 1)
    mp.inputs["Location"].default_value = (0.5, 0.5, 0)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = col
    tx.interpolation = "Smart"
    th = nt.nodes.new("ShaderNodeTexImage")
    th.image = hgt
    th.interpolation = "Smart"
    for t in (tx, th):
        nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.45
    bump.inputs["Distance"].default_value = 0.05
    nt.links.new(th.outputs["Color"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    nt.links.new(tx.outputs["Color"], b.inputs["Base Color"])
    return ob


# ------------------------------------------------------------------ procedural ground materials


def _noise_mat(name, c1, c2, scale=40.0, rough=0.85, speck=None, speck_scale=260.0, bump=0.0, detail=4.0):
    """Two-colour noise material (concrete, asphalt, lawn, mulch); optional dark speckles and bump."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    try:
        b.inputs["Specular IOR Level"].default_value = 0.25
    except KeyError:
        pass
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale / 100.0
    nz.inputs["Detail"].default_value = detail
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[0].color = hexcol(c1)
    ramp.color_ramp.elements[1].position = 0.65
    ramp.color_ramp.elements[1].color = hexcol(c2)
    nt.links.new(nz.outputs["Fac"], ramp.inputs[0])
    col = ramp.outputs[0]
    if speck:
        vz = nt.nodes.new("ShaderNodeTexNoise")
        vz.inputs["Scale"].default_value = speck_scale / 100.0 * 10
        vz.inputs["Detail"].default_value = 2.0
        nt.links.new(tc.outputs["Object"], vz.inputs["Vector"])
        r2 = nt.nodes.new("ShaderNodeValToRGB")
        r2.color_ramp.elements[0].position = 0.3
        r2.color_ramp.elements[0].color = (1, 1, 1, 1)
        r2.color_ramp.elements[1].position = 0.36
        r2.color_ramp.elements[1].color = (0, 0, 0, 1)
        nt.links.new(vz.outputs["Fac"], r2.inputs[0])
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        nt.links.new(r2.outputs[0], mix.inputs[0])
        nt.links.new(col, mix.inputs[6])
        mix.inputs[7].default_value = hexcol(speck)
        col = mix.outputs[2]
    nt.links.new(col, b.inputs["Base Color"])
    if bump:
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump
        bp.inputs["Distance"].default_value = 0.02
        nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


TEX = os.path.join(ROOT, "assets", "textures")


def tex_mat(name, kind, tile=10.0, tint="#ffffff", tint_mix=0.0, bright=1.0, rough=0.85, normal=0.6):
    """Image-textured ground (assets/textures/<kind>_col.jpg + _nrm.jpg, CC0), tiled every `tile` studs in object
    space (planes/batches sit at the origin, so this is world space), optionally tinted toward a Roblox colour."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    try:
        b.inputs["Specular IOR Level"].default_value = 0.25
    except KeyError:
        pass
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0 / tile, 1.0 / tile, 1.0 / tile)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    col = nt.nodes.new("ShaderNodeTexImage")
    col.image = bpy.data.images.load(os.path.join(TEX, kind + "_col.jpg"), check_existing=True)
    nt.links.new(mp.outputs["Vector"], col.inputs["Vector"])
    out = col.outputs["Color"]
    if tint_mix > 0:
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "COLOR"
        mix.inputs[0].default_value = tint_mix
        nt.links.new(out, mix.inputs[6])
        mix.inputs[7].default_value = hexcol(tint)
        out = mix.outputs[2]
    if abs(bright - 1.0) > 1e-3:
        bc = nt.nodes.new("ShaderNodeBrightContrast")
        bc.inputs["Bright"].default_value = bright - 1.0
        nt.links.new(out, bc.inputs["Color"])
        out = bc.outputs["Color"]
    nt.links.new(out, b.inputs["Base Color"])
    np_ = os.path.join(TEX, kind + "_nrm.jpg")
    if normal and os.path.exists(np_):
        nm = nt.nodes.new("ShaderNodeTexImage")
        nm.image = bpy.data.images.load(np_, check_existing=True)
        nm.image.colorspace_settings.name = "Non-Color"
        nt.links.new(mp.outputs["Vector"], nm.inputs["Vector"])
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = normal
        nt.links.new(nm.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], b.inputs["Normal"])
    return m


def grass_mat(name="grass"):
    return tex_mat(name, "grass", tile=9.0, tint="#7fd13b", tint_mix=0.5, bright=1.28, rough=0.95, normal=0.8)


def concrete_mat(name="concrete", tint="#c9c5cf"):
    return tex_mat(name, "concrete", tile=12.0, tint=tint, tint_mix=0.25, bright=1.0, rough=0.9, normal=0.5)


def asphalt_mat(name="asphalt"):
    return tex_mat(name, "asphalt", tile=10.0, tint="#44444c", tint_mix=0.2, bright=1.0, rough=0.85, normal=0.5)


def _brick_mat(name="brick", c1="#a66a5c", c2="#97604f", mortar="#d4c6c0", scale=1.7):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.85
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    # bricks on vertical faces: use (x + y, z) so walls facing either axis get bricks
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    add = nt.nodes.new("ShaderNodeMath")
    add.operation = "ADD"
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    nt.links.new(sep.outputs["X"], add.inputs[0])
    nt.links.new(sep.outputs["Y"], add.inputs[1])
    nt.links.new(add.outputs[0], comb.inputs["X"])
    nt.links.new(sep.outputs["Z"], comb.inputs["Y"])
    nt.links.new(comb.outputs[0], mp.inputs["Vector"])
    mp.inputs["Scale"].default_value = (scale, scale, scale)
    br = nt.nodes.new("ShaderNodeTexBrick")
    br.inputs["Color1"].default_value = hexcol(c1)
    br.inputs["Color2"].default_value = hexcol(c2)
    br.inputs["Mortar"].default_value = hexcol(mortar)
    br.inputs["Scale"].default_value = 1.0
    br.inputs["Mortar Size"].default_value = 0.035
    br.inputs["Brick Width"].default_value = 1.1
    br.inputs["Row Height"].default_value = 0.42
    br.offset = 0.5
    nt.links.new(mp.outputs["Vector"], br.inputs["Vector"])
    nt.links.new(br.outputs["Color"], b.inputs["Base Color"])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.35
    bp.inputs["Distance"].default_value = 0.03
    nt.links.new(br.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m
