# SPDX-License-Identifier: GPL-3.0-or-later
"""Pictures for docs/ux-screen-options.md: six different looks for the keyboard's small screen, all with the same example data.

    python make_options.py [folder]            # writes docs/images/ux/screen-options/*.png

Mockups only: no line of this runs on the keyboard. 320 x 172 pixels, every colour rounded to the panel's 16 bits (5 red,
6 green, 5 blue); gradients are dithered, as a stored picture would be. Needs PySide6 6.7 or later and Pillow.
Letters: Barlow (SIL Open Font License) and Ubuntu (Ubuntu Font Licence). The figures of B and F and every drawing are our own."""
import math
import os
import random
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PIL import Image, ImageFilter
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QConicalGradient, QFont, QFontDatabase, QFontMetricsF, QGuiApplication, QImage, QLinearGradient, QPainter,
                           QPainterPath, QPainterPathStroker, QPen, QPolygonF, QRadialGradient, QTransform)

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(ROOT, "docs", "images", "ux", "screen-options")
W, H, SS = 320, 172, 6
EDGE = 16                                          # corners of the glass unknown: nothing important nearer to the edge
TEXT = 24                                          # capitals of the small text: 24 px = 2.8 mm (0.116 mm a pixel, measured by the owner)

app = QGuiApplication(sys.argv[:1])


def load(folder, name):
    return QFontDatabase.applicationFontFamilies(QFontDatabase.addApplicationFont(os.path.join(ROOT, "pc-app", folder, name + ".ttf")))[0]


BENCH, UBU = os.path.join("openzoom_qt", "qml", "bench", "fonts"), os.path.join("openzoom_app", "assets", "fonts")
FONTS = {                                          # name: family, style, height of a capital
    "barlow": (load(BENCH, "Barlow-Medium"), "Medium", .7),
    "bold": (load(BENCH, "Barlow-SemiBold"), "SemiBold", .7),
    "narrow": (load(BENCH, "BarlowSemiCondensed-Medium"), "Medium", .7),
    "ubuntu": (load(UBU, "Ubuntu-M"), "Medium", .693),
    "ubold": (load(UBU, "Ubuntu-B"), "Bold", .693),
}


# ---------------------------------------------------------------- tools
def font(kind, cap):
    family, style, k = FONTS[kind]
    f = QFontDatabase.font(family, style, 10)
    f.setPixelSize(1000)
    f.setFeature(QFont.Tag("tnum"), 1)
    f.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    return f, cap / k / 1000


def width(s, kind, cap):
    f, k = font(kind, cap)
    return QFontMetricsF(f).horizontalAdvance(s) * k


def words(s, kind, cap, x, base, align="left"):
    """The outline of a line of text; x is its left end, right end or middle."""
    f, k = font(kind, cap)
    w = QFontMetricsF(f).horizontalAdvance(s) * k
    x = round(x - (w if align == "right" else w / 2 if align == "centre" else 0))
    p = QPainterPath()
    p.addText(QPointF(0, 0), f, s)
    return QTransform(k, 0, 0, k, x, base).map(p)


def figure(d, w, h, t, soft):
    """Our own figures: one line of thickness t in a box of w x h; soft = round ends (F), otherwise cut straight (B)."""
    x0, x1, y0, y1 = t / 2, w - t / 2, t / 2, h - t / 2
    r = (x1 - x0) / 2
    m = h * .5                                     # middle line
    p, extra = QPainterPath(), []
    box = QRectF

    def arc(cx, cy, a, sweep):
        p.arcTo(box(cx - r, cy - r, 2 * r, 2 * r), a, sweep)
    cx = (x0 + x1) / 2
    if d == "0":
        p.addRoundedRect(box(x0, y0, x1 - x0, y1 - y0), r, r)
    elif d == "1":
        if soft:
            p.moveTo(cx - r * .62, y0 + r * .62); p.lineTo(cx + r * .25, y0); p.lineTo(cx + r * .25, y1)
        else:
            q = QPainterPath()
            q.addPolygon(QPolygonF([QPointF(a, b) for a, b in ((w * .94, 0), (w * .94, h), (w * .94 - t, h), (w * .94 - t, t * 1.18), (0, t * 1.75), (0, t * .85), (w * .56, 0), (w * .94, 0))]))
            return q
    elif d == "2":
        p.moveTo(x0, y0 + r * 1.15); p.lineTo(x0, y0 + r); arc(cx, y0 + r, 180, -180)
        p.cubicTo(x1, h * .52, x0, h * .62, x0, y1); p.lineTo(x1 + (0 if soft else t / 2), y1)
    elif d == "3":
        p.moveTo(x0, y0 + r); arc(cx, y0 + r, 180, -180); p.lineTo(x1, m - r); arc(cx, m - r, 0, -90)
        p.lineTo(cx - r * .3, m); p.moveTo(cx, m); arc(cx, m + r, 90, -90); p.lineTo(x1, y1 - r); arc(cx, y1 - r, 0, -180)
    elif d == "4":
        p.moveTo(cx + r * .1, y0 if soft else 0); p.lineTo(x0, h * .7); p.lineTo(w - (t / 2 if soft else 0), h * .7)
        p.moveTo(x1 - r * .5, h * .42); p.lineTo(x1 - r * .5, y1 if soft else h)
    elif d == "5":
        b = m + r * (.62 if soft else .3)
        p.moveTo(x1 if soft else w, y0); p.lineTo(x0, y0); p.lineTo(x0, b - r * .5 if soft else b)
        p.arcMoveTo(box(cx - r, b - r, 2 * r, 2 * r), 140 if soft else 180); arc(cx, b, 140 if soft else 180, -140 if soft else -180)
        p.lineTo(x1, y1 - r); arc(cx, y1 - r, 0, -180 if not soft else -158)
    elif d in "69":
        a, b = (22, m + r * .62) if soft else (0, m + r * .55)
        p.arcMoveTo(box(cx - r, y0, 2 * r, 2 * r), a); arc(cx, y0 + r, a, 180 - a); p.lineTo(x0, y1 - r); arc(cx, y1 - r, 180, 180)
        p.lineTo(x1, b); arc(cx, b, 0, 180)
    elif d == "7":
        p.moveTo(x0 if soft else 0, y0); p.lineTo(x1, y0); p.cubicTo(x1 - r * .1, h * .4, cx - r * .15, h * .55, cx - r * .15, y1 if soft else h)
    elif d == "8":
        p.addRoundedRect(box(x0, y0, x1 - x0, m - y0), r, min(r, (m - y0) / 2)); p.addRoundedRect(box(x0, m, x1 - x0, y1 - m), r, min(r, (y1 - m) / 2))
    s = QPainterPathStroker()
    s.setWidth(t)
    s.setCapStyle(Qt.PenCapStyle.RoundCap if soft else Qt.PenCapStyle.FlatCap)
    s.setJoinStyle(Qt.PenJoinStyle.RoundJoin if soft else Qt.PenJoinStyle.MiterJoin)
    q = s.createStroke(p).simplified()
    return QTransform(-1, 0, 0, -1, w, h).map(q) if d == "9" else q


