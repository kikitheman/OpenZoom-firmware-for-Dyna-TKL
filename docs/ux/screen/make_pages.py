# SPDX-License-Identifier: GPL-3.0-or-later
"""Three looks for the ten built-in pages of the keyboard's screen, to choose from. Mockups: no line of this runs on the keyboard.

    python make_pages.py [folder]            # writes pages-glass.png, pages-calm.png, pages-paper.png and pages-compare.png

320 x 172 pixels, 16-bit colours. Letters: Barlow. Invented example data; the signs are line_signs.py."""
import math
import os
import sys

from line_signs import line_sign, path
from make_options import (H, OUT, SS, W, QTransform, Image, ImageFilter, QBrush, QColor, QImage, QLinearGradient, QPainterPath, QPen, QPointF, QRectF, Qt, Screen, circle, colour, d_cover, down, rounded,
                          sheet, width)
from make_options2 import cat_sit

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "pc-app"))


def theme_out_of_focus(name="Northern"):
    """The home page as the page menu shows it behind its glass: blurred, darker."""
    from openzoom_app import designs, screentheme as T  # noqa: F401
    im = T.to_image(T.render(T.theme_from_options(T.options(name)), T.State(battery=64, sod=36540))).convert("RGB")
    im = im.resize((40, 22), Image.Resampling.BOX).filter(ImageFilter.GaussianBlur(3.2)).resize((W, H), Image.Resampling.BICUBIC)
    return im.point([round(v * .62 + 9) for v in range(256)] * 3)


class Look:
    """Colours and surfaces of one direction; every page below is drawn with nothing else."""
    def __init__(self, name):
        self.name = name
        if name == "glass":
            self.ink, self.dim, self.accent, self.warn, self.bad = "#ffffff", "#b9c3cc", "#9fd8c6", "#f0c48e", "#f2a49b"
            self.back = theme_out_of_focus()
        elif name == "calm":
            self.ink, self.dim, self.accent, self.warn, self.bad = "#eceeed", "#8d9698", "#8fcfba", "#e6bd7c", "#ffaca4"
        else:
            self.ink, self.dim, self.accent, self.warn, self.bad = "#262523", "#77716a", "#b5472f", "#b57a1c", "#b5472f"

    def screen(self):
        if self.name == "glass":
            s = Screen()
            q = QImage(self.back.tobytes("raw", "BGRX"), W, H, W * 4, QImage.Format.Format_RGB32)
            s.p.drawImage(QRectF(0, 0, W, H), q)
        elif self.name == "calm":
            s = Screen()
            s.fill(down((0, "#181b1d"), (1, "#0d0f10")), 0, 0, W, H)
        else:
            s = Screen()
            s.fill(down((0, "#f1ede4"), (1, "#e3ddd0")), 0, 0, W, H)
        return s

    def panel(self, s, x, y, w, h, r=12, on=False):
        q = rounded(x, y, w, h, r)
        if self.name == "glass":
            s.soft(q, "#000000", .26, 5, 0, 2.5)
            s.draw(q, "#ffffff", .26 if on else .13)
            g = QLinearGradient(0, y, 0, y + h)
            g.setColorAt(0, colour("#ffffff", .55)); g.setColorAt(.45, colour("#ffffff", .14)); g.setColorAt(1, colour("#ffffff", .08))
            s.p.strokePath(rounded(x + .5, y + .5, w - 1, h - 1, r - .5), QPen(QBrush(g), 1))
        elif self.name == "calm":
            if on:
                s.draw(q, self.accent, .16)
            s.line(rounded(x + .5, y + .5, w - 1, h - 1, r - .5), self.accent if on else "#ffffff", 1.2 if on else 1, .9 if on else .13)
        else:
            s.soft(q, "#4a3d2a", .22, 3.4, 0, 2)
            s.draw(q, "#fffdf8" if not on else self.ink)

    def on_ink(self, on):                              # the letters on a panel
        return "#fffdf8" if on and self.name == "paper" else self.accent if on and self.name == "calm" else self.ink

    def bar(self, s, x, y, w, k, c=None, h=5):
        s.draw(rounded(x, y, w, h, h / 2), self.ink, .16)
        s.draw(rounded(x, y, max(h, w * k), h, h / 2), c or self.accent)

    def sign(self, s, kind, cx, cy, size, c=None, weight=1.55):
        s.p.save()
        s.p.translate(cx, cy)
        s.p.scale(size / 24, size / 24)
        line_sign(s.p, kind, c or self.ink, weight)
        s.p.restore()

    def t(self, s, text, cap, x, base, c=None, align="left", kind="barlow"):
        s.text(text, kind, cap, x, base, c or self.ink, align)


