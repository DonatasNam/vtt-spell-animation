---
name: vtt-spell-animation
description: Create original animated spell, item and area-template effects as transparent WebM files for virtual tabletops (Foundry VTT, Roll20, Owlbear Rodeo, Fantasy Grounds and similar), built procedurally in headless Blender and encoded with ffmpeg. Use this skill whenever the user wants an animated effect for a tabletop RPG - a D&D or Pathfinder spell animation, a measured template animation (circle, cone, line, square/cube) sized in feet or grid squares, a token aura or buff effect, an animated item or spell icon, a looping persistent effect with intro and outro, or "a webm like JB2A" - and whenever they ask for a transparent WebM animation made with Blender, even if they do not mention a VTT. Also use it to revise, resize, recolour, re-time or loop an animation made this way, and when the user wants to choose or change an animation's colour palette. Do not use it for static images, battle maps, or video editing of existing footage.
---

# VTT spell animations

Build an original animated effect in Blender from a Python script, render it
with a transparent background, encode it as a VP9 WebM with alpha, and prove
it is correct before handing it over.

The work is done by two bundled files, so most of your effort should go into
design and review rather than plumbing:

- `scripts/fxkit.py` - Blender helper module: scene setup, a library of effect
  shaders (glow, hollow halo, sparkle, rays, shockwave, beam, fire, cracks, scorch,
  smoke, measured range rings, swirls, trails, outlines), school-of-magic
  symbols and damage-type emblems,
  mesh builders, the colour palette, and animation helpers. Read its
  docstrings before writing a build script; each shape says how it is animated.
- `scripts/vtt_tool.py` - the pipeline: `init`, `build`, `render`, `sheet`,
  `palette`, `encode`, `check`, `done`. It finds Blender, needs ffmpeg on PATH, and uses only the
  Python standard library.

Five complete, tested build scripts are in `assets/`. Read the one closest to
the request and adapt it rather than starting from a blank file:

- `assets/example_area_burst.py` - one-shot, measured circle template, top-down
  (sigil, flash, shockwave, fire, scorch, cracks, embers).
- `assets/example_line_beam.py` - one-shot, measured line template: a beam
  of light from the caster at the left edge (charge and aiming line, beam,
  collapse, sparkles left on the path).
- `assets/example_cone.py` - one-shot, measured cone template: a spray of
  fire that leaves scorch. Read "Lines, cones and bolts" before adapting
  either of these; both change material with one setting.
- `assets/example_token_aura.py` - seamless loop that sits on a token: hollow
  halo, two plated rings with travelling lights, marks and sparkles, all
  around the rim with the centre left clear.
- `assets/example_item_loop.py` - seamless loop showcasing a modelled item or
  spell icon (aura, rays, swirls, expanding outlines, orbiting glyphs). Busy on
  purpose; not a pattern for token overlays.

## Workflow

### 1. Pin down the brief

You need three things. Take them from the request when they are there; ask
only for what is missing and matters.

- **What** - the spell or effect, and its look (element, colours, mood). If
  the user names colours, those are the palette. If they do not, propose one
  yourself; they get to change it in step 6, so do not ask up front.
- **Shape and size** - a measured template (circle radius, cone length, line
  length and width, square side, in feet) or a token/item effect.
- **Behaviour** - one-shot (instantaneous spells) or persistent (needs a
  seamless loop, usually with a separate intro and outro).

If the user names a game spell, look up or recall its area and duration and
state what you assumed. Read `references/measurement.md` for how each template
shape maps to the frame, resolution and file name. Getting this right is the
difference between a file that drops onto a template and one the user has to
nudge by hand.

Design something original. Take the *idea* of the spell, not the artwork of an
existing game, asset pack or card.

### 2. Plan the beats

Write a short timeline before any code: which frames are anticipation, impact
and aftermath, and what is on screen in each. Good effects have contrast in
timing - a slow build, an impact that lands in one or two frames, a fast decay,
then a quieter tail. Smooth easing on everything reads as mush. For a loop,
choose the loop length first and give every motion a period that divides it.

### 3. Design so it reads clearly

Procedural effects drift toward soft, translucent glows, and several of those
stacked over a map average out to a blurry, muddy patch. People reviewing
these animations notice that first. Build contrast in deliberately:

