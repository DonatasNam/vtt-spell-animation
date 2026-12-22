"""fxkit - helpers for building transparent VTT spell animations in Blender.

Copy this file next to your build script and `import fxkit as fx`.
Run the build script with:  blender -b --factory-startup --python build_x.py

CONVENTIONS (one set for every animation)
  * The camera is orthographic and looks straight down -Z. +X is screen-right,
    +Y is screen-up. Build everything in the XY plane; higher Z is nearer the
    camera and draws on top. A "front-on" token item is simply modelled lying
    flat, facing +Z.
  * 1 Blender unit = 10 ft for area templates.
  * Effects are flat meshes with an emission + transparent shader, so the
    alpha channel stays clean without bloom or the compositor.
  * Each effect object is animated through plain keyframes on location /
    rotation_euler / scale / color. `color` is the object colour: its RGB is
    the effect's colour and its alpha is the effect's opacity. A few shapes
    (fire, cracks, smoke, glint) read the RGB channels as animation parameters
    instead; their docstrings say which.
  * Keep emission strength near 1 and pick the colour you want to see.
    With the Standard view transform, strengths well above 1 clip every hue
    toward yellow-white.
  * Colours come from fx.palette(), not from literals scattered through the
    build script, so they can be changed in palette.json without code edits.

Tested with Blender 5.3 (Eevee). Avoids f-curve editing, the compositor and
bpy.ops mesh operators, which have all changed between versions.
"""
import math
import os
import random

import bpy
import bmesh
from mathutils import Vector, noise as _mnoise

TINY = 1e-4          # use instead of 0 for scale, so matrices stay invertible
_state = {"frame": 1}


# ================================================================ scene ====
def init_scene(px=(1024, 1024), frames=150, fps=30, width_units=8.0,
               center=(0.0, 0.0), frames_dir="frames", samples=16,
               ambient=((0.4, 0.35, 0.3), 0.5), sun=3.0):
    """Reset the file and set up a top-down orthographic, transparent render.

    px           output size in pixels (w, h)
    width_units  how many Blender units the frame is wide (10 ft each for
                 templates). Height follows from the pixel aspect.
    center       world XY at the centre of the frame
    frames_dir   PNG frames go to <blend dir>/<frames_dir>/f_0001.png ...
    """
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    scene = bpy.context.scene
    for engine in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            scene.render.engine = engine
            break
        except TypeError:
            pass
    r = scene.render
    r.resolution_x, r.resolution_y = px
    r.resolution_percentage = 100
    r.fps = fps
    scene.frame_start, scene.frame_end = 1, frames
    r.film_transparent = True
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGBA"
    r.filepath = f"//{frames_dir}/f_"
    scene.view_settings.view_transform = "Standard"
    r.filter_size = 1.0          # default 1.5 px softens thin lines noticeably
    try:
        scene.eevee.taa_render_samples = samples
    except AttributeError:
        pass

    world = bpy.data.worlds.new("World")
    scene.world = world
    try:
        world.use_nodes = True
    except AttributeError:
        pass
    bg = world.node_tree.nodes.get("Background") if world.node_tree else None
    if bg:
        bg.inputs[0].default_value = (*ambient[0], 1)
        bg.inputs[1].default_value = ambient[1]

    cam_data = bpy.data.cameras.new("Cam")
    cam_data.type = "ORTHO"
    w, h = px
    cam_data.ortho_scale = width_units if w >= h else width_units * h / w
    cam = link(bpy.data.objects.new("Cam", cam_data))
    cam.location = (center[0], center[1], 50)
    scene.camera = cam

    if sun:
        light = link(bpy.data.objects.new("Key", bpy.data.lights.new("Key", "SUN")))
        light.data.energy = sun
        light.rotation_euler = (math.radians(40), 0, math.radians(35))
    return scene


def link(ob):
    bpy.context.scene.collection.objects.link(ob)
    return ob


def empty(name, parent=None):
    ob = link(bpy.data.objects.new(name, None))
    ob.parent = parent
    return ob


def finish(script_file, blend_name):
    """Save the .blend next to the build script (pass __file__)."""
    bpy.context.scene.frame_set(1)
    path = os.path.join(os.path.dirname(os.path.abspath(script_file)), blend_name)
    bpy.ops.wm.save_as_mainfile(filepath=path)
    print("saved", path)


# ============================================================ animation ====
def each_frame():
    """Loop over every frame; key() inserts at the current one."""
    scene = bpy.context.scene
    for f in range(scene.frame_start, scene.frame_end + 1):
        _state["frame"] = f
        yield f


def key(ob, **props):
    """Set properties and keyframe them at the current frame of each_frame().

        fx.key(ring, scale=(s, s, 1), color=(1, 0.3, 0.02, alpha))
    """
    for path, value in props.items():
        setattr(ob, path, value)
        ob.keyframe_insert(path, frame=_state["frame"])


def clamp01(x):
    return max(0.0, min(1.0, x))


def ramp(f, a, b):
    """0 before a, 1 after b, smoothstep between."""
    t = clamp01((f - a) / (b - a))
    return t * t * (3 - 2 * t)


def out_back(t, overshoot=1.9):
    """Ease-out with overshoot, for things that pop into place."""
    t = clamp01(t)
    return 1 + (overshoot + 1) * (t - 1) ** 3 + overshoot * (t - 1) ** 2


def out_pow(t, p=2.2):
    """Fast start, soft landing: shockwaves, thrown debris."""
    return 1 - (1 - clamp01(t)) ** p


def spike(f, at, width):
    """Gaussian bump centred on frame `at`: flashes, sparkle bursts."""
    return math.exp(-((f - at) / width) ** 2)


def loop_wave(f, period, phase=0.0):
    """sin wave with a whole-frame period. In a seamless loop every period
    must divide the loop length."""
    return math.sin(math.tau * f / period + phase)


# ============================================================== palette ====
PALETTE_FILE = "palette.json"


def hex_rgb(value):
    """'#ff5919' (a colour as seen on screen) -> linear (r, g, b) for Blender.
    A tuple is passed through unchanged, as already linear."""
    if not isinstance(value, str):
        return tuple(float(c) for c in value[:3])
    h = value.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def rgb_hex(color):
    """Linear (r, g, b) -> '#rrggbb' as seen on screen."""
    out = "#"
    for c in color[:3]:
        c = clamp01(c)
        c = c * 12.92 if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055
        out += f"{round(c * 255):02x}"
    return out


class Palette(dict):
    """Role name -> linear (r, g, b). Read roles as P.main or P["main"]."""
    __getattr__ = dict.__getitem__


def palette(**defaults):
    """The animation's colours, by role. Every colour in a build script
    should come from here, so the user can change them without touching code.

        P = fx.palette(main="#ff5919", accent="#ffb347", hot="#fff4d6", deep="#7a1200")
        fx.key(ring, color=fx.rgba(P.main, alpha))

    Use these four role names where they fit (the palette page has presets
    for them) and add others when an effect needs more:
        main    the dominant colour: line work, the body of the effect
        accent  the second colour: highlights, sparks, travelling lights
        hot     the brightest tone: cores, flashes, sparkle centres
        deep    the darkest saturated tone: outer flame, cooled cracks, shadows

    The values given here are only the first proposal. They are written to
    palette.json next to this file on the first build, and from then on
    palette.json wins: edit it (or let `vtt_tool.py palette` and the user do
    so) and rebuild. All build scripts in one folder share the file, so an
    intro, loop and outro stay the same colours. Delete it to go back to the
    values in the script.
    """
    import json
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), PALETTE_FILE)
    saved = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            saved = json.load(fh)
    missing = [k for k in defaults if k not in saved]
    for k in missing:
        v = defaults[k]
        saved[k] = v if isinstance(v, str) else rgb_hex(v)
    if missing:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(saved, fh, indent=2)
    return Palette((k, hex_rgb(v)) for k, v in saved.items())


def rgba(color, alpha=1.0):
    """(r, g, b) + opacity -> the 4-tuple that `color=` takes."""
    return (color[0], color[1], color[2], alpha)


def mix(a, b, t):
    """Blend colour a toward colour b; t = 0 gives a, 1 gives b."""
    t = clamp01(t)
    return tuple(x + (y - x) * t for x, y in zip(a[:3], b[:3]))