def figures(s, x, y, w, h, t, gap, soft):
    out = QPainterPath()
    for i, d in enumerate(s):
        out.addPath(figure(d, w, h, t, soft).translated(x + i * (w + gap), y))
    return out


def rounded(x, y, w, h, r):
    p = QPainterPath()
    p.addRoundedRect(QRectF(x, y, w, h), r, r)
    return p


def circle(cx, cy, r):
    p = QPainterPath()
    p.addEllipse(QPointF(cx, cy), r, r)
    return p


def poly(*pts):
    p = QPainterPath()
    p.addPolygon(QPolygonF([QPointF(a, b) for a, b in pts]))
    p.closeSubpath()
    return p


def colour(c, a=1.0):
    q = QColor(c)
    q.setAlphaF(a)
    return q


def lerp(a, b, k):
    a, b = QColor(a), QColor(b)
    return QColor(*(round(u + (v - u) * k) for u, v in zip(a.getRgb()[:3], b.getRgb()[:3]))).name()


def flat(c):
    """The nearest colour the panel has, so that plain areas stay plain."""
    r, g, b, _ = QColor(c).getRgb()
    return "#%02x%02x%02x" % tuple(round(round(v * m / 255) * 255 / m) for v, m in ((r, 31), (g, 63), (b, 31)))


def down(*stops, y0=0, y1=H, x0=0, x1=0):
    g = QLinearGradient(x0, y0, x1, y1)
    for k, c in stops:
        g.setColorAt(k, QColor(c) if isinstance(c, str) else c)
    return QBrush(g)


BAYER = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5]


class Screen:
    def __init__(self, back="#000000"):
        self.q = QImage(W * SS, H * SS, QImage.Format.Format_RGB32)
        self.p = QPainter(self.q)
        self.p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        self.p.scale(SS, SS)
        self.p.setPen(Qt.PenStyle.NoPen)
        self.fill(back, 0, 0, W, H)

    def fill(self, c, x, y, w, h):
        self.p.fillRect(QRectF(x, y, w, h), QBrush(QColor(flat(c))) if isinstance(c, str) else c)

    def draw(self, path, c, a=1.0):
        self.p.fillPath(path, c if isinstance(c, QBrush) else QBrush(colour(flat(c) if a == 1 else c, a)))

    def line(self, path, c, w, a=1.0, cap=Qt.PenCapStyle.RoundCap):
        self.p.strokePath(path, QPen(colour(c, a), w, Qt.PenStyle.SolidLine, cap, Qt.PenJoinStyle.RoundJoin))

    def text(self, s, kind, cap, x, base, c, align="left"):
        self.draw(words(s, kind, cap, x, base, align), c)

    def soft(self, path, c, a, blur, dx=0, dy=0, clip=None):
        """A blurred shape: shadow or glow."""
        k = 2
        m = QImage(W * k, H * k, QImage.Format.Format_Grayscale8)
        m.fill(0)
        q = QPainter(m)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        q.scale(k, k)
        q.fillPath(path.translated(dx, dy), QColor("white"))
        q.end()
        im = Image.frombytes("L", (W * k, H * k), bytes(m.constBits()), "raw", "L", m.bytesPerLine()).filter(ImageFilter.GaussianBlur(blur * k))
        rgb = Image.new("RGBA", im.size, QColor(c).getRgb()[:3] + (0,))
        rgb.putalpha(im.point([round(v * a) for v in range(256)]))
        data = rgb.tobytes("raw", "BGRA")
        img = QImage(data, W * k, H * k, W * k * 4, QImage.Format.Format_ARGB32)
        self.p.save()
        if clip is not None:
            self.p.setClipPath(clip)
        self.p.drawImage(QRectF(0, 0, W, H), img)
        self.p.restore()

    def done(self):
        self.p.end()
        im = Image.frombytes("RGB", (W * SS, H * SS), bytes(self.q.constBits()), "raw", "BGRX", self.q.bytesPerLine()).resize((W, H), Image.Resampling.BOX)
        px = im.load()
        for y in range(H):                         # to 16 bits, with a fixed 4 x 4 pattern; colours the panel has exactly stay as they are
            for x in range(W):
                t = (BAYER[(y & 3) * 4 + (x & 3)] - 7.5) / 16.5
                px[x, y] = tuple(round(min(m, max(0, round(v * m / 255 + t))) * 255 / m) for v, m in zip(px[x, y], (31, 63, 31)))
        return im


def sun(s, cx, cy, r, c, rays=8, inner=1.45, outer=2.1, w=.3):
    s.draw(circle(cx, cy, r), c)
    for i in range(rays):
        a = 2 * math.pi * i / rays
        p = QPainterPath(QPointF(cx + math.cos(a) * r * inner, cy + math.sin(a) * r * inner))
        p.lineTo(cx + math.cos(a) * r * outer, cy + math.sin(a) * r * outer)
        s.line(p, c, r * w)


def cloud(x, y, k):
    """A flat-bottomed cloud, 60 x 34 at k = 1; x, y is its bottom left."""
    p = rounded(x, y - 18 * k, 60 * k, 18 * k, 9 * k)
    return p.united(circle(x + 22 * k, y - 18 * k, 13 * k)).united(circle(x + 39 * k, y - 21 * k, 11 * k * 1.1))


# ---------------------------------------------------------------- A  watch face
A_LIGHT, A_ORANGE = "#eef2f6", "#ff8a3c"


def a_dial(cx, cy, seed=3):
    """Blue metal, brushed outwards from the middle: light runs round it as on a turned dial."""
    s = Screen("#0c1c38")
    rnd = random.Random(seed)
    g = QConicalGradient(cx, cy, 0)
    n = 360
    noise = [rnd.random() for _ in range(n)]
    for i in range(n + 1):
        a = 2 * math.pi * i / n
        k = (.5 + .5 * math.cos(2 * (a - math.radians(58)))) ** 2.2
        k = min(1, max(0, .06 + .72 * k + .10 * (noise[i % n] - .5)))
        g.setColorAt(i / n, QColor(lerp("#0d2145", "#4a7fb8", k)))
    s.fill(QBrush(g), 0, 0, W, H)
    v = QRadialGradient(cx, cy, 200)
    for k, a in ((0, .0), (.35, .05), (.7, .38), (1, .72)):
        v.setColorAt(k, colour("#050c1c", a))
    s.fill(QBrush(v), 0, 0, W, H)
    return s


def at(cx, cy, deg):
    t = QTransform()
    t.translate(cx, cy)
    t.rotate(deg)
    return t


def hand(s, cx, cy, deg, length, w, tail=14):
    """A four-sided hand with a ridge: one half in the light, one in the shade."""
    t = at(cx, cy, deg)
    a, b = poly((0, -length), (-w / 2, 0), (0, tail)), poly((0, -length), (w / 2, 0), (0, tail))
    whole = t.map(poly((0, -length), (-w / 2, 0), (0, tail), (w / 2, 0)))
    s.soft(whole, "#000010", .6, 2.2, 1.5, 3.5)
    lit = math.sin(math.radians(deg - 45)) > 0
    s.draw(t.map(a), "#ffffff" if lit else "#aebccb")
    s.draw(t.map(b), "#aebccb" if lit else "#ffffff")


