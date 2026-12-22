"""Example: an ITEM showcase as a seamless loop (an arcane ward medallion), for item or spell icons. For an effect that sits on a token, see example_token_aura.py.

The item is modelled lying flat, facing the camera. The loop is 120 frames and
every animated value uses a period that divides 120, so frame 121 would equal
frame 1. Intro and outro would be separate build scripts whose end and start
states match this loop's first frame.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fxkit as fx

LOOP = 120
random.seed(3)

# 3 x 3 units: the item is about 1 unit wide, leaving room for the aura
fx.init_scene(px=(512, 512), frames=LOOP, width_units=3.0, frames_dir="frames", samples=24)

# Every colour comes from the palette, so palette.json can restyle the effect.
# The item has roles of its own next to the four standard ones.
P = fx.palette(main="#a050ff", accent="#c4a0ff", hot="#fff9ff",
               metal="#f9ce76", enamel="#613095", gem="#daaaff")
M_GOLD = fx.solid("Gold", P.metal, metallic=0.85, rough=0.3)
M_ENAMEL = fx.solid("Enamel", P.enamel, metallic=0.3, rough=0.25)
M_GEM = fx.solid("Gem", P.gem, rough=0.15, emit=P.gem, emit_scale=3.0)
M_AURA = fx.effect("Aura", fx.shape_glow, 1.2)
M_RAYS = fx.effect("Rays", fx.make_shape_rays(6), 1.2)
M_STAR = fx.effect("Star", fx.shape_star, 1.5)
M_ARC = fx.effect("Arc", fx.shape_uv_swirl, 1.3)
M_BAND = fx.effect("Band", fx.shape_uv_band, 1.3)
M_GLYPH = fx.effect("Glyph", fx.shape_flat, 1.5)

VIOLET, PALE = P.main, P.accent

item = fx.empty("Item")
hexagon = fx.circle_pts(0.5, 6)
fx.prism("Rim", hexagon, 0.0, 0.10, M_GOLD, 0.015, item)
fx.prism("Face", fx.scaled(hexagon, 0.84), 0.05, 0.13, M_ENAMEL, 0.01, item)
fx.prism("Sigil", fx.star_pts(6, 0.3, 0.14), 0.12, 0.16, M_GOLD, 0.004, item)
gem = fx.sphere("Gem", M_GEM, 1.0, 3, item)
gem.scale = (0.1, 0.1, 0.05)
gem.location = (0, 0, 0.16)
star = fx.quad("Sparkle", M_STAR, 0.3, item)

aura = fx.quad("Aura", M_AURA, -0.5)
rays = fx.quad("Rays", M_RAYS, -0.4)
arcs = [fx.arc(f"Arc{i}", M_ARC, 200, 0.12, z=-0.2) for i in range(2)]
wards = [fx.outline_band(f"Ward{i}", hexagon, fx.scaled(hexagon, 1.12), M_BAND, z=-0.3) for i in range(2)]

RUNE_FONT = r"C:\Windows\Fonts\seguihis.ttf"         # falls back to the built-in font
chars = "ᚠᚢᚦᚨᚱᚲ" if os.path.exists(RUNE_FONT) else "xyzwvu"
glyphs = [fx.glyph(f"Glyph{i}", chars[i], M_GLYPH, 0.22, RUNE_FONT) for i in range(6)]

for f in fx.each_frame():
    # idle item: gentle bob and sway (periods 60 and 120 divide the loop)
    s = 1.0 + 0.03 * fx.loop_wave(f, 60)
    fx.key(item, scale=(s, s, s), rotation_euler=(math.radians(5 * fx.loop_wave(f, 120)),
                                                   math.radians(5 * fx.loop_wave(f, 60, 1.0)),
                                                   math.radians(4 * fx.loop_wave(f, 120, 0.5))))
    pulse = 0.85 + 0.15 * fx.loop_wave(f, 40)
    fx.key(aura, color=(*VIOLET, 0.9 * pulse), scale=(1.45, 1.45, 1))
    # the ray pattern repeats every 60 degrees, so one sixth of a turn per loop is seamless
    fx.key(rays, color=(*PALE, 0.5 * pulse), scale=(1.4, 1.4, 1),
           rotation_euler=(0, 0, math.radians(60 * f / LOOP)))
    fx.key(gem, color=(1, 1, 1, 0.7 + 0.3 * fx.loop_wave(f, 30)))
    st = 0.16 + 0.05 * fx.loop_wave(f, 30)
    fx.key(star, color=fx.rgba(P.hot, 0.9), scale=(st, st, 1),
           rotation_euler=(0, 0, math.radians(90 * f / LOOP)))       # 4-fold symmetric
    for i, ob in enumerate(arcs):
        # one full turn per loop, the two arcs opposite each other
        fx.key(ob, color=(*PALE, 0.7), scale=(0.85, 0.85, 1),
               rotation_euler=(0, 0, math.tau * f / LOOP + math.pi * i))
    for i, ob in enumerate(wards):
        # expanding outlines: phase wraps exactly once every 60 frames
        ph = ((f + 30 * i) % 60) / 60
        ws = 1.0 + 0.9 * ph
        fx.key(ob, color=(*PALE, math.sin(math.pi * ph) * (1 - ph)), scale=(ws, ws, 1))
    for i, ob in enumerate(glyphs):
        th = math.tau * (f / LOOP + i / len(glyphs))                  # one orbit per loop
        fx.key(ob, location=(1.05 * math.cos(th), 1.05 * math.sin(th), 0.2),
               color=(*PALE, 0.55 + 0.35 * fx.loop_wave(f, 40, i)))

fx.finish(__file__, "example_item_loop.blend")
