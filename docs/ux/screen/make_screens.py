# SPDX-License-Identifier: GPL-3.0-or-later
"""Pictures for docs/ux-screen-first.md: the proposed look of the keyboard's small screen, with example data.

    python make_screens.py            # writes docs/images/ux/screen-*.png

Drawn as the screen could draw it: 320 x 172 pixels, letters prepared with 16 levels of edge smoothing, every colour
rounded to the panel's 16 bits (5 red, 6 green, 5 blue) and back. A mockup only: no line of this runs on the keyboard.
Needs PySide6 6.7 or later (equally wide figures) and Pillow. Letters: Barlow, SIL Open Font License."""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PIL import Image, ImageChops
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QFontMetricsF, QGuiApplication, QImage, QPainter, QPainterPath, QPen, QPolygonF

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(ROOT, "docs", "images", "ux")
FONTS = os.path.join(ROOT, "pc-app", "openzoom_qt", "qml", "bench", "fonts")
W, H, SS = 320, 172, 8
MM = 20 / 172                            # one pixel, up and down: the lit area is 35 x 20 mm, measured by the owner

# the app's dark colours (qml/bench/Ui.qml); black instead of its grey, because the panel cannot be darker than black
BLACK, INK, DIM, UNLIT, LAMP, BAD = "#000000", "#eceeed", "#a5adaf", "#4b5254", "#8fcfba", "#ffaca4"
QUIET = "#7f878a"                        # menu rows that are not chosen: between the two
EDGE = 16                                # nothing nearer to the glass edge
BIG, TEXT, R = 76, 26, 9                 # heights of a capital (the main value, everything else); the lamp, always the same one

app = QGuiApplication(sys.argv[:1])
FAMILY = QFontDatabase.applicationFontFamilies(QFontDatabase.addApplicationFont(os.path.join(FONTS, "Barlow-Medium.ttf")))[0]


def font(cap):
    f = QFontDatabase.font(FAMILY, "Medium", 10)
    f.setPixelSize(round(cap / 0.7 * SS))          # Barlow's capitals are 0.7 of the size
    f.setFeature(QFont.Tag("tnum"), 1)             # figures equally wide
    f.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    return f


def width(s, cap):
    return QFontMetricsF(font(cap)).horizontalAdvance(s) / SS