def sunk(s, cx, cy, r):
    """A small dial let into the large one: turned rings, a dark upper rim and a light lower one."""
    s.draw(circle(cx, cy, r + 2), down((0, colour("#02060f", .8)), (.5, colour("#02060f", .15)), (1, colour("#a9c8ea", .75)), y0=cy - r - 2, y1=cy + r + 2))
    s.draw(circle(cx, cy, r), down((0, "#0a1a36"), (1, "#16315a"), y0=cy - r, y1=cy + r))
    for i in range(int(r / 2.6)):
        s.line(circle(cx, cy, r - 1 - i * 2.6), "#7fa5d0" if i % 2 else "#020814", .8, .16 if i % 2 else .4)


def a_home(hour=10, minute=9, battery=64, link="USB", layer=1):
    cx, cy = 160, 86
    s = a_dial(cx, cy)
    for i in range(60):                            # minute track
        t = at(cx, cy, i * 6)
        five = i % 5 == 0
        s.draw(t.map(rounded(-.9 if five else -.5, -83, 1.8 if five else 1.0, 7 if five else 4.5, .3)), A_LIGHT, 1 if five else .75)
    s.line(circle(cx, cy, 76), A_LIGHT, .6, .30)
    for i in range(12):                            # applied markers, the one at twelve is double
        t = at(cx, cy, i * 30)
        for dx in ((-4.6, 4.6) if i == 0 else (0,)):
            w, top, n = 6.6 if i else 6.0, -73, 19 if i % 3 == 0 else 15
            m = t.map(rounded(dx - w / 2, top, w, n, .8))
            s.soft(m, "#000010", .6, 1.4, 1, 2.2)
            s.draw(t.map(poly((dx - w / 2, top), (dx, top), (dx, top + n), (dx - w / 2, top + n))), "#ffffff" if i * 30 in range(30, 211) else "#b4c2d2")
            s.draw(t.map(poly((dx, top), (dx + w / 2, top), (dx + w / 2, top + n), (dx, top + n))), "#b4c2d2" if i * 30 in range(30, 211) else "#ffffff")
    # battery: a power reserve
    bx, by, r = 47, 58, 31
    sunk(s, bx, by, r)
    a0, span = -130, 260
    for i in range(11):
        t = at(bx, by, a0 + span * i / 10)
        s.draw(t.map(rounded(-.8, -r + 3, 1.6, 7 if i % 5 == 0 else 4.5, .3)), A_ORANGE if i < 2 else A_LIGHT)
    if battery is not None:
        t = at(bx, by, a0 + span * battery / 100)
        n = t.map(poly((0, -r + 5), (-2.2, 0), (-1.2, 8), (1.2, 8), (2.2, 0)))
        s.soft(n, "#000010", .6, 1.2, .8, 1.8)
        s.draw(n, A_ORANGE)
        s.draw(circle(bx, by, 3.4), A_ORANGE)
    s.text("--" if battery is None else "%d%%" % battery if battery < 100 else "100", "narrow", TEXT, bx, 128, A_LIGHT, "centre")
    # layer: the figure, and its place on the ring
    lx = W - bx
    sunk(s, lx, by, r)
    for i in range(3):
        p = QPainterPath()
        p.arcMoveTo(QRectF(lx - 25, by - 25, 50, 50), 84 - 120 * i)
        p.arcTo(QRectF(lx - 25, by - 25, 50, 50), 84 - 120 * i, -108)
        s.line(p, A_ORANGE if i + 1 == layer else A_LIGHT, 3.2 if i + 1 == layer else 1.4, 1 if i + 1 == layer else .55, Qt.PenCapStyle.FlatCap)
    s.text(str(layer), "barlow", TEXT, lx, by + 12, A_LIGHT, "centre")
    s.text(link, "narrow", TEXT, lx, 128, A_LIGHT, "centre")
    hand(s, cx, cy, (hour % 12) * 30 + minute / 2, 48, 11)
    hand(s, cx, cy, minute * 6, 75, 8.5)
    s.soft(circle(cx, cy, 6), "#000010", .5, 1.2, .5, 1.5)
    s.draw(circle(cx, cy, 6), down((0, "#ffffff"), (1, "#8fa0b2"), y0=cy - 6, y1=cy + 6))
    s.draw(circle(cx, cy, 2.2), A_ORANGE)
    return s.done()


def a_light(value=65):
    cx, cy, r = 160, 204, 186
    s = a_dial(cx, cy, 5)
    s.line(circle(cx, cy, r - 26), A_LIGHT, .7, .35)
    a0, span = -49, 98
    for i in range(41):
        t = at(cx, cy, a0 + span * i / 40)
        long = i % 10 == 0
        s.draw(t.map(rounded(-1.5 if long else -.8 if i % 2 == 0 else -.5, -r + 8, 3 if long else 1.6 if i % 2 == 0 else 1, 17 if long else 11 if i % 2 == 0 else 7, .4)), A_LIGHT, 1 if i % 2 == 0 else .7)
    t = at(cx, cy, a0 + span * value / 100)
    n = t.map(poly((0, -r + 9), (-4.4, -r + 62), (4.4, -r + 62)))
    s.soft(n, "#000010", .6, 2, 1.5, 3)
    s.draw(n, A_ORANGE)
    sun(s, 40, 132, 5.5, A_LIGHT)
    sun(s, W - 42, 132, 9, A_LIGHT)
    s.soft(rounded(92, 84, 136, 80, 30), "#081530", .55, 16)       # calm behind the figures
    w = words(str(value), "barlow", 58, cx, 150, "centre")
    s.soft(w, "#000010", .55, 2, 1, 2.5)
    s.draw(w, down((0, "#ffffff"), (1, "#dbe4ed"), y0=92, y1=150))
    return s.done()


def a_list(before="Notifications", now="Now playing", after="Timer"):
    """The names are engraved on a wheel whose middle lies far to the left; it turns behind a fixed mark."""
    cx, cy = -330, 86
    s = a_dial(-40, 86, 7)
    step = 7.0
    sector = QPainterPath(QPointF(cx, cy))
    sector.arcTo(QRectF(cx - 670, cy - 670, 1340, 1340), step / 2, -step)
    sector.closeSubpath()
    s.draw(sector, down((0, "#eef2f6"), (.5, "#ffffff"), (1, "#bccada"), y0=54, y1=118))
    for k in (-1.5, -.5, .5, 1.5):
        t = at(cx, cy, k * step)
        s.draw(t.map(rounded(300, -.6, 800, 1.2, 0)), "#020814", .55)
        s.draw(t.map(rounded(300, .6, 800, 1.0, 0)), "#a9c8ea", .35)
    for k, name in ((-1, before), (0, now), (1, after)):
        t = at(cx, cy, k * step)
        cap = 25 if k == 0 else TEXT
        s.draw(t.map(words(name, "barlow", cap, 380, cap / 2)), "#0b1c3a" if k == 0 else A_LIGHT)
    n = poly((16, 74), (36, 86), (16, 98))
    s.soft(n, "#000010", .4, 1.2, 0, 1.5)
    s.draw(n, "#d8540a")
    return s.done()