- **Lead with something crisp.** Every effect needs a focal layer with hard
  edges and near-full opacity: line work (`g.line`), shards, plates, an
  emblem, a defined silhouette. Glow is the accent around it, not the subject.
- **Put dark behind bright.** A soft black backing (`shape_glow` or
  `make_shape_halo(rim=False)` with a black colour at 0.3-0.5 alpha) under
  bright line work keeps it legible on both light and dark maps.
- **Few layers, each with a job.** Two or three confident layers beat six
  washes at 30% alpha. If a layer cannot be seen when you hide the others,
  cut it or make it stronger.
- **Saturated colour, clear values.** Pick one main hue and one accent. Keep a
  real spread from dark to light; pale-on-pale is where "muddy" comes from.
- **Say what kind of magic it is.** A magic circle carries two things a
  player can read at a glance: the spell's school and its damage type.
  `fx.symbol(name, kind, mat)` draws either. The school goes large in the
  centre of the circle during the anticipation beat: abjuration, conjuration,
  divination, enchantment, evocation, illusion, necromancy or transmutation.
  The damage type goes small, repeated round the rim or between the rings:
  fire, cold, lightning, radiant, necrotic, acid, thunder, arcane, psychic or
  ward (with aliases such as "ice", "holy", "poison"). Look up the school of
  a named spell rather than guessing; a spell with no damage type just has
  its school. See "Symbols" below for where they come from and how the user
  swaps in their own.
- **Token effects never cover the token.** They sit on a token for minutes,
  so the token art must stay readable: keep the middle of the frame empty and
  build outward from the rim (`make_shape_halo`, `make_shape_segments`). That
  is the only restriction. Around the rim the effect should be as rich and
  layered as a one-shot: plated rings, travelling lights, marks, sparkles,
  glow. What reads as clutter is a dome, mesh or pattern drawn across the
  token itself, not the amount of detail around it. Avoid hard flashes in a
  loop, since they repeat every few seconds.

### 4. Write the build script

Make the working folder for this animation with `python TOOL init <folder>`.
It copies in `fxkit.py` and a `symbols/` folder (the build script imports the
kit from its own folder, so the folder stays self-contained and the user can
re-run it later), and prints which symbols are available and which of them
are the user's own. Then write `build_<name>.py` there.

The shape of every build script:

```python
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # Blender does not add it
import fxkit as fx
fx.init_scene(px=(800, 800), frames=120, width_units=4.0)   # 40 ft across
P = fx.palette(main="#ff5919", accent="#ffcb7c",            # colours, by role
               hot="#fff9da", deep="#a01900")
M_RING = fx.effect("Ring", fx.make_shape_range_rings(2.0), 1.3)   # materials
ring = fx.quad("Ring", M_RING, z=0.1)                       # objects
for f in fx.each_frame():                                   # animation
    fx.key(ring, color=fx.rgba(P.main, fx.ramp(f, 2, 12)))
fx.finish(__file__, "name.blend")
```

Things that are easy to get wrong:

- **One camera convention.** The camera always looks straight down. Build in
  the XY plane; `z` is only draw order (higher is on top). A token item is
  modelled lying flat, facing up.
- **Every colour comes from the palette.** Declare the roles once with
  `fx.palette(...)` and write `fx.rgba(P.main, alpha)`, `fx.mix(P.accent,
  P.main, t)` and so on; never type an RGB tuple into a `color=` or a shape.
  That is what lets the user restyle the effect in step 6 without anyone
  editing code. Use the role names `main`, `accent`, `hot` and `deep` where
  they fit (the palette page has presets for exactly those) and add roles of
  your own when the effect has more distinct colours, such as `metal` for a
  modelled item. Shapes with built-in colours take them as arguments:
  `fx.make_shape_fire(fx.heat_stops(P.deep, P.main, P.accent, P.hot))`,
  `fx.make_shape_cracks(cool=P.deep, warm=P.main, hot=P.accent)`. The black
  backing, scorch and smoke are contrast, not palette, and stay as they are.
  The values in the script are only the first proposal: the first build
  writes them to `palette.json`, and from then on that file wins.