def heat_stops(deep, main, accent, hot):
    """Colour-ramp stops from coolest to hottest, for make_shape_fire() and
    any other shape that uses g.ramp()."""
    return [(0.0, deep), (0.35, main), (0.7, mix(main, accent, 0.5)), (0.92, accent), (1.0, hot)]


# ============================================================ materials ====
def _new_mat(name):
    mat = bpy.data.materials.new(name)
    try:
        mat.use_nodes = True
    except AttributeError:
        pass
    mat.node_tree.nodes.clear()
    return mat, mat.node_tree


def solid(name, color, metallic=0.0, rough=0.5, emit=None, emit_scale=0.0):
    """Lit, opaque material for modelled props. With `emit`, emission strength
    is the object colour alpha x emit_scale, so glow can be keyframed."""
    mat, nt = _new_mat(name)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    p = nt.nodes.new("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Metallic"].default_value = metallic
    p.inputs["Roughness"].default_value = rough
    if emit:
        p.inputs["Emission Color"].default_value = (*emit, 1)
        info = nt.nodes.new("ShaderNodeObjectInfo")
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = emit_scale
        nt.links.new(info.outputs["Alpha"], mul.inputs[0])
        nt.links.new(mul.outputs[0], p.inputs["Emission Strength"])
    nt.links.new(p.outputs[0], out.inputs[0])
    return mat


class G:
    """Node-graph helper handed to shape functions.

    g.co   object-space coordinates (sockets "X", "Y", "Z"); a quad spans -1..1
    g.uv   UV coordinates (sockets "X", "Y")
    g.a    object colour alpha            g.p  object colour RGB as "X","Y","Z"
    g.m(op, a, b)   math node; a/b are sockets or numbers; returns a socket
    """

    def __init__(self, nt):
        self.nt = nt

    def m(self, op, a, b=None, clamp=False):
        n = self.nt.nodes.new("ShaderNodeMath")
        n.operation = op
        n.use_clamp = clamp
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                self.nt.links.new(v, n.inputs[i])
        return n.outputs[0]

    def noise(self, scale, detail=4.0, rough=0.6, distortion=0.0, w=None, vector=None):
        """Noise 0..1 (mean ~0.5). Pass w=<socket> to animate it over time."""
        n = self.nt.nodes.new("ShaderNodeTexNoise")
        if w is not None:
            n.noise_dimensions = "4D"
            self.nt.links.new(w, n.inputs["W"])
        self.nt.links.new(vector or self.obj, n.inputs["Vector"])
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Distortion"].default_value = distortion
        return n.outputs[0]

    def warped(self, amount=0.35, scale=3.0):
        """Object coordinates pushed around by noise: breaks up regular patterns."""
        nt = self.nt
        warp = nt.nodes.new("ShaderNodeTexNoise")
        warp.inputs["Scale"].default_value = scale
        nt.links.new(self.obj, warp.inputs["Vector"])
        sub = nt.nodes.new("ShaderNodeVectorMath")
        sub.operation = "SUBTRACT"
        nt.links.new(warp.outputs[1], sub.inputs[0])
        sub.inputs[1].default_value = (0.5, 0.5, 0.5)
        scl = nt.nodes.new("ShaderNodeVectorMath")
        scl.operation = "SCALE"
        nt.links.new(sub.outputs[0], scl.inputs[0])
        scl.inputs["Scale"].default_value = amount
        add = nt.nodes.new("ShaderNodeVectorMath")
        add.operation = "ADD"
        nt.links.new(self.obj, add.inputs[0])
        nt.links.new(scl.outputs[0], add.inputs[1])
        return add.outputs[0]

    def ramp(self, fac, stops):
        """Colour ramp. stops = [(position, (r, g, b)), ...] in rising order."""
        n = self.nt.nodes.new("ShaderNodeValToRGB")
        els = n.color_ramp.elements
        while len(els) < len(stops):
            els.new(0.5)
        for el, (pos, col) in zip(els, stops):
            el.position = pos
            el.color = (*col, 1)
        self.nt.links.new(fac, n.inputs[0])
        return n.outputs[0]

    def radius(self):
        xx = self.m("MULTIPLY", self.co["X"], self.co["X"])
        yy = self.m("MULTIPLY", self.co["Y"], self.co["Y"])
        return self.m("SQRT", self.m("ADD", xx, yy))

    def angle(self):
        return self.m("ARCTAN2", self.co["Y"], self.co["X"])

    def ring(self, r, r0, width):
        """1 on the circle r == r0, falling linearly to 0 at +-width."""
        d = self.m("ABSOLUTE", self.m("SUBTRACT", r, r0))
        return self.m("SUBTRACT", 1.0, self.m("DIVIDE", d, width), clamp=True)

    def line(self, r, r0, half_width, edge=0.3):
        """Crisp line on the circle r == r0: solid across most of its width,
        with only a short antialiased edge. Use for line work that must read
        clearly; use ring() for soft glows."""
        d = self.m("ABSOLUTE", self.m("SUBTRACT", r, r0))
        t = self.m("SUBTRACT", 1.0, self.m("DIVIDE", d, half_width))
        return self.m("DIVIDE", t, edge, clamp=True)

    def mul(self, *xs):
        out = xs[0]
        for x in xs[1:]:
            out = self.m("MULTIPLY", out, x)
        return out

    def add(self, *xs):
        out = xs[0]
        for x in xs[1:]:
            out = self.m("ADD", out, x)
        return out


def effect(name, shape, strength=1.2):
    """Emission + alpha material from a shape function.

    `shape(g)` builds nodes with the G helper and returns the alpha socket, or
    (alpha, colour) to override the colour. Without an override the object
    colour RGB is the emitted colour. The shape decides how g.a is used; every
    built-in shape multiplies it in as opacity unless its docstring says
    otherwise.
    """
    mat, nt = _new_mat(name)
    g = G(nt)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    info = nt.nodes.new("ShaderNodeObjectInfo")
    g.a = info.outputs["Alpha"]
    sep_p = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(info.outputs["Color"], sep_p.inputs[0])
    g.p = sep_p.outputs
    tc = nt.nodes.new("ShaderNodeTexCoord")
    g.obj = tc.outputs["Object"]
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(g.obj, sep.inputs[0])
    g.co = sep.outputs
    sep_uv = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["UV"], sep_uv.inputs[0])
    g.uv = sep_uv.outputs
    res = shape(g)
    alpha, color = res if isinstance(res, tuple) else (res, info.outputs["Color"])
    alpha = g.m("MINIMUM", alpha, 1.0, clamp=True)
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = strength
    nt.links.new(color, em.inputs["Color"])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(alpha, mix.inputs[0])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs[0])
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED"
    else:
        mat.blend_method = "BLEND"
    mat.use_backface_culling = False
    return mat


# ---------------------------------------------------------------- shapes ---
# Pass these to effect(). Shapes on a quad use object coords (-1..1); shapes
# on ribbons use UVs. Write your own the same way when none fits.

def shape_glow(g):
    """Soft round glow: auras, flashes, halos, shadows (use a black colour)."""
    fall = g.m("SUBTRACT", 1.0, g.radius(), clamp=True)
    return g.m("MULTIPLY", g.m("POWER", fall, 1.7), g.a)


def make_shape_halo(inner=0.55, rim=True):
    """Hollow glow for token overlays: nothing inside radius `inner` (so the
    token art stays readable), a crisp bright rim at `inner`, and a glow that
    falls away to the quad edge."""
    def shape_halo(g):
        r = g.radius()
        outside = g.m("MULTIPLY", g.m("SUBTRACT", r, inner), 40.0, clamp=True)
        fall = g.m("DIVIDE", g.m("SUBTRACT", 1.0, r, clamp=True), 1.0 - inner)
        glow = g.mul(g.m("POWER", fall, 1.6), outside, 0.75)
        if rim:
            glow = g.add(glow, g.line(r, inner + 0.02, 0.02))
        return g.mul(g.m("MINIMUM", glow, 1.0), g.a)
    return shape_halo