# ---------------------------------------------------------------- B  print
PAPER, BLACK, RED = "#f3ead9", "#14110e", "#f4552b"


def b_home(hours="10", minutes="09", battery="64 %", link="USB"):
    s = Screen(PAPER)
    s.fill(RED, 160, 0, 160, H)                    # the edge between paper and colour is the colon
    w, gap, h, t = 63, 8, 120, 24
    if hours is None:
        for x in (16, 87, 170, 241):
            s.fill(BLACK, x, 54, w, t)
    else:
        x = 150 - len(hours) * w - (len(hours) - 1) * gap       # 9:05 leaves the first place empty
        s.draw(figures(hours, x, 0, w, h, t, gap, False), BLACK)
        s.draw(figures(minutes, 170, 0, w, h, t, gap, False), BLACK)
    s.text(link, "bold", TEXT, 16, 156, BLACK)
    s.text(battery, "bold", TEXT, W - 16, 156, BLACK, "right")
    return s.done()


def b_light(value=65):
    s = Screen(PAPER)
    s.fill(RED, 0, 0, round(W * value / 100), H)
    s.draw(figures(str(value), 16, 0, 63, 120, 24, 8, False), BLACK)
    s.text("Brightness", "bold", TEXT, 16, 156, BLACK)
    return s.done()


def b_list(before="Notifications", now="Now playing", after="Timer"):
    s = Screen(PAPER)
    s.fill(RED, 0, 58, W, 56)
    s.text(before, "bold", TEXT, 16, 41, BLACK)
    s.text(now, "bold", 28, 16, 100, BLACK)
    s.text(after, "bold", TEXT, 16, 155, BLACK)
    return s.done()


# ---------------------------------------------------------------- C  sky
SKIES = {   # sky from top to bottom, ridges from far to near, the time, the text on the near hill, sun or moon
    "day": (("#7db7dc", "#a9d2e8", "#e6f0ea"), ("#a5c6d4", "#7fa9b8", "#4d8288", "#1f4f55"), "#123250", "#f4f1e4", "sun"),
    "dawn": (("#a9a4d6", "#e9b3c4", "#ffe0b8"), ("#cfadc9", "#ab8cb8", "#6c5a92", "#372f5e"), "#2b1a45", "#ffeedd", "low"),
    "dusk": (("#e08a8a", "#f7ab7c", "#ffd792"), ("#e09a82", "#c67a7a", "#74405f", "#3a2347"), "#2c0d29", "#ffe9cf", "set"),
    "night": (("#0a1636", "#1a2b5c", "#3d4f86"), ("#33447a", "#25345f", "#182445", "#0a1226"), "#f3ecd2", "#e6e4d4", "moon"),
    "rain": (("#3a4f62", "#465e70", "#587180"), ("#506976", "#435a67", "#33494f", "#1a2c31"), "#f5f3e8", "#f0f0e6", "none"),
}


def ridge(base, amp, seed, rough=1.0):
    """The upper edge of a range of hills across the screen, as a closed shape down to the bottom."""
    rnd = random.Random(seed)
    waves = [(rnd.uniform(.5, 1), f, rnd.uniform(0, 6.3)) for f in (1.1, 2.3, 4.1)] + [(.28 * rough, 9.7, rnd.uniform(0, 6)), (.14 * rough, 21, rnd.uniform(0, 6))]
    p = QPainterPath(QPointF(-2, H + 2))
    y = lambda x: base - amp * sum(a * math.sin(f * x / W * 6.283 / 1.6 + o) / (1 + i * .7) for i, (a, f, o) in enumerate(waves))
    for x in range(-2, W + 4, 2):
        p.lineTo(x, y(x))
    p.lineTo(W + 2, H + 2)
    p.closeSubpath()
    return p, y


def pine(x, y, h):
    p = QPainterPath()
    w = h * .42
    for i, (a, b, k) in enumerate(((0, .45, .55), (.22, .72, .8), (.46, 1.02, 1))):
        p = p.united(poly((x, y - h + h * a), (x + w / 2 * k, y - h + h * b), (x - w / 2 * k, y - h + h * b)))
    return p.united(rounded(x - h * .03, y - h * .06, h * .06, h * .12, 0))


def land(sky, light="sun", weather="cloud", pos=(258, 34)):
    (c0, c1, c2), hills, ink, text, _ = sky
    s = Screen(c0)
    s.fill(down((0, c0), (.45, c1), (.78, c2)), 0, 0, W, H)
    if light == "moon":
        rnd = random.Random(4)
        for _ in range(46):
            x, y = rnd.uniform(4, W - 4), rnd.uniform(3, 96)
            s.draw(circle(x, y, rnd.choice((.5, .6, .9))), "#ffffff", rnd.uniform(.4, .95))
        s.soft(circle(290, 26, 15), "#c9d4ff", .5, 12)
        s.draw(circle(290, 26, 12).subtracted(circle(284, 22, 11)), "#fbf3d6")
    elif light != "none":
        x, y = pos
        r = 17
        s.soft(circle(x, y, r + 12), "#fff3c8", .85, 16)
        s.draw(circle(x, y, r), "#fff6d2" if light == "sun" else "#fff0b8")
    return s, hills, ink, text