- **Colour, not brightness.** Keep `effect(..., strength)` between about 1.0
  and 1.5 and choose the colour you actually want. Higher strengths clip
  every hue toward yellow-white, which is the most common reason a first
  render looks washed out.
- **Animate through `fx.key` only**, once per frame, on `location`,
  `rotation_euler`, `scale` and `color`. Object colour carries each effect's
  colour and opacity; some shapes use its channels as parameters instead
  (documented per shape). This avoids f-curve and driver APIs, which differ
  between Blender versions.
- **Hide with scale, not zero.** Use `fx.TINY` instead of 0 for scale.
- **Stay inside the frame.** For a measured template nothing should reach the
  frame edge: size quads to the template radius, and limit how far particles
  travel. The built-in fire, scorch and crack shapes already fade before the
  edge of their quad.
- **One-shots start and end empty.** The first and last frames must be fully
  transparent, so fade everything out before the end.
- **Write new shapes when needed.** A shape is a small function that builds
  math nodes with the `G` helper and returns an alpha socket. Lightning, ice,
  poison clouds, vines and so on are new shapes in your build script, in the
  same style as the ones in the kit.

### 5. Build, test-render, look

Run from the working folder (`TOOL` is the path to `scripts/vtt_tool.py`):

```
python TOOL build  build_name.py
python TOOL render name.blend --frames 1,15,23,30,45,70,100,120
python TOOL sheet  frames test_sheet.png --pick 1,15,23,30,45,70,100,120
```

Pick test frames that cover every beat, including the impact frame and the
last frame. Then **open the sheet and look at it**. The sheet composites the
frames over a mid-tone ground colour on purpose: a black background hides dark
smoke and scorch and makes weak glows look better than they are.

Judge it as the user would. Is the subject recognisable as this spell? Do the
colours match the element? Does it look crisp, or is it a soft blur with no
hard edge anywhere? Is anything washed out, muddy, too thin to see at this
size, cut off by the frame, or too regular and geometric? For a token loop,
is the middle third clear, and is there enough going on around it to be worth
looking at? Make a second sheet on a light
background (`--bg d8d2c0`) as well: an effect that only works on one of the
two needs a backing or stronger colour. Fix what is wrong
and re-render the test frames. Expect two or three rounds; the first render is
rarely the one to ship.

### 6. Let the user choose the colours

Colour is the thing people most often want different, and they cannot judge
it from a description. Once the test sheet looks right to you, and before
the full render, show them the effect and let them pick:

```
python TOOL palette name.blend
```

This scans the animation for the frame with the most coloured effect on
screen, renders that frame at full size, and writes `palette.html` next to
the `.blend`. It prints the frame number, the frame's PNG and the page's
path. Look at the frame yourself first. If the fullest frame is not a fair
picture of the effect (a loop where every frame is alike, or a spell whose
signature moment is a different beat), pass `--frame N`.

Then show the user that page: open it for them if you have a way to display
a local HTML file, otherwise give them the path to open in a browser. Say
in one or two lines what the current palette is, and ask them to adjust it
or tell you it is fine. On the page they see the frame over a choice of map
colours, a colour picker per role, presets by magic type and a hue shift;
the picture recolours as they go, as an estimate. It gives them one line to
copy back to you, of the form
`Use this palette for name: {"main":"#38b6ff", ...}`.

When they send a palette (or describe one in words: "make it green",
"colder", "the sparks should be white"):

1. Write the colours into `palette.json`. Keep every role that is already
   there; change only the values.
2. `python TOOL build build_name.py`, then
   `python TOOL palette name.blend --frame N` with the same frame number, so
   they compare like with like.
3. Look at the real frame. The page's estimate cannot show clipping or how
   layers blend, so check that the new colours still read: a real spread
   from dark to light, the line work still clear on both a dark and a light
   ground, nothing washed out. Fix what the palette broke (usually `hot` too
   close to `main`, or a `deep` that vanishes on a dark map) and tell them
   what you changed and why.
4. Show the refreshed page and ask again. Carry on to the full render when
   they say the colours are right.

Skip the question only when nobody is there to answer (a batch or
unattended run) or the user has said to go ahead without asking. In that
case still run `palette`, so the page ships with the files, and say in the
hand-over that the colours can be changed there.

