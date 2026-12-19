"""Framing, move and beat presets shared by bounce/camera/shots* modules (split from shots.py)."""

import os

F = 1 / 30.0


def active_aspect(default=9 / 16.0):
    """Frame width / height from TSE_ASPECT or TSE_RES (e.g. '720x720' -> 1.0)."""
    raw = os.environ.get("TSE_ASPECT", "").strip()
    if raw:
        try:
            v = float(raw)
            if v > 0.1:
                return v
        except ValueError:
            pass
    res = os.environ.get("TSE_RES", "").strip().lower()
    if "x" in res:
        try:
            w, h = [float(p) for p in res.split("x", 1)]
            if w > 0 and h > 0:
                return w / h
        except ValueError:
            pass
    return default


ASPECT = active_aspect()    # frame width / height (respects TSE_RES / TSE_ASPECT)

P = dict(
    # ---- framing (camera_look.md 8; critique r1 #1/#3: ref head tops 30-41 % from the top, median 34 %)
    size=dict(wide=0.25, medium=0.52, close=0.85, xclose=1.45),   # projected body span / frame height
    top_y=dict(medium=0.34, close=0.35, xclose=0.33),             # HEAD TOP (incl. hair) from the top at settle;
    # the face (zoom fixed point) sits below it by the real projected head size (medium ~0.45, close ~0.53)
    wide_centre=0.60,            # wides (< 0.4): body centre 60 % from the top (ref V3 f108 62 %, V1 f10 59 %)
    group_width=0.90,            # groups span 85-95 % of the frame width
    height=dict(chest=2.5, ground=0.6, high=None, shoulder=4.0),  # camera height (studs)
    high_el=30.0,                # high: look down 25-35 deg
    top_el=78.0,                 # top-down 70-85 deg (sized on body length)
    level_el=dict(chest=(-8.0, 5.0), shoulder=(-6.0, 6.0)),   # pitch limits that keep chest shots level
    ground_el=(8.0, 22.0),       # ground: look up between these (no skybox in our sets: keep sky < 50 %)
    ground_el_sky=(15.0, 35.0),  # ... when the set has a skybox/backdrop (S.skybox = True)
    fov=50.0, fov_ground=72.0,   # lens: default 50, low hero 70-80; flat group wides fov=32
    backing_az=60.0, backing_range=(5.0, 25.0),  # backing=True: search az +-60 for a prop 5-25 studs behind
    # ---- shot opening ease-out + drift (section 0.1/0.2)
    decay=0.85,                  # velocity x0.85 per 30 fps frame (0.80-0.89) == lerp alpha 0.15
    amount=dict(push=0.30, pull=0.15, orbit=0.0, hold=0.0),
    drift=dict(push=0.35, pull=0.30, orbit=0.22, hold=0.0),   # %/fr; sign from move (orbit drifts out)
    orbit=dict(orbit=20.0), orbit_drift=dict(orbit=0.45),      # deg of az ease-out / deg per fr after
    shot_dolly=0.15,             # share of shot zoom done by dolly (V2 S1 near/far ratio ~0.85: mostly lens)
    # ---- damped follow (critique #7): c += 0.15 (subject - c) per fr; z weight 0.35, +-0.5 dead zone
    follow_alpha=0.15, follow_z=0.35, follow_dead=0.5, follow_lead=0.12,
    # ---- beat punch (bell) [0.03,0.08,0.16,0.21,0.17,0.14,0.11,0.08,0.04,0.01] x total over 10 fr
    bell=(0.03, 0.08, 0.16, 0.21, 0.17, 0.14, 0.11, 0.08, 0.04, 0.01),
    punch_amount=0.12,
    # ---- shout: anticipation -15 % over 4 fr (measured -5.4 -2.6 -3.8 -3.1: starts at speed), 1 fr hold,
    # +25 % in 3 fr (0.45 0.40 0.15)
    shout=(0.45, 0.40, 0.15), shout_antic_vel=(0.32, 0.22, 0.25, 0.21), shout_amount=0.25, shout_antic=0.15,
    shout_antic_fr=4, shout_hold_fr=1,
    # ---- impact kick: back 20 % in 2 fr, camera drops 7 % of frame height (pivoting on the face), 4 deg roll;
    # return x0.82/fr to 75 % (= 65 % by fr 11); drop and roll held
    kick_back=0.20, kick_fr=2, kick_down=0.07, kick_roll=4.0, kick_decay=0.82, kick_recover=0.75,
    kick_dolly=0.6, kick_tilt_recover=0.0,
    # ---- slap: +14 % in 3 fr, back out to the previous framing over ~8 fr (camera_look 0.4, V3 S1 f11-23)
    slap_in=(0.45, 0.40, 0.15), slap_out=(0.26, 0.31, 0.20, 0.10, 0.06, 0.04, 0.02, 0.01), slap_amount=0.14,
    # ---- spin jolt: -3.9 % in 2 fr then 30 % back over 4 fr (V1 S4 f164-169)
    jolt_amount=-0.039, jolt_back=0.3,
    # ---- whip: old shot ramps 0.25/0.70/1.0 x peak on its last 3 fr, cut, 1 landing step 0.33 (V2 60 fps)
    whip_peak=0.38, whip_ramp=(0.25, 0.70, 1.0), whip_land=(0.33,),
    # ---- fly-through (critique #2, V2 f158-169): approach 4 fr at head height (arc-length), wrap 5 fr around
    # the arrival head (r 1.7, aim locked), release 2 fr + geometric settle (x0.5/fr)
    fly_approach=(0.10, 0.30, 0.35, 0.25), fly_wrap_fr=5, fly_r=2.0, fly_wrap_deg=135.0, fly_wrap_el=(0.0, 10.0),
    fly_release=0.5, fly_settle_fr=6, fly_fov=60.0, fly_max_len=14.0, fly_lift=0.3,
    # ---- shake (scream): new offset every 1-2 fr, wide spread, jitter on holds, no roll, no decay
    shake_x=(0.002, 0.024), shake_y=0.011, shake_flip=0.6, shake_jitter=0.15,
    # ---- dutch: snap in 2 fr and hold, or creep 0.2 deg/fr
    dutch_fr=2, dutch_rate=0.2,
    # ---- crash zoom: accelerating push 8-10 fr, +100-120 %
    crash_fr=9, crash_amount=1.1,
    # ---- check(): caption band, limits
    caption_band=(0.15, 0.28), max_turn=40.0, max_sky=0.5,
)
