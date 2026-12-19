# bounce/core — index

- `anim.py` — spring/bounce animation math; bakes actor poses, girth and props per frame.
- `ease.py` — easing curves used by moves and camera timing.
- `picture_words.json` — word → required-on-screen object map consumed by picture_check.
- `propinfo.py` — prop catalog and metadata (sizes, defaults, categories).
- `setinfo.py` — `SETS` registry: which sets exist and their properties.
- `render_compat.py` — EEVEE Next engine-ID helper, premium EEVEE settings, JPEG/PNG frame format env, explicit Cycles guard.

Note: `anim.py` is 766 lines, over the 400-line rule; split is Phase 2 work.