def make_shape_segments(r0, r1, count, gap=0.14, sweep=None):
    """Ring of crisp plates between radii r0 and r1 (quad coords, 0..1), split
    into `count` segments. Good for armour, wards and runic bands round a token.
    Rotate by a whole 360/count degrees per loop to keep a loop seamless.

    With sweep=(r, g, b) the material instead draws a highlight in that colour
    travelling round the same plates:  color = (phase, 0, 0, opacity), where
    phase 0..1 is one full turn. Layer it just above the plain plates.
    """
    def shape_segments(g):
        r = g.radius()
        band = g.line(r, (r0 + r1) / 2, (r1 - r0) / 2, edge=0.12)
        ang = g.angle()
        t = g.m("FRACT", g.m("MULTIPLY", ang, count / math.tau))
        d = g.m("SUBTRACT", 0.5, g.m("ABSOLUTE", g.m("SUBTRACT", t, 0.5)))
        seg = g.m("MULTIPLY", g.m("SUBTRACT", d, gap / 2), 25.0, clamp=True)
        plates = g.mul(band, seg)
        if sweep is None:
            return g.mul(plates, g.a)
        phase = g.m("MULTIPLY", g.p["X"], math.tau)
        win = g.m("POWER", g.m("MAXIMUM", g.m("COSINE", g.m("SUBTRACT", ang, phase)), 0.0), 5.0)
        color = g.ramp(win, [(0.0, sweep), (1.0, sweep)])
        return g.mul(plates, win, g.a), color
    return shape_segments


def shape_dot(g):
    """Small bright dot with a soft edge: embers, motes, sparks."""
    fall = g.m("SUBTRACT", 1.0, g.radius(), clamp=True)
    return g.mul(g.m("MULTIPLY", g.m("POWER", fall, 1.2), 2.5, clamp=True), g.a)


def shape_star(g):
    """Four-point sparkle with a hot core. Rotate the quad to spin it."""
    ax = g.m("SQRT", g.m("ABSOLUTE", g.co["X"]))
    ay = g.m("SQRT", g.m("ABSOLUTE", g.co["Y"]))
    rays = g.m("SUBTRACT", 1.0, g.m("ADD", ax, ay), clamp=True)
    rays = g.m("MULTIPLY", g.m("POWER", rays, 1.1), 2.2)
    core = g.m("SUBTRACT", 1.0, g.m("MULTIPLY", g.radius(), 3.0), clamp=True)
    return g.mul(g.m("ADD", rays, g.m("POWER", core, 2.0), clamp=True), g.a)


def make_shape_rays(count=6, sharpness=10.0):
    """Radial light rays fading outward (count*2 main rays). Rotate slowly.
    The pattern repeats every 360/count degrees, which is the turn to use
    per cycle in a seamless loop."""
    def shape_rays(g):
        ang = g.angle()
        a = g.m("POWER", g.m("ABSOLUTE", g.m("SINE", g.m("MULTIPLY", ang, float(count)))), sharpness)
        b = g.m("POWER", g.m("ABSOLUTE", g.m("SINE", g.add(g.m("MULTIPLY", ang, count / 2.0), 0.9))),
                sharpness * 2.4)
        rays = g.m("ADD", a, g.m("MULTIPLY", b, 0.7), clamp=True)
        r = g.radius()
        fall = g.m("POWER", g.m("SUBTRACT", 1.0, r, clamp=True), 1.3)
        hole = g.m("MULTIPLY", r, 3.0, clamp=True)
        return g.mul(rays, fall, hole, g.a)
    return shape_rays


def shape_shock(g):
    """Shockwave: bright leading edge at the quad's rim, fading inward.
    Animate by scaling the quad from small to the blast radius."""
    r = g.radius()
    edge = g.m("MULTIPLY", g.m("SUBTRACT", 0.98, r), 14.0, clamp=True)
    body = g.m("POWER", g.m("DIVIDE", r, 0.98), 7.0)
    n = g.m("ADD", 0.6, g.m("MULTIPLY", g.noise(6.0, 3, 0.6, 0.4), 0.7))
    return g.mul(edge, body, n, g.a)


BEAM_KINDS = ("light", "fire", "lightning", "cold", "acid", "shadow", "force")
_BEAM_RAGGED = dict(light=0.12, fire=0.5, lightning=0.25, cold=0.32, acid=0.45, shadow=0.5, force=0.0)