class Screen:
    def __init__(self):
        self.im = Image.new("RGB", (W, H), BLACK)

    def _stamp(self, colour, paint):
        q = QImage(W * SS, H * SS, QImage.Format.Format_Grayscale8)
        q.fill(0)
        p = QPainter(q)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("white"))
        paint(p)
        p.end()
        mask = Image.frombuffer("L", (W * SS, H * SS), q.constBits(), "raw", "L", q.bytesPerLine(), 1).resize((W, H), Image.Resampling.BOX)
        mask = mask.point([round(round(v / 17) * 17) for v in range(256)])           # 16 levels, as the prepared letters have
        self.im.paste(Image.new("RGB", (W, H), colour), (0, 0), mask)

    def text(self, x, base, s, cap, colour=INK, align="left"):
        f, w = font(cap), width(s, cap)
        x = round(x - (w if align == "right" else w / 2 if align == "centre" else 0))
        path = QPainterPath()
        path.addText(QPointF(x * SS, base * SS), f, s)
        self._stamp(colour, lambda p: p.drawPath(path))
        return x, x + w

    def lamp(self, cx, cy, r, colour=LAMP, full=True):
        """The diamond of the keyboard's lamps; full = yes or chosen, empty = no."""
        def poly(k):
            return QPolygonF([QPointF((cx + a * k + .5) * SS, (cy + b * k + .5) * SS) for a, b in ((0, -1), (1, 0), (0, 1), (-1, 0))])

        def paint(p):
            p.drawPolygon(poly(r))
            if not full:
                p.setBrush(QColor("black"))
                p.drawPolygon(poly(r - 3.2))
        self._stamp(colour, paint)

    def mark(self, x, y, w, h, colour):
        self.im.paste(colour, (x, y, x + w, y + h))

    def bolt(self, x, y, colour):                  # 14 x 26, on whole pixels
        pts = [(9, 0), (0, 15), (6, 15), (4, 26), (14, 10), (8, 10)]
        self._stamp(colour, lambda p: p.drawPolygon(QPolygonF([QPointF((x + a) * SS, (y + b) * SS) for a, b in pts])))

    def sun(self, cx, cy, colour):
        """Core and eight marks; the marks are those of the scale."""
        def paint(p):
            p.drawEllipse(QPointF((cx + .5) * SS, (cy + .5) * SS), 11 * SS, 11 * SS)
            p.translate((cx + .5) * SS, (cy + .5) * SS)
            for _ in range(8):
                p.drawRect(-3 * SS // 2, -27 * SS, 3 * SS, 9 * SS)
                p.rotate(45)
        self._stamp(colour, paint)

    def done(self):
        """Through the panel's 16 bits and back."""
        def cut(v, bits):
            n = v >> (8 - bits)
            return n << (8 - bits) | n >> (2 * bits - 8)
        r, g, b = self.im.split()
        return Image.merge("RGB", (r.point([cut(v, 5) for v in range(256)]), g.point([cut(v, 6) for v in range(256)]), b.point([cut(v, 5) for v in range(256)])))


def home(clock="13:07", place="USB", battery=64, charging=False):
    """place: the link in use; while Caps Lock or another layer is on, that stands there."""
    s = Screen()
    known = clock is not None
    base, gap = 23 + BIG, 21                       # gap: middle of the colon to the figures
    cell = width("0", BIG)
    left, right = 160 - gap - 2 * cell, 160 + gap
    if known:
        hours, minutes = clock.split(":")
        s.text(left + (2 - len(hours)) * cell, base, hours, BIG)
        s.text(right, base, minutes, BIG)
    else:
        for x in (left, left + cell, right, right + cell):
            s.mark(round(x + 11), base - BIG // 2 - 3, round(cell - 22), 7, UNLIT)
    for up in (22, 54):                            # the colon: two lamps, full while the time is known
        s.lamp(159, base - up, R, LAMP if known else UNLIT, known)
    foot = H - EDGE - 1
    s.lamp(EDGE + 9, foot - 13, R)
    s.text(EDGE + 27, foot, place, TEXT, DIM)
    low = battery is not None and battery <= 15 and not charging
    x, _ = s.text(W - EDGE, foot, "--" if battery is None else "%d %%" % battery, TEXT, BAD if low else DIM, "right")
    if charging:
        s.bolt(x - 21, foot - 26, LAMP)
    return s.done()


def adjust(value=65):
    s = Screen()
    base = 23 + BIG
    s.sun(EDGE + 28, base - BIG // 2, DIM)
    x, _ = s.text(W - EDGE, base, "%", TEXT, DIM, "right")
    s.text(x - 8, base, "%d" % value, BIG, INK, "right")
    n = value // 5                                 # twenty marks, one for each press of the key
    for i in range(1, 21):
        x = 26 + (i - 1) * 14
        if i == n:
            s.lamp(x + 1, 143, R)
        else:
            s.mark(x, 134, 3, 19, INK if i < n else UNLIT)
    return s.done()


def menu(before="Weather", now="Notifications", after="Now playing"):
    s = Screen()
    for text, base, colour in ((before, 47, QUIET), (now, 99, INK), (after, 151, QUIET)):
        s.text(45, base, text, TEXT, colour)
    s.lamp(EDGE + 9, 86, R)
    return s.done()


def sheet(rows, scale, path, gap=24, back="#26292b"):
    cols = max(len(r) for r in rows)
    im = Image.new("RGB", (cols * W * scale + (cols + 1) * gap, len(rows) * (H * scale + gap) + gap), back)
    for j, r in enumerate(rows):
        for i, p in enumerate(r):
            im.paste(p.resize((W * scale, H * scale), Image.Resampling.NEAREST), (gap + i * (W * scale + gap), gap + j * (H * scale + gap)))
    im.save(path)


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else OUT
    os.makedirs(out, exist_ok=True)
    for name, im in (("home", home()), ("adjust", adjust()), ("menu", menu())):
        im.save(os.path.join(out, "screen-%s-1x.png" % name))
        im.resize((W * 4, H * 4), Image.Resampling.NEAREST).save(os.path.join(out, "screen-%s-4x.png" % name))
    sheet([[home(), adjust(), menu()],
           [home("20:48", "2.4G", 100), adjust(100), menu("Status", "System monitor", "Weather")],
           [home("11:11", "Caps", 9), adjust(5), menu("Notifications", "Audio spectrum", "Calendar")],
           [home(None, "BT1", None), home("9:05", "USB", 82, charging=True), menu("Calendar", "Connections", "Status")]], 2, os.path.join(out, "screen-all.png"))
    for what, cap in (("time, value", BIG), ("other text", TEXT)):
        print("%-11s capitals %2d px = %.1f mm" % (what, cap, cap * MM))
    room = W - 45 - EDGE
    for t in ("Status", "Picture", "System monitor", "Weather", "Notifications", "Now playing", "Timer", "Typing pet", "Audio spectrum", "Calendar", "Layers", "Connections"):
        print("%-16s %3.0f of %d px" % (t, width(t, TEXT), room))
    print("foot of the home screen, widest: %.0f of %d px" % (27 + width("Win lock", TEXT) + 21 + width("100 %", TEXT), W - 2 * EDGE))
