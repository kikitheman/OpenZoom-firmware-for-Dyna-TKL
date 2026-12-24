# SPDX-License-Identifier: GPL-3.0-or-later
"""The letters, signs and glass of the page menu (menu.h) as pictures in the firmware: writes ../../../firmware/screen/app/menu_art.h.

    python make_menu_art.py

Letters: Barlow (SIL Open Font License, licenses/). The signs are our own. Every picture is stored column by column from the left, each column from the top,
because the panel is refreshed that way. Two forms: 4 bits a pixel (ink; the upper pixel in the low half), or 8 bits: high half = ink or white light, low half =
the shadow outside, and inside a tile the light on its rim."""
import functools
import math
import os
import sys

from make_options import (Image, QBrush, QColor, QFontMetricsF, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPointF, QRectF, Qt, circle, font, poly,
                          rounded, width, words)

from line_signs import line_sign

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "..", "..", "firmware", "screen", "app", "menu_art.h")
SS = 8
# id: name on the screen, sign, colours of the tile (top, bottom). 0 home, 1 picture, 2 to 11 the built-in pages in the firmware's order, then the theme's pages 2 to 8
ITEMS = [("Home", "home", "#7f93b8", "#54678c"), ("Picture", "picture", "#46b98f", "#1f8465"), ("System info", "system", "#8b95a5", "#596373"),
         ("Weather", "weather", "#4fb0ee", "#1f77c4"), ("Notifications", "bell", "#f0736a", "#c43f48"), ("Now playing", "note", "#e56aa6", "#ab3a7b"),
         ("Timer", "timer", "#f2a244", "#cd7420"), ("Typing pet", "pet", "#c08d6c", "#8d5c41"), ("Spectrum", "spectrum", "#9a7cf0", "#6547c0"),
         ("Calendar", "calendar", "#e8eaee", "#bfc5cf"), ("Layers", "layers", "#45bcc0", "#1f8289"), ("Connections", "link", "#6d86f2", "#4257c4")]
ITEMS += [("Theme page %d" % n, str(n), "#7c9a86", "#4d6b58") for n in range(2, 9)]
# the same signs as thin lines in a quiet colour of their own
TINTS = ["#b9c8e4", "#93d6ba", "#bcc5d2", "#92cbf2", "#f2aaa2", "#ecabca", "#f2c892", "#dab99c", "#bdabf4", "#e4e8ee", "#93d6d8", "#adbaf5"] + ["#b6cfbc"] * 7
SIZES = range(34, 57, 2)
PAD = 5                                                             # room round a tile for its shadow
BIG, ROW, SMALL, BIG_W = 26.0, 18.0, 15.0, 208
KX, KY, RING, RING_X = 421, 86, 152, 228                            # the knob's middle seen from the screen, the ring's middle radius, its first column


