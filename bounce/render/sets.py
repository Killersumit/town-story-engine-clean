"""Sets, looks, props and effects for the bounce renderer (Blender side): thin facade.

The implementation is split across sets_common.py (looks + mesh/material basics),
sets_materials.py (baseplate + ground materials), sets_lighting.py (sky/lights/haze),
sets_builtin.py (dressing + built-in sets), sets_visibility.py (cutaways/occluders/movers),
sets_load.py (build dispatch + prop/sign) and sets_effects.py (keyed effects).
"""
import math
import os
import random
import sys

import bpy
from mathutils import Vector

if __package__:
    from .sets_common import (
        Batch, HERE, LOOKS, ROOT, SET_LOOK, _link, box, emit_mat, hexcol,
        look_for, mat, plane,
    )
    from .sets_materials import (
        STUD_PITCH, TEX, _brick_mat, _noise_mat, _stud_images, asphalt_mat,
        baseplate, concrete_mat, grass_mat, tex_mat,
    )
    from .sets_lighting import (
        apply_haze, math_rad, point, sky, sun,
    )
    from .sets_builtin import (
        _behind_ok, _baseplate_set, _clear, _driveway_set, _lane_ok, _midground,
        _models, lowpoly_pine, ring, stepped_wall, voxel_pine,
    )
    from .sets_visibility import (
        CUTAWAYS, MOVERS, OCCLUDERS, SHOT_HIDE, _all_children, _mover_pos,
        _seg_hits_box, apply_shot_hides, cutaway, mover_blocks, occluder,
        occluder_blocks, precompute_shot_hides, update_cutaways, update_movers,
    )
    from .sets_load import SCHOOL_SETS, _sign, build, finish, prop
    from .sets_effects import (
        _billboard, _ease_out, _key_life, _star_mesh, build_effects,
        update_effects,
    )
else:
    from sets_common import (
        Batch, HERE, LOOKS, ROOT, SET_LOOK, _link, box, emit_mat, hexcol,
        look_for, mat, plane,
    )
    from sets_materials import (
        STUD_PITCH, TEX, _brick_mat, _noise_mat, _stud_images, asphalt_mat,
        baseplate, concrete_mat, grass_mat, tex_mat,
    )
    from sets_lighting import (
        apply_haze, math_rad, point, sky, sun,
    )
    from sets_builtin import (
        _behind_ok, _baseplate_set, _clear, _driveway_set, _lane_ok, _midground,
        _models, lowpoly_pine, ring, stepped_wall, voxel_pine,
    )
    from sets_visibility import (
        CUTAWAYS, MOVERS, OCCLUDERS, SHOT_HIDE, _all_children, _mover_pos,
        _seg_hits_box, apply_shot_hides, cutaway, mover_blocks, occluder,
        occluder_blocks, precompute_shot_hides, update_cutaways, update_movers,
    )
    from sets_load import SCHOOL_SETS, _sign, build, finish, prop
    from sets_effects import (
        _billboard, _ease_out, _key_life, _star_mesh, build_effects,
        update_effects,
    )