def make_shape_beam(edge, core, aspect=4.0, kind="light", soft=False, rim=None, cone=False,
                    flare=0.0, bolt=0.0, ragged=None, start=0.012, taper=None):
    """Beam, cone or bolt along a quad: it leaves the quad's left end (-X) and
    runs toward +X. Scale the quad to (length / 2, frame height / 2) and pass
    aspect = length / frame height (1 for a cone's square frame), so the ends
    stay in proportion and the texture is not stretched.

        color = (head, width, time, opacity)          line or bolt
        color = (head, tail,  time, opacity)          cone=True
    head     how far it reaches, 0..1 of the quad's length. Keep it at or
             below about 0.985 so the tip stays inside the frame.
    width    half-thickness, 0..1 of the frame's half-height
    tail     cone only: where the near end is, 0..1. Leave it at 0 while the
             cone sprays from the caster; raise it to let the cone leave the
             caster and die away at the far end. A cone always fills its
             template angle, so it has no width.
    time     keep increasing it (about +0.08 per frame): the inside streams
             toward the tip
    opacity  overall alpha

    kind is what the beam is made of, and changes its inside and its edge:
        light      straight fast streaks, smooth edge
        fire       billowing, tongues licking off the edge
        lightning  thin jagged strands that jump every frame, inside a glow
        cold       faceted like broken ice, barbed edge
        acid       blobs and bubbles, an edge that drips and has holes
        shadow     wispy and smoky; pass a dark `core` and a pale `edge`
        force      a clear pane with bright borders and chevrons travelling
    A new material is a new branch here, not a recolour of another one:
    frost that is blue fire still reads as fire.

    The colours are fixed in the material and run across the beam from `rim`
    at the very outside (defaults to `edge`) through `edge` to `core`, which
    fills only the middle: a beam that is white from side to side reads as a
    blank bar. soft=True gives a plain glow of the same outline in the `edge`
    colour, for the halo and the black backing.

    Geometry:
        cone   True for a cone template: zero width at the caster, as wide as
               it is long at the far end (the 5e cone)
        flare  line only: how much wider it is at the caster than at the tip
               (0.3 is plenty); gives the beam a direction in a still frame
        bolt   line only: length of a travelling bolt, 0..1 of the quad. The
               near end then follows the head instead of staying at the caster
        ragged how much the edge ripples; defaults to suit the kind
        taper  (start, tip): how long each end takes to reach full width, in
               half-widths. 1 is a round cap; the defaults are pointed, which
               is what stops a wide beam looking like a capsule
    """
    kind = kind.lower()
    if kind not in BEAM_KINDS:
        raise ValueError(f"beam kind '{kind}' is not one of {BEAM_KINDS}")
    rag = _BEAM_RAGGED[kind] if ragged is None else ragged
    if taper is None:
        taper = (0.5, 0.15) if cone else ((5.0, 1.0) if bolt else (2.0, 1.2))

    def shape_beam(g):
        nt = g.nt
        X, Y = g.co["X"], g.co["Y"]
        u = g.m("MULTIPLY", g.m("ADD", X, 1.0), 0.5)
        av = g.m("ABSOLUTE", Y)
        head, time = g.p["X"], g.p["Z"]
        if cone:
            wparam, near = 1.0, g.m("MAXIMUM", g.p["Y"], start)
        else:
            wparam = g.m("MAXIMUM", g.p["Y"], 0.001)
            near = g.m("MAXIMUM", g.m("SUBTRACT", head, bolt), start) if bolt else start

        if cone:
            prof = g.m("DIVIDE", g.m("SUBTRACT", u, start), 1.0 - start, clamp=True)
        elif flare:
            back = g.m("SUBTRACT", 1.0, u, clamp=True)
            prof = g.add(1.0, g.m("MULTIPLY", g.m("MULTIPLY", back, back), flare))
        else:
            prof = 1.0
        # across-coordinate for textures: in a cone it fans out from the caster
        across = g.m("DIVIDE", Y, g.m("MAXIMUM", prof, 0.08)) if cone else Y

        def stream(sx, sy, speed):
            """Coordinates that flow toward the tip; sx < sy makes streaks."""
            vec = nt.nodes.new("ShaderNodeCombineXYZ")
            nt.links.new(g.m("SUBTRACT", g.m("MULTIPLY", X, aspect * sx), g.m("MULTIPLY", time, speed)),
                         vec.inputs[0])
            nt.links.new(g.m("MULTIPLY", across, sy), vec.inputs[1])
            return vec.outputs[0]

        def voronoi(vector, scale, feature="F1", w=None):
            n = nt.nodes.new("ShaderNodeTexVoronoi")
            n.feature = feature
            if w is not None:
                n.voronoi_dimensions = "4D"
                nt.links.new(w, n.inputs["W"])
            nt.links.new(vector, n.inputs["Vector"])
            n.inputs["Scale"].default_value = scale
            return n

        # ---- the texture each material is made of, and its edge ripple ----
        dist = None
        if kind == "light":
            n1 = g.noise(3.0, 2, 0.5, 0.0, w=g.m("MULTIPLY", time, 0.2), vector=stream(0.10, 2.6, 1.6))
        elif kind == "fire":
            n1 = g.noise(3.0, 4, 0.6, 0.4, w=g.m("MULTIPLY", time, 0.35), vector=stream(0.35, 1.6, 1.0))
        elif kind == "lightning":
            n1 = g.noise(2.0, 2, 0.5, 0.0, w=g.m("MULTIPLY", time, 12.0), vector=stream(0.4, 0.0, 0.0))
        elif kind == "cold":
            n0 = g.noise(2.5, 3, 0.6, 0.2, vector=stream(0.3, 1.5, 0.5))
            n1 = g.m("FRACT", g.add(g.m("MULTIPLY", u, aspect * 1.7), g.m("MULTIPLY", n0, 0.8),
                                    g.m("MULTIPLY", time, -0.25)))               # sawtooth: barbs
        elif kind == "acid":
            dist = voronoi(stream(0.6, 0.9, 0.45), 3.2, "SMOOTH_F1", g.m("MULTIPLY", time, 0.25)).outputs["Distance"]
            n1 = g.m("SUBTRACT", 1.0, g.m("MULTIPLY", dist, 1.3), clamp=True)
        elif kind == "shadow":
            n1 = g.noise(2.6, 5, 0.65, 1.2, w=g.m("MULTIPLY", time, 0.3), vector=stream(0.25, 1.4, 0.7))
        else:
            n1 = None

        # ---- outline: width along the length, ripple, and the two ends ----
        width = g.m("MULTIPLY", wparam, prof)
        if rag and n1 is not None:
            width = g.m("MULTIPLY", width, g.add(1.0 - rag * 0.5, g.m("MULTIPLY", n1, rag)))

        def cap(d, length):
            c = g.m("DIVIDE", g.m("MULTIPLY", d, 2.0 * aspect), g.m("MULTIPLY", wparam, length), clamp=True)
            if length <= 1.0:
                return g.m("SQRT", g.m("MULTIPLY", c, g.m("SUBTRACT", 2.0, c)))
            return g.m("POWER", c, 0.6)
        local = g.mul(width, cap(g.m("SUBTRACT", head, u), taper[1]), cap(g.m("SUBTRACT", u, near), taper[0]))
        on = g.m("GREATER_THAN", local, 0.001)
        local = g.m("MAXIMUM", local, 0.0005)
        t = g.m("SUBTRACT", 1.0, g.m("DIVIDE", av, local), clamp=True)
        if soft:
            return g.mul(g.m("POWER", t, 1.7), on, g.a), g.ramp(t, [(0.0, edge), (1.0, edge)])

        # ---- inside: opacity and heat (which colour of the ramp) ----
        firm = g.m("MULTIPLY", t, 30.0, clamp=True)
        edge_t = t
        if cone and kind != "shadow":   # a cone is wide: without this its middle is one white wedge
            t = g.m("MULTIPLY", t, 0.62)
        if kind == "light":
            alpha = g.m("MULTIPLY", edge_t, 6.0, clamp=True)
            heat = g.add(g.m("MULTIPLY", t, 1.15), g.m("MULTIPLY", g.m("SUBTRACT", n1, 0.5), 0.9))
        elif kind == "fire":
            lick = g.add(edge_t, g.m("MULTIPLY", g.m("SUBTRACT", n1, 0.55), 0.7))
            alpha = g.mul(g.m("MULTIPLY", lick, 4.0, clamp=True), firm)
            heat = g.add(t, g.m("MULTIPLY", g.m("SUBTRACT", n1, 0.5), 1.2))
        elif kind == "lightning":
            def strand(seed, thick, scale, amp):
                n = g.noise(scale, 3, 0.6, 0.0, w=g.add(g.m("MULTIPLY", time, 12.0), seed),
                            vector=stream(0.45, 0.0, 0.0))
                off = g.mul(g.m("SUBTRACT", n, 0.5), local, amp)
                d = g.m("ABSOLUTE", g.m("SUBTRACT", Y, off))
                return g.m("SUBTRACT", 1.0, g.m("DIVIDE", d, g.m("MULTIPLY", local, thick)), clamp=True)

            def gate(seed):                     # forks come and go along the length
                n = g.noise(1.6, 2, 0.5, 0.0, w=g.add(g.m("MULTIPLY", time, 12.0), seed), vector=stream(0.3, 0.0, 0.0))
                return g.m("MULTIPLY", g.m("SUBTRACT", n, 0.47), 7.0, clamp=True)
            lines = g.m("MAXIMUM", strand(0.0, 0.13, 3.6, 2.6),
                        g.m("MAXIMUM", g.m("MULTIPLY", strand(31.7, 0.07, 5.0, 3.6), gate(7.0)),
                            g.m("MULTIPLY", strand(63.1, 0.06, 4.4, 4.0), gate(19.0))))
            glow = g.m("MULTIPLY", g.m("POWER", edge_t, 2.0), 0.4)
            alpha = g.m("MAXIMUM", g.m("MULTIPLY", lines, 4.0, clamp=True), glow)
            heat = g.add(g.m("MULTIPLY", lines, 1.3), g.m("MULTIPLY", glow, 0.5))
        elif kind == "cold":
            vec = stream(0.28, 1.3, 0.5)
            cells = voronoi(vec, 4.5, "F1")
            sep = nt.nodes.new("ShaderNodeSeparateXYZ")
            nt.links.new(cells.outputs["Color"], sep.inputs[0])
            seam = voronoi(vec, 4.5, "DISTANCE_TO_EDGE").outputs["Distance"]
            crack = g.m("SUBTRACT", 1.0, g.m("DIVIDE", seam, 0.06), clamp=True)
            alpha = g.m("MULTIPLY", edge_t, 9.0, clamp=True)
            heat = g.add(g.m("MULTIPLY", t, 0.75), g.m("MULTIPLY", g.m("SUBTRACT", sep.outputs[0], 0.5), 0.8),
                         g.m("MULTIPLY", crack, 0.45))
        elif kind == "acid":
            body = g.add(g.m("MULTIPLY", edge_t, 1.35), g.m("MULTIPLY", g.m("SUBTRACT", n1, 0.62), 1.3))
            alpha = g.mul(g.m("MULTIPLY", body, 5.0, clamp=True), firm)
            ring = g.m("SUBTRACT", 1.0, g.m("DIVIDE", g.m("ABSOLUTE", g.m("SUBTRACT", dist, 0.32)), 0.05), clamp=True)
            heat = g.add(g.m("MULTIPLY", t, 0.7), g.m("MULTIPLY", g.m("SUBTRACT", n1, 0.5), 0.8),
                         g.m("MULTIPLY", ring, 0.4))
        elif kind == "shadow":
            wisp = g.mul(g.m("POWER", edge_t, 0.7), g.add(0.3, g.m("MULTIPLY", n1, 1.2)), 1.25)
            alpha = g.mul(g.m("MINIMUM", wisp, 1.0), g.m("MULTIPLY", edge_t, 4.0, clamp=True))
            heat = g.add(g.m("MULTIPLY", t, 1.25), g.m("MULTIPLY", g.m("SUBTRACT", n1, 0.5), 0.7))
        else:                                                       # force
            border = g.m("SUBTRACT", 1.0, g.m("DIVIDE", g.m("ABSOLUTE", g.m("SUBTRACT", edge_t, 0.09)), 0.07), clamp=True)
            ph = g.m("FRACT", g.add(g.m("MULTIPLY", u, aspect * 0.8), g.m("MULTIPLY", g.m("ABSOLUTE", across), 0.4),
                                    g.m("MULTIPLY", time, -0.9)))
            band = g.m("SUBTRACT", 1.0, g.m("DIVIDE", g.m("ABSOLUTE", g.m("SUBTRACT", ph, 0.5)), 0.06), clamp=True)
            alpha = g.mul(g.m("MAXIMUM", g.m("MAXIMUM", border, band), 0.38), g.m("MULTIPLY", edge_t, 25.0, clamp=True))
            heat = g.add(g.m("MAXIMUM", g.m("MULTIPLY", border, 0.75), band), 0.12)
        color = g.ramp(g.m("MINIMUM", g.m("MAXIMUM", heat, 0.0), 1.0),
                       [(0.0, rim or edge), (0.22, edge), (0.6, mix(edge, core, 0.55)), (0.86, core)])
        return g.mul(g.m("MINIMUM", alpha, 1.0), on, g.a), color
    return shape_beam


