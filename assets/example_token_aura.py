"""Example: persistent TOKEN effect as a seamless loop (a plated force ward).

A token overlay sits on top of the token for minutes at a time. The one rule
is that it never covers the token: the middle third of the frame stays empty.
Around the rim it is as rich and layered as any other effect - a hollow halo,
two counter-rotating plated rings with lights travelling round them, an outer
line, ward marks and sparkles.

Frame = 3 x the token's width, token centred, so the token's radius is 1/3 of
the frame half-width. LOOP is 120 frames; every motion completes a whole cycle
(or a whole symmetry step) in it, so frame 121 would equal frame 1.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fxkit as fx

LOOP = 120
TOKEN = 1.0 / 3.0             # token radius; the frame half-width is 1 unit

fx.init_scene(px=(512, 512), frames=LOOP, width_units=2.0, sun=0)

# Every colour comes from the palette, so palette.json can restyle the effect.
P = fx.palette(main="#5095ff", accent="#cbedff", hot="#f3fcff")
BLUE, PALE = P.main, P.accent
MID = fx.mix(P.main, P.accent, 0.3)

RIM = TOKEN * 1.1             # everything starts just outside the token
A0, A1, NA = RIM + 0.03, RIM + 0.13, 14        # inner plated ring
B0, B1, NB = RIM + 0.16, RIM + 0.27, 10        # outer plated ring
OUTER = RIM + 0.34

M_BACK = fx.effect("Backing", fx.make_shape_halo(inner=RIM, rim=False), 1.0)
M_HALO = fx.effect("Halo", fx.make_shape_halo(inner=RIM), 1.2)
M_PA = fx.effect("PlatesA", fx.make_shape_segments(A0, A1, NA), 1.2)
M_PB = fx.effect("PlatesB", fx.make_shape_segments(B0, B1, NB), 1.2)
M_LA = fx.effect("LightA", fx.make_shape_segments(A0, A1, NA, sweep=PALE), 1.3)
M_LB = fx.effect("LightB", fx.make_shape_segments(B0, B1, NB, sweep=PALE), 1.3)
M_BAND = fx.effect("Band", fx.shape_uv_band, 1.3)
M_FLAT = fx.effect("Flat", fx.shape_flat, 1.3)
M_STAR = fx.effect("Star", fx.shape_star, 1.4)

# quads are left at scale 1, so shape radii are in world units
backing = fx.quad("Backing", M_BACK, 0.00)       # dark under-layer for contrast
halo = fx.quad("Halo", M_HALO, 0.01)
plates_a, light_a = fx.quad("PlatesA", M_PA, 0.02), fx.quad("LightA", M_LA, 0.03)
plates_b, light_b = fx.quad("PlatesB", M_PB, 0.02), fx.quad("LightB", M_LB, 0.03)
outer = fx.outline_band("Outer", fx.circle_pts(OUTER, 72), fx.circle_pts(OUTER + 0.025, 72), M_BAND, z=0.04)
marks = [fx.emblem(f"Mark{i}", "ward", M_FLAT, z=0.05) for i in range(4)]
sparks = [fx.quad(f"Spark{i}", M_STAR, 0.06) for i in range(3)]

for f in fx.each_frame():
    turn = f / LOOP                               # 0..1 over the loop
    breathe = fx.loop_wave(f, 60)
    fx.key(backing, color=(0, 0, 0, 0.5))
    fx.key(halo, color=(*BLUE, 0.75 + 0.15 * breathe))

    # plated rings step round by one plate per loop, in opposite directions
    rot_a = math.tau / NA * turn
    rot_b = -math.tau / NB * turn
    fx.key(plates_a, color=(*MID, 0.8), rotation_euler=(0, 0, rot_a))
    fx.key(plates_b, color=(*BLUE, 0.7), rotation_euler=(0, 0, rot_b))
    # the lights share each ring's rotation and travel one full turn per loop
    fx.key(light_a, color=(turn, 0, 0, 0.95), rotation_euler=(0, 0, rot_a))
    fx.key(light_b, color=(1.0 - turn + 0.5, 0, 0, 0.9), rotation_euler=(0, 0, rot_b))

    fx.key(outer, color=(*PALE, 0.55 + 0.15 * breathe))
    for i, ob in enumerate(marks):
        th = math.tau * (turn / 4 + i / 4) + math.pi / 4        # quarter turn: 4-fold symmetric
        fx.key(ob, location=((OUTER + 0.1) * math.cos(th), (OUTER + 0.1) * math.sin(th), 0.05),
               scale=(0.055, 0.055, 1), color=(*PALE, 0.8 + 0.15 * fx.loop_wave(f, 40, i)))
    for i, ob in enumerate(sparks):
        th = -math.tau * (turn + i / 3)                         # one orbit per loop
        tw = 0.5 + 0.5 * fx.loop_wave(f, 30, i * 2.1)
        sz = 0.035 + 0.035 * tw
        fx.key(ob, location=((B1 + 0.03) * math.cos(th), (B1 + 0.03) * math.sin(th), 0.06),
               scale=(sz, sz, 1), color=fx.rgba(P.hot, 0.5 + 0.5 * tw))

fx.finish(__file__, "example_token_aura.blend")
