"""Example: one-shot AREA template, a 20-ft-radius fire burst, top-down.

Frame = the template's bounding box (40 ft x 40 ft = 4 x 4 units), no padding.
800 px / 8 squares = 100 px per 5-ft square.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fxkit as fx

RADIUS = 2.0                      # 20 ft
HIT = 22                          # impact frame
random.seed(5)

fx.init_scene(px=(800, 800), frames=120, width_units=RADIUS * 2)

# Every colour comes from the palette, so palette.json can restyle the effect
# (frost, acid, necrotic ...) without touching the code below.
P = fx.palette(main="#ff5919", accent="#ffcb7c", hot="#fff9da", deep="#a01900")

M_SIGIL = fx.effect("Sigil", fx.make_shape_range_rings(RADIUS, step=1.0, spokes=4, ticks=24), 1.3)
M_GLOW = fx.effect("Glow", fx.shape_glow, 1.15)
M_SHOCK = fx.effect("Shock", fx.shape_shock, 1.2)
M_FIRE = fx.effect("Fire", fx.make_shape_fire(fx.heat_stops(P.deep, P.main, P.accent, P.hot)), 1.25)
M_CRACKS = fx.effect("Cracks", fx.make_shape_cracks(cool=P.deep, warm=P.main, hot=P.accent), 1.4)
M_SCORCH = fx.effect("Scorch", fx.shape_scorch, 1.0)
M_DOT = fx.effect("Ember", fx.shape_dot, 1.5)
M_FLAT = fx.effect("Emblem", fx.shape_flat, 1.3)

# z sets the draw order: ground stains lowest, sparks highest
scorch = fx.quad("Scorch", M_SCORCH, 0.00)
cracks = fx.quad("Cracks", M_CRACKS, 0.02)
# a dark backing under the line work keeps it readable on light and dark maps
backing = fx.quad("Backing", M_GLOW, 0.03)
sigil = fx.quad("Sigil", M_SIGIL, 0.04)
# what kind of magic this is: the school's symbol in the middle of the circle,
# the damage type as four small marks between the rings
emblem = fx.symbol("School", "evocation", M_FLAT, z=0.05)
emblem.scale = (0.55, 0.55, 1)
marks = [fx.symbol(f"Mark{i}", "fire", M_FLAT, z=0.05) for i in range(4)]
fire = fx.quad("Fire", M_FIRE, 0.10)
shock = fx.quad("Shock", M_SHOCK, 0.15)
flash = fx.quad("Flash", M_GLOW, 0.50)
for ob in (cracks, sigil, fire, backing):
    ob.scale = (RADIUS, RADIUS, 1)

embers = []
for i, r in enumerate(fx.scatter(40)):
    embers.append(dict(ob=fx.quad(f"Ember{i}", M_DOT, 0.4), ang=r["ang"],
                       far=RADIUS * (0.35 + 0.58 * r["u"]),      # stays inside the template
                       start=HIT + int(3 * r["v"]), life=20 + int(35 * r["w"]),
                       size=0.02 + 0.03 * r["u"]))

for f in fx.each_frame():
    age = f - HIT
    ending = 1 - fx.ramp(f, 95, 118)          # everything is gone by the last frame

    # anticipation: the sigil draws in, then the blast wipes it out
    show = fx.ramp(f, 2, 12) * (1 - fx.ramp(f, HIT + 1, HIT + 8))
    fx.key(sigil, color=fx.rgba(P.main, show), rotation_euler=(0, 0, math.radians(f * 0.6)))
    fx.key(backing, color=(0, 0, 0, 0.45 * show))
    pop = 0.55 * (0.8 + 0.2 * fx.out_back((f - 4) / 10))
    fx.key(emblem, color=fx.rgba(fx.mix(P.main, P.accent, 0.3),
                             fx.ramp(f, 4, 12) * (1 - fx.ramp(f, HIT - 1, HIT + 2))),
           scale=(pop, pop, 1))
    for i, ob in enumerate(marks):
        th = math.radians(45 + 90 * i + f * 0.6)              # turns with the sigil
        fx.key(ob, location=(1.5 * math.cos(th), 1.5 * math.sin(th), 0.05), scale=(0.16, 0.16, 1),
               color=fx.rgba(P.accent, show))

    # impact: a short flash, a fast shockwave to the template edge
    fs = max(fx.TINY, RADIUS * (0.3 + 0.3 * fx.clamp01(age / 5)))
    fx.key(flash, color=fx.rgba(P.accent, 0.9 * fx.spike(f, HIT + 1, 2.5) if age >= 0 else 0.0),
           scale=(fs, fs, 1))
    st = fx.clamp01(age / 12) if age >= 0 else 0.0
    ss = max(fx.TINY, RADIUS * 1.02 * fx.out_pow(st))
    fx.key(shock, color=fx.rgba(P.accent, 0.8 * (1 - st) ** 1.3 if age >= 0 else 0.0), scale=(ss, ss, 1))

    # fire: front sweeps out, then burns down into patches
    front = 1.25 * fx.out_pow(age / 9, 2.0) if age >= 0 else 0.0
    inten = (1.0 - 0.6 * fx.ramp(age, 4, 22)) * (1 - fx.ramp(age, 25, 70)) * ending if age >= 0 else 0.0
    fx.key(fire, color=(f * 0.045, front, 0.0, inten))

    # aftermath: scorch and cooling cracks
    sc = max(fx.TINY, RADIUS * 0.95 * fx.ramp(age, 0, 8))
    fx.key(scorch, color=(0, 0, 0, 0.85 * fx.ramp(age, 0, 6) * ending), scale=(sc, sc, 1))
    fx.key(cracks, color=(1.0 - 0.75 * fx.ramp(age, 6, 60), 1.3 * fx.ramp(age, 0, 12), 0.0,
                          (1.0 if age >= 0 else 0.0) * ending))

    for em in embers:
        t = (f - em["start"]) / em["life"]
        if 0 <= t <= 1:
            d = em["far"] * fx.out_pow(t, 3)
            fx.key(em["ob"], location=(d * math.cos(em["ang"]), d * math.sin(em["ang"]), 0.4),
                   scale=(em["size"], em["size"], 1),
                   color=fx.rgba(fx.mix(P.accent, P.main, t), 1 - fx.ramp(t, 0.5, 1.0)))   # cools as it flies
        else:
            fx.key(em["ob"], scale=(fx.TINY, fx.TINY, 1), color=fx.rgba(P.main, 0.0))

fx.finish(__file__, "example_area_burst.blend")