def beam_envelope(age, line_width, tip=0.985, travel=2, overshoot=1.2, hold=15, collapse=11):
    """(head, width, opacity) for a beam that fired `age` frames ago: it
    covers its length in `travel` frames, overshoots its width by `overshoot`
    for about four frames, holds at `line_width` until `hold`, thins to a
    thread over `collapse` frames and only then goes out. Before it fires
    everything is 0."""
    if age < 0:
        return 0.0, 0.0, 0.0
    head = tip * clamp01((age + 1) / travel)
    width = line_width * (1 + overshoot * spike(age, 1.5, 2.2)) * (1 - 0.92 * ramp(age, hold, hold + collapse))
    return head, width, 1 - ramp(age, hold + collapse - 4, hold + collapse + 4)


def make_shape_range_rings(radius_units, step=1.0, spokes=8, ticks=36):
    """Measured ground sigil for a circle template. Scale the quad to
    `radius_units`; the outer ring then sits on the template edge and inner
    rings mark every `step` units (1 unit = 10 ft)."""
    def shape_range_rings(g):
        r = g.m("MULTIPLY", g.radius(), radius_units)
        total = g.line(r, radius_units - 0.05, 0.04)
        r0 = step
        while r0 < radius_units - 0.5 * step:
            total = g.add(total, g.m("MULTIPLY", g.line(r, r0, 0.018), 0.7))
            r0 += step
        ang = g.angle()
        if ticks:
            t = g.m("POWER", g.m("ABSOLUTE", g.m("SINE", g.m("MULTIPLY", ang, ticks / 2.0))), 40.0)
            t = g.m("MULTIPLY", t, 3.0, clamp=True)
            total = g.add(total, g.mul(t, g.line(r, radius_units - 0.28, 0.13)))
        if spokes:
            s = g.m("POWER", g.m("ABSOLUTE", g.m("COSINE", g.m("MULTIPLY", ang, spokes / 2.0))), 1500.0)
            mid = radius_units / 2.0
            s = g.m("MULTIPLY", s, 3.0, clamp=True)
            band = g.m("MULTIPLY", g.ring(r, mid, mid * 0.5), 2.0, clamp=True)
            total = g.add(total, g.mul(s, band, 0.6))
        return g.mul(g.m("MINIMUM", total, 1.0), g.a)
    return shape_range_rings


FIRE_STOPS = [(0.0, (0.35, 0.01, 0.0)), (0.35, (0.9, 0.1, 0.0)), (0.7, (1.0, 0.38, 0.02)),
              (0.92, (1.0, 0.72, 0.22)), (1.0, (1.0, 0.95, 0.7))]


def make_shape_fire(stops=None):
    """Roiling fire seen from above, with a ragged edge that stays inside
    the quad.
        color = (time, front, 0, intensity)
    time       keep increasing it (about +0.045 per frame) so the fire churns
    front      flame-front radius 0..1.25; animate 0 -> 1.25 to spread outward
    intensity  1 = full fire; as it drops the fire breaks into patches, 0 = out

    The colours are fixed in the material, coolest to hottest. Pass
    stops=fx.heat_stops(P.deep, P.main, P.accent, P.hot) so they follow the
    palette; the same shape then serves for frost, acid, necrotic flame etc.
    """
    def shape_fire(g):
        n = g.noise(3.4, 5, 0.62, 0.9, w=g.p["X"])
        r = g.add(g.radius(), g.m("MULTIPLY", g.m("SUBTRACT", n, 0.5), 0.45))
        front = g.p["Y"]
        fmask = g.m("MULTIPLY", g.m("SUBTRACT", front, r), 4.0, clamp=True)
        edge = g.m("MULTIPLY", g.m("SUBTRACT", 0.92, r), 3.0, clamp=True)
        rim = g.m("MULTIPLY", g.ring(r, front, 0.2), 0.3)
        core = g.m("MULTIPLY", g.m("SUBTRACT", 1.0, g.m("MULTIPLY", r, 2.2), clamp=True), 0.35)
        heat = g.add(n, rim, g.m("MULTIPLY", core, g.a))
        thr = g.add(0.3, g.m("MULTIPLY", g.m("SUBTRACT", 1.0, g.a), 0.6))
        inten = g.m("MULTIPLY", g.m("SUBTRACT", heat, thr), 1.9, clamp=True)
        color = g.ramp(inten, stops or FIRE_STOPS)
        return g.mul(g.m("POWER", inten, 0.7), fmask, edge), color
    return shape_fire


shape_fire = make_shape_fire()          # fixed fire colours; prefer make_shape_fire(stops)


def make_shape_cracks(cool=(0.5, 0.015, 0.0), warm=(1.0, 0.2, 0.01), hot=(1.0, 0.6, 0.15),
                      scale=4.2, crater=True):
    """Glowing fissures spreading from the centre, densest in the middle.
        color = (heat, reveal, 0, opacity)
    heat    1 = hot colour, lower = cooler      reveal  radius 0..1.3 shown so far
    Change the three colours for ice, necrotic, lightning scars and so on.
    """
    def shape_cracks(g):
        r = g.radius()
        vor = g.nt.nodes.new("ShaderNodeTexVoronoi")
        vor.feature = "DISTANCE_TO_EDGE"
        vor.inputs["Scale"].default_value = scale
        g.nt.links.new(g.warped(0.35, 3.0), vor.inputs["Vector"])
        crack = g.m("SUBTRACT", 1.0, g.m("DIVIDE", vor.outputs["Distance"], 0.035), clamp=True)
        crack = g.m("POWER", crack, 1.5)
        gaps = g.m("MULTIPLY", g.m("SUBTRACT", g.noise(2.2, 3, 0.6), 0.36), 5.0, clamp=True)
        weight = g.m("MULTIPLY", g.m("POWER", g.m("SUBTRACT", 1.0, r, clamp=True), 1.2), 1.8, clamp=True)
        total = g.mul(crack, gaps, weight)
        if crater:
            pool = g.m("POWER", g.m("SUBTRACT", 1.0, g.m("DIVIDE", r, 0.1), clamp=True), 0.8)
            total = g.add(total, pool, g.m("MULTIPLY", g.ring(r, 0.15, 0.03), 0.7))
        total = g.m("MINIMUM", total, 1.0)
        reveal = g.m("MULTIPLY", g.m("SUBTRACT", g.p["Y"], r), 8.0, clamp=True)
        color = g.ramp(g.m("MULTIPLY", total, g.p["X"]), [(0.0, cool), (0.5, warm), (1.0, hot)])
        return g.mul(total, reveal, g.a), color
    return shape_cracks


def shape_scorch(g):
    """Blotchy dark ground stain. Alpha = opacity; the colour is fixed black-brown.
    Scale the quad up to reveal it."""
    fall = g.m("MULTIPLY", g.m("SUBTRACT", 1.0, g.radius()), 2.2, clamp=True)
    n = g.add(0.45, g.m("MULTIPLY", g.noise(4.0, 5, 0.7, 0.6), 0.6))
    black = g.ramp(n, [(0.0, (0.0, 0.0, 0.0)), (1.0, (0.035, 0.02, 0.012))])
    return g.mul(fall, n, g.a), black