def c_home(when="day", time="10:09", battery="64 %", link="USB", weather="cloud", temp="4°"):
    sky = SKIES[when]
    pos = {"sun": (284, 25), "low": (58, 100), "set": (262, 98)}.get(sky[4], (0, 0))
    s, hills, ink, text = land(sky, sky[4], pos=pos)
    if weather == "cloud":
        c = {"day": "#ffffff", "dawn": "#ffe9e4", "dusk": "#ffd9b0", "night": "#53659c", "rain": "#8ea3ae"}[when]
        for x, y, k, a in ((-12, 31, 1.0, .8), (88, 20, .62, .6), (238, 33, .78, .95)):
            s.draw(cloud(x, y, k), c, a if when != "night" else a * .5)
    if weather == "rain":
        for x, y, k in ((-20, 26, 1.7), (70, 20, 1.6), (150, 27, 1.8), (240, 22, 1.7)):
            s.draw(cloud(x, y, k), "#33475a", .85)
    far, _ = ridge(92, 15, 11, 1.6)
    s.draw(far, down((0, hills[0]), (1, lerp(hills[0], sky[0][2], .55)), y0=78, y1=125))
    mid, _ = ridge(106, 9, 23)
    s.draw(mid, down((0, hills[1]), (1, lerp(hills[1], sky[0][2], .35)), y0=95, y1=135))
    cap = 76
    s.draw(words(time, "ubuntu", cap, 160, 113, "centre"), ink)        # the time stands between the hills
    near, edge = ridge(118, 6, 37)
    s.draw(near, down((0, hills[2]), (1, lerp(hills[2], hills[3], .6)), y0=108, y1=140))
    front, edge = ridge(130, 4, 52)
    rnd = random.Random(9)
    trees = QPainterPath()
    for x in (3, 13, 24, 35, 284, 294, 304, 315):
        trees = trees.united(pine(x, edge(x) + 3, rnd.uniform(15, 27)))
    s.draw(trees.united(front), hills[3])
    y = edge(112) + 1                              # someone lives there: the window is lit from dusk to dawn
    s.draw(poly((101, y - 9), (112, y - 17), (123, y - 9)), "#c8553d" if when == "day" else lerp("#c8553d", hills[3], .55))
    s.draw(rounded(103.5, y - 9.5, 17, 11, 0), "#f4ecd8" if when == "day" else lerp("#f4ecd8", hills[3], .62))
    lit = when not in ("day", "dawn")
    if lit:
        s.soft(rounded(108, y - 8, 7, 7, 0), "#ffc850", .9, 5)
    s.draw(rounded(109, y - 7.5, 6, 5.5, 0), "#ffd873" if lit else hills[3])
    if weather == "rain":
        rnd = random.Random(2)
        for _ in range(60):
            x, y = rnd.uniform(0, W), rnd.uniform(28, 122)
            p = QPainterPath(QPointF(x, y))
            p.lineTo(x - 3, y + 9)
            s.line(p, "#dfeaf0", .9, .42)
    s.text(link, "ubuntu", TEXT, 16, 158, text)
    if temp:
        a, b = 16 + width(link, "ubuntu", TEXT), W - 16 - width(battery, "ubuntu", TEXT)
        s.text(temp, "ubuntu", TEXT, (a + b) / 2, 158, text, "centre")
    s.text(battery, "ubuntu", TEXT, W - 16, 158, text, "right")
    return s.done()


def c_light(value=65):
    """The value is how high the sun stands; the land gets lighter with it."""
    k = value / 100
    a, b = SKIES["dawn"], SKIES["day"]
    m = min(1, k * 1.25)
    sky = (tuple(lerp(u, v, m) for u, v in zip(a[0], b[0])), tuple(lerp(u, v, m) for u, v in zip(a[1], b[1])), lerp(a[2], b[2], m), lerp(a[3], b[3], m), "sun")
    y = 124 - 92 * k
    s, hills, ink, text = land(sky, "sun", pos=(78, y))
    for i in range(1, 11):                         # the path of the sun, one mark for each tenth
        yy = 124 - 9.2 * i
        if abs(yy - y) > 21:
            s.draw(rounded(72, yy - 1, 12, 2, 1), ink, .55)
    far, _ = ridge(106, 11, 11, 1.6)
    s.draw(far, down((0, hills[0]), (1, lerp(hills[0], sky[0][2], .55)), y0=90, y1=130))
    s.draw(words("%d" % value, "ubuntu", 76, W - 16, 113, "right"), ink)
    near, _ = ridge(120, 6, 37)
    s.draw(near, down((0, hills[2]), (1, lerp(hills[2], hills[3], .6)), y0=110, y1=140))
    front, edge = ridge(131, 4, 52)
    trees = QPainterPath()
    for x, h in ((4, 24), (15, 17), (27, 26), (290, 20), (302, 25), (314, 16)):
        trees = trees.united(pine(x, edge(x) + 3, h))
    s.draw(trees.united(front), hills[3])
    s.text("Brightness", "ubuntu", TEXT, 160, 159, text, "centre")
    return s.done()


def c_list(before="Notifications", now="Now playing", after="Timer"):
    """Three ranges of hills, one name on each; the chosen one lies in the sun."""
    s = Screen("#a9d2e8")
    s.fill(down((0, "#8cc2e2"), (.3, "#d9ecec")), 0, 0, W, H)
    a, _ = ridge(14, 5, 71)
    s.draw(a, down((0, "#8fb9c9"), (1, "#bcd8dc"), y0=6, y1=70))
    b, eb = ridge(64, 6, 37)
    s.soft(b, "#0d3340", .35, 5, 0, -3)
    s.draw(b, down((0, "#ffd36e"), (1, "#f3a94a"), y0=56, y1=122))
    c, ec = ridge(121, 5, 52)
    trees = QPainterPath()
    for x, h in ((264, 10), (275, 15), (287, 11), (299, 16), (312, 13)):
        trees = trees.united(pine(x, ec(x) + 3, h))
    s.draw(trees.united(c), down((0, "#24585c"), (1, "#153e44"), y0=112, y1=H))
    s.text(before, "ubuntu", TEXT, 18, 47, "#123250")
    s.text(now, "ubold", 26, 18, 104, "#3a1f05")
    s.text(after, "ubuntu", TEXT, 18, 157, "#f4f1e4")
    return s.done()


# ---------------------------------------------------------------- D  tiles
INK = "#1a1440"
D = dict(blue="#2b35c9", sky="#74c8f2", pink="#ff86b3", yellow="#ffc62e", orange="#ff9a1f", red="#ff7452", redder="#f4502f",
         green="#5fd08c", leaf="#c9f0c6", violet="#5a2a9e", cream="#fff0d4", white="#ffffff")


def d_weather(s, x, y, w, h, temp, cap=36):
    s.fill(D["sky"], x, y, w, h)
    s.p.save()
    s.p.setClipRect(QRectF(x, y, w, h))
    s.draw(circle(x + w - 20, y + 16, 34), D["yellow"])
    s.draw(cloud(x + w - 70, y + h + 1, 1.35), "#ffffff")
    s.p.restore()
    s.text(temp, "bold", cap, x + 12, y + (h + cap) / 2, INK)


def d_cover(s, x, y, n):
    """An invented record cover."""
    s.fill("#1d6f7a", x, y, n, n)
    s.p.save()
    s.p.setClipRect(QRectF(x, y, n, n))
    s.draw(circle(x + n * .68, y + n * .34, n * .19), "#ffd9a0")
    s.fill("#134b5c", x, y + n * .66, n, n * .34)
    s.draw(poly((x + n * .16, y + n * .62), (x + n * .84, y + n * .62), (x + n * .68, y + n * .82), (x + n * .32, y + n * .82)), "#fff4e2")
    s.draw(poly((x + n * .5, y + n * .2), (x + n * .5, y + n * .6), (x + n * .24, y + n * .6)), "#fff4e2")
    s.p.restore()


def gauge(s, x, y, w, h, k, low, high):
    """The tile itself is the gauge."""
    s.fill(low, x, y, w, h)
    s.fill(high, x, y, round(w * k), h)


