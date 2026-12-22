#!/usr/bin/env python3
"""Draws the bundled school-of-magic symbols into assets/symbols/*.svg.

Not part of the animation pipeline: run it only to change the bundled set.
Needs shapely (pip install shapely). Each symbol is drawn in a -1..1 square,
+Y up, from strokes and filled shapes, merged into one outline and written
as a single filled path, which is the form fxkit.symbol() reads.

    python make_symbols.py [output folder]
"""
import math
import os
import sys

from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

W = 0.10                                    # the set's line weight


def stroke(pts, w=W, closed=False):
    pts = list(pts)
    if closed:
        pts = pts + pts[:2]
    return LineString(pts).buffer(w / 2, quad_segs=6)


def arc(cx, cy, r, a0, a1, n=40):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def disc(cx, cy, r):
    return Point(cx, cy).buffer(r, quad_segs=12)


def ring(cx, cy, r, w=W):
    return disc(cx, cy, r + w / 2).difference(disc(cx, cy, r - w / 2))


def spike(angle, r0, r1, half):
    a = math.radians(angle)
    c, s = math.cos(a), math.sin(a)
    return Polygon([(r0 * c + half * s, r0 * s - half * c), (r1 * c, r1 * s), (r0 * c - half * s, r0 * s + half * c)])


def star(cx, cy, points, r_out, r_in, rot=90):
    pts = []
    for i in range(points * 2):
        r = r_out if i % 2 == 0 else r_in
        a = math.radians(rot + 180 * i / points)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return Polygon(pts)


def almond(cx, cy, half, sag, n=24):
    top = [(cx - half + 2 * half * i / n, cy + sag * (1 - (2 * i / n - 1) ** 2)) for i in range(n + 1)]
    bot = [(x, 2 * cy - y) for x, y in reversed(top[1:-1])]
    return top + bot


def evocation():
    """Power thrown outward: a core, a ring, and eight spikes leaving it."""
    parts = [disc(0, 0, 0.15), ring(0, 0, 0.36)]
    parts += [spike(a, 0.52, 1.0, 0.115) for a in (0, 90, 180, 270)]
    parts += [spike(a, 0.52, 0.80, 0.09) for a in (45, 135, 225, 315)]
    return unary_union(parts)


def abjuration():
    """A barrier: a shield with a boss at its centre."""
    side = [(0.72, 0.84), (0.72, 0.18)] + [(0.72 * math.cos(math.radians(a)) ** 0.8,
                                            0.18 - 1.12 * math.sin(math.radians(a))) for a in range(8, 90, 8)]
    outline = side + [(0.0, -0.94)] + [(-x, y) for x, y in reversed(side)]
    return unary_union([stroke(outline, 0.11, closed=True), ring(0, 0.14, 0.24), disc(0, 0.14, 0.08)])


def conjuration():
    """A circle left open, and something drawn in through the gap."""
    parts = [stroke(arc(0, 0, 0.90, 122, 418), 0.11), star(0, -0.08, 4, 0.44, 0.12)]
    parts += [disc(0, y, r) for y, r in ((0.98, 0.075), (0.72, 0.06), (0.50, 0.045))]
    return unary_union(parts)


def divination():
    """An open eye with light rising from it."""
    parts = [stroke(almond(0, -0.14, 0.95, 0.46), closed=True), ring(0, -0.14, 0.25, 0.09), disc(0, -0.14, 0.09)]
    for a, r0 in ((90, 0.50), (58, 0.56), (122, 0.56)):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        parts.append(stroke([(r0 * c, r0 * s - 0.0), (0.86 * c, 0.86 * s)], 0.09))
    return unary_union(parts)


def illusion():
    """A mask: the face that is shown instead of the real one."""
    from shapely import affinity
    lobe = affinity.scale(disc(0, 0, 1.0), 0.54, 0.38)
    face = unary_union([affinity.translate(lobe, -0.42, 0), affinity.translate(lobe, 0.42, 0),
                        Polygon([(-0.60, 0.26), (-1.08, 0.30), (-0.86, -0.10)]),
                        Polygon([(0.60, 0.26), (1.08, 0.30), (0.86, -0.10)])])
    eyes = unary_union([Polygon(almond(-0.44, 0.02, 0.27, 0.15)), Polygon(almond(0.44, 0.02, 0.27, 0.15))])
    return face.difference(eyes)


def enchantment():
    """Two wills bound together: linked rings round a shared point."""
    return unary_union([ring(-0.40, 0, 0.55), ring(0.40, 0, 0.55), star(0, 0, 4, 0.20, 0.07)])


def transmutation():
    """One form inside another inside another: the alchemist's figure."""
    tri = [(0.86 * math.cos(math.radians(a)), 0.86 * math.sin(math.radians(a))) for a in (90, 210, 330)]
    square = [(-0.31, -0.36), (0.31, -0.36), (0.31, 0.26), (-0.31, 0.26)]
    return unary_union([ring(0, 0, 0.93, 0.09), stroke(tri, 0.09, closed=True),
                        stroke(square, 0.08, closed=True), ring(0, -0.05, 0.15, 0.07)])


def necromancy():
    """A skull."""
    head = unary_union([disc(0, 0.22, 0.64), box(-0.30, -0.74, 0.30, 0.0).buffer(0.08, quad_segs=6)])
    holes = [disc(-0.27, 0.12, 0.18), disc(0.27, 0.12, 0.18),
             Polygon([(0, -0.10), (-0.09, -0.30), (0.09, -0.30)])]
    holes += [box(x - 0.028, -0.9, x + 0.028, -0.52) for x in (-0.19, 0.0, 0.19)]
    return head.difference(unary_union(holes))


SYMBOLS = dict(evocation=evocation, abjuration=abjuration, conjuration=conjuration, divination=divination,
               illusion=illusion, enchantment=enchantment, transmutation=transmutation, necromancy=necromancy)


def to_svg(geom):
    geom = geom.simplify(0.003)
    polys = list(geom.geoms) if hasattr(geom, "geoms") else [geom]
    d = []
    for p in polys:
        for loop in [p.exterior, *p.interiors]:
            pts = [f"{100 + 100 * x:.1f} {100 - 100 * y:.1f}" for x, y in list(loop.coords)[:-1]]
            d.append("M" + " L".join(pts) + " Z")
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200">\n'
            f'<path fill="#000" fill-rule="evenodd" d="{" ".join(d)}"/>\n</svg>\n')


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "assets", "symbols")
    os.makedirs(out, exist_ok=True)
    for name, fn in SYMBOLS.items():
        with open(os.path.join(out, name + ".svg"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(to_svg(fn()))
        print("wrote", name + ".svg")
