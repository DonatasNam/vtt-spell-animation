"""Example: one-shot CONE template, a 15-ft cone of fire, top-down.

Frame = the cone's bounding box, 15 ft x 15 ft (1.5 x 1.5 units): a 5e cone
is as wide at its far end as it is long. The caster is at the middle of the
left edge and the cone opens to the right. 600 x 600 px = 200 px per square.

A cone is a spray, not a beam: it takes a few frames to reach its length, it
has no width to overshoot, and it ends by leaving the caster and dying away
at the far end (the `tail` channel), not by thinning.

For another kind of magic change KIND and the palette (fx.BEAM_KINDS).
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fxkit as fx

KIND = "fire"
LENGTH = 1.5                      # 15 ft
SPRAY = 9                         # the frame the cone starts
REACH, HOLD, LEAVE = 5, 16, 14    # frames to reach full length, to hold, to leave
HALF_ANGLE = math.atan(0.5)       # the template's edge, from its centre line
CASTER = (0.13, 0.0)              # inset so the glow is not cut by the left edge
ROOM = 0.12
random.seed(4)

fx.init_scene(px=(600, 600), frames=66, width_units=LENGTH, center=(LENGTH / 2, 0), sun=0)

P = fx.palette(main="#ff5919", accent="#ffcb7c", hot="#fff9da", deep="#8a1400")

BLACK = (0.0, 0.0, 0.0)
shape = dict(aspect=1.0, cone=True)
M_SCORCH = fx.effect("Scorch", fx.make_shape_beam(BLACK, BLACK, kind="shadow", **shape), 1.0)   # soot: an even, wispy fan
M_HALO = fx.effect("Halo", fx.make_shape_beam(P.main, P.main, soft=True, **shape), 1.2)
M_BODY = fx.effect("Body", fx.make_shape_beam(P.main, P.hot, kind=KIND, rim=P.deep, **shape), 1.12)
M_GLOW = fx.effect("Glow", fx.shape_glow, 1.2)
M_DOT = fx.effect("Ember", fx.shape_dot, 1.5)
M_FLAT = fx.effect("Flat", fx.shape_flat, 1.3)


def fan(name, mat, z):
    ob = fx.quad(name, mat, z)
    ob.location = (LENGTH / 2, 0, z)
    ob.scale = (LENGTH / 2, LENGTH / 2, 1)
    return ob


scorch = fan("Scorch", M_SCORCH, 0.00)        # what the fire leaves on the ground
halo = fan("Halo", M_HALO, 0.02)
body = fan("Body", M_BODY, 0.04)
school = fx.symbol("School", "evocation", M_FLAT, z=0.06)
charge = fx.quad("Charge", M_GLOW, 0.07)

embers = []
for i, r in enumerate(fx.scatter(36)):
    ang = (r["u"] * 2 - 1) * HALF_ANGLE * 0.85               # inside the template's angle
    embers.append(dict(ob=fx.quad(f"Ember{i}", M_DOT, 0.09), ang=ang, far=0.5 + 0.8 * r["v"],
                       start=SPRAY + 2 + int(24 * r["w"]), life=14 + int(14 * r["v"]), size=0.012 + 0.016 * r["w"]))

for f in fx.each_frame():
    age = f - SPRAY
    t = f * 0.08
    end = REACH + HOLD + LEAVE

    # wind-up: a breath of light at the caster and the school's mark
    cs = min(ROOM, max(fx.TINY, 0.05 + 0.07 * fx.ramp(f, 2, SPRAY) + 0.05 * fx.spike(f, SPRAY + 1, 2)))
    fx.key(charge, location=(*CASTER, 0.07), scale=(cs, cs, 1),
           color=fx.rgba(fx.mix(P.main, P.hot, fx.ramp(f, 2, SPRAY)), fx.ramp(f, 2, 5) * (1 - fx.ramp(age, 4, REACH + HOLD))))
    fx.key(school, location=(*CASTER, 0.06), scale=(0.1, 0.1, 1),
           color=fx.rgba(P.accent, fx.ramp(f, 2, 5) * (1 - fx.ramp(f, SPRAY - 2, SPRAY + 1))))

    # the spray: out in a few frames, hold, then it leaves the caster
    if age >= 0:
        head = 0.985 * fx.out_pow(age / REACH, 2.0)
        tail = 0.92 * fx.ramp(age, REACH + HOLD, end)
        alpha = 1 - fx.ramp(age, end - 10, end - 2)
    else:
        head = tail = alpha = 0.0
    fx.key(body, color=(head, tail, t, alpha))
    fx.key(halo, color=(head, tail, t, 0.45 * alpha))
    fx.key(scorch, color=(head, 0.0, t, 0.4 * fx.ramp(age, 2, REACH + 4) * (1 - fx.ramp(f, 54, 64)) if age >= 0 else 0.0))

    for em in embers:
        k = (f - em["start"]) / em["life"]
        if 0 <= k <= 1:
            d = 0.15 + em["far"] * fx.out_pow(k, 2.2)
            fx.key(em["ob"], location=(d * math.cos(em["ang"]), d * math.sin(em["ang"]), 0.09),
                   scale=(em["size"], em["size"], 1),
                   color=fx.rgba(fx.mix(P.accent, P.main, k), fx.ramp(k, 0, 0.1) * (1 - fx.ramp(k, 0.5, 1.0))))
        else:
            fx.key(em["ob"], scale=(fx.TINY, fx.TINY, 1), color=fx.rgba(P.main, 0.0))

fx.finish(__file__, "example_cone.blend")
