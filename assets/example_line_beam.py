"""Example: one-shot LINE template, a 60-ft beam of light, top-down.

Frame = 60 ft long x 15 ft tall (6 x 1.5 units): the 5-ft-wide line with one
square of padding above and below, because a strip one square tall is too
thin to hold an effect. The caster is at the middle of the left edge and the
beam runs to the right. 1200 x 300 px = 100 px per 5-ft square.

Beats: a one-second charge with a thin aiming line; the beam arriving along
its whole length in two frames, far wider than it will stay, with a flash and
a ring at the caster; a short hold; a collapse to a white thread that snaps
out; sparkles shed from the beam's edge and a glow left on the path.

For another kind of magic change KIND and the palette: fire, lightning, cold,
acid, shadow and force are different materials, not recolours (fx.BEAM_KINDS).
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fxkit as fx

KIND = "light"
LENGTH, STRIP = 6.0, 1.5          # 60 ft long; frame 15 ft tall
ASPECT = LENGTH / STRIP
LINE = 0.5 / STRIP                # half-width of the 5-ft line, as the beam's `width`
FIRE = 31                         # the frame the beam goes off
HOLD, COLLAPSE = 15, 11           # frames at full width, frames to thin out
CASTER = (0.42, 0.0)              # charge point, inset so its glow is not cut by the edge
ROOM = 0.40                       # the largest radius anything centred there may reach
random.seed(11)

fx.init_scene(px=(1200, 300), frames=84, width_units=LENGTH, center=(LENGTH / 2, 0), sun=0)

P = fx.palette(main="#ffc23d", accent="#7fd8ff", hot="#fffbe8", deep="#c9741e")

BLACK = (0.0, 0.0, 0.0)
shape = dict(aspect=ASPECT, flare=0.3)                 # a little wider at the caster: shows direction
M_BACK = fx.effect("Backing", fx.make_shape_beam(BLACK, BLACK, soft=True, **shape), 1.0)
M_HALO = fx.effect("Halo", fx.make_shape_beam(P.main, P.main, soft=True, **shape), 1.2)
M_FRINGE = fx.effect("Fringe", fx.make_shape_beam(P.accent, P.accent, soft=True, **shape), 1.2)
M_FLASH = fx.effect("Flash", fx.make_shape_beam(P.hot, P.hot, soft=True, **shape), 1.3)
M_BODY = fx.effect("Body", fx.make_shape_beam(P.main, P.hot, kind=KIND, rim=P.deep, **shape), 1.15)
M_AIM = fx.effect("Aim", fx.make_shape_beam(P.accent, P.hot, ASPECT, ragged=0.0, taper=(1, 1)), 1.3)
M_GLOW = fx.effect("Glow", fx.shape_glow, 1.2)
M_SHOCK = fx.effect("Shock", fx.shape_shock, 1.2)
M_STAR = fx.effect("Star", fx.shape_star, 1.4)
M_DOT = fx.effect("Dot", fx.shape_dot, 1.4)
M_FLAT = fx.effect("Flat", fx.shape_flat, 1.3)


def strip(name, mat, z):
    ob = fx.quad(name, mat, z)
    ob.location = (LENGTH / 2, 0, z)
    ob.scale = (LENGTH / 2, STRIP / 2, 1)
    return ob


backing = strip("Backing", M_BACK, 0.00)
afterglow = strip("Afterglow", M_HALO, 0.01)
halo = strip("Halo", M_HALO, 0.02)
fringe = strip("Fringe", M_FRINGE, 0.03)
body = strip("Body", M_BODY, 0.04)
flash = strip("Flash", M_FLASH, 0.045)
aim_back = strip("AimBack", M_BACK, 0.047)     # keeps the thin line readable on a light map
aim = strip("Aim", M_AIM, 0.05)
thread = strip("Thread", M_AIM, 0.055)

school = fx.symbol("School", "evocation", M_FLAT, z=0.06)
charge = fx.quad("Charge", M_GLOW, 0.07)
ring = fx.quad("Ring", M_SHOCK, 0.075)
flare = fx.quad("Flare", M_STAR, 0.08)
tip_glow = fx.quad("TipGlow", M_GLOW, 0.07)
tip_star = fx.quad("TipStar", M_STAR, 0.08)

motes = [dict(ob=fx.quad(f"Mote{i}", M_DOT, 0.09), ang=r["ang"], far=0.16 + 0.22 * r["u"],
              start=3 + int(22 * r["v"]), life=6 + int(5 * r["w"])) for i, r in enumerate(fx.scatter(26))]
# sparkles are shed from the beam's two edges as it thins, and drift outward
sparks = [dict(ob=fx.quad(f"Spark{i}", M_STAR, 0.10), x=0.3 + 5.4 * r["u"], side=1 if i % 2 else -1,
               start=FIRE + 6 + int(20 * r["w"]), life=16 + int(14 * r["v"]), size=0.07 + 0.10 * r["w"],
               drift=0.12 + 0.22 * r["v"], cool=r["u"] > 0.6) for i, r in enumerate(fx.scatter(46))]

for f in fx.each_frame():
    age = f - FIRE
    t = f * 0.08
    build = fx.ramp(f, 4, FIRE)
    rush = build * build                                   # everything speeds up toward the shot

    # ---- charge: the aiming line runs out, light gathers at the caster ----
    aim_head = 0.985 * fx.out_pow((f - 3) / 9, 2.5) if f >= 3 else 0.0
    flick = 0.75 + 0.25 * math.sin(f * (1.2 + 2.2 * rush))
    aim_a = fx.ramp(f, 3, 6) * (0.6 + 0.4 * build) * flick * (1 - fx.ramp(f, FIRE - 1, FIRE))   # gone the moment the beam fires
    aim_w = 0.035 + 0.035 * rush
    fx.key(aim, color=(aim_head, aim_w, t, aim_a))
    fx.key(aim_back, color=(aim_head, aim_w * 4, t, 0.55 * aim_a))

    bang = fx.spike(f, FIRE + 1, 2.0)
    cs = min(ROOM, max(fx.TINY, 0.14 + 0.2 * build + 0.2 * bang))
    fx.key(charge, location=(*CASTER, 0.07), scale=(cs, cs, 1),
           color=fx.rgba(fx.mix(P.main, P.hot, build), fx.ramp(f, 2, 6) * (0.5 + 0.5 * build) * (1 - fx.ramp(age, 3, 12))))
    fs = min(ROOM, max(fx.TINY, 0.12 + 0.2 * rush + 0.2 * bang))
    fx.key(flare, location=(*CASTER, 0.08), scale=(fs, fs, 1), rotation_euler=(0, 0, f * 0.05 + rush * 4),
           color=fx.rgba(P.hot, fx.ramp(f, 6, 16) * (1 - fx.ramp(age, 2, 9))))
    ss = 0.3 * (0.8 + 0.2 * fx.out_back((f - 4) / 10))
    fx.key(school, location=(*CASTER, 0.06), scale=(ss, ss, 1),
           color=fx.rgba(P.main, fx.ramp(f, 4, 10) * (1 - fx.ramp(f, 22, 29))))
    for m in motes:
        k = (f - m["start"]) / m["life"]
        if 0 <= k <= 1 and f < FIRE:
            d = m["far"] * (1 - k) ** 1.6                        # falls inward, speeding up
            fx.key(m["ob"], location=(CASTER[0] + d * math.cos(m["ang"]), d * math.sin(m["ang"]), 0.09),
                   scale=(0.026, 0.026, 1), color=fx.rgba(P.accent, fx.ramp(k, 0.0, 0.25)))
        else:
            fx.key(m["ob"], scale=(fx.TINY, fx.TINY, 1), color=fx.rgba(P.accent, 0.0))

    # ---- fire: full length in two frames, far wider than it will stay ----
    head, width, alpha = fx.beam_envelope(age, LINE, hold=HOLD, collapse=COLLAPSE)
    fx.key(body, color=(head, width, t, alpha))
    fx.key(halo, color=(head, min(0.9, width * 1.9), t, 0.55 * alpha))
    fx.key(backing, color=(head, min(0.9, width * 1.6), t, 0.4 * alpha))
    # the impact frame: a white flash over the whole beam, a coloured fringe, a ring at the caster
    fx.key(flash, color=(head, min(0.9, width * 1.25), t, fx.spike(age, 1, 1.3) if age >= 0 else 0.0))
    fx.key(fringe, color=(head, min(0.9, width * 1.45), t, 0.9 * (1 - fx.ramp(age, 2, 10)) if age >= 0 else 0.0))
    rs = max(fx.TINY, ROOM * fx.out_pow(age / 7)) if age >= 0 else fx.TINY
    fx.key(ring, location=(*CASTER, 0.075), scale=(rs, rs, 1),
           color=fx.rgba(P.accent, (1 - fx.clamp01(age / 7)) ** 1.2 if age >= 0 else 0.0))

    tx = LENGTH - 0.34                                            # room for the flare inside the right edge
    ts = max(fx.TINY, 0.14 + 0.16 * fx.spike(age, 2, 2.5))
    tip_a = fx.ramp(age, 0, 2) * (1 - fx.ramp(age, 8, 20)) if age >= 0 else 0.0
    fx.key(tip_glow, location=(tx, 0, 0.07), scale=(ts * 1.08, ts * 1.08, 1), color=fx.rgba(P.main, 0.8 * tip_a))
    fx.key(tip_star, location=(tx, 0, 0.08), scale=(ts, ts, 1), rotation_euler=(0, 0, -f * 0.09),
           color=fx.rgba(P.hot, tip_a))

    # ---- collapse: a white-hot thread that snaps out, not a dimming one ----
    end = HOLD + COLLAPSE
    th_a = fx.ramp(age, HOLD + 3, end - 2) * (1 - fx.ramp(age, end + 2, end + 5)) if age >= 0 else 0.0
    fx.key(thread, color=(0.985, 0.035, t, th_a))

    # ---- aftermath: a glow on the path, sparkles shed from the edges ----
    fx.key(afterglow, color=(0.985, LINE * 1.5, t, 0.3 * fx.ramp(age, HOLD, end) * (1 - fx.ramp(age, end + 2, end + 20))
                             if age >= 0 else 0.0))
    for sp in sparks:
        k = (f - sp["start"]) / sp["life"]
        if 0 <= k <= 1:
            tw = 0.55 + 0.45 * math.sin(f * 0.9 + sp["x"] * 7)
            sz = sp["size"] * (0.5 + 0.5 * tw) * (1 - 0.5 * k)
            y = sp["side"] * (0.5 * LINE * 0.75 + sp["drift"] * fx.out_pow(k, 1.6))
            fx.key(sp["ob"], location=(sp["x"] + 0.1 * k, y, 0.10), scale=(sz, sz, 1), rotation_euler=(0, 0, k * 1.2),
                   color=fx.rgba(P.accent if sp["cool"] else P.hot, fx.ramp(k, 0, 0.12) * (1 - fx.ramp(k, 0.55, 1.0))))
        else:
            fx.key(sp["ob"], scale=(fx.TINY, fx.TINY, 1), color=fx.rgba(P.hot, 0.0))

fx.finish(__file__, "example_line_beam.blend")