def d_home(time="10:09", battery=64, link="USB", layer="1", pc=True, song="Night Owl"):
    s = Screen(D["blue"])
    if pc:
        a, r1, r2 = 190, 78, 125
        s.text(time, "bold", 48, a / 2 + 2, 63, "#ffffff", "centre")
        d_weather(s, a, 0, W - a, r1, "4°")
        s.fill(D["pink"], 0, r1, a, r2 - r1)
        if song:
            d_cover(s, 0, r1, r2 - r1)
            s.text(song, "narrow", TEXT, 54, r1 + 36, INK)
        else:
            s.text("Thu 24 Dec", "narrow", TEXT, 16, r1 + 36, INK)
        for y, h, name, v, lo, hi in ((r1, r2 - r1, "CPU", 56, D["yellow"], D["orange"]), (r2, H - r2, "GPU", 61, D["red"], D["redder"])):
            gauge(s, a, y, W - a, h, v / 100, lo, hi)
            base = y + 36 if y == r1 else 158
            s.text(name, "narrow", TEXT, a + 8, base, INK)
            s.text("%d°" % v, "narrow", TEXT, W - 11, base, INK, "right")
        base = 158
        s.fill(D["violet"], 0, r2, 82, H - r2)
        s.text(link, "narrow", TEXT, 16, base, "#ffffff")
        gauge(s, 82, r2, 74, H - r2, battery / 100, D["leaf"], D["green"])
        s.text("%d%%" % battery if battery < 100 else "100", "narrow", TEXT, 119, base, INK, "centre")
        s.fill(D["cream"], 156, r2, a - 156, H - r2)
        s.text(layer, "bold", TEXT, 173, base, INK, "centre")
    else:                                          # the PC says nothing: its tiles go, the others grow
        s.text(time, "bold", 78, 160, 95, "#ffffff", "centre")
        y, base = 114, 156
        s.fill(D["violet"], 0, y, 86, H - y)
        s.text(link, "narrow", TEXT, 16, base - 2, "#ffffff")
        gauge(s, 86, y, 82, H - y, battery / 100, D["leaf"], D["green"])
        s.text("%d%%" % battery if battery < 100 else "100", "narrow", TEXT, 127, base - 2, INK, "centre")
        s.fill(D["cream"], 168, y, 40, H - y)
        s.text(layer, "bold", TEXT, 188, base - 2, INK, "centre")
        s.fill(D["yellow"], 208, y, W - 208, H - y)
        s.text("Thu 24", "narrow", TEXT, W - 16, base - 2, INK, "right")
    return s.done()


def d_light(value=65):
    s = Screen(D["blue"])
    shades = [D["violet"], "#8a3fb8", "#c04fc0", D["pink"], D["red"], D["orange"], D["yellow"]]
    for i in range(20):                            # twenty strips, one for each press
        k = i / 19 * (len(shades) - 1)
        c = lerp(shades[int(k)], shades[min(len(shades) - 1, int(k) + 1)], k - int(k))
        h = 14 + round(i * i * .36 + i)
        s.fill(c if i < round(value / 5) else "#1d2496", i * 16, H - h, 16, h)
    s.text("%d" % value, "bold", 78, 16, 98, "#ffffff")
    sun(s, 16 + width("%d" % value, "bold", 78) + 32, 36, 9, D["yellow"])
    return s.done()


def d_icon(s, kind, cx, cy, c, back):
    """Twelve signs, 28 x 28 each."""
    x, y = cx - 14, cy - 14
    bar = lambda a, b, w, h, r=1.5: s.draw(rounded(x + a, y + b, w, h, r), c)
    if kind == "home":
        s.draw(poly((x + 14, y + 1), (x + 28, y + 14), (x + 24, y + 14), (x + 24, y + 27), (x + 4, y + 27), (x + 4, y + 14), (x, y + 14)), c); s.draw(rounded(x + 11, y + 17, 6, 10, 0), back)
    elif kind == "picture":
        bar(0, 3, 28, 22, 3); s.draw(circle(x + 8, y + 10, 2.8), back); s.draw(poly((x + 4, y + 21), (x + 12, y + 14), (x + 15, y + 17), (x + 19, y + 11), (x + 25, y + 21)), back)
    elif kind == "system":
        bar(5, 5, 18, 18, 2.5); s.draw(rounded(x + 10, y + 10, 8, 8, 1), back)
        for k in (8, 13, 18):
            bar(k, 0, 2.4, 6, .5); bar(k, 22, 2.4, 6, .5); bar(0, k, 6, 2.4, .5); bar(22, k, 6, 2.4, .5)
    elif kind == "weather":
        s.draw(cloud(x, y + 24, .47), c)
    elif kind == "bell":
        p = QPainterPath(QPointF(x + 4, y + 21)); p.cubicTo(x + 9, y + 16, x + 3, y + 3, x + 14, y + 2); p.cubicTo(x + 25, y + 3, x + 19, y + 16, x + 24, y + 21); p.closeSubpath()
        s.draw(p, c); s.draw(circle(x + 14, y + 24, 3.3), c)
    elif kind == "note":
        s.draw(circle(x + 6.5, y + 22.5, 5), c); s.draw(circle(x + 21.5, y + 19.5, 5), c); bar(8.5, 5, 3, 18, 0); bar(23.5, 2, 3, 18, 0); s.draw(poly((x + 8.5, y + 5), (x + 26.5, y + 1), (x + 26.5, y + 7), (x + 8.5, y + 11)), c)
    elif kind == "timer":
        bar(10, 0, 8, 3.5, 1); s.draw(circle(cx, cy + 2, 12), c); s.draw(rounded(cx - 1.4, cy - 6, 2.8, 9.4, 1.4), back)
    elif kind == "pet":
        s.draw(circle(cx, cy + 3, 11).united(poly((x + 3, y + 1), (x + 12, y + 8), (x + 4, y + 16))).united(poly((x + 25, y + 1), (x + 16, y + 8), (x + 24, y + 16))), c)
        s.draw(circle(cx - 4.4, cy + 2, 1.9), back); s.draw(circle(cx + 4.4, cy + 2, 1.9), back)
    elif kind == "spectrum":
        for i, h in enumerate((9, 18, 27, 14, 21)):
            bar(1 + i * 5.6, 27 - h, 3.8, h, 1)
    elif kind == "calendar":
        bar(2, 4, 24, 23, 2.5); s.draw(rounded(x + 5, y + 11, 18, 13, 1), back); bar(7, 0, 3, 7, 1); bar(18, 0, 3, 7, 1); bar(15, 17, 5, 4, .5)
    elif kind == "layers":
        for i in (2, 1, 0):
            q = poly((cx, y + 1 + i * 6), (x + 28, y + 8 + i * 6), (cx, y + 15 + i * 6), (x, y + 8 + i * 6)); s.line(q, back, 2.4); s.draw(q, c)
    elif kind == "link":
        for dx in (-5.5, 5.5):
            s.line(rounded(cx + dx - 7.5, cy - 5, 15, 10, 5), c, 3.2)


