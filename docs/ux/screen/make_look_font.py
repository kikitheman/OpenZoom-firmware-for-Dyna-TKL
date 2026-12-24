# SPDX-License-Identifier: GPL-3.0-or-later
"""The letters, signs, weather and cat of the Glass and Calm pages: writes pc-app/openzoom_app/assets/fonts/barlow-look.ozf, a set of letters in the form of
sysfont.py. gen_sysimg.py puts the same file into the firmware (lookfont.h), so the app's preview and the screen show the same pixels.

    python make_look_font.py

Letters: Barlow (SIL Open Font License 1.1, licenses/Barlow-OFL.txt). Signs, weather and cat are our own drawings.
Places in the set (a widget's `scale`): 1 small, 2 labels, 3 bold, 4 headings and the small signs (128 on), 5 to 7 figures, 8 the big pictures; 9 (BODY) running text."""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "pc-app"))
from line_signs import arc, cloud, line_sign, path, rays  # noqa: E402
from make_menu_art import picture  # noqa: E402
from make_options import QBrush, QColor, QPainterPath, QPen, QPointF, Qt, circle, font, width  # noqa: E402
from make_options2 import cat_sit  # noqa: E402
from openzoom_app import sysfont  # noqa: E402
from openzoom_app.screentheme import Font, WX_ICONS  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "..", "pc-app", "openzoom_app", "assets", "fonts", "barlow-look.ozf")
EVERY = "".join(map(chr, range(32, 128)))
FIGURES = "0123456789:.-% \x7f"
# place: (weight, height of the capitals, letters)
SIZES = {1: ("barlow", 11, EVERY), 2: ("barlow", 13, EVERY), 3: ("bold", 14, EVERY), 4: ("bold", 19, EVERY), 5: ("bold", 29, FIGURES), 6: ("bold", 34, FIGURES), 7: ("bold", 48, FIGURES), 9: ("barlow", 13.5, EVERY)}
SIGNS = ("bell", "link", "layers", "timer", "note")                 # chr(128) on, in place 4
PEN = dict(s=Qt.PenStyle.SolidLine, c=Qt.PenCapStyle.RoundCap, j=Qt.PenJoinStyle.RoundJoin)


def packed(px):
    """Rows of 0..1 -> 4 bits a pixel, the left one in the high half."""
    out = bytearray()
    for r in px:
        v = [round(a * 15) for a in r] + [0]
        out += bytes(v[i] << 4 | v[i + 1] for i in range(0, len(r), 2))
    return bytes(out)


def letters(kind, cap, chars):
    f, k = font(kind, cap)
    small = all(c in FIGURES for c in chars)
    up, low = cap + 2, 2 if small else cap * .32                      # room above the capitals (accents of the degree sign) and below the line
    h, base = math.ceil(up + low), math.ceil(up)

    def one(c):
        real = "\u00b0" if c == "\x7f" else c
        w = max(1, round(width(real, kind, cap)))

        def draw(p):
            q = QPainterPath()
            q.addText(QPointF(0, 0), f, real)
            sink = max(0, 1 - base - q.boundingRect().top() * k) if small else 0  # the big degree sign reaches higher than the figures
            p.translate((w - width(real, kind, cap)) / 2, base + sink)
            p.scale(k, k)
            p.fillPath(q, QColor("white"))
        return w, packed(picture(w, h, draw))
    return h, [one(c) if c in chars else (0, b"") for c in EVERY]


def stroke(p, q, w):
    p.strokePath(q, QPen(QBrush(QColor("white")), w, PEN["s"], PEN["c"], PEN["j"]))


