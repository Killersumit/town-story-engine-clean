"""What every set offers to staging, crowds and sound (pure python, no Blender).

    import setinfo
    info = setinfo.get("school_hall")
    info["surface"]           default floor material for footsteps ("grass" | "concrete" | "tile" | "wood" | "carpet")
    setinfo.surface(name, x, y)  floor material at a point (regions override the default)
    info["ambience"]          looping bed from assets/sfx (amb_*.wav) and its level (dB under the voice)
    info["lanes"]             background walking lanes for extras: (x0, y0, x1, y1); extras walk either way
    info["spots"]             places for idle extras (chatting groups): (x, y, yaw)
    info["stage"]             the clear acting area around the origin: (x0, y0, x1, y1). Keep main actors inside.
    info["look"]              default look name (render/sets.py LOOKS)
    info["use"]               when to pick this set (for the auto-stager / script breakdown)

Coordinates: studs, actors near the origin, the default camera (az 0) on the +y side looking toward -y.
Indoor sets cut away any wall the camera is behind (render/sets.py cutaways), so every shot angle works.
"""
import json
import os

try:
    from . import json_meta
except ImportError:
    import json_meta

SETS = json_meta.set_table(json_meta.load_table("sets.json"))


SETLIB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "render", "setlib")


def _load_setlib():
    """Saved sets (render/setlib/<name>.json) join the catalogue, so a set built once is reused forever."""
    if not os.path.isdir(SETLIB):
        return
    for f in os.listdir(SETLIB):
        if f.endswith(".json"):
            d = json.load(open(os.path.join(SETLIB, f), encoding="utf8"))
            d["ambience"] = tuple(d["ambience"]) if d.get("ambience") else None
            d["lanes"] = [tuple(x) for x in d.get("lanes", [])]
            d["spots"] = [tuple(x) for x in d.get("spots", [])]
            d["regions"] = [(tuple(r[0]), r[1]) for r in d.get("regions", [])]
            SETS.setdefault(f[:-5], d)


def get(name):
    if name in SETS:
        return SETS[name]
    base = name.rsplit("_", 1)[0]
    return SETS.get(base, SETS["baseplate"])


_load_setlib()


def surface(name, x, y):
    info = get(name)
    for (x0, y0, x1, y1), kind in info.get("regions", []):
        if x0 <= x <= x1 and y0 <= y <= y1:
            return kind
    return info["surface"]