An intro, loop and outro built in one folder share `palette.json`, so one
choice colours all three; rebuild each of them after it changes.

### 7. Full render, encode, check

```
python TOOL render name.blend
python TOOL sheet  frames final_sheet.png
python TOOL encode frames <output>.webm
python TOOL check  frames <output>.webm --kind oneshot
```

`--kind` is `oneshot` (empty at both ends), `loop` (seamless), `intro` (empty
start, full end) or `outro` (the reverse). For an intro or outro add
`--match <loop frames folder>` to confirm it joins the loop without a jump.

Look at the final sheet too, since it shows frames you did not test. `check`
verifies the things you cannot see in a sheet: the WebM really carries alpha,
the decoded alpha matches the render, the frame count and size are right, the
file is under 5 MB, a one-shot starts and ends transparent, a loop's seam is
no bigger than any other frame step, and nothing opaque touches the frame
border. Every line should say PASS. `encode` defaults to `--crf 24`, which
keeps fine lines sharp; if the size check fails, raise it (up to about 36)
before reducing resolution. If the border
check fails on a token effect where a soft aura is meant to fill the frame,
say so rather than silencing it.

Blender overwrites frames in place, so there is no need to delete the frames
folder between renders.

### 8. Hand over

Deliver what was asked for. If you think an extra file would help (a looping
version of a lingering effect, say), build the request first and offer the
extra in your reply; build it too only when the request clearly implies
something remains on the map.

Deliver, in the working folder: the `.webm` file(s), the `.blend`, the build
script, `fxkit.py`, `symbols/`, `palette.json` and `palette.html`. Leave the PNG frames in place unless asked to remove
them.

In your reply give:

- the file, its length, frame rate and pixel size;
- for templates, the size in feet, in grid squares, and pixels per square, and
  where the origin is (see `references/measurement.md`);
- a short description of what happens, beat by beat;
- the palette, role by role, and that `palette.html` is where to try others;
- what you verified (the `check` results) and what you did not - normally that
  it has not been played inside the user's VTT;
- anything you would flag for a second pass.

### 9. When the user says it is done

The hand-over is not the end: the user usually asks for changes first. When
they say the animation is done (or finished, good, approved, "ship it"), run

```
python TOOL done <working folder>
```

It copies every `.webm` in the working folder into the finished folder,
which is `finished` beside the working folder (for a working folder
`animations/ice-storm`, that is `animations/finished/`), and prints each
file it wrote. Tell the user the paths. The working folder stays as it is,
so the animation can still be revised; if it is changed and accepted again,
run `done` again and the newer file replaces the earlier copy.

Do this only on the user's word, never on your own judgement that the work
is good, and never before `check` passes on the files being copied. An
intro, loop and outro go together. If the working folder holds a `.webm`
that is not part of what was accepted (an abandoned variant), delete or
move it first, or ask.

## Persistent effects: intro, loop, outro

A spell that lasts needs a loop that can play for minutes without a visible
jump, plus optional clips to bring it in and out.

- Build the **loop** first. Every periodic value uses a period that divides
  the loop length (`fx.loop_wave`), rotations turn by a whole symmetry of the
  thing being rotated per loop, and particles wrap with modular phase. No
  fades at either end. `check --kind loop` measures the seam.
- The **intro** ends on the loop's first frame and the **outro** starts from
  it. The simplest way is to share the idle animation code and multiply in an
  appear or vanish envelope. Intro starts transparent; outro ends transparent.
- Use separate build scripts or one script with a mode switch, and separate
  frames folders (`frames_dir=` in `init_scene`).

## Lines, cones and bolts

Lightning bolt, a ray, a breath weapon, burning hands, a magic missile: all
of these leave the caster and travel one way. They share one shape,
`fx.make_shape_beam`, which draws a line, a cone or a travelling bolt in any
of seven materials, and two examples: `example_line_beam.py` and
`example_cone.py`. Start from the one with the right geometry and set its
`KIND`.

### The material is not the colour

`kind` changes what the inside and the edge are made of. Pick it from the
damage type, then pick colours; never get a new material by recolouring
another one. Frost made from blue fire still reads as fire.