def system(k):
    s = k.screen()
    for x, name, load, heat, c in ((10, "CPU", 24, 54, k.accent), (164, "GPU", 71, 66, k.warn)):
        k.panel(s, x, 10, 146, 88)
        k.t(s, name, 13, x + 14, 34, k.dim)
        k.t(s, "%d\u00b0" % heat, 13, x + 134, 34, k.dim, "right")
        k.t(s, "%d" % load, 29, x + 14, 73, kind="bold")
        k.t(s, "%", 15, x + 18 + width("%d" % load, "bold", 29), 73, k.dim)
        k.bar(s, x + 14, 82, 118, load / 100, c)
    for i, (name, v) in enumerate((("RAM", "54 %"), ("Disk", "61 %"), ("Fan", "1240"), ("Net", "2.4 M"))):
        x = 22 + i * 75
        k.t(s, name, 11, x, 126, k.dim)
        k.t(s, v, 14, x, 151, kind="bold")
    return s.done()


def weather(k):
    s = k.screen()
    k.t(s, "Berlin", 15, 18, 32, k.dim)
    k.t(s, "4\u00b0", 46, 16, 95, kind="bold")
    s.p.save(); s.p.translate(238, 55); s.p.scale(3.3, 3.3)
    line_sign(s.p, "weather", k.ink, 1.05)
    s.p.restore()
    k.panel(s, 10, 110, 300, 52)
    for i, (n, v) in enumerate((("High", "6\u00b0"), ("Low", "1\u00b0"), ("Humid", "78 %"), ("Wind", "14 km/h"))):
        x = 24 + (0, 58, 114, 194)[i]
        k.t(s, n, 10, x, 129, k.dim)
        k.t(s, v, 14, x, 152, kind="bold")
    return s.done()


def notifications(k):
    s = k.screen()
    k.sign(s, "bell", 30, 30, 26, k.accent)
    k.t(s, "3", 22, 52, 41, kind="bold")
    k.t(s, "new", 14, 72, 40, k.dim)
    k.t(s, "10:09", 13, 302, 38, k.dim, "right")
    k.panel(s, 10, 58, 300, 104)
    k.t(s, "Mail", 12, 26, 84, k.accent)
    k.t(s, "2 min", 12, 294, 84, k.dim, "right")
    k.t(s, "Anna Weber", 17, 26, 113, kind="bold")
    k.t(s, "Lunch at noon tomorrow?", 13.5, 26, 142, k.dim)
    return s.done()


def playing(k):
    s = k.screen()
    q = rounded(14, 22, 128, 128, 12)
    s.soft(q, "#000000", .45 if k.name != "paper" else .28, 7, 0, 4)
    c = Screen()
    d_cover(c, 14, 22, 128)
    c.p.end()
    b = QBrush(c.q)
    b.setTransform(QTransform.fromScale(1 / SS, 1 / SS))
    s.p.fillPath(q, b)
    s.line(rounded(14.5, 22.5, 127, 127, 11.5), "#ffffff", 1, .18)
    k.t(s, "Night Owl", 19, 160, 58, kind="bold")
    k.t(s, "Open Road", 14, 160, 85, k.dim)
    k.bar(s, 160, 112, 144, .38)
    k.t(s, "1:31", 12.5, 160, 142, k.dim)
    k.t(s, "-2:31", 12.5, 304, 142, k.dim, "right")
    return s.done()


def timer(k):
    s = k.screen()
    cx, cy, r = 84, 86, 62
    s.line(circle(cx, cy, r), k.ink, 6, .16)
    a = QPainterPath(); box = QRectF(cx - r, cy - r, 2 * r, 2 * r)
    a.arcMoveTo(box, 90); a.arcTo(box, 90, -360 * .51)
    s.line(a, k.accent, 6)
    k.sign(s, "timer", cx, cy - 2, 42, k.ink, 1.3)
    k.t(s, "Focus", 14, 168, 56, k.dim)
    k.t(s, "12:45", 34, 166, 103, kind="bold")
    k.t(s, "of 25 min", 13.5, 168, 131, k.dim)
    return s.done()


