# Measurement, framing and file naming

The goal: the user scales the file to the template and it lines up, with no
manual offset. That works when the frame is exactly the template's bounding
box and the origin is where the VTT expects it.

## Scale

- 1 Blender unit = 10 ft. A 5-ft grid square is 0.5 units.
- Default resolution: **100 px per 5-ft square** (200 px per unit), which
  matches Foundry's default grid size, so the file needs no scaling on a
  default scene.
- Never go below 600 px on the long side. A 15-ft cone at 100 px per square is
  only 300 px and looks soft when zoomed in, so small templates use 200 px per
  square (state it in the reply so the user can set the scale).
- Cap the long side at 2000 px. Above that, drop to 64 or 50 px per square and
  say so. File size and VTT performance matter more than sharpness at high zoom.
- 30 fps. One-shots usually 3-6 s; loops 3-5 s.

## Template shapes

| Shape | Frame (bounding box) | Origin in frame | `init_scene` |
|---|---|---|---|
| Circle / sphere / cylinder, radius R ft | 2R x 2R ft, square | centre | `width_units=2R/10`, `center=(0,0)` |
| Square / cube, side S ft | S x S ft | centre | `width_units=S/10` |
| Cone, length L ft | L x L ft | middle of the left edge, pointing right (+X) | `width_units=L/10`, `center=(L/20, 0)` |
| Line, length L ft, width W ft | L x W ft | middle of the left edge, pointing right | `px=(L*20, W*20)`, `width_units=L/10`, `center=(L/20, 0)` |
| Ray / projectile between two points | L x H ft strip | left edge = caster, right edge = target | as line |

Notes:

- **Cone.** A 5e cone is as wide at its far end as it is long, so its bounding
  box is L x L. Build the effect with its apex at the world origin and keep
  everything inside the triangle from the apex to the far corners
  (|y| <= x/2), fading before the boundary.
- **Ends of a line or cone.** The origin is on the frame edge, so anything
  centred there (a charge glow, a muzzle flash) is cut in half and fails the
  border check. Inset such effects by their own radius and let the beam or
  cone itself start at the edge. The same goes for a flare at the far end.
- **Line.** A 5-ft-wide line is only one square tall, which is too thin to
  hold glow. Either keep the effect within the strip, or render a taller frame
  (say 3 squares) with the line centred and state the padding in the reply so
  the user can set the scale. Do not pad silently.
- **Circle.** Put the visible edge of the effect on the template edge. A
  measured sigil (`fx.make_shape_range_rings`) helps players read the area
  before the blast.
- **No padding by default.** If an effect truly needs to spill past the
  template (a wide shockwave glow, say), keep the template centred, make the
  frame a round multiple of the template (1.5x), and state the factor.

## Token and item effects

- Square frame, 512 x 512 by default (768 when there is fine line work).
- **Token overlay** (sits on a token while a spell lasts): the token is the
  middle third of the frame, so the file is scaled to 3x the token. Keep that
  middle third empty or nearly so, so the token art stays readable, and use
  the rest of the frame freely for a rich, layered effect around the rim. State the 3x convention in the reply.
- **Item or icon showcase** (a spell book, a potion, a shield): the subject is
  centred and fills about one third to one half of the frame so the aura has
  room.
- Auras may fade softly toward the frame edge but should reach zero before it.

## Module-specific expectations

Animation modules differ in how they anchor and scale files (for example
Sequencer, Automated Animations and the JB2A naming scheme in Foundry). The
conventions above are a sensible default, not a guarantee. If the user names a
module, check its documentation for anchor, padding and naming rules and
follow those instead, and say which you followed.

## File names

Lowercase, underscores, the measurement in the name:

- `fireball_20ft_radius.webm`
- `burning_hands_15ft_cone.webm`
- `lightning_bolt_100ft_line.webm`
- `shield_of_faith_token_loop.webm`, `..._intro.webm`, `..._outro.webm`

## What to state in the reply (templates)

- Size in feet and in grid squares.
- Pixels per square.
- Where the origin is.
- Any padding factor.
- That it is one instance, if the spell creates several areas.