| kind | inside | edge | leave behind |
|---|---|---|---|
| `light` | straight fast streaks | smooth | sparkles, a glow on the path |
| `fire` | billowing | tongues licking off | embers, scorch |
| `lightning` | thin jagged strands that jump every frame, in a glow | forks | short arcs crackling on the path |
| `cold` | facets like broken ice | barbed | frost on the ground |
| `acid` | blobs and bubbles | drips, holes | a pooling stain |
| `shadow` | smoke; dark core, pale rim | wisps | fading wisps |
| `force` | a clear pane, chevrons travelling | ruled border | nothing, or runes |

`shadow` is inverted: pass a dark `core` and a pale `edge`. In black it also
makes good soot (the cone example's scorch). The right column is what the
aftermath should be built from; it is not part of the shape.

### Three geometries

- **Line** (default): `color=(head, width, time, opacity)`. Give it
  `flare=0.3` so it is a little wider at the caster; without that a still
  frame does not show which way it is going.
- **Cone** (`cone=True`, `aspect=1`): `color=(head, tail, time, opacity)`.
  It always fills the template's angle, so the second channel is where its
  near end is instead of a width.
- **Bolt** (`bolt=0.28`): a line whose near end follows the head, so a
  comet-shaped piece travels the length. Animate `head` from 0 to the far
  end over the flight time.

Stack the same outline several times, lowest first: a black backing
(`soft=True`), a halo in the main colour (`soft=True`), the body with its
`kind`, and for a line a thin ruled aiming line (`ragged=0.0,
taper=(1, 1)`) with a narrow backing of its own so it shows on a light map.

### Frame

A line is padded to three squares tall with the line in the middle row; a
cone's frame is its bounding square (`references/measurement.md`). Either
way the caster is on the left edge, so whatever is centred on the caster or
on the far end gets cut off. Inset those effects from the edge and cap their
scale to the room they have: two of the three check failures while building
the line example were exactly this.

### Beats for a beam

A beam is on screen for well under a second. What sells it is the time
either side.

1. *Charge, about a second.* A thin aiming line runs out to full length in
   a third of that time, then holds. Light gathers at the caster: a growing
   glow, a spinning sparkle, motes falling inward. Make everything speed up
   toward the shot (drive it with the square of a 0..1 ramp), or the charge
   is dead time. The school symbol goes here, at the caster, as large as the
   room allows; a line has no centre to put it in.
2. *Fire, two frames.* `fx.beam_envelope(age, line_width)` returns `(head,
   width, opacity)` for the whole shot. `head` covers the length in two
   frames: a beam that visibly crawls reads as a projectile. `width`
   overshoots to about twice the template width for four frames.
3. *The impact frame.* The frame after firing must be the busiest in the
   file: a white flash over the whole beam for one or two frames, a coloured
   fringe wider than the body, a ring kicked out at the caster. Take the
   aiming line away on the firing frame or it shows through the beam.
4. *Hold, half a second or less,* at the true template width.
5. *Collapse to a thread.* Thinning reads as energy spent; fading a
   full-width beam reads as a video dissolve. Lay a white-hot thread over the
   last of it and cut that in three frames, so it snaps out instead of dimming.
6. *Aftermath, a second.* Particles are born on the beam's two edges as it
   thins and drift outward; scattering them evenly round the path makes them
   look like a separate layer switched on afterwards. Under them, a faint
   glow or stain along the path. Last frame empty.

### Beats for a cone

A cone is a spray, and the beam's rules mostly do not apply. It takes four
or five frames to reach its length (`fx.out_pow`), it has no width to
overshoot, and it ends by leaving: raise `tail` so the near end lets go of
the caster and the cone dies away at the far end, with opacity following
late. A short wind-up of six to eight frames is enough. Throw particles
outward inside the template's angle (`math.atan(0.5)` either side of the
centre line) and leave the material's mark on the ground as a fan.

### What goes wrong

- *A white bar.* The core must fill only the middle of the body; keep
  emission strength near 1.1 and pass a darker `rim` so there is an outline
  on a light map. Cones are scaled back automatically for the same reason.
