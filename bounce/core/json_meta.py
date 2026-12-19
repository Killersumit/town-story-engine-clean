"""Load the JSON metadata tables kept next to this module (sets.json, props.json; no Blender)."""
import json
from pathlib import Path

_HERE = Path(__file__).resolve().parent


def load_table(filename):
    """-> dict parsed from filename next to this module (UTF-8)."""
    with open(_HERE / filename, encoding="utf8") as f:
        return json.load(f)


def _tuple(v):
    return tuple(v) if isinstance(v, list) else v


def set_table(sets):
    """Restore Python tuple types in a sets registry loaded from sets.json (in place)."""
    for info in sets.values():
        for key in ("ambience", "stage"):
            if info.get(key) is not None:
                info[key] = _tuple(info[key])
        for key in ("lanes", "spots"):
            if key in info:
                info[key] = [_tuple(x) for x in info[key]]
        if "regions" in info:
            info["regions"] = [(_tuple(r[0]), r[1]) for r in info["regions"]]
    return sets


def prop_table(props):
    """Restore Python tuple types in a props mapping loaded from props.json (in place)."""
    for info in props.values():
        for key in ("size", "grip", "hold_rot"):
            if key in info:
                info[key] = _tuple(info[key])
    return props


def tuples(table):
    """-> {key: tuple(value)} for a flat mapping of number lists."""
    return {k: tuple(v) for k, v in table.items()}
