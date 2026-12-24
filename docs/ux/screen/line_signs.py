# SPDX-License-Identifier: GPL-3.0-or-later
"""The calm signs of the keyboard's screen: one thin line of even weight, no faces, nothing filled. Our own drawings, in a 24 x 24 box round 0,0.
Used by make_menu_art.py (the page menu) and make_pages.py (the built-in pages)."""
import math

from make_options import QBrush, QColor, QPainterPath, QPen, QPointF, QRectF, Qt, circle, rounded

WEIGHT = 1.55


def path(*parts):
    """Each part: a list of points (a line), or a ready path."""
    q = QPainterPath()
    for a in parts:
        if isinstance(a, QPainterPath):
            q.addPath(a)
            continue
        q.moveTo(*a[0])
        for b in a[1:]:
            q.lineTo(*b) if len(b) == 2 else q.cubicTo(*b)
    return q


def arc(cx, cy, r, start, sweep):
    q, box = QPainterPath(), QRectF(cx - r, cy - r, 2 * r, 2 * r)
    q.arcMoveTo(box, start)
    q.arcTo(box, start, sweep)
    return q


def cloud(x=0.0, y=0.0, k=1.0):
    p = lambda a, b: (x + a * k, y + b * k)
    return path([p(-6, 7.6), p(6.2, 7.6), (*p(8.6, 7.6), *p(10.4, 5.8), *p(10.4, 3.5)), (*p(10.4, 1.2), *p(8.6, -.6), *p(6.2, -.6)),
                 (*p(5.8, -4), *p(3.2, -6.4), *p(-.2, -6.4)), (*p(-3.6, -6.4), *p(-6, -4), *p(-6.2, -.9)), (*p(-8.7, -.9), *p(-10.4, 1), *p(-10.4, 3.3)), (*p(-10.4, 5.7), *p(-8.5, 7.6), *p(-6, 7.6))])


def rays(cx, cy, r0, r1, angles):
    return path(*[[(cx + r0 * math.cos(math.radians(a)), cy + r0 * math.sin(math.radians(a))), (cx + r1 * math.cos(math.radians(a)), cy + r1 * math.sin(math.radians(a)))] for a in angles])


def outline(kind):
    """-> (lines, small solid parts)."""
    none = QPainterPath()
    if kind == "home":
        return path([(-9.4, -.4), (0, -8.8), (9.4, -.4)], [(-6.8, -2.6), (-6.8, 8.4), (6.8, 8.4), (6.8, -2.6)], [(-2.3, 8.2), (-2.3, 2.6), (2.3, 2.6), (2.3, 8.2)]), none
    if kind == "picture":
        return path(rounded(-9.6, -7.8, 19.2, 15.6, 2.6), circle(-4.2, -2.6, 1.7), [(-9.2, 5), (-3.6, .8), (-.2, 3.4), (4.4, -1.4), (9.2, 3.2)]), none
    if kind == "system":
        pins = [[(s * k, o * a), (s * k, o * b)] for s in (-1, 1) for k in (2.6,) for o in (-1, 1) for a, b in ((6.6, 9.6),)]
        return path(rounded(-6.6, -6.6, 13.2, 13.2, 2), rounded(-2.8, -2.8, 5.6, 5.6, .8), *pins, *[[(b, a), (d, c)] for (a, b), (c, d) in pins]), none
    if kind == "weather":
        return path(cloud(-1.2, 2.2, .86), arc(4.6, -4.2, 3.9, -38, 172), rays(4.6, -4.2, 6, 7.9, (-128, -83, -38, 7))), none
    if kind == "bell":
        return path([(-8.4, 5.4), (8.4, 5.4), (6.6, 3.4, 6.2, 1.6, 6.2, -2), (6.2, -5.8, 3.6, -8.4, 0, -8.4), (-3.6, -8.4, -6.2, -5.8, -6.2, -2), (-6.2, 1.6, -6.6, 3.4, -8.4, 5.4)], arc(0, 7, 2.2, 200, 140)), none
    if kind == "note":
        return path([(-3.2, 6), (-3.2, -6.6), (7.4, -8.6), (7.4, 4)], [(-3.2, -2.8), (7.4, -4.8)], circle(-5.6, 6, 2.4), circle(5, 4, 2.4)), none
    if kind == "timer":
        return path(circle(0, 1.4, 7.8), [(-2.4, -9.6), (2.4, -9.6)], [(0, -9.4), (0, -6.6)], [(0, 1.4), (3, -2)]), none
    if kind == "pet":                                               # a paw would be a cartoon again: a cat's head in one line
        return path([(-8, -8.2), (-7.9, 1), (-7.6, 5.6, -4, 8, 0, 8), (4, 8, 7.6, 5.6, 7.9, 1), (8, -8.2), (3.4, -4.6), (-3.4, -4.6), (-8, -8.2)]), path(circle(-3.1, .9, .95), circle(3.1, .9, .95))
    if kind == "spectrum":
        return path(*[[(-9 + 4.5 * i, -h), (-9 + 4.5 * i, h)] for i, h in enumerate((2.6, 6.2, 9, 4.4, 7))]), none
    if kind == "calendar":
        return path(rounded(-8.4, -7, 16.8, 15.4, 2.6), [(-8.4, -2.2), (8.4, -2.2)], [(-4, -9), (-4, -5.4)], [(4, -9), (4, -5.4)]), none
    if kind == "layers":
        return path([(0, -8.6), (9, -3.8), (0, 1), (-9, -3.8), (0, -8.6)], [(-9, .8), (0, 5.6), (9, .8)], [(-9, 5), (0, 9.8), (9, 5)]), none
    if kind == "link":                                              # two halves of a chain, at 45 degrees
        t = lambda a, b: ((a - b) * .7071, (a + b) * .7071)
        half = lambda s: [t(s * 1.6, -3.6), t(s * 5.6, -3.6), (*t(s * 7.6, -3.6), *t(s * 9.2, -2), *t(s * 9.2, 0)), (*t(s * 9.2, 2), *t(s * 7.6, 3.6), *t(s * 5.6, 3.6)), t(s * 1.6, 3.6)]
        return path(half(1), half(-1), [t(-4, 0), t(4, 0)]), none
    raise KeyError(kind)


def line_sign(p, kind, c, weight=WEIGHT):
    lines, solid = outline(kind)
    p.strokePath(lines, QPen(QBrush(QColor(c)), weight, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.fillPath(solid, QBrush(QColor(c)))