def shape_smoke(g):
    """Soft dark puff.  color = (time, 0, 0, opacity); grow and drift the quad."""
    fall = g.m("POWER", g.m("SUBTRACT", 1.0, g.radius(), clamp=True), 1.3)
    n = g.add(0.35, g.noise(2.5, 4, 0.65, 0.5, w=g.p["X"]))
    dark = g.ramp(n, [(0.0, (0.02, 0.015, 0.012)), (1.0, (0.09, 0.07, 0.06))])
    return g.mul(fall, n, g.a), dark


def shape_glint(g):
    """Diagonal highlight band that sweeps across a flat face.
    Alpha is the sweep position 0..1 (not opacity): 0 and 1 are off the face."""
    pos = g.m("SUBTRACT", g.m("MULTIPLY", g.a, 4.0), 2.0)
    diag = g.add(g.co["X"], g.m("MULTIPLY", g.co["Y"], 0.5))
    band = g.m("SUBTRACT", 1.0, g.m("DIVIDE", g.m("ABSOLUTE", g.m("SUBTRACT", diag, pos)), 0.2), clamp=True)
    return g.m("MULTIPLY", g.m("POWER", band, 2.0), 0.65)


def shape_flat(g):
    """Uniform fill: glyphs and other cut-out meshes."""
    return g.m("MULTIPLY", g.a, 1.0)


def shape_uv_band(g):
    """Soft across a ribbon (UV.y 0..1): outlines, expanding ward rings."""
    across = g.m("ABSOLUTE", g.m("SINE", g.m("MULTIPLY", g.uv["Y"], math.pi)))
    return g.mul(g.m("POWER", across, 1.5), g.a)


def shape_uv_swirl(g):
    """For arc(): bright rounded head (UV.x = 1) fading to the tail."""
    u = g.uv["X"]
    along = g.m("POWER", u, 1.6)
    tip = g.m("MULTIPLY", g.m("SUBTRACT", 1.0, u), 30.0, clamp=True)
    across = g.m("POWER", g.m("ABSOLUTE", g.m("SINE", g.m("MULTIPLY", g.uv["Y"], math.pi))), 1.4)
    return g.mul(along, tip, across, g.a)


def shape_uv_trail(g):
    """For trail(): bright at the head (UV.x = 0), fading down the tail."""
    along = g.m("POWER", g.m("SUBTRACT", 1.0, g.uv["X"], clamp=True), 0.9)
    across = g.m("POWER", g.m("ABSOLUTE", g.m("SINE", g.m("MULTIPLY", g.uv["Y"], math.pi))), 1.3)
    return g.mul(along, across, g.a)


# =============================================================== meshes ====
def _mesh_obj(name, bm, mat, smooth=False, parent=None, shadow=False):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    me.materials.append(mat)
    ob = link(bpy.data.objects.new(name, me))
    ob.visible_shadow = shadow
    ob.parent = parent
    return ob


def quad(name, mat, z=0.0, parent=None):
    """2x2 plane in XY facing the camera: the canvas for every quad shape.
    Scale it to the radius you need. `z` sets the draw order."""
    bm = bmesh.new()
    bm.faces.new([bm.verts.new(p) for p in ((-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0))])
    ob = _mesh_obj(name, bm, mat, parent=parent)
    ob.location = (0, 0, z)
    return ob


def arc(name, mat, span_deg=300, width=0.2, z=0.0):
    """Tapered arc ribbon of radius 1 for swirls. UV.x runs tail -> head.
    Rotate about Z to spin it, scale to grow it."""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    seg, rows = 72, []
    for i in range(seg + 1):
        u = i / seg
        a = math.radians(span_deg) * u
        w = width * (0.15 + 0.85 * u ** 0.8)
        rows.append((bm.verts.new(((1 - w / 2) * math.cos(a), (1 - w / 2) * math.sin(a), 0)),
                     bm.verts.new(((1 + w / 2) * math.cos(a), (1 + w / 2) * math.sin(a), 0)), u))
    for (i0, o0, u0), (i1, o1, u1) in zip(rows, rows[1:]):
        f = bm.faces.new((i0, o0, o1, i1))
        for loop, uv in zip(f.loops, ((u0, 0), (u0, 1), (u1, 1), (u1, 0))):
            loop[uvl].uv = uv
    ob = _mesh_obj(name, bm, mat)
    ob.location.z = z
    return ob


def trail(name, mat, parent=None):
    """Tapered tail along +X, length 1, head width 1, for shape_uv_trail.
    Point +X back along the direction of travel."""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    seg, rows = 24, []
    for i in range(seg + 1):
        u = i / seg
        w = 0.5 * (1 - u) ** 0.7 + 0.01
        rows.append((bm.verts.new((u, -w, 0)), bm.verts.new((u, w, 0)), u))
    for (a0, b0, u0), (a1, b1, u1) in zip(rows, rows[1:]):
        f = bm.faces.new((a0, a1, b1, b0))
        for loop, uv in zip(f.loops, ((u0, 0), (u1, 0), (u1, 1), (u0, 1))):
            loop[uvl].uv = uv
    return _mesh_obj(name, bm, mat, parent=parent)


def outline_band(name, inner, outer, mat, z=0.0):
    """Closed band between two (x, y) outlines of equal length, for
    shape_uv_band. Use with scaled() to make an outline of any silhouette."""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    vi = [bm.verts.new((x, y, 0)) for x, y in inner]
    vo = [bm.verts.new((x, y, 0)) for x, y in outer]
    n = len(inner)
    for i in range(n):
        j = (i + 1) % n
        f = bm.faces.new((vi[i], vo[i], vo[j], vi[j]))
        for loop, uv in zip(f.loops, ((0, 0), (0, 1), (1, 1), (1, 0))):
            loop[uvl].uv = uv
    ob = _mesh_obj(name, bm, mat)
    ob.location.z = z
    return ob


def flat(name, pts, mat, z=0.0, parent=None):
    """Flat face from an (x, y) outline: glint overlays, cut-out shapes."""
    bm = bmesh.new()
    bm.faces.new([bm.verts.new((x, y, 0)) for x, y in pts])
    ob = _mesh_obj(name, bm, mat, parent=parent)
    ob.location.z = z
    return ob


