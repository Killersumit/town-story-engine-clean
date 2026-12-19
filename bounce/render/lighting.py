"""Per-look lighting rig polish and subtle volumetric fog (guarded for Blender 4.5 LTS / 5.x)."""
import bpy
from mathutils import Vector

def _attr(obj, name, val):
    if hasattr(obj, name):
        try: setattr(obj, name, val)
        except Exception: pass

def _hex3(color):
    try:
        h = str(color).lstrip("#")
        return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    except Exception:
        return (1.0, 1.0, 1.0)

def _aim(ob, target):
    try: ob.rotation_euler = (Vector(target) - ob.location).to_track_quat("-Z", "Y").to_euler()
    except Exception: pass

def _add_area(scene, name, loc, target, energy, color, size, shadow=False):
    try:
        L = bpy.data.lights.new(name, "AREA")
        L.energy = float(energy); L.color = _hex3(color)
        _attr(L, "shape", "SQUARE"); _attr(L, "size", float(size)); _attr(L, "use_shadow", bool(shadow))
        ob = bpy.data.objects.new(name, L)
        scene.collection.objects.link(ob); ob.location = Vector(loc); _aim(ob, target)
        return ob
    except Exception:
        return None

def _lights(scene):
    try: return [o for o in scene.objects if getattr(o, "type", "") == "LIGHT"]
    except Exception: return []

def _flag(o, key):
    return bool(getattr(o, "get", lambda *_: None)(key))

def _has_rim(lights, target=(0.0, 0.0, 2.5)):
    t = Vector(target)
    for o in lights:
        d = getattr(o, "data", None)
        if d is None: continue
        try:
            if float(getattr(d, "energy", 0.0)) <= 0.05: continue
            typ = getattr(d, "type", "")
            if typ == "SUN":
                fwd = o.matrix_world.to_3x3() @ Vector((0.0, 0.0, -1.0)); src = -fwd
            else:
                src = o.matrix_world.translation - t
            if src.length < 1e-6: continue
            src.normalize()
            if src.y < -0.25 and src.z > 0.05 and typ in ("SUN", "AREA", "SPOT"): return True
        except Exception:
            continue
    return False

AMBIENT_FLOOR_HEX = "#101622"   # cool slate floor so dark/interior/dusk never collapse to pitch-black void


def _srgb_to_linear(hex_str):
    vals = []
    for c in _hex3(hex_str):
        vals.append(((c + 0.055) / 1.055) ** 2.4 if c > 0.04045 else c / 12.92)
    return vals


def _lift_ambient_floor(scene, look):
    """Ensure night/interior/dusk world ambient lighting stays above a cool slate floor (#101622)."""
    if look not in ("night", "hall_night", "dusk", "interior", "room"):
        return
    try:
        w = scene.world
        nt = getattr(w, "node_tree", None) if getattr(w, "use_nodes", False) else None
        if not nt:
            return
        floor_lin = _srgb_to_linear(AMBIENT_FLOOR_HEX)
        min_strength = 0.55 if look in ("night", "hall_night") else 0.62
        for n in nt.nodes:
            if n.type != "BACKGROUND":
                continue
            col_in = n.inputs.get("Color")
            str_in = n.inputs.get("Strength")
            if col_in is not None and not col_in.is_linked:
                cur = list(col_in.default_value)
                col_in.default_value = (max(cur[0], floor_lin[0]), max(cur[1], floor_lin[1]),
                                        max(cur[2], floor_lin[2]), cur[3] if len(cur) > 3 else 1.0)
            if str_in is not None and not str_in.is_linked and float(str_in.default_value) < min_strength:
                str_in.default_value = min_strength
    except Exception:
        pass