- *A capsule.* Round ends on a wide beam. The default tapers are pointed.
- *Visible on frame 1.* A glow keyed with a resting opacity is there on the
  first frame, which must be empty: multiply charge layers by a fade-in.
- *Judged from stills.* Timing cannot be seen on a sheet. Say in the
  hand-over that the pacing is unverified until the user has played it.

`assets/beam_lab.py` renders all seven materials side by side in one frame,
as lines, cones or bolts (`LAB=cones python TOOL build beam_lab.py`, then
render and make a sheet). Run it before trusting a new or changed material:
that is how every row in the table above was checked, and how the first
lightning (a straight wire) and the first cones (white wedges) were caught.

## Symbols

`fx.symbol(name, kind, mat)` reads `symbols/<kind>.svg` in the working
folder and returns a flat object about 1 unit in radius, used like any other
shape: give it a `shape_flat` material, scale it, key its colour. Holes in
the drawing stay open. A kind with no SVG file falls back to the damage-type
emblems drawn in code.

`init` fills `symbols/` from two places, the second over the first:

1. `assets/symbols/` in this skill: an original set for the eight schools.
2. The user's own folder, `~/vtt-symbols/` (or the `VTT_SYMBOLS` environment
   variable). A file there named after a school or damage type replaces the
   bundled symbol in every animation from then on; a file with any other name
   adds a symbol, for example `fey.svg` for `fx.symbol("Fey", "fey", mat)`.

When the user asks for a different symbol, or gives you one to use, put the
SVG in their folder (create it if needed) and in the current working
folder's `symbols/`, and tell them where it went. Do not edit the bundled
set for one user's taste. When they ask for a symbol that does not exist,
draw it as an SVG of filled shapes and add it the same way; draw your own
design from the idea, not a copy of a published game's symbol artwork.

What the reader accepts: filled `<path>`, `<polygon>`, `<rect>`, `<circle>`
and `<ellipse>`, with group transforms. It ignores strokes, text, colours
and gradients, so a drawing made of outlines must have its strokes converted
to paths first (Inkscape: Path > Stroke to Path). The drawing is centred and
scaled to fit automatically, so its size and position on the page do not
matter. Render a test frame after adding one: a symbol that comes out as a
solid blob had its holes drawn as white shapes rather than cut out.

`scripts/make_symbols.py` is the source of the bundled set. It is not part
of the pipeline and needs `shapely`; run it only to change that set.

## Recolouring an animation made earlier

Open its working folder. If the build script already uses `fx.palette`,
this is step 6 on its own: run `palette`, let the user choose, then the full
render, encode and check again. If it is an older script with RGB tuples
typed into it, first copy the current `scripts/fxkit.py` over the folder's
copy, move the colours into `fx.palette(...)` roles, build, and confirm a
test frame still looks as it did before changing anything.

## When something goes wrong

- **Build fails** - `build` prints Blender's traceback. Node socket names are
  the usual cause on a new Blender version; index sockets (`outputs[0]`) if a
  name has changed.
- **Everything is white or pale** - emission strength too high, or a colour
  with large values in all three channels. Lower the strength, deepen the hue.
- **A colour change in the script does nothing** - `palette.json` overrides
  the values passed to `fx.palette`. Edit the file, or delete it to return to
  the script's values.
- **`fx.symbol` says there is no such symbol** - the working folder has no
  `symbols/` (made before `init` existed: run `init` on it) or the name is
  not a file there. The error lists what is available.
- **`palette` says there is no palette.json** - the build script does not
  call `fx.palette`, or the folder has an old `fxkit.py`.
- **An effect is missing** - check its `z` (something may be drawn over it),
  its colour alpha, and that its scale is not still `TINY`.
- **Hard square edges** - a quad shape that does not fall to zero before
  radius 1. Multiply by a radial falloff.
- **Looks blurry or muddy** - too many soft translucent layers and no crisp
  one. Add hard-edged line work or shapes, a dark backing, and cut washes.
- **Loop check fails** - some value does not complete a whole cycle. Compare
  frame 1 with the frame after the last and find what differs.
- **Blender or ffmpeg not found** - tell the user what to install; `vtt_tool`
  prints which one is missing. Set the `BLENDER` environment variable for a
  non-standard install.