def prism(name, pts, z0, z1, mat, bevel=0.0, parent=None):
    """Solid from an (x, y) outline extruded from z0 up to z1 (toward camera)."""
    bm = bmesh.new()
    top = [bm.verts.new((x, y, z1)) for x, y in pts]
    bot = [bm.verts.new((x, y, z0)) for x, y in pts]
    bm.faces.new(top)
    bm.faces.new(reversed(bot))
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((top[i], bot[i], bot[j], top[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = _mesh_obj(name, bm, mat, parent=parent, shadow=True)
    if bevel:
        mod = ob.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 3
    return ob


def box(name, half, loc, mat, bevel=0.012, parent=None):
    """Bevelled box with half-extents `half` centred at `loc`."""
    hx, hy, hz = half
    ob = prism(name, [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)], -hz, hz, mat, bevel, parent)
    ob.location = loc
    return ob


def sphere(name, mat, radius=1.0, subdiv=3, parent=None):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=radius)
    return _mesh_obj(name, bm, mat, smooth=subdiv > 1, parent=parent, shadow=True)


def rock(name, mat, seed=1.0, parent=None):
    """Lumpy unit boulder (noise-displaced icosphere)."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    off = Vector((seed * 7.3, seed * 3.1, seed * 5.7))
    for v in bm.verts:
        v.co *= 1.0 + _mnoise.noise(v.co * 1.4 + off) * 0.28 + _mnoise.noise(v.co * 3.5 + off) * 0.1
    return _mesh_obj(name, bm, mat, smooth=True, parent=parent, shadow=True)


def glyph(name, char, mat, size=0.4, font_path=None, parent=None):
    """One text character lying flat, facing the camera. If the font file is
    missing Blender's built-in font is used, so check the glyph exists in it."""
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = char
    cu.size = size
    cu.align_x = cu.align_y = "CENTER"
    if font_path and os.path.exists(font_path):
        cu.font = bpy.data.fonts.load(font_path, check_existing=True)
    cu.materials.append(mat)
    ob = link(bpy.data.objects.new(name, cu))
    ob.visible_shadow = False
    ob.parent = parent
    return ob


# -------------------------------------------------------------- emblems ----
def _polyline(bm, pts, w, closed=False):
    """Add a stroke of width w along (x, y) points to a bmesh."""
    n = len(pts)
    for i in range(n if closed else n - 1):
        (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
        dx, dy = x1 - x0, y1 - y0
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln * w / 2, dx / ln * w / 2
        ex, ey = dx / ln * w / 2, dy / ln * w / 2          # extend ends so joints close
        bm.faces.new([bm.verts.new(p) for p in ((x0 - ex + nx, y0 - ey + ny, 0), (x0 - ex - nx, y0 - ey - ny, 0),
                                                (x1 + ex - nx, y1 + ey - ny, 0), (x1 + ex + nx, y1 + ey + ny, 0))])


def _arc_pts(r, a0, a1, n=24, cx=0.0, cy=0.0):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


EMBLEM_ALIASES = {"ice": "cold", "frost": "cold", "holy": "radiant", "light": "radiant", "sun": "radiant",
                  "flame": "fire", "storm": "lightning", "electric": "lightning", "death": "necrotic",
                  "shadow": "necrotic", "dark": "necrotic", "poison": "acid", "sonic": "thunder",
                  "sound": "thunder", "magic": "arcane", "force": "arcane", "mind": "psychic",
                  "abjuration": "ward", "protection": "ward", "shield": "ward"}
EMBLEM_KINDS = ("fire", "cold", "lightning", "radiant", "necrotic", "acid", "thunder", "arcane", "psychic", "ward")


def emblem(name, kind, mat, z=0.0, parent=None):
    """Flat symbol of a damage type or school, about 1 unit in radius, facing
    the camera. Put one in the middle of a targeting circle (or on a token
    effect) so players can tell what kind of magic it is at a glance.
    kind: one of EMBLEM_KINDS, or an alias such as "ice", "holy", "poison".
    Use a material made with effect(..., shape_flat) and scale the object.
    For a symbol that is not here, build one the same way from flat() outlines.
    """
    kind = EMBLEM_ALIASES.get(kind.lower(), kind.lower())
    bm = bmesh.new()

    def poly(pts):
        bm.faces.new([bm.verts.new((x, y, 0)) for x, y in pts])

    if kind == "fire":
        poly([(0, -0.95), (0.45, -0.75), (0.64, -0.3), (0.52, 0.12), (0.3, 0.48), (0.3, 0.14), (0.12, 0.5),
              (0.0, 1.0), (-0.26, 0.56), (-0.52, 0.2), (-0.64, -0.3), (-0.45, -0.75)])
    elif kind == "cold":
        for k in range(6):
            a = math.tau * k / 6
            c, s_ = math.cos(a), math.sin(a)
            _polyline(bm, [(0, 0), (0.95 * c, 0.95 * s_)], 0.09)
            for d, ln in ((0.5, 0.3), (0.75, 0.2)):
                for side in (-1, 1):
                    b = a + side * math.radians(55)
                    _polyline(bm, [(d * c, d * s_), (d * c + ln * math.cos(b), d * s_ + ln * math.sin(b))], 0.07)
    elif kind == "lightning":
        poly([(0.2, 1.0), (-0.45, 0.02), (-0.04, 0.02), (-0.3, -1.0), (0.5, 0.24), (0.08, 0.24), (0.5, 1.0)])
    elif kind == "radiant":
        poly(star_pts(8, 1.0, 0.42))
    elif kind == "necrotic":
        poly(_arc_pts(0.9, 60, 300, 32) + _arc_pts(0.78, 273.7, 86.3, 28, cx=0.4)[1:-1])
    elif kind == "acid":
        poly(_arc_pts(0.58, 160, 380, 28, cy=-0.35) + [(0.0, 0.98)])      # droplet
    elif kind == "thunder":
        for r in (0.4, 0.68, 0.96):
            _polyline(bm, _arc_pts(r, -55, 55, 16, cx=-0.45), 0.1)
        poly([(-0.45 + 0.14 * math.cos(math.tau * i / 16), 0.14 * math.sin(math.tau * i / 16))
              for i in range(16)])
    elif kind == "psychic":
        _polyline(bm, [((0.12 + 0.37 * t) * math.cos(math.tau * t), (0.12 + 0.37 * t) * math.sin(math.tau * t))
                       for t in [i / 40 * 2.25 for i in range(41)]], 0.09)
    elif kind == "ward":
        _polyline(bm, [(0, 0.95), (0.7, 0.7), (0.7, 0.0), (0, -0.95), (-0.7, 0.0), (-0.7, 0.7)], 0.1, closed=True)
        poly([(0, 0.52), (0.36, 0.4), (0.36, 0.02), (0, -0.48), (-0.36, 0.02), (-0.36, 0.4)])
    else:                                   # arcane: seven-pointed star inside a circle
        tips = [(0.84 * math.cos(math.tau * k / 7 + math.pi / 2), 0.84 * math.sin(math.tau * k / 7 + math.pi / 2))
                for k in range(7)]
        _polyline(bm, [tips[(3 * k) % 7] for k in range(7)], 0.06, closed=True)
        _polyline(bm, circle_pts(0.92, 40), 0.07, closed=True)
    ob = _mesh_obj(name, bm, mat, parent=parent)
    ob.location.z = z
    return ob


# -------------------------------------------------------------- symbols ----
SYMBOL_DIR = "symbols"       # folder of <kind>.svg files next to this file
SCHOOLS = ("abjuration", "conjuration", "divination", "enchantment",
           "evocation", "illusion", "necromancy", "transmutation")


def _svg_matrix(text):
    """SVG transform attribute -> (a, b, c, d, e, f)."""
    import re
    m = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    for fn, args in re.findall(r"(\w+)\s*\(([^)]*)\)", text or ""):
        v = [float(x) for x in re.findall(r"[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?", args)]
        if fn == "matrix" and len(v) == 6:
            t = tuple(v)
        elif fn == "translate" and v:
            t = (1, 0, 0, 1, v[0], v[1] if len(v) > 1 else 0.0)
        elif fn == "scale" and v:
            t = (v[0], 0, 0, v[1] if len(v) > 1 else v[0], 0, 0)
        elif fn == "rotate" and v:
            c, s = math.cos(math.radians(v[0])), math.sin(math.radians(v[0]))
            cx, cy = (v[1], v[2]) if len(v) > 2 else (0.0, 0.0)
            t = (c, s, -s, c, cx - c * cx + s * cy, cy - s * cx - c * cy)
        else:
            continue
        m = _svg_mul(m, t)
    return m


def _svg_mul(m, t):
    a, b, c, d, e, f = m
    a2, b2, c2, d2, e2, f2 = t
    return (a * a2 + c * b2, b * a2 + d * b2, a * c2 + c * d2, b * c2 + d * d2,
            a * e2 + c * f2 + e, b * e2 + d * f2 + f)


def _svg_arc(p0, rx, ry, rot, large, sweep, p1):
    """Points along an SVG elliptical arc from p0 to p1 (p0 not included)."""
    (x0, y0), (x1, y1) = p0, p1
    rx, ry = abs(rx), abs(ry)
    if rx == 0 or ry == 0 or p0 == p1:
        return [p1]
    cr, sr = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    dx, dy = (x0 - x1) / 2, (y0 - y1) / 2
    xp, yp = cr * dx + sr * dy, -sr * dx + cr * dy
    lam = (xp / rx) ** 2 + (yp / ry) ** 2
    if lam > 1:
        rx, ry = rx * math.sqrt(lam), ry * math.sqrt(lam)
    num = rx * rx * ry * ry - rx * rx * yp * yp - ry * ry * xp * xp
    k = math.sqrt(max(0.0, num) / (rx * rx * yp * yp + ry * ry * xp * xp))
    if bool(large) == bool(sweep):
        k = -k
    cxp, cyp = k * rx * yp / ry, -k * ry * xp / rx
    cx, cy = cr * cxp - sr * cyp + (x0 + x1) / 2, sr * cxp + cr * cyp + (y0 + y1) / 2
    a0 = math.atan2((yp - cyp) / ry, (xp - cxp) / rx)
    da = math.atan2((-yp - cyp) / ry, (-xp - cxp) / rx) - a0
    if sweep and da < 0:
        da += math.tau
    elif not sweep and da > 0:
        da -= math.tau
    n = max(2, int(abs(da) / math.radians(8)) + 1)
    out = []
    for i in range(1, n + 1):
        a = a0 + da * i / n
        ex, ey = rx * math.cos(a), ry * math.sin(a)
        out.append((cr * ex - sr * ey + cx, sr * ex + cr * ey + cy))
    out[-1] = p1
    return out


def _svg_path(d):
    """Path data -> list of closed outlines, curves flattened to points."""
    import re
    toks = re.findall(r"[MmLlHhVvCcSsQqTtAaZz]|[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?", d)
    outs, cur, i, cmd = [], [], 0, ""
    x = y = sx = sy = 0.0
    last_c = last_q = None

    def num():
        nonlocal i
        i += 1
        return float(toks[i - 1])

    def bez(pts, steps):
        for s in range(1, steps + 1):
            t, ps = s / steps, pts
            while len(ps) > 1:
                ps = [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t) for a, b in zip(ps, ps[1:])]
            cur.append(ps[0])

    while i < len(toks):
        if toks[i].isalpha():
            cmd = toks[i]
            i += 1
            if cmd in "Zz":
                if len(cur) > 2:
                    outs.append(cur)
                cur, x, y = [], sx, sy
                continue
        rel, c = cmd.islower(), cmd.upper()
        ox, oy = (x, y) if rel else (0.0, 0.0)
        if c == "M":
            if len(cur) > 2:
                outs.append(cur)
            x, y = ox + num(), oy + num()
            sx, sy, cur = x, y, [(x, y)]
            cmd = "l" if rel else "L"
        elif c == "L":
            x, y = ox + num(), oy + num()
            cur.append((x, y))
        elif c == "H":
            x = ox + num()
            cur.append((x, y))
        elif c == "V":
            y = oy + num()
            cur.append((x, y))
        elif c in "CS":
            if c == "C":
                c1 = (ox + num(), oy + num())
            else:
                c1 = (2 * x - last_c[0], 2 * y - last_c[1]) if last_c else (x, y)
            c2 = (ox + num(), oy + num())
            end = (ox + num(), oy + num())
            bez([(x, y), c1, c2, end], 14)
            x, y = end
            last_c = c2
        elif c in "QT":
            if c == "Q":
                q = (ox + num(), oy + num())
            else:
                q = (2 * x - last_q[0], 2 * y - last_q[1]) if last_q else (x, y)
            end = (ox + num(), oy + num())
            bez([(x, y), q, end], 10)
            x, y = end
            last_q = q
        elif c == "A":
            rx, ry, rot, large, sweep = num(), num(), num(), num(), num()
            end = (ox + num(), oy + num())
            cur.extend(_svg_arc((x, y), rx, ry, rot, large, sweep, end))
            x, y = end
        else:
            i += 1
        if c not in "CS":
            last_c = None
        if c not in "QT":
            last_q = None
    if len(cur) > 2:
        outs.append(cur)
    return outs


def svg_outlines(path):
    """Filled shapes of an SVG file as closed (x, y) outlines, centred and
    scaled so the drawing just fits a 2 x 2 square (about 1 unit in radius),
    +Y up. Reads <path>, <polygon>, <rect>, <circle> and <ellipse> with group
    transforms. Strokes are ignored: convert strokes to paths before saving.
    """
    import xml.etree.ElementTree as ET
    outs = []

    def walk(el, m):
        tag = el.tag.rsplit("}", 1)[-1]
        if tag in ("defs", "clipPath", "mask", "symbol", "pattern", "metadata"):
            return
        m = _svg_mul(m, _svg_matrix(el.get("transform")))
        style = dict(p.split(":", 1) for p in (el.get("style") or "").split(";") if ":" in p)
        if (style.get("fill") or el.get("fill") or "").strip() == "none":
            shapes = []
        elif tag == "path":
            shapes = _svg_path(el.get("d", ""))
        elif tag == "polygon":
            v = [float(t) for t in (el.get("points") or "").replace(",", " ").split()]
            shapes = [list(zip(v[0::2], v[1::2]))]
        elif tag == "rect":
            x, y = float(el.get("x", 0)), float(el.get("y", 0))
            w, h = float(el.get("width", 0)), float(el.get("height", 0))
            shapes = [[(x, y), (x + w, y), (x + w, y + h), (x, y + h)]]
        elif tag in ("circle", "ellipse"):
            cx, cy = float(el.get("cx", 0)), float(el.get("cy", 0))
            rx = float(el.get("r", 0) or el.get("rx", 0))
            ry = float(el.get("r", 0) or el.get("ry", 0))
            shapes = [[(cx + rx * math.cos(math.tau * k / 48), cy + ry * math.sin(math.tau * k / 48))
                       for k in range(48)]]
        else:
            shapes = []
        a, b, c, d, e, f = m
        outs.extend([(a * px + c * py + e, b * px + d * py + f) for px, py in s] for s in shapes if len(s) > 2)
        for child in el:
            walk(child, m)

    walk(ET.parse(path).getroot(), (1.0, 0.0, 0.0, 1.0, 0.0, 0.0))
    if not outs:
        raise ValueError(f"{path}: no filled shapes found (strokes are ignored; convert them to paths)")
    xs = [p[0] for s in outs for p in s]
    ys = [p[1] for s in outs for p in s]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    k = 1.0 / (max(max(xs) - min(xs), max(ys) - min(ys)) / 2 or 1.0)
    return [[((px - cx) * k, (cy - py) * k) for px, py in s] for s in outs]


def symbol_file(kind):
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), SYMBOL_DIR, kind.lower() + ".svg")
    return path if os.path.exists(path) else None


