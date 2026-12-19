"""PBR micro-detail, bevels and contact shadows (guarded for Blender 4.5 LTS / 5.x)."""
import bpy
from mathutils import Vector
_SPEC = ("Specular IOR Level", "Specular")
def _col(c, a=1.0):
    if not isinstance(c, str): return tuple(c) if len(c) == 4 else (c[0], c[1], c[2], a)
    h = c.strip().lstrip("#"); v = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    v = [((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in v]; return tuple(v) + (a,)
def _attr(obj, name, val):
    if hasattr(obj, name):
        try: setattr(obj, name, val)
        except Exception: pass
def _set(node, names, value):
    for n in ((names,) if isinstance(names, str) else names):
        try: s = node.inputs.get(n); s.default_value = value; return True
        except Exception: pass
    return False
def _sock(node, names=None, output=False):
    coll = getattr(node, "outputs" if output else "inputs", None)
    for n in ([names] if isinstance(names, str) else list(names or ())):
        try: s = coll.get(n)
        except Exception: s = None
        if s is not None: return s
    try: return coll[0]
    except Exception: return None
def _principled(nt):
    try: return next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    except Exception: return None
def _link(nt, a, b):
    try: nt.links.new(a, b)
    except Exception: pass
def _inject(nt, scale, strength):
    b = _principled(nt)
    if b is None: return None
    tc = nt.nodes.new("ShaderNodeTexCoord"); nz = nt.nodes.new("ShaderNodeTexNoise")
    _set(nz, "Scale", float(scale)); _set(nz, "Detail", 3.0); _set(nz, "Roughness", 0.55)
    _link(nt, _sock(tc, "Object", True), _sock(nz, "Vector"))
    fac = _sock(nz, ("Fac", "Factor"), True); ri = _sock(b, "Roughness")
    if ri is not None and not getattr(ri, "is_linked", False):
        m = nt.nodes.new("ShaderNodeMath"); m.operation = "MULTIPLY_ADD"; _link(nt, fac, m.inputs[0]); m.inputs[1].default_value = 0.16
        try: m.inputs[2].default_value = max(0.0, min(1.0, float(ri.default_value) - 0.08)); _link(nt, m.outputs[0], ri)
        except Exception: pass
    ni = _sock(b, "Normal")
    if ni is not None and not getattr(ni, "is_linked", False) and strength > 0:
        bp = nt.nodes.new("ShaderNodeBump"); _set(bp, "Strength", float(strength)); _set(bp, "Distance", 0.02)
        _link(nt, fac, _sock(bp, "Height")); _link(nt, _sock(bp, "Normal", True), ni)
    return b
def pbr_material(name, base_color, roughness=0.7, noise_scale=8.0, bump_strength=0.15, metallic=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name); _attr(m, "use_nodes", True)
    nt = m.node_tree; b = _principled(nt)
    if b is None:
        try:
            out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"); b = nt.nodes.new("ShaderNodeBsdfPrincipled")
            _link(nt, _sock(b, None, True), out.inputs["Surface"])
        except Exception: return m
    _set(b, "Base Color", _col(base_color)); _set(b, "Roughness", float(roughness)); _set(b, "Metallic", float(metallic))
    _set(b, _SPEC, 0.4); _inject(nt, noise_scale, bump_strength); m["tse_pbr"] = True; return m
def apply_pbr(mat):
    if mat is None or not getattr(mat, "use_nodes", False): return mat
    g = getattr(mat, "get", lambda *_: None)
    if g("tse_pbr") or g("no_haze") or g("tse_pbr_skip"): return mat
    nt = getattr(mat, "node_tree", None); b = _principled(nt) if nt is not None else None
    if b is None: return mat
    est = _sock(b, "Emission Strength")
    if est is not None and float(getattr(est, "default_value", 0.0)) > 0.01: mat["tse_pbr_skip"] = True; return mat
    _inject(nt, 8.0, 0.15); mat["tse_pbr"] = True; return mat
def add_bevel(obj, width=0.02, segments=2):
    if obj is None or getattr(obj, "type", "") != "MESH": return None
    g = getattr(obj, "get", lambda *_: None)
    if g("exclude") or g("tse_exclude") or g("no_bevel"): return None
    for md in getattr(obj, "modifiers", []):
        if getattr(md, "type", "") == "BEVEL":
            if g("tse_bevel"): md.width, md.segments = width, segments
            return md
    try:
        md = obj.modifiers.new("tse_bevel", "BEVEL"); md.width, md.segments = width, segments
        _attr(md, "limit_method", "ANGLE"); _attr(md, "angle_limit", 0.5236)
        obj["tse_bevel"] = True; return md
    except Exception: return None
def _objects(root):
    if root is None: return []
    if isinstance(root, (list, tuple, set)): return list(root)
    if hasattr(root, "all_objects"): return list(root.all_objects)
    if hasattr(root, "objects") and not hasattr(root, "type"): return list(root.objects)
    out = [root]
    for c in getattr(root, "children", []): out += _objects(c)
    return out
def _skinned(obj):
    p = obj
    while p is not None:
        if getattr(p, "type", "") == "ARMATURE" or any(getattr(m, "type", "") == "ARMATURE" for m in getattr(p, "modifiers", [])): return True
        p = getattr(p, "parent", None)
    return False
def bevel_all_objects(root, min_dim=0.05, max_dim=20.0):
    done = []
    for ob in _objects(root):
        g = getattr(ob, "get", lambda *_: None)
        if getattr(ob, "type", "") != "MESH" or g("exclude") or g("tse_exclude") or g("no_bevel") or _skinned(ob): continue
        if any(getattr(m, "type", "") == "BEVEL" for m in getattr(ob, "modifiers", [])): continue
        d = list(getattr(ob, "dimensions", []))
        if not d or min(d) < min_dim or max(d) > max_dim: continue
        if add_bevel(ob, width=min(0.02, min(d) * 0.2)): done.append(ob)
    return done
def _contact_mat(opacity):
    op = max(0.0, min(1.0, float(opacity))); nm = "tse_contact_%02d" % int(round(op * 100))
    m = bpy.data.materials.get(nm)
    if m: return m
    m = bpy.data.materials.new(nm); _attr(m, "use_nodes", True); nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); lw = nt.nodes.new("ShaderNodeLayerWeight"); _set(lw, "Blend", 0.35)
    ramp = nt.nodes.new("ShaderNodeValToRGB"); e = ramp.color_ramp.elements
    e[0].position, e[0].color = 0.0, (op, op, op, 1.0); e[1].position, e[1].color = 1.0, (0.0, 0.0, 0.0, 1.0)
    tr = nt.nodes.new("ShaderNodeBsdfTransparent"); dk = nt.nodes.new("ShaderNodeBsdfDiffuse"); mix = nt.nodes.new("ShaderNodeMixShader")
    _set(dk, "Color", (0.015, 0.015, 0.018, 1.0))
    _link(nt, _sock(lw, "Facing", True), ramp.inputs[0]); _link(nt, _sock(ramp, None, True), mix.inputs[0])
    _link(nt, _sock(tr, None, True), mix.inputs[1]); _link(nt, _sock(dk, None, True), mix.inputs[2]); _link(nt, _sock(mix, None, True), out.inputs["Surface"])
    _attr(m, "surface_render_method", "BLENDED"); _attr(m, "blend_method", "BLEND"); _attr(m, "shadow_method", "NONE")
    m["no_haze"] = True; return m
def add_contact_shadow(obj, radius=0.5, opacity=0.5):
    if obj is None or getattr(obj, "type", "") == "ARMATURE": return None
    g = lambda o: getattr(o, "get", lambda *_: None)
    if g(obj)("dynamic") or g(obj)("actor") or g(obj)("tse_contact") or _skinned(obj): return None
    p = getattr(obj, "parent", None)
    while p is not None and not g(p)("actor") and getattr(p, "type", "") != "ARMATURE": p = getattr(p, "parent", None)
    if p is not None: return None
    name = "%s_contact" % getattr(obj, "name", "obj")
    if bpy.data.objects.get(name) is not None: return bpy.data.objects.get(name)
    try: bpy.context.view_layer.update()
    except Exception: pass
    xs, ys, zs = [], [], []
    for o in [obj] + list(getattr(obj, "children_recursive", [])):
        if getattr(o, "type", "") == "MESH":
            for c in o.bound_box:
                w = o.matrix_world @ Vector(c); xs.append(w.x); ys.append(w.y); zs.append(w.z)
    if not xs: w = obj.matrix_world.translation; xs, ys, zs = [w.x], [w.y], [w.z]
    cx, cy, fz = (min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0, min(zs)
    rad = float(radius) if radius else max(0.35, 0.62 * max(max(xs) - min(xs), max(ys) - min(ys)))
    me = bpy.data.meshes.new(name); me.from_pydata([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [], [(0, 1, 2, 3)])
    me.materials.append(_contact_mat(opacity)); ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob); ob.location = (cx, cy, fz + 0.015); ob.scale = (rad, rad, 1.0)
    _attr(ob, "visible_shadow", False)
    try: ob.parent = obj; ob.matrix_parent_inverse = obj.matrix_world.inverted()
    except Exception: pass
    ob["tse_contact"] = True; return ob
def post_process_set_materials(root):
    objs = _objects(root); seen = set()
    for ob in objs:
        for slot in getattr(ob, "material_slots", []) if getattr(ob, "type", "") == "MESH" else []:
            mat = getattr(slot, "material", None)
            if mat is not None and mat.name not in seen: seen.add(mat.name); apply_pbr(mat)
    bevel_all_objects(objs); return len(seen)
