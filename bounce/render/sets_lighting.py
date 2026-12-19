"""Sky, sun/point lights and distance haze for sets (Blender side)."""
import math

import bpy
from mathutils import Vector

if __package__:
    from .sets_common import hexcol, _link
else:
    from sets_common import hexcol, _link

# ------------------------------------------------------------------ sky / lights


def sky(scene, kind, lk):
    """World: the camera sees a painted skybox (gradient + clouds, or navy + 4-point stars); everything else is lit
    by a flat ambient colour (blue-violet: that is what tints the shadows)."""
    w = bpy.data.worlds.new("sky")
    scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    L = nt.links.new
    out = nt.nodes.new("ShaderNodeOutputWorld")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nrm = nt.nodes.new("ShaderNodeVectorMath")
    nrm.operation = "NORMALIZE"
    L(tc.outputs["Generated"], nrm.inputs[0])
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    L(nrm.outputs[0], sep.inputs[0])

    def math(op, a, b=None, v=None):
        n = nt.nodes.new("ShaderNodeMath")
        n.operation = op
        for i, x in enumerate((a, b)):
            if x is None:
                continue
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = x
            else:
                L(x, n.inputs[i])
        return n.outputs[0]

    def ramp(fac, stops):
        r = nt.nodes.new("ShaderNodeValToRGB")
        els = r.color_ramp.elements
        while len(els) < len(stops):
            els.new(0.5)
        for e, (p, c) in zip(els, stops):
            e.position = p
            e.color = hexcol(c)
        L(fac, r.inputs[0])
        return r.outputs[0]

    def mixc(fac, a, b, blend="MIX"):
        n = nt.nodes.new("ShaderNodeMix")
        n.data_type = "RGBA"
        n.blend_type = blend
        for i, x in ((0, fac), (6, a), (7, b)):
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = x
            elif isinstance(x, tuple):
                n.inputs[i].default_value = x
            else:
                L(x, n.inputs[i])
        return n.outputs[2]

    z = sep.outputs["Z"]
    # dome projection for clouds / stars: p = xy / (z + 0.12)
    zc = math("ADD", z, 0.12)
    zc = math("MAXIMUM", zc, 0.02)
    px = math("DIVIDE", sep.outputs["X"], zc)
    py = math("DIVIDE", sep.outputs["Y"], zc)
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    L(px, comb.inputs["X"])
    L(py, comb.inputs["Y"])
    dome = comb.outputs[0]
    if kind == "night":
        col = ramp(z, [(0.0, "#1c2d3d"), (0.06, "#142030"), (0.3, "#101622"), (1.0, "#101622")])
        # big sparse grey 4-point stars + a few small dots
        rot = nt.nodes.new("ShaderNodeVectorRotate")
        rot.rotation_type = "Z_AXIS"
        rot.inputs["Angle"].default_value = math_rad(17)
        L(dome, rot.inputs["Vector"])
        vor = nt.nodes.new("ShaderNodeTexVoronoi")
        vor.voronoi_dimensions = "2D"
        vor.inputs["Scale"].default_value = 1.5
        vor.inputs["Randomness"].default_value = 0.7
        L(rot.outputs[0], vor.inputs["Vector"])
        d = nt.nodes.new("ShaderNodeVectorMath")
        d.operation = "SUBTRACT"
        L(rot.outputs[0], d.inputs[0])
        L(vor.outputs["Position"], d.inputs[1])
        ds = nt.nodes.new("ShaderNodeSeparateXYZ")
        L(d.outputs[0], ds.inputs[0])
        ax = math("POWER", math("ABSOLUTE", ds.outputs["X"]), 0.5)
        ay = math("POWER", math("ABSOLUTE", ds.outputs["Y"]), 0.5)
        astro = math("ADD", ax, ay)                     # astroid-like: small along the axes -> 4 points
        star = math("SUBTRACT", 1.0, math("DIVIDE", astro, 0.42))
        star = math("MAXIMUM", star, 0.0)
        star = math("POWER", star, 1.6)
        # keep only ~35 % of cells, random brightness
        cs = nt.nodes.new("ShaderNodeSeparateColor")
        L(vor.outputs["Color"], cs.inputs[0])
        keep = math("GREATER_THAN", cs.outputs[0], 0.78)
        star = math("MULTIPLY", star, keep)
        star = math("MULTIPLY", star, math("ADD", 0.45, math("MULTIPLY", cs.outputs[1], 0.5)))
        above = math("GREATER_THAN", z, 0.06)
        star = math("MULTIPLY", star, above)
        col = mixc(star, col, hexcol("#8a90b8"))
        # tiny dots
        vor2 = nt.nodes.new("ShaderNodeTexVoronoi")
        vor2.voronoi_dimensions = "2D"
        vor2.inputs["Scale"].default_value = 14.0
        L(dome, vor2.inputs["Vector"])
        dot = math("LESS_THAN", vor2.outputs["Distance"], 0.035)
        cs2 = nt.nodes.new("ShaderNodeSeparateColor")
        L(vor2.outputs["Color"], cs2.inputs[0])
        dot = math("MULTIPLY", dot, math("GREATER_THAN", cs2.outputs[0], 0.7))
        dot = math("MULTIPLY", dot, math("MULTIPLY", above, 0.0))
        col = mixc(dot, col, hexcol("#9aa0c8"))
    else:
        col = ramp(z, lk.get("sky") or [(0.0, "#cfe9f6"), (0.06, "#a9d6f6"), (0.25, "#5aa6f2"), (0.7, "#2a78e6")])
        # cumulus: fbm noise on the dome, thresholded, with a slightly grey-blue underside
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.noise_dimensions = "3D"
        nz.inputs["Scale"].default_value = 0.9
        nz.inputs["Detail"].default_value = 7.0
        nz.inputs["Roughness"].default_value = 0.58
        L(dome, nz.inputs["Vector"])
        cov = ramp(nz.outputs["Fac"], [(0.48, "#000000"), (0.62, "#ffffff")])
        cs = nt.nodes.new("ShaderNodeSeparateColor")
        L(cov, cs.inputs[0])
        cloud = cs.outputs[0]
        fade = math("MULTIPLY", math("SUBTRACT", z, 0.015), 9.0)
        fade = math("MINIMUM", math("MAXIMUM", fade, 0.0), 1.0)
        cloud = math("MULTIPLY", cloud, fade)
        shade = ramp(nz.outputs["Fac"], lk.get("clouds") or [(0.5, "#c8d6ea"), (0.75, "#ffffff")])
        col = mixc(math("MULTIPLY", cloud, 0.95), col, shade)
    cam_bg = nt.nodes.new("ShaderNodeBackground")
    cam_bg.inputs["Strength"].default_value = 1.0
    L(col, cam_bg.inputs["Color"])
    amb = lk["ambient"]
    light_bg = nt.nodes.new("ShaderNodeBackground")
    ac = hexcol(amb["color"])
    if kind == "night":
        fl = hexcol("#101622")
        ac = (max(ac[0], fl[0]), max(ac[1], fl[1]), max(ac[2], fl[2]), ac[3])
    light_bg.inputs["Color"].default_value = ac
    light_bg.inputs["Strength"].default_value = max(amb["strength"], 0.52 if kind == "night" else 0.0)
    lp = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    L(lp.outputs["Is Camera Ray"], mix.inputs[0])
    L(light_bg.outputs[0], mix.inputs[1])
    L(cam_bg.outputs[0], mix.inputs[2])
    L(mix.outputs[0], out.inputs["Surface"])
    return w