def symbol(name, kind, mat, z=0.0, parent=None):
    """Flat symbol about 1 unit in radius, facing the camera, read from
    symbols/<kind>.svg next to this file. The bundled set has the eight
    schools of magic (SCHOOLS); any other SVG placed in that folder works the
    same way, so the user can swap a symbol or add their own by file name.
    A kind with no SVG falls back to emblem() (the damage types).
    Use a material made with effect(..., shape_flat) and scale the object.
    Holes in the drawing stay open.
    """
    path = symbol_file(kind)
    if not path:
        if EMBLEM_ALIASES.get(kind.lower(), kind.lower()) in EMBLEM_KINDS:
            return emblem(name, kind, mat, z, parent)
        folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), SYMBOL_DIR)
        have = sorted(f[:-4] for f in os.listdir(folder) if f.endswith(".svg")) if os.path.isdir(folder) else []
        raise ValueError(f"no symbol '{kind}': {SYMBOL_DIR}/ has {have or 'no SVG files'}; "
                         f"emblem kinds are {EMBLEM_KINDS}")
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "2D"
    cu.fill_mode = "BOTH"
    for pts in svg_outlines(path):
        sp = cu.splines.new("POLY")
        sp.points.add(len(pts) - 1)
        for p, (x, y) in zip(sp.points, pts):
            p.co = (x, y, 0.0, 1.0)
        sp.use_cyclic_u = True
    cu.materials.append(mat)
    ob = link(bpy.data.objects.new(name, cu))
    ob.visible_shadow = False
    ob.parent = parent
    ob.location.z = z
    return ob


# ------------------------------------------------------------- outlines ----
def circle_pts(radius=1.0, n=48):
    return [(radius * math.cos(math.tau * i / n), radius * math.sin(math.tau * i / n)) for i in range(n)]


def star_pts(points=12, r_outer=1.0, r_inner=0.5, rotate=math.pi / 2):
    out = []
    for i in range(points * 2):
        r = r_outer if i % 2 == 0 else r_inner
        a = math.tau * i / (points * 2) + rotate
        out.append((r * math.cos(a), r * math.sin(a)))
    return out


def scaled(pts, s, about=(0.0, 0.0)):
    ax, ay = about
    return [(ax + (x - ax) * s, ay + (y - ay) * s) for x, y in pts]


def scatter(n, rng=random):
    """n dicts of per-particle random values, for embers, motes and glyphs:
    ang (0..tau), u, v, w (0..1 each). Seed `random` first for repeatability."""
    return [dict(ang=rng.uniform(0, math.tau), u=rng.random(), v=rng.random(), w=rng.random())
            for _ in range(n)]
