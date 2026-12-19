# bounce/core — index

- `anim.py` — spring/bounce animation math; bakes actor poses, girth and props per frame.
- `ease.py` — easing curves used by moves and camera timing.
- `json_meta.py` — small loader helper for the JSON metadata tables (restores Python tuples).
- `picture_words.json` — word → required-on-screen object map consumed by picture_check.
- `propinfo.py` — prop catalog queries (sizes, grips, seats, furniture tops) over `props.json`.
- `props.json` — prop metadata: `PROPS`, `SURFACES`, `SEATS`, `SWING_SEATS`.
- `setinfo.py` — `SETS` registry loader and queries (which sets exist and their properties).
- `sets.json` — set registry metadata: `SETS` (looks, surfaces, ambience, regions, stage, lanes, spots).
- `render_compat.py` — EEVEE Next engine-ID helper, premium EEVEE settings, JPEG/PNG frame format env, explicit Cycles guard.

Note: `anim.py` is 766 lines, over the 400-line rule; split is Phase 2 work.
