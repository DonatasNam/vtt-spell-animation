"""Lab: every beam material side by side, as lines, cones or bolts.
    LAB=lines|cones|bolts  python vtt_tool.py build beam_lab.py
Frames are states, not time: lines 1 travelling, 2 hold, 3 overshoot, 4 thin.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fxkit as fx

MODE = os.environ.get("LAB", "lines")
H = fx.hex_rgb
#            edge       core       rim
COLOURS = dict(
    light=("#ffcf5a", "#fffbe8", "#e89a2e"),
    fire=("#ff5919", "#fff1b8", "#8a1400"),
    lightning=("#6f8cff", "#ffffff", "#2a2fb0"),
    cold=("#58c4ff", "#f2fbff", "#0e4a94"),
    acid=("#7ddc1f", "#f0ffb0", "#2a6100"),
    shadow=("#b48cff", "#0d0518", "#6a3fd0"),
    force=("#b04dff", "#f6e6ff", "#5a1fb0"),
)
BLACK = (0, 0, 0)
kinds = fx.BEAM_KINDS

if MODE == "cones":
    fx.init_scene(px=(1200, 600), frames=3, width_units=8.4, center=(4.2, -1.05), frames_dir="frames_cones", sun=0)
    states = {1: (0.6, 0.0), 2: (0.985, 0.0), 3: (0.985, 0.45)}
else:
    rows = len(kinds)
    fx.init_scene(px=(900, 1680), frames=4, width_units=6.0, center=(3.0, -1.6 * (rows - 1) / 2),
                  frames_dir="frames_" + MODE, sun=0)
    states = {1: (0.55, 0.34), 2: (0.985, 0.34), 3: (0.985, 0.62), 4: (0.985, 0.08)}
    if MODE == "bolts":
        states = {1: (0.3, 0.3), 2: (0.6, 0.3), 3: (0.9, 0.3), 4: (0.985, 0.3)}

objs = []
for i, kind in enumerate(kinds):
    edge, core, rim = (H(c) for c in COLOURS[kind])
    if MODE == "cones":
        kw = dict(aspect=1.0, cone=True)
        loc, scl = (1.05 + 2.1 * (i % 4), -2.1 * (i // 4)), (1.0, 1.0)
    else:
        kw = dict(aspect=4.0, flare=0.3, bolt=0.28 if MODE == "bolts" else 0.0)
        loc, scl = (3.0, -1.6 * i), (3.0, 0.75)
    for tag, mat, z, wk, ak in (
            ("back", fx.effect(kind + "Back", fx.make_shape_beam(BLACK, BLACK, soft=True, **kw), 1.0), 0.0, 1.5, 0.4),
            ("halo", fx.effect(kind + "Halo", fx.make_shape_beam(edge, edge, soft=True, **kw), 1.2), 0.01, 1.8, 0.5),
            ("body", fx.effect(kind + "Body", fx.make_shape_beam(edge, core, kind=kind, rim=rim, **kw), 1.15), 0.02, 1.0, 1.0)):
        if MODE == "cones" and tag != "body":
            continue
        ob = fx.quad(kind + tag, mat, z)
        ob.location, ob.scale = (*loc, z), (*scl, 1)
        objs.append((ob, wk, ak))

for f in fx.each_frame():
    head, w = states[f]
    for ob, wk, ak in objs:
        fx.key(ob, color=(head, w if MODE == "cones" else min(0.92, w * wk), 2.0 + f * 0.9, ak))

fx.finish(__file__, f"lab_{MODE}.blend")
