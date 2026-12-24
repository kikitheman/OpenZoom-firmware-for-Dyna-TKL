# SPDX-License-Identifier: GPL-3.0-or-later
"""The two pictures of docs/ux-screen-menus.md: the menu tree, and the prototype's transition frame by frame.

    python make_menus.py tree                      # menu-tree.png
    python make_menus.py film <folder>             # filmstrip.png, from open.raw, half.raw and theme.raw of firmware/screen/app/test/menu_host.c"""
import os
import sys

from make_options import words, QColor, QImage, QPainter
from PIL import Image
from PySide6.QtCore import QRectF
from PySide6.QtGui import QPen

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "images", "ux", "screen-menus")
INK, SOFT, LINE, GREEN = "#1c1f22", "#5d666b", "#9aa3a7", "#2d7a62"

PAGES = (("Home", "the theme, or the built-in one"), ("Picture", "the picture you sent"), ("Theme page 2 to 8", "if the theme has them"),
         ("System", "if switched on in the app"), ("Weather", "if switched on"), ("Notifications", "if switched on"), ("Now playing", "if switched on"), ("Timer", "if switched on"),
         ("Typing pet", "if switched on"), ("Spectrum", "if switched on"), ("Calendar", "if switched on"), ("Layers", "if switched on"), ("Connections", "if switched on"))


def tree():
    w, row, y0 = 1500, 40, 120
    h = y0 + len(PAGES) * row + 30
    q = QImage(w, h, QImage.Format.Format_RGB888)
    q.fill(QColor("#f3f4f4"))
    p = QPainter(q)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    def text(t, kind, cap, x, base, c=INK, align="left"):
        p.fillPath(words(t, kind, cap, x, base, align), QColor(c))

    def box(x, y, bw, name, note="", strong=False):
        p.setPen(QPen(QColor(GREEN if strong else LINE), 2 if strong else 1.2))
        p.setBrush(QColor("#ffffff"))
        p.drawRoundedRect(QRectF(x, y, bw, 34), 6, 6)
        text(name, "bold", 12, x + 12, y + 23)
        text(note, "barlow", 11, x + 178, y + 23, SOFT)

    def wire(x0, y0, x1, y1):
        p.setPen(QPen(QColor(LINE), 1.5))
        m = x1 - 22
        for a in ((x0, y0, m, y0), (m, y0, m, y1), (m, y1, x1, y1)):
            p.drawLine(*map(int, a))

    x, mid = (40, 460, 960), y0 + 17
    for t, a in zip(("Any page", "Page menu", "The page you chose"), x):
        text(t, "bold", 15, a, 44)
    text("Number: key presses. Turning the knob is not counted.", "barlow", 12, 40, 80, SOFT)
    for i in range(len(PAGES)):
        wire(x[1] + 290, mid, x[2], y0 + i * row + 17)
    wire(x[0] + 270, mid, x[1], mid)
    for i, (name, note) in enumerate(PAGES):
        box(x[2], y0 + i * row, 420, name, note)
        text("2", "bold", 13, x[2] + 446, y0 + i * row + 24, GREEN, "center")
    box(x[0], y0, 270, "Any page", strong=True)
    box(x[1], y0, 290, "Page menu", strong=True)
    text("1", "bold", 13, x[1] + 312, y0 + 14, GREEN, "center")
    for a, lines in ((x[0], ("Select: opens the page menu", "Ctrl + knob: page after or before, as today", "Hold Fn+Backspace: home at once")),
                     (x[1], ("Ctrl + knob: up and down the pages", "Select: opens the page", "Back: to the page you came from", "30 s without a key: the same", "Hold Fn+Backspace: home at once"))):
        for k, t in enumerate(lines):
            text(t, "barlow", 12, a, y0 + 66 + 26 * k, SOFT)
    p.end()
    q.save(os.path.join(OUT, "menu-tree.png"))


def frames(path):
    b, n, out = open(path, "rb").read(), 8 + 320 * 172 * 2, []
    for i in range(0, len(b), n):
        px, rgb = memoryview(b[i + 8:i + n]).cast("H"), bytearray(320 * 172 * 3)
        for k, v in enumerate(px):
            rgb[3 * k:3 * k + 3] = bytes(((v >> 11) * 255 // 31, (v >> 5 & 63) * 255 // 63, (v & 31) * 255 // 31))
        out.append((int.from_bytes(b[i:i + 4], "little"), int.from_bytes(b[i + 4:i + 8], "little"), Image.frombytes("RGB", (320, 172), bytes(rgb))))
    return out


def film(folder):
    rows = [("Opening the menu", "open.raw", (0, 2, 4, 6, 9, 17)), ("Back pressed on the way: it turns round from where it is", "half.raw", (0, 2, 3, 4, 7, 16)),
            ("Over a moving theme (Synthwave)", "theme.raw", (0, 2, 4, 6, 9, 17))]
    gap, top, lab = 14, 46, 30
    w, h = gap + 6 * (320 + gap), len(rows) * (top + 172 + lab) + gap
    im, marks = Image.new("RGB", (w, h), "#e4e6e8"), []
    for r, (title, name, pick) in enumerate(rows):
        f, y = frames(os.path.join(folder, name)), r * (top + 172 + lab)
        marks.append((title, "bold", 14, gap, y + 32, INK))
        for i, k in enumerate(pick):
            ms, cols, pic = f[min(k, len(f) - 1)]
            x = gap + i * (320 + gap)
            im.paste(pic, (x, y + top))
            marks.append(("frame %d, %d ms, menu %d of 320" % (min(k, len(f) - 1) + 1, ms, cols), "barlow", 11, x, y + top + 172 + 19, SOFT))
    q = QImage(im.tobytes(), w, h, w * 3, QImage.Format.Format_RGB888).copy()
    p = QPainter(q)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    for t, kind, cap, x, base, c in marks:
        p.fillPath(words(t, kind, cap, x, base), QColor(c))
    p.end()
    q.save(os.path.join(OUT, "filmstrip.png"))


if __name__ == "__main__":
    film(sys.argv[2]) if sys.argv[1] == "film" else tree()