def weather(name):
    """In a 24 x 24 box round 0,0, one line."""
    moon = lambda x, y, k: path([(x + 1.6 * k, y - 6.6 * k), (x - 3.4 * k, y - 5.6 * k, x - 6.6 * k, y - 1.2 * k, x - 5.4 * k, y + 3 * k), (x - 4 * k, y + 7.4 * k, x + 2.6 * k, y + 8 * k, x + 5.8 * k, y + 3.8 * k),
                                 (x + 1.2 * k, y + 3.6 * k, x - 2 * k, y - 1.6 * k, x + 1.6 * k, y - 6.6 * k)])
    sun = [arc(4.6, -4.2, 3.9, -38, 172), rays(4.6, -4.2, 6, 7.9, (-128, -83, -38, 7))]
    high = cloud(-.4, -2.4, .84)
    fall = lambda xs, y0, y1, dx: [[(x, y0), (x - dx, y1)] for x in xs]
    if name == "clear": return path(circle(0, 0, 4.6), rays(0, 0, 7.4, 10, range(0, 360, 45)))
    if name == "clear_night": return moon(.4, -.4, 1.25)
    if name == "mostly_clear": return path(arc(1.6, -2.4, 4.4, -58, 236), rays(1.6, -2.4, 6.9, 9.1, (-180, -135, -90, -45, 0, 45)), cloud(-4, 5, .56))
    if name == "partly": return path(cloud(-1.2, 2.2, .86), *sun)
    if name in ("partly_night", "showers_night"):
        m = path([(5.2, -9.6), (1.8, -8.6, .2, -6.2, .4, -4.4)], [(5.2, -9.6), (4.2, -5.6, 7, -3, 10.2, -3.4), (9.6, -1.8, 8.6, -.8, 7.6, -.4)])
        return path(cloud(-1.2, 2.2, .86), m) if name == "partly_night" else path(cloud(-1.2, -.6, .8), m.translated(-.4, -2.2), *fall((-5.4, -1.2, 3), 8, 10.6, 1.1))
    if name == "overcast": return path(cloud(-1.4, 2.6, .86), [(1.4, -7), (4.6, -8.6, 8.6, -6.4, 8.8, -2.8), (10.4, -2, 11, -.4, 10.6, 1.4)])
    if name == "fog": return path(cloud(-.2, -3.4, .78), [(-8.4, 5.8), (5.6, 5.8)], [(-5, 9.2), (8.8, 9.2)])
    if name == "rain": return path(high, *fall((-6, -1.6, 2.8, 7.2), 7, 10.4, 1.5))
    if name == "showers": return path(cloud(-1.2, .4, .8), *[a.translated(-.2, -1.6) for a in sun], *fall((-5.4, -1.2, 3), 8, 10.6, 1.1))
    if name == "snow":
        flakes = [[(x + 1.35 * math.cos(math.radians(a)), y + 1.35 * math.sin(math.radians(a))), (x - 1.35 * math.cos(math.radians(a)), y - 1.35 * math.sin(math.radians(a)))] for x, y in ((-5.4, 8), (0, 9.8), (5.4, 8)) for a in (0, 60, 120)]
        return path(high, *flakes)
    if name == "thunder": return path(high, [(1.2, 6.2), (-1.4, 9), (1.4, 9), (-1.2, 12)])
    raise KeyError(name)


CAT_W, CAT_H, PIC_H = 92, 96, 88


def cat(part):
    """The sitting cat, 92 x 96. body0 to body2: the tail lies down, half up, up; eyes: open."""
    def draw(p):
        p.translate(38, CAT_H - 2)
        p.scale(1.02, 1.02)
        if part == "eyes":
            for x in (-6, 6):
                p.fillPath(circle(x, -67, 2.2), QBrush(QColor("white")))
            return
        tail = {"body0": [(18, -4), (32, -1, 44, -2, 47, -9)], "body1": [(18, -4), (34, -2, 43, -9, 42, -20), (41.6, -25, 44, -29, 47.4, -29)],
                "body2": [(18, -4), (34, -3, 41, -14, 39, -28), (38, -36, 41, -42, 46, -43)]}[part]
        p.fillPath(cat_sit(True), QBrush(QColor("white")))
        stroke(p, path(tail), 5.6)
    return CAT_W, packed(picture(CAT_W, CAT_H, draw))


def main():
    fonts = [None] * 9
    for place, (kind, cap, chars) in SIZES.items():
        h, glyphs = letters(kind, cap, chars)
        if place == 4:
            for s in SIGNS:
                def draw(p, s=s):
                    p.translate(13, h / 2)
                    p.scale(1.08, 1.08)
                    line_sign(p, s, "white", 1.5)
                glyphs.append((26, packed(picture(26, h, draw))))
        fonts[place - 1] = Font(h, 4, 32, glyphs, 0, "Barlow")
    big = [(1, bytes(CAT_H))] + [cat(k) for k in ("body0", "body1", "body2", "eyes")]
    for n in WX_ICONS:
        def draw(p, n=n):
            p.translate(48, 48)
            p.scale(3.7, 3.7)
            stroke(p, weather(n), 1.0)
        big.append((96, packed(picture(96, CAT_H, draw))))
    fonts[7] = Font(CAT_H, 4, 32, big, 0, "signs")
    data = sysfont.pack(fonts)
    with open(OUT, "wb") as f:
        f.write(data)
    print("%s: %d bytes" % (os.path.basename(OUT), len(data)), [(k + 1, f.height) for k, f in enumerate(fonts) if f])


if __name__ == "__main__":
    main()
