"""Render compatibility and premium EEVEE defaults for Blender 4.5 LTS and 5.x.

Engine ID: 'BLENDER_EEVEE_NEXT' when the build offers it (Blender 4.2-4.5 LTS), else 'BLENDER_EEVEE'
(Blender 5.x renamed EEVEE Next back to EEVEE / legacy). Cycles is explicit only: USE_CYCLES_GPU=1 or
the --cycles / --hero hero flag; never the default for animation.

Frame format: TSE_FRAME_EXT = jpg (default) | png ; TSE_JPEG_QUALITY = 1..100 (default 93).
Details: docs/render_eevee.md
"""
import os

EEVEE_NEXT = "BLENDER_EEVEE_NEXT"
EEVEE_LEGACY = "BLENDER_EEVEE"                   # helper fallback for Blender 5.x / legacy only
_ENGINE_ORDER = (EEVEE_NEXT, EEVEE_LEGACY)
FRAME_EXTS = ("jpg", "jpeg", "png")


def engine_identifiers():
    """Engine IDs this Blender build offers (needs bpy; empty outside Blender)."""
    try:
        import bpy
        return [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    except Exception:
        return []


def eevee_engine_id():
    """'BLENDER_EEVEE_NEXT' first (4.5 LTS), else 'BLENDER_EEVEE' (5.x fallback), else first available."""
    avail = engine_identifiers()
    for ident in _ENGINE_ORDER:
        if ident in avail:
            return ident
    return avail[0] if avail else EEVEE_NEXT


def _env_on(name):
    return os.environ.get(name, "").strip().lower() in ("1", "true", "yes", "on")


def cycles_requested():
    """Cycles only when explicitly asked: USE_CYCLES_GPU=1 (hero/still mode, never animation default)."""
    return _env_on("USE_CYCLES_GPU")


def _setattr(obj, attr, value):
    """Defensive setter: only touches attributes this Blender build actually exposes."""
    if obj is None or not hasattr(obj, attr):
        return False
    try:
        setattr(obj, attr, value)
        return True
    except Exception:
        return False


def apply_eevee_premium(scene, samples=16, final=False, blur=0.5):
    """Premium EEVEE Next: soft shadows, screen-space raytracing/GI, volumetrics, motion blur."""
    ee = scene.eevee
    r = scene.render
    n = max(int(samples or 0), 24 if final else 16)
    _setattr(ee, "taa_render_samples", n)
    # soft shadows
    _setattr(ee, "use_shadows", True)
    _setattr(ee, "shadow_ray_count", 4 if final else 2)
    _setattr(ee, "shadow_step_count", 16 if final else 8)
    _setattr(ee, "use_shadow_jitter_viewport", True)
    _setattr(ee, "use_shadow_jitter", True)
    _setattr(ee, "shadow_resolution_scale", 1.0 if final else 0.5)
    # screen-space raytracing + fast GI / reflections
    _setattr(ee, "use_raytracing", True)
    rto = getattr(ee, "ray_tracing_options", None)
    _setattr(rto, "resolution_scale", "1" if final else "2")
    _setattr(rto, "use_denoise", True)
    _setattr(rto, "denoise_spatial", True)
    _setattr(rto, "denoise_temporal", True)
    _setattr(rto, "denoise_bilateral", True)
    _setattr(rto, "screen_trace_quality", 0.35 if final else 0.2)
    _setattr(rto, "screen_trace_thickness", 0.2)
    _setattr(rto, "trace_max_roughness", 0.5)
    _setattr(ee, "use_fast_gi", True)
    _setattr(ee, "fast_gi_distance", 6.0)
    _setattr(ee, "fast_gi_resolution", "2" if final else "4")
    _setattr(ee, "fast_gi_ray_count", 2 if final else 1)
    _setattr(ee, "gi_diffuse_bounces", 2)
    _setattr(ee, "bokeh_max_size", 60.0)
    # volumetric haze / fog shadows
    _setattr(ee, "use_volumetric_shadows", True)
    _setattr(ee, "volumetric_samples", 32 if final else 24)
    _setattr(ee, "volumetric_shadow_samples", 32 if final else 16)
    _setattr(ee, "volumetric_tile_size", "4" if final else "8")
    # motion blur (renderer side)
    _setattr(r, "use_motion_blur", blur > 0)
    if blur > 0:
        _setattr(r, "motion_blur_shutter", blur)
        _setattr(r, "motion_blur_position", "CENTER")
        _setattr(ee, "motion_blur_steps", 3 if final else 2)
    return n


def setup_cycles(scene, samples=None):
    """Explicit single-frame/hero Cycles mode only. CYCLES_SAMPLES, CYCLES_DEVICE=GPU|CPU."""
    r = scene.render
    r.engine = "CYCLES"
    cy = scene.cycles
    env_n = os.environ.get("CYCLES_SAMPLES", "64")
    try:
        n = int(samples if samples is not None else env_n)
    except ValueError:
        n = 64
    _setattr(cy, "samples", max(1, n))
    _setattr(cy, "use_denoising", True)
    _setattr(cy, "max_bounces", 6)
    _setattr(cy, "diffuse_bounces", 3)
    _setattr(cy, "glossy_bounces", 3)
    _setattr(cy, "transparent_max_bounces", 16)
    if os.environ.get("CYCLES_DEVICE", "GPU").upper() == "GPU":
        try:
            import bpy
            prefs = bpy.context.preferences.addons["cycles"].preferences
            for kind in ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL"):
                try:
                    prefs.compute_device_type = kind
                    prefs.get_devices()
                    if any(d.type == kind for d in prefs.devices):
                        for d in prefs.devices:
                            d.use = d.type == kind
                        _setattr(cy, "device", "GPU")
                        break
                except Exception:
                    continue
        except Exception:
            pass
    return n


def frame_ext():
    """'jpg' (default) or 'png' from TSE_FRAME_EXT; 'jpeg' is normalised to 'jpg'."""
    ext = os.environ.get("TSE_FRAME_EXT", "").strip().lower().lstrip(".")
    if ext == "jpeg":
        ext = "jpg"
    return ext if ext in ("jpg", "png") else "jpg"


def jpeg_quality():
    """1..100 from TSE_JPEG_QUALITY (default 93)."""
    try:
        q = int(os.environ.get("TSE_JPEG_QUALITY", "93"))
    except ValueError:
        q = 93
    return max(1, min(100, q))


def apply_frame_format(scene):
    """JPEG q93 by default (env respected) for fast animation frames; PNG keeps RGBA."""
    ims = scene.render.image_settings
    ext = frame_ext()
    if ext == "png":
        _setattr(ims, "file_format", "PNG")
        _setattr(ims, "color_mode", "RGBA")
        _setattr(ims, "compression", 25)
    else:
        _setattr(ims, "file_format", "JPEG")
        _setattr(ims, "color_mode", "RGB")
        _setattr(ims, "quality", jpeg_quality())
    return ext


def frame_files(fdir):
    """Sorted numeric frame files (.jpg/.jpeg/.png) in fdir."""
    try:
        names = os.listdir(fdir)
    except OSError:
        return []
    out = [os.path.join(fdir, n) for n in names
           if os.path.splitext(n)[0].isdigit() and os.path.splitext(n)[1].lower().lstrip(".") in FRAME_EXTS]
    return sorted(out, key=lambda p: int(os.path.splitext(os.path.basename(p))[0]))


def clear_frames(fdir):
    for p in frame_files(fdir):
        try:
            os.remove(p)
        except OSError:
            pass


def frame_pattern(fdir, files=None):
    """ffmpeg image2 pattern ('%04d.jpg' / '%04d.png') matching the frames actually present."""
    files = frame_files(fdir) if files is None else files
    ext = os.path.splitext(files[0])[1] if files else "." + frame_ext()
    return os.path.join(fdir, "%04d" + ext)