def math_rad(d):
    return math.radians(d)


def sun(energy=2.75, elev=52, az=-38, color="#fff1dc", angle=2.0, shadow=True):
    """az in camera terms: 0 = behind the default camera (+y side), negative = screen-left (+x)."""
    s = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    s.data.energy = energy
    s.data.angle = math.radians(angle)
    s.data.color = hexcol(color)[:3]
    s.data.use_shadow = shadow
    a, e = math.radians(az), math.radians(elev)
    d = Vector((-math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))
    s.rotation_mode = "QUATERNION"
    s.rotation_quaternion = d.to_track_quat("Z", "Y")
    try:
        s.data.shadow_maximum_resolution = 0.02
    except Exception:
        pass
    _link(s)
    return s


def point(loc, color, energy=300.0, radius=0.5):
    L = bpy.data.lights.new("glow", "POINT")
    L.energy = energy
    L.color = hexcol(color)[:3]
    L.shadow_soft_size = radius
    ob = _link(bpy.data.objects.new("glow", L))
    ob.location = loc
    return ob


# ------------------------------------------------------------------ haze


def apply_haze(lk):
    """Distance haze baked into every set material (not actors, not effects): mix toward the haze colour by
    view distance, f = max * (1 - exp(-(d - start) / scale)). Cheap, anti-aliased, leaves the skybox alone."""
    hz = lk.get("haze")
    if not hz:
        return
    for m in list(bpy.data.materials):
        if not m.use_nodes or m.get("no_haze") or m.get("hazed"):
            continue
        nt = m.node_tree
        outs = [n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"]
        if not outs or not outs[0].inputs["Surface"].is_linked:
            continue
        o = outs[0]
        src = o.inputs["Surface"].links[0].from_socket
        cam = nt.nodes.new("ShaderNodeCameraData")
        n1 = nt.nodes.new("ShaderNodeMath")
        n1.operation = "SUBTRACT"
        nt.links.new(cam.outputs["View Distance"], n1.inputs[0])
        n1.inputs[1].default_value = hz["start"]
        n2 = nt.nodes.new("ShaderNodeMath")
        n2.operation = "MULTIPLY"
        nt.links.new(n1.outputs[0], n2.inputs[0])
        n2.inputs[1].default_value = -1.0 / hz["scale"]
        n3 = nt.nodes.new("ShaderNodeMath")
        n3.operation = "MINIMUM"
        nt.links.new(n2.outputs[0], n3.inputs[0])
        n3.inputs[1].default_value = 0.0
        n4 = nt.nodes.new("ShaderNodeMath")
        n4.operation = "EXPONENT"
        nt.links.new(n3.outputs[0], n4.inputs[0])
        n5 = nt.nodes.new("ShaderNodeMath")
        n5.operation = "MULTIPLY_ADD"     # (exp * -max) + max
        nt.links.new(n4.outputs[0], n5.inputs[0])
        n5.inputs[1].default_value = -hz["max"]
        n5.inputs[2].default_value = hz["max"]
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = hexcol(hz["color"])
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(n5.outputs[0], mix.inputs[0])
        nt.links.new(src, mix.inputs[1])
        nt.links.new(em.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], o.inputs["Surface"])
        m["hazed"] = True