def pet(k):
    s = k.screen()
    c = {"glass": "#0b0f13", "calm": "#c9d0d2", "paper": k.ink}[k.name]
    s.p.save(); s.p.translate(84, 142); s.p.scale(1.32, 1.32)
    b = cat_sit(True); s.p.fillPath(b, QBrush(QColor(c)))
    q = path([(20, -4), (34, -2, 40, -12, 36, -22), (33, -28, 38, -34, 42, -32)])
    s.p.strokePath(q, QPen(QBrush(QColor(c)), 6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    eye = "#f0d264" if k.name != "calm" else "#16191b"
    for x in (-6, 6):
        s.p.fillPath(circle(x, -67, 2.3), QBrush(QColor(eye)))
    s.p.restore()
    s.line(path([(18, 143), (152, 143)]), k.ink, 1.2, .3)
    k.t(s, "Words a minute", 12.5, 178, 42, k.dim)
    k.t(s, "72", 34, 176, 87, kind="bold")
    k.t(s, "Keys", 12.5, 178, 118, k.dim)
    k.t(s, "8 412", 17, 177, 144, kind="bold")
    return s.done()


def spectrum(k):
    s = k.screen()
    v = [.42, .7, .92, .8, .62, .74, .55, .66, .48, .36, .52, .4, .28, .34, .2, .13]
    for i, h in enumerate(v):
        x, n = 17 + i * 18.2, h * 124
        q = rounded(x, 146 - n, 11, n, 5.5)
        g = down((0, k.warn if h > .78 else k.accent), (1, k.accent), y0=146 - n, y1=146)
        s.draw(q, g)
        s.draw(rounded(x, 150, 11, max(3, n * .1), 2), k.accent, .22)
    return s.done()


def calendar(k):
    s = k.screen()
    k.panel(s, 14, 18, 122, 136, 16)
    k.t(s, "Thu", 15, 75, 47, k.accent, "centre", "bold")
    k.t(s, "24", 52, 75, 126, None, "centre", "bold")
    k.t(s, "December", 21, 158, 66, kind="bold")
    k.t(s, "2026", 17, 158, 96, k.dim)
    k.t(s, "Week 52", 14, 158, 132, k.accent)
    return s.done()


def layers(k):
    s = k.screen()
    for i in range(4):
        x, on = 12 + i * 75, i == 1
        k.panel(s, x, 26, 71, 88, 14, on)
        k.t(s, str(i), 34, x + 35.5, 87, k.on_ink(on) if on else k.dim, "centre", "bold")
    k.sign(s, "layers", 28, 142, 22, k.accent)
    k.t(s, "Layer 1 is on", 15, 48, 150)
    return s.done()


def links(k):
    s = k.screen()
    for i, (a, b) in enumerate((("BT", "1"), ("BT", "2"), ("BT", "3"), ("2.4", "GHz"), ("USB", ""))):
        x, on = 9 + i * 61, i == 4
        k.panel(s, x, 34, 57, 72, 13, on)
        c = k.on_ink(on) if on else k.dim
        k.t(s, a, 15, x + 28.5, 78 if not b else 67, c, "centre", "bold")
        if b:
            k.t(s, b, 13, x + 28.5, 91, c, "centre")
    k.sign(s, "link", 26, 138, 24, k.accent)
    k.t(s, "Connected by cable", 15, 46, 146)
    return s.done()


PAGES = [("System", system), ("Weather", weather), ("Notifications", notifications), ("Now playing", playing), ("Timer", timer), ("Typing pet", pet), ("Spectrum", spectrum),
         ("Calendar", calendar), ("Layers", layers), ("Connections", links)]

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(OUT, "..", "screen-pages")
    os.makedirs(out, exist_ok=True)
    got = {}
    for n in ("glass", "calm", "paper"):
        k = Look(n)
        got[n] = [f(k) for _, f in PAGES]
        sheet([got[n][i:i + 2] for i in range(0, 10, 2)], 2, os.path.join(out, "pages-%s.png" % n), notes=[[a for a, _ in PAGES[i:i + 2]] for i in range(0, 10, 2)])
    pick = (0, 1, 3, 4, 7)
    sheet([[got[n][i] for n in ("glass", "calm", "paper")] for i in pick], 2, os.path.join(out, "pages-compare.png"), heads=("A  Glass, over your theme", "B  Calm, dark", "C  Paper, light"))
