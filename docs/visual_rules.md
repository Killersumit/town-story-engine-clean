# Visual quality rules (Phase 3)

Target: Blender 4.5 LTS (`BLENDER_EEVEE_NEXT`) and 5.x fallback. bpy attribute/socket access uses
`hasattr`/`getattr`/`try-except` guards so both run the same code.

Verified on Blender 5.3.0 (local `--background` smoke test, no render): `pbr_material`, `apply_pbr`
(including idempotency), `add_bevel`, `add_contact_shadow`, `enhance_look_lighting`, and `ensure_fog`
(non-day look) all execute and produce expected nodes/modifiers/lights. No socket/attribute guard fixes
were needed. Notes: 5.3 Noise output is `Factor` while 4.5 LTS uses `Fac` (the module's
`("Fac", "Factor")` guard covers both); `Material.shadow_method` is absent in 5.3 (guarded via `_attr`);
`Material.use_nodes` still exists but emits a deprecation warning (removal slated for 6.0).
Env flags `TSE_NO_LIGHT_ENHANCE`, `TSE_BEVEL_OFF`, `TSE_PBR_OFF` are checked at the call site in
`bounce/render/blender_render.py`, not inside `materials.py`/`lighting.py`.

## Modules

- `bounce/render/materials.py`
  - `pbr_material(name, base_color, roughness=0.7, noise_scale=8.0, bump_strength=0.15, metallic=0.0)`:
    Principled BSDF + Object-coordinate Noise -> Bump + mild Roughness variation.
  - `apply_pbr(mat)`: injects Noise -> Bump + mild Roughness variation into existing flat Principled
    materials; idempotent via `tse_pbr`. Skips emission, `no_haze`, and linked Normal/Roughness.
  - `add_bevel(obj, width=0.02, segments=2)`: 2-segment Bevel modifier (ANGLE limit 30 deg); updates
    its own modifier; skips `exclude` / `no_bevel` objects.
  - `bevel_all_objects(root, min_dim=0.05, max_dim=20.0)`: bevels box-like meshes in range; skips
    skinned meshes (Armature modifier/ancestor) and existing bevels.
  - `add_contact_shadow(obj, radius=0.5, opacity=0.5)`: shadow plane parented under a static prop
    (0.015 above floor). Layer Weight -> ColorRamp -> Mix with Transparent BSDF; skips dynamic/actor/skinned.
  - `post_process_set_materials(root)`: `apply_pbr` on set materials, then `bevel_all_objects`.
- `bounce/render/lighting.py`
  - `enhance_look_lighting(scene, look_name)`: adds a soft cool area fill (`tse_fill`) when fewer
    than 2 lights exist; adds a rim area light (`tse_rim`) when no back/rim light is detected.
  - `ensure_fog(scene, density=0.015, height=0.6)`: subtle cube volume (`tse_fog`) if no existing
    world/material volume fog; skipped for `day` / `aerial` / `noon` looks.

## Render hooks (`bounce/render/blender_render.py`)

- After `sets.build` + props + `sets.finish`: `enhance_look_lighting`, `ensure_fog` (non-noon),
  `post_process_set_materials(SET_OBJS)`.
- Static prop roots (no path/visibility animation) get `bevel_all_objects` + `add_contact_shadow`;
  moving props (`path`, `turkey`, `sign`) are flagged `dynamic`; skinned actors/hand props untouched.

## Environment flags

- `TSE_NO_LIGHT_ENHANCE=1` — skip lighting enhancement and fog.
- `TSE_BEVEL_OFF=1` — skip prop bevels and contact shadows.
- `TSE_PBR_OFF=1` — skip `post_process_set_materials` (PBR conversion + set bevels).

Assets: prefer curated CC0 PBR/GLB in `assets_ext/public` (not present in this clean clone) plus
procedural shader detail over downloading new low-poly packs per story.