def d_list(chosen=5, name="Now playing"):
    kinds = ("home", "picture", "system", "weather", "bell", "note", "timer", "pet", "spectrum", "calendar", "layers", "link")
    colours = (D["blue"], D["cream"], D["yellow"], D["sky"], D["red"], D["pink"], D["green"], D["orange"], D["violet"], D["leaf"], "#38b6b0", "#b79cf5")
    s = Screen(INK)
    xs = [round(i * W / 6) for i in range(7)]
    for i, (k, c) in enumerate(zip(kinds, colours)):
        x, y = xs[i % 6], (i // 6) * 58
        on = i == chosen
        dark = c in (D["blue"], D["violet"])
        back = flat(INK if on else c)
        s.fill(back, x, y, xs[i % 6 + 1] - x, 58)
        mx = (x + xs[i % 6 + 1]) / 2 + (3 if i % 6 == 0 else -3 if i % 6 == 5 else 0)
        d_icon(s, k, mx, y + (31 if i < 6 else 29), (lerp(c, "#ffffff", .45) if dark else c) if on else "#ffffff" if dark else INK, back)
    s.fill(colours[chosen], 0, 116, W, 56)
    s.text(name, "bold", 28, 16, 157, "#ffffff" if colours[chosen] in (D["blue"], D["violet"]) else INK)
    return s.done()


# ---------------------------------------------------------------- E  split flap
E_CASE, E_TEXT, E_YEL = "#eeb12c", "#f6f1e6", "#ffd24a"


def e_case():
    s = Screen(E_CASE)
    s.fill(down((0, "#f8c64c"), (.12, "#efb231"), (.85, "#e2a01f"), (1, "#c98a12")), 0, 0, W, H)
    return s


def flap(s, x, y, w, h, content, r=5, c=E_TEXT, card="#2a2826", turn=None):
    """One card in its well. content(clip) draws the lettering. turn = (new content, 0..1): the upper half falling."""
    well = rounded(x - 3, y - 3, w + 6, h + 6, r + 2.5)
    s.draw(well, down((0, "#5c3d04"), (.5, "#7a5208"), (1, "#8f6310"), y0=y - 3, y1=y + h + 3))
    s.line(rounded(x - 3, y - 2, w + 6, h + 6, r + 2.5), "#ffe39a", 1, .55)
    s.draw(well, "#1a1206", .75)
    mid = y + h / 2
    for i in (2, 1):                               # the cards behind
        s.draw(rounded(x + i * .8, y + 2, w - i * 1.6, h - 2 + i * 1.6, r), lerp(card, "#0c0b0a", .35 * i))
    top, bottom = QRectF(x - 1, y - 1, w + 2, h / 2 + .2), QRectF(x - 1, mid + .8, w + 2, h / 2 + 2)

    def half(rect, a, b, y0, y1, what):
        s.p.save()
        s.p.setClipRect(rect)
        s.draw(rounded(x, y, w, h, r), down((0, a), (1, b), y0=y0, y1=y1))
        what(s)
        s.p.restore()
    light, dark = lerp(card, "#ffffff", .16), lerp(card, "#000000", .28)
    if turn is None:
        half(top, card, dark, y, mid, content)
        half(bottom, light, card, mid, y + h, content)
    else:
        new, k = turn
        half(top, card, dark, y, mid, new)         # the new upper half is already there, the old lower half still
        half(bottom, light, card, mid, y + h, content)
        s.p.save()                                 # the falling card, shorter the further it has come
        s.p.setClipRect(QRectF(x - 1, y - 6, w + 2, h / 2 + 6))
        s.p.translate(0, mid)
        s.p.scale(1, 1 - k)
        s.p.translate(0, -mid)
        s.p.setClipRect(top, Qt.ClipOperation.IntersectClip)
        s.draw(rounded(x, y, w, h, r), down((0, light), (1, dark), y0=y, y1=mid))
        content(s)
        s.draw(rounded(x, y, w, h, r), "#000000", .35 * k)
        s.p.restore()
    k = 1 if h > 60 else .5                        # small cards: a fine seam, so that it does not cut the letters
    s.fill(QBrush(colour("#0b0a09", 1 if k == 1 else .7)), x, round(mid) - k, w, 2 * k)
    if k == 1:
        s.fill(QBrush(colour("#ffffff", .22)), x + 1, round(mid) + 1, w - 2, .7)
    for px in (x - .5, x + w - 3.5) if k == 1 else (x - 1.5, x + w - 1.5):          # the pins it turns on
        s.draw(rounded(px, mid - 5 * k - 1, 4 if k == 1 else 3, 10 * k + 2, 1), down((0, "#d8d4cc"), (1, "#6d6a64"), y0=mid - 5, y1=mid + 5))


def fl_text(t, kind, cap, x, base, c=E_TEXT):
    return lambda s: s.text(t, kind, cap, x, base, c, "centre")


def e_home(time="1009", battery="64 %", link="USB", turn=None):
    s = e_case()
    y, h, w = 12, 112, 63
    for i, x in enumerate((14, 86, 171, 243)):
        t = None
        if turn and i == 3:
            t = (fl_text(turn[0], "bold", 80, x + w / 2, y + h / 2 + 40), turn[1])
        flap(s, x, y, w, h, fl_text(time[i], "bold", 80, x + w / 2, y + h / 2 + 40), turn=t)
    a, b = width(link, "bold", TEXT) + 18, width(battery, "bold", TEXT) + 18
    flap(s, 14, 133, a, 32, fl_text(link, "bold", TEXT, 14 + a / 2, 161), 3.5)
    flap(s, 306 - b, 133, b, 32, fl_text(battery, "bold", TEXT, 306 - b / 2, 161), 3.5)
    return s.done()


def e_light(value=65):
    s = e_case()
    y, h, t = 14, 144, str(value)
    w, step, kind = (45, 53, "narrow") if value == 100 else (69, 78, "bold")
    for i in range(max(2, len(t))):                # below ten the first card is blank
        x, c = 14 + i * step, t.rjust(2)[i]
        flap(s, x, y, w, h, fl_text(c, kind, 72 if value == 100 else 92, x + w / 2, y + h / 2 + (36 if value == 100 else 46)))
    n = round(value / 5)
    for i in range(20):                            # twenty discs; the turned ones show their bright side
        cx, cy = 188 + (i % 4) * 32, 156 - 14 - (i // 4) * 28.4
        on = i < n
        s.draw(circle(cx, cy, 13), "#3a2703", .9)
        s.line(circle(cx, cy + .7, 13), "#ffe9ae", .8, .6)
        p = circle(cx, cy, 11)
        s.draw(p, down((0, "#fffdf2"), (1, "#f1dfae"), y0=cy - 11, y1=cy + 11) if on else down((0, "#1f1d1b"), (1, "#383431"), y0=cy - 11, y1=cy + 11))
    return s.done()


def e_list(before="Notifications", now="Now playing", after="Timer"):
    s = e_case()
    for name, y, h, cap, card, c in ((before, 9, 40, TEXT, "#2a2826", E_TEXT), (now, 60, 52, 26, "#f4ecd8", "#1b1815"), (after, 123, 40, TEXT, "#2a2826", E_TEXT)):
        x, w = 14, 292
        flap(s, x, y, w, h, lambda s, name=name, cap=cap, y=y, h=h, c=c: s.text(name, "bold", cap, x + 16, y + h / 2 + cap / 2, c), 4.5, c, card)
    return s.done()


# ---------------------------------------------------------------- F  colour field
F_INK = "#2a0a30"
FIELDS = {   # frame, empty part, full part, seam
    "USB": ("#cc3c66", "#ec7a8c", "#ffc27a", "#ffd9a2"), "BT 1": ("#5a5fd0", "#97a6f4", "#bfe6ff", "#eafaff"),
    "2.4G": ("#2f9e96", "#7fd0b4", "#e2f39a", "#fbffd8"), "light": ("#c9803a", "#eab26c", "#ffe9a0", "#fff3c4"),
}


def field(colours, k):
    """Two glowing fields without a hard edge; the lower one stands as high as the value."""
    frame, empty, full, seam = colours
    s = Screen(frame)
    y = H * (1 - k)
    s.fill(down((0, empty), (max(.001, min(.98, (y - 30) / H)), empty), (min(.985, max(.002, (y + 12) / H)), seam), (min(.99, max(.003, (y + 62) / H)), full), (1, full)), 0, 0, W, H)
    edge = QPainterPath()
    edge.addRect(QRectF(-40, -40, W + 80, H + 80))
    s.soft(edge.subtracted(rounded(5, 5, W - 10, H - 10, 26)), frame, 1, 11)
    return s


def f_home(time="1009", battery=64, link="USB", word=None):
    s = field(FIELDS[link], battery / 100)
    if word:                                       # only when something changes
        s.text(word, "ubold", 60, 160, 116, F_INK, "centre")
        return s.done()
    w, h, t = 61, 134, 20
    if battery <= 15:
        h = 104
        s.text("%d %%" % battery, "ubold", TEXT, 160, 157, F_INK, "centre")
    y = (H - h) / 2 if battery > 15 else 17
    p = figures(time[:2], 20, y, w, h, t, 5, True)
    p.addPath(figures(time[2:], 173, y, w, h, t, 5, True))
    s.soft(p, F_INK, .22, 5)
    s.draw(p, F_INK)
    return s.done()


def f_light(value=65):
    s = field(FIELDS["light"], value / 100)
    n = str(value)
    w = 74
    x = 160 - (len(n) * w + (len(n) - 1) * 10) / 2
    p = figures(n, x, 19, w, 134, 23, 10, True)
    s.soft(p, F_INK, .22, 5)
    s.draw(p, F_INK)
    return s.done()


def f_list(before="Notifications", now="Now playing", after="Timer"):
    s = Screen("#ff9d86")
    a, b, c = "#ff8f7c", "#ffd0dd", "#a99cf0"
    s.fill(down((0, a), (.17, a), (.42, b), (.58, b), (.83, c), (1, c)), 0, 0, W, H)
    glow = rounded(-30, 62, W + 60, 48, 20)
    s.soft(glow, "#ffffff", .7, 12)
    s.text(before, "ubuntu", TEXT, 160, 41, F_INK, "centre")
    s.text(now, "ubold", 26, 160, 99, F_INK, "centre")
    s.text(after, "ubuntu", TEXT, 160, 155, F_INK, "centre")
    return s.done()


# ---------------------------------------------------------------- sheets
NAMES = (("A", "Watch face"), ("B", "Print"), ("C", "Sky"), ("D", "Tiles"), ("E", "Split flap"), ("F", "Colour field"))
MAIN = {"A": (a_home, a_light, a_list), "B": (b_home, b_light, b_list), "C": (c_home, c_light, c_list),
        "D": (d_home, d_light, d_list), "E": (e_home, e_light, e_list), "F": (f_home, f_light, f_list)}


def sheet(rows, scale, path, side=0, heads=(), notes=None, back="#e4e6e8"):
    gap, top = 12 * scale, (26 * scale if heads else 0)
    foot = 20 * scale if notes else 0
    cols = max(len(r) for r in rows)
    im = Image.new("RGB", (side + cols * (W * scale + gap) + gap, top + len(rows) * (H * scale + gap + foot) + gap), back)
    labels = []
    for j, r in enumerate(rows):
        for i, p in enumerate(r):
            x, y = side + gap + i * (W * scale + gap), top + gap + j * (H * scale + gap + foot)
            im.paste(p.resize((W * scale, H * scale), Image.Resampling.NEAREST), (x, y))
            if notes:
                labels.append((notes[j][i], "barlow", 9 * scale, x, y + H * scale + 14 * scale))
        if side:
            y = top + gap + j * (H * scale + gap + foot) + H * scale // 2
            labels += [(NAMES[j][0], "bold", 90, 30, y + 18), (NAMES[j][1], "barlow", 24, 30, y + 66)]
    for i, h in enumerate(heads):
        labels.append((h, "barlow", 11 * scale, side + gap + i * (W * scale + gap), 24 * scale))
    q = QImage(im.tobytes(), im.width, im.height, im.width * 3, QImage.Format.Format_RGB888).copy()
    p = QPainter(q)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    for t, kind, cap, x, base in labels:
        p.fillPath(words(t, kind, cap, x, base), QColor("#1c1f22"))
    p.end()
    q.save(path)


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else OUT
    only = sys.argv[2] if len(sys.argv) > 2 else ""
    os.makedirs(out, exist_ok=True)
    if only:                                       # while drawing: one option, enlarged
        sheet([[f() for f in MAIN[only]]], 2, os.path.join(out, "try-%s.png" % only))
        sys.exit()
    rows = [[f() for f in MAIN[k]] for k, _ in NAMES]
    for (k, _), r in zip(NAMES, rows):
        r[0].resize((W * 4, H * 4), Image.Resampling.NEAREST).save(os.path.join(out, "home-%s-4x.png" % k.lower()))
    sheet(rows, 2, os.path.join(out, "overview-2x.png"), 260, ("Home", "Brightness", "Page list"))
    sheet([[r[0] for r in rows[:3]], [r[0] for r in rows[3:]]], 1, os.path.join(out, "homes-1x.png"))
    more = [[("C at dawn", c_home("dawn", "7:52")), ("C at dusk", c_home("dusk", "16:05")), ("C at night", c_home("night", "22:48"))],
            [("C in the rain", c_home("rain", weather="rain")), ("C, PC app closed", c_home(weather=None, temp=None)), ("D, PC app closed", d_home(pc=False))],
            [("D, no song", d_home(song=None)), ("E, a card falling, 10:08 to 10:09", e_home(turn=("9", .42), time="1008")), ("F on Bluetooth", f_home(link="BT 1"))],
            [("F on 2.4 GHz", f_home(link="2.4G")), ("F just after a change", f_home(link="BT 1", word="BT 1")), ("F, battery 9 %", f_home(battery=9))]]
    sheet([[p for _, p in r] for r in more], 2, os.path.join(out, "more-states-2x.png"), notes=[[n for n, _ in r] for r in more])