def enhance_look_lighting(scene, look_name):
    """Lift ambient floor for dark/interior/dusk looks and ensure warm key + cool fill + rim/back light."""
    created = []; look = str(look_name or "day").lower()
    try: scene["tse_look"] = look
    except Exception: pass
    _lift_ambient_floor(scene, look)
    lights = _lights(scene)
    dark = look in ("night", "hall_night", "dusk")
    interior = look in ("interior", "room", "hall", "hall_night")
    if (dark or interior) and not any(_flag(o, "tse_key") for o in lights):
        has_warm = any(float(getattr(getattr(o, "data", None), "energy", 0.0)) > 80.0 for o in lights
                       if getattr(getattr(o, "data", None), "type", "") in ("AREA", "SPOT", "POINT"))
        if not has_warm:
            k = _add_area(scene, "tse_key", (-5.5, 7.5, 7.5), (0.0, 0.0, 2.4),
                          155.0 if dark else 140.0, "#ffd29d", 4.5, shadow=True)
            if k is not None: k["tse_key"] = True; created.append(k)
    if (len(lights) < 2 or dark) and not any(_flag(o, "tse_fill") for o in lights):
        f = _add_area(scene, "tse_fill", (5.0, 8.0, 7.0), (0.0, 0.0, 2.2), 75.0 if dark else 85.0,
                      "#9ebcff" if dark else "#cfe0ff", 5.5, shadow=False)
        if f is not None: f["tse_fill"] = True; created.append(f)
    if not _has_rim(lights) and not any(_flag(o, "tse_rim") for o in lights):
        r = _add_area(scene, "tse_rim", (-4.0, -8.0, 6.5), (0.0, 0.0, 2.8), 240.0 if dark else 260.0,
                      "#bcd6ff" if look in ("night", "hall_night") else ("#ffcca0" if look == "dusk" else "#fff0d0"),
                      4.0, shadow=False)
        if r is not None: r["tse_rim"] = True; created.append(r)
    return created

def _has_fog(scene):
    try:
        if scene.get("tse_fog") or bpy.data.objects.get("tse_fog") is not None: return True
    except Exception: pass
    try:
        w = scene.world; nt = getattr(w, "node_tree", None) if getattr(w, "use_nodes", False) else None
        if nt and any(n.type in ("VOLUME_SCATTER", "VOLUME_PRINCIPLED") for n in nt.nodes): return True
    except Exception: pass
    try:
        for m in bpy.data.materials:
            if not getattr(m, "use_nodes", False): continue
            nt = getattr(m, "node_tree", None)
            if nt and any(n.type in ("VOLUME_SCATTER", "VOLUME_PRINCIPLED") for n in nt.nodes): return True
    except Exception: pass
    return False

def ensure_fog(scene, density=0.015, height=0.6):
    """Add a subtle cube volume (skipped when existing fog/mist is present, or for exterior-noon looks)."""
    try:
        if str(scene.get("tse_look", "")).lower() in ("day", "aerial", "noon"): return None
    except Exception: pass
    if _has_fog(scene): return bpy.data.objects.get("tse_fog")
    try:
        m = bpy.data.materials.new("tse_fog_mat"); _attr(m, "use_nodes", True)
        nt = m.node_tree; nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        sc = nt.nodes.new("ShaderNodeVolumeScatter")
        for k, v in (("Color", (0.82, 0.88, 0.96, 1.0)), ("Density", float(density)), ("Anisotropy", 0.2)):
            try:
                s = sc.inputs.get(k)
                if s is not None: s.default_value = v
            except Exception: pass
        try: nt.links.new(sc.outputs[0], out.inputs["Volume"])
        except Exception: return None
        h = max(2.0, float(height) * 20.0); w = 150.0
        verts = [(-w, -w, 0.0), (w, -w, 0.0), (w, w, 0.0), (-w, w, 0.0),
                 (-w, -w, h), (w, -w, h), (w, w, h), (-w, w, h)]
        faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        me = bpy.data.meshes.new("tse_fog"); me.from_pydata(verts, [], faces); me.materials.append(m)
        ob = bpy.data.objects.new("tse_fog", me); scene.collection.objects.link(ob)
        _attr(ob, "visible_shadow", False); _attr(ob, "display_type", "WIRE")
        try: scene["tse_fog"] = True
        except Exception: pass
        return ob
    except Exception:
        return None