def sign(p, kind, c, cut):
    """One of our own signs in a 24 x 24 box round 0,0: solid shapes, round corners, one weight."""
    f = lambda path, r=1.6, k=c: (p.fillPath(path, QBrush(k)), p.strokePath(path, QPen(QBrush(k), r, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)))
    ln = lambda pts, w=2.4, k=c: p.strokePath(functools.reduce(lambda q, a: (q.lineTo(*a), q)[1], pts[1:], QPainterPath(QPointF(*pts[0]))), QPen(QBrush(k), w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    R = lambda x, y, w, h, r, k=c: p.fillPath(rounded(x, y, w, h, r), QBrush(k)); C = lambda x, y, r, k=c: p.fillPath(circle(x, y, r), QBrush(k))
    if kind == "home": f(poly((0, -9.4), (10, -.8), (7.4, -.8), (7.4, 8.6), (-7.4, 8.6), (-7.4, -.8), (-10, -.8)), 2.4); R(-2.5, 2, 5, 8.4, 1.4, cut)
    elif kind == "picture": R(-11, -9, 22, 18, 4.2); C(-4.6, -3.2, 2.3, cut); f(poly((-7.4, 5.4), (-2.2, .6), (.8, 3), (4.4, -1.8), (8, 5.4)), 1, cut)
    elif kind == "system":
        for k in (-4.6, 0, 4.6): ln([(k, -10.8), (k, 10.8)], 1.7); ln([(-10.8, k), (10.8, k)], 1.7)
        R(-8.2, -8.2, 16.4, 16.4, 2.6); R(-4.2, -4.2, 8.4, 8.4, 1.6, cut)
    elif kind == "weather":
        C(4.6, -4.6, 4.4)
        for a in range(-150, 60, 42): ln([(4.6 + 6.9 * math.cos(math.radians(a)), -4.6 + 6.9 * math.sin(math.radians(a))), (4.6 + 8.6 * math.cos(math.radians(a)), -4.6 + 8.6 * math.sin(math.radians(a)))], 1.9)
        cl = rounded(-11, 0, 19, 9.4, 4.7).united(circle(-3.4, .2, 5.6)).united(circle(3, 2.4, 4)); p.strokePath(cl, QPen(QBrush(cut), 2.8)); p.fillPath(cl, QBrush(c))
    elif kind == "bell":
        q = QPainterPath(QPointF(-9, 5.6)); q.cubicTo(-5.4, 2, -8.6, -9.6, 0, -9.6); q.cubicTo(8.6, -9.6, 5.4, 2, 9, 5.6); q.closeSubpath(); f(q, 1.8); q = QPainterPath(); q.arcMoveTo(QRectF(-3.4, 4.8, 6.8, 6.4), 200); q.arcTo(QRectF(-3.4, 4.8, 6.8, 6.4), 200, 140); q.closeSubpath(); f(q, 1)
    elif kind == "note":
        p.save(); p.translate(-5.4, 7); p.rotate(-18); p.fillPath(QPainterPath_ell(4.3, 3.3), QBrush(c)); p.restore(); p.save(); p.translate(5.6, 4.8); p.rotate(-18); p.fillPath(QPainterPath_ell(4.3, 3.3), QBrush(c)); p.restore()
        ln([(-2.2, 6.4), (-2.2, -6.6)], 2.2); ln([(8.8, 4.2), (8.8, -8.8)], 2.2); f(poly((-2.2, -6.8), (8.8, -9), (8.8, -5.8), (-2.2, -3.6)), 2.2)
    elif kind == "timer": R(-3.4, -11.6, 6.8, 3, 1.5); C(0, 1.6, 9.4); ln([(0, 1.6), (0, -3.6)], 2.4, cut); ln([(7.6, -7.4), (8.6, -6.4)], 2.8)
    elif kind == "pet": f(circle(0, 1.6, 8.4).united(poly((-8.6, -9), (-2, -5.6), (-8, 1))).united(poly((8.6, -9), (2, -5.6), (8, 1))), 1.8); C(-3.6, .8, 1.6, cut); C(3.6, .8, 1.6, cut); f(poly((-1, 4.6), (1, 4.6), (0, 5.6)), .8, cut)
    elif kind == "spectrum":
        for i, h in enumerate((7, 13, 20, 11, 16)): R(-11 + i * 4.75, -h / 2, 3, h, 1.5)
    elif kind == "calendar": R(-10, -8.6, 20, 18.6, 4.2); R(-7.4, -2.4, 14.8, 9.8, 2, cut); R(-6.6, -11, 2.8, 5, 1.4); R(3.8, -11, 2.8, 5, 1.4); R(1.2, 1.6, 3.8, 3.4, 1.1)
    elif kind == "layers":
        for y in (5, 0, -5):
            q = poly((0, y - 5.4), (10, y), (0, y + 5.4), (-10, y)); p.strokePath(q, QPen(QBrush(cut), 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)); f(q, 1.4)
    elif kind == "link":
        for x in (-5, 5): p.strokePath(rounded(x - 6, -4.4, 12, 8.8, 4.4), QPen(QBrush(c), 2.6))
def QPainterPath_ell(a, b): q = QPainterPath(); q.addEllipse(QPointF(0, 0), a, b); return q

def squircle(cx, cy, r):
    q = QPainterPath()
    for i in range(97):
        a = 2 * math.pi * i / 96; c, s = math.cos(a), math.sin(a); x, y = cx + r * math.copysign(abs(c) ** .44, c), cy + r * math.copysign(abs(s) ** .44, s)
        q.moveTo(x, y) if not i else q.lineTo(x, y)
    return q


def col(h, a=1.0):
    q = QColor(h)
    q.setAlphaF(a)
    return q


def picture(w, h, draw):
    """draw(painter) with white on black -> rows of 0.0 to 1.0, each pixel the mean of SS x SS."""
    q = QImage(w * SS, h * SS, QImage.Format.Format_Grayscale8)
    q.fill(0)
    p = QPainter(q)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(SS, SS)
    draw(p)
    p.end()
    im = Image.frombytes("L", (w * SS, h * SS), bytes(q.constBits()), "raw", "L", q.bytesPerLine()).resize((w, h), Image.Resampling.BOX)
    d = im.tobytes()
    return [[v / 255 for v in d[y * w:(y + 1) * w]] for y in range(h)]


def nibbles(px):
    out = bytearray()
    for x in range(len(px[0])):
        c = [round(r[x] * 15) for r in px] + [0]
        out += bytes(c[y] | c[y + 1] << 4 for y in range(0, len(px), 2))
    return bytes(out)


def cut(px):
    """-> (left, top, the part with ink)."""
    ys = [y for y, r in enumerate(px) if max(r) >= 1 / 30]
    xs = [x for x in range(len(px[0])) if any(r[x] >= 1 / 30 for r in px)]
    if not ys:
        return 0, 0, [[0.0]]
    return xs[0], ys[0], [r[xs[0]:xs[-1] + 1] for r in px[ys[0]:ys[-1] + 1]]


class Art:
    def __init__(self):
        self.data, self.pics = bytearray(), []

    def add(self, raw, x, y, w, h):
        self.pics.append((len(self.data), x, y, w, h))
        self.data += raw
        return len(self.pics) - 1

    def ink(self, px, dx=0, dy=0):
        x, y, c = cut(px)
        return self.add(nibbles(c), x + dx, y + dy, len(c[0]), len(c))


def text_pic(art, s, kind, cap, most=999):
    """A whole word with its kerning; x and y from its left end and from the middle of its capitals."""
    while width(s, kind, cap) > most:
        cap -= .25
    w, h = int(width(s, kind, cap)) + 8, 48
    f, k = font(kind, cap)

    def draw(p):
        q = QPainterPath()
        q.addText(QPointF(0, 0), f, s)
        p.translate(3, 26 + cap / 2)
        p.scale(k, k)
        p.fillPath(q, QColor("white"))
    return art.ink(picture(w, h, draw), -3, -26)


def eight(hi, lo):
    return bytes(round(min(1, hi[y][x]) * 15) << 4 | round(min(1, lo[y][x]) * 15) for x in range(len(hi[0])) for y in range(len(hi)))


def tile(size):
    n, c = size + 2 * PAD, size / 2 + PAD
    ink = picture(n, n, lambda p: p.fillPath(squircle(c, c, size / 2), QColor("white")))

    def rim(p):
        q = squircle(c, c, size / 2)
        g = QLinearGradient(0, PAD, 0, PAD + size)
        for t, a in ((0, .55), (.35, .10), (1, 0)):
            g.setColorAt(t, col("#ffffff", a))
        p.setClipPath(q)
        p.strokePath(squircle(c, c, size / 2 - .6), QPen(QBrush(g), 1.5))

    def shade(p):
        for k, o in ((4.4, .05), (3.2, .06), (2.2, .08), (1.2, .10)):
            p.fillPath(squircle(c, c + 1.4, size / 2 + k), col("#ffffff", o))
    light, dark = picture(n, n, rim), picture(n, n, shade)
    lo = [[light[y][x] / .6 if ink[y][x] > .966 else dark[y][x] / .4 for x in range(n)] for y in range(n)]       # full = 0.6 white inside, 0.4 black outside
    return eight(ink, lo)


def sign_pic(art, kind, size):
    n = size + 2
    k = size / 24 * .60

    def draw(p):
        p.translate(n / 2, n / 2)
        if kind.isdigit():
            p.fillPath(words(kind, "bold", 24 * k * .74, 0, 24 * k * .37, "centre"), QColor("white"))
        else:
            p.scale(k, k)
            sign(p, kind, QColor("white"), QColor("black"))
    return art.ink(picture(n, n, draw), -n // 2, -n // 2)


def line_pic(art, kind, size):
    n, k = size + 2, size / 24 * .66

    def draw(p):
        p.translate(n / 2, n / 2)
        if kind.isdigit():
            p.fillPath(words(kind, "barlow", 24 * k * .62, 0, 24 * k * .31, "centre"), QColor("white"))
        else:
            p.scale(k, k)
            line_sign(p, kind, "white")
    return art.ink(picture(n, n, draw), -n // 2, -n // 2)


def glass_bar():
    """The left end of the glass bar with its shadow, 26 columns from x = 3; the last column is the same all the way to the other end. Rows 52 to 121."""
    w, h, x, y, r = 26, 70, 7, 7, 17

    def light(p):
        g = QLinearGradient(0, y, 0, y + 54)
        for t, a in ((0, .55), (.4, .12), (1, .07)):
            g.setColorAt(t, col("#ffffff", a / .6))
        p.strokePath(rounded(x + .5, y + .5, 293, 53, r - .5), QPen(QBrush(g), 1))
    fill = picture(w, h, lambda p: p.fillPath(rounded(x, y, 294, 54, r), QColor("white")))

    def shade(p):
        for k, o in ((6, .03), (4.6, .04), (3.2, .05), (1.8, .06)):
            p.fillPath(rounded(x - k, y - k + 2, 294 + 2 * k, 54 + 2 * k, r + k), col("#ffffff", o / .4))
    a, b = picture(w, h, light), picture(w, h, shade)
    first = [next(i for i in range(h) if fill[i][c] > .5) if any(fill[i][c] > .5 for i in range(h)) else 255 for c in range(w)]
    lo = [[b[i][c] * (1 - fill[i][c]) for c in range(w)] for i in range(h)]
    return eight(a, lo), [f if f == 255 else f + 52 for f in first], w, h


def ring():
    """The ring round the knob from column RING_X: its two rims and its shadow, and the first row of the ring and of the space inside it for every column."""
    w, r1, r0 = 320 - RING_X, RING + 35, RING - 35
    cx = KX - RING_X

    def light(p):
        g = QLinearGradient(0, 0, 0, 172)
        for t, a in ((0, .12), (.5, .55), (1, .12)):
            g.setColorAt(t, col("#ffffff", a / .6))
        p.strokePath(circle(cx, KY, r1 - .5), QPen(QBrush(g), 1.1))
        p.strokePath(circle(cx, KY, r0 + .5), QPen(col("#ffffff", .10 / .6), 1))

    def shade(p):
        for k, o in ((7, .03), (5, .04), (3, .05), (1.5, .05)):
            p.fillPath(circle(cx, KY, r1 + k), col("#ffffff", o / .4))
    a, b = picture(w, 172, light), picture(w, 172, shade)
    lo = [[b[y][x] if math.hypot(x + .5 - cx, y + .5 - KY) > r1 - .5 else 0 for x in range(w)] for y in range(172)]

    def top(r, x):
        d = r * r - (x + .5 - cx) ** 2
        return 86 if d <= 0 else max(0, round(KY - math.sqrt(d)))
    return eight(a, lo), [top(r1, x) for x in range(w)], [top(r0, x) for x in range(w)], w


def c_bytes(name, d, kind="uint8_t"):
    rows = [",".join(str(v) for v in d[i:i + 40]) for i in range(0, len(d), 40)]
    return "static const %s %s[%d] MN_ART = {\n%s};\n" % (kind, name, len(d), ",\n".join(rows))


def rgb(h):
    return "0x%s" % h[1:]


def main():
    art = Art()
    big = [text_pic(art, n, "bold", BIG, BIG_W) for n, *_ in ITEMS]
    row = [text_pic(art, n, "bold", ROW) for n, *_ in ITEMS]
    signs = [[sign_pic(art, k, s) for s in SIZES] for _, k, *_ in ITEMS]
    lines = [[line_pic(art, k, s) for s in SIZES] for _, k, *_ in ITEMS]
    tiles = [art.add(tile(s), 0, 0, s + 2 * PAD, s + 2 * PAD) for s in SIZES]
    chars, small, adv = [chr(c) for c in range(32, 127)] + ["\u00b0", "\u2026"], [], []
    f, k = font("barlow", SMALL)
    for ch in chars:                                                # four places within a pixel, so that the letters stand evenly
        adv.append(round(QFontMetricsF(f).horizontalAdvance(ch) * k * 16))
        for ph in range(4):
            def draw(p):
                q = QPainterPath()
                q.addText(QPointF(0, 0), f, ch)
                p.translate(3 + ph / 4, 26 + SMALL / 2)
                p.scale(k, k)
                p.fillPath(q, QColor("white"))
            small.append(art.ink(picture(34, 48, draw), -3, -26))
    bar, bar_top, bw, bh = glass_bar()
    bar = art.add(bar, 3, 52, bw, bh)
    rd, r1, r0, rw = ring()
    rd = art.add(rd, RING_X, 0, rw, 172)
    sine = [round(math.sin(math.radians(i * 90 / 128)) * 16384) for i in range(129)]
    with open(OUT, "w", encoding="ascii", newline="\n") as o:
        o.write("// SPDX-License-Identifier: GPL-3.0-or-later\n// Made by docs/ux/screen/make_menu_art.py, do not edit. The letters are Barlow's (SIL Open Font License 1.1, licenses/).\n"
                "// Pictures of the page menu (menu.h), column by column from the left. struct mn_pic: where, offset from the place it is drawn at, size.\n#pragma once\n"
                "struct mn_pic {\n    uint32_t at;\n    int8_t   x, y;\n    uint8_t  w, h;\n};\n")
        o.write("#define MN_ITEMS %d\n#define MN_SIZE0 %d\n#define MN_PAD %d\n#define MN_BAR_W %d\n#define MN_RING_X %d\n#define MN_RING_W %d\n#define MN_P_BIG %d\n#define MN_P_ROW %d\n#define MN_P_SIGN %d\n#define MN_P_LINE %d\n#define MN_P_TILE %d\n#define MN_P_SMALL %d\n#define MN_P_BAR %d\n#define MN_P_RING %d\n#define MN_SIZES %d\n"
                % (len(ITEMS), SIZES[0], PAD, bw, RING_X, rw, big[0], row[0], signs[0][0], lines[0][0], tiles[0], small[0], bar, rd, len(SIZES)))
        o.write("static const struct mn_pic mn_pics[%d] MN_ART = {\n%s};\n" % (len(art.pics), ",\n".join("{%d,%d,%d,%d,%d}" % (a, x if i != rd else 0, y, w, h) for i, (a, x, y, w, h) in enumerate(art.pics))))
        o.write("static const uint32_t mn_colour[%d][2] MN_ART = {%s};\n" % (len(ITEMS), ",".join("{%s,%s}" % (rgb(a), rgb(b)) for *_, a, b in ITEMS)))
        mask = lambda h: "0x%08xu" % (lambda c: (c | c << 16) & 0x07E0F81F)(int(h[1:3], 16) >> 3 << 11 | int(h[3:5], 16) >> 2 << 5 | int(h[5:7], 16) >> 3)
        o.write("static const uint32_t mn_tint[%d] MN_ART = {%s};\n" % (len(ITEMS), ",".join(mask(t) for t in TINTS)))
        o.write("static const uint8_t mn_row_w[%d] MN_ART = {%s};\n" % (len(ITEMS), ",".join(str(math.ceil(width(n, "bold", ROW))) for n, *_ in ITEMS)))
        o.write(c_bytes("mn_adv", adv, "uint16_t") + c_bytes("mn_bar_top", bar_top) + c_bytes("mn_ring_top", r1) + c_bytes("mn_ring_in", r0) + c_bytes("mn_sine", sine, "int16_t") + c_bytes("mn_ink", art.data))
    print(len(art.pics), "pictures,", len(art.data), "bytes")


if __name__ == "__main__":
    main()
