# SPDX-License-Identifier: GPL-3.0-or-later
"""Four layouts for the page menu of the keyboard's screen, for docs/ux-screen-menus.md: the screen that lists every page.

    python make_page_menu.py            # writes docs/images/ux/screen-menus/page-menu-options.png
    python make_page_menu.py try.png 9  # all 19 pages a screen can have, page 9 chosen (from 0): a check

Mockups only, 320 x 172 pixels in the panel's 16 bits, in the firmware's present colours and letters (Ubuntu). The small pages of number 3 are drawn by the
app's own copy of the firmware's drawing code. The icons are our own."""
import math
import os
import sys

from make_options import (H, ROOT, UBU, W, FONTS, Image, QColor, QImage, QPainter, QPainterPath, QPointF, QRectF, Qt, Screen, circle, d_icon, load,
                          rounded, width, words)

sys.path.insert(0, os.path.join(ROOT, "pc-app"))
from openzoom_app import screentheme as T   # noqa: E402

FONTS["screen"] = (load(UBU, "Ubuntu-R"), "Regular", .693)
CYAN, WHITE, GREY, DIM, BAR = "#00ffff", "#ffffff", "#848284", "#5a5d5a", "#212421"
PAGES = (("Home", "home"), ("Picture", "picture"), ("System", "system"), ("Weather", "weather"), ("Notifications", "bell"), ("Now playing", "note"),
         ("Timer", "timer"), ("Typing pet", "pet"), ("Spectrum", "spectrum"), ("Calendar", "calendar"), ("Layers", "layers"), ("Connections", "link"))
ALL = PAGES[2:]
N, AT = len(PAGES), 3
OUT = os.path.join(ROOT, "docs", "images", "ux", "screen-menus", "page-menu-options.png")


def icon(s, kind, cx, cy, c, back, k=1.0):
    s.p.save()
    s.p.translate(cx, cy)
    s.p.scale(k, k)
    if kind.isdigit():                                              # a page of the theme: its number on a card
        s.draw(rounded(-14, -11, 28, 22, 3), c)
        s.text(kind, "ubold", 14, 0, 7, back, "centre")
    else:
        d_icon(s, kind, 0, 0, c, back)
    s.p.restore()


def count(s, x, base, c=GREY, cap=17):
    s.text("%d / %d" % (AT + 1, N), "screen", cap, x, base, c, "right")


def menu_list():
    s = Screen()
    first = max(0, min(AT - 1, N - 4))
    for i in range(4):
        k, y = first + i, i * 43
        on = k == AT
        if on:
            s.fill(BAR, 0, y, 262, 43)
        c = CYAN if on else WHITE
        icon(s, PAGES[k][1], 32, y + 21, c, BAR if on else "#000000")
        s.text(PAGES[k][0], "screen", 21, 62, y + 32, c)
    s.text(str(AT + 1), "screen", 17, 286, 78, CYAN, "centre")
    s.fill(GREY, 274, 85, 24, 2)
    s.text(str(N), "screen", 17, 286, 109, GREY, "centre")
    s.draw(rounded(312, 16, 4, 140, 2), DIM)
    s.draw(rounded(312, 16 + 140 * first / N, 4, 140 * 4 / N, 2), CYAN)
    return s.done()


def menu_dial():
    s = Screen()
    cx, cy, r = -150, H / 2, 186                                    # the rim of a large knob, one mark for each page
    step = 9.2
    for k in range(N):
        a = math.radians((k - AT) * step)
        on = k == AT
        p = QPainterPath(QPointF(cx + math.cos(a) * (r - (22 if on else 12)), cy + math.sin(a) * (r - (22 if on else 12))))
        p.lineTo(cx + math.cos(a) * r, cy + math.sin(a) * r)
        s.line(p, CYAN if on else GREY, 5 if on else 3)
    if AT:
        s.text(PAGES[AT - 1][0], "screen", 19, 46, 40, GREY)
    if AT < N - 1:
        s.text(PAGES[AT + 1][0], "screen", 19, 46, 151, GREY)
    s.text(PAGES[AT][0], "screen", 32 if width(PAGES[AT][0], "screen", 32) < 252 else 26, 52, 102 if width(PAGES[AT][0], "screen", 32) < 252 else 99, WHITE)
    count(s, 304, 151)
    return s.done()


def cover(n):
    im = Image.new("RGB", (n, n))
    px = im.load()
    for y in range(n):
        for x in range(n):
            d = math.hypot(x - n * .62, y - n * .4) / n
            px[x, y] = (245, 196, 120) if d < .2 else (int(30 + 150 * y / n), int(40 + 40 * y / n), int(96 + 30 * (1 - y / n))) if y < n * .72 else (18, 20, 44)
    return im


def page(k):
    """Page k of PAGES. The picture page: an example."""
    if PAGES[k][1] == "picture" or PAGES[k][1].isdigit():
        im = cover(W).crop((0, 74, W, 74 + H))
        return im
    k = 0 if not k else 1 + [n for n, _ in ALL].index(PAGES[k][0])
    v = T.SLOTS
    st = T.State(battery=64, conn=5, layer=1, sod=10 * 3600 + 9 * 60, month=12, day=24, weekday=4,
                 values={v["wx_temp"]: 4, v["wx_hi"]: 6, v["wx_lo"]: -1, v["wx_hum"]: 71, v["wx_wind"]: 12, v["wx_code"]: 3, v["notif_count"]: 3,
                         v["media_pos"]: 83, v["media_left"]: -151, v["media_progress"]: 36, v["wpm"]: 62, v["keys"]: 4210, v["cpu_temp"]: 54},
                 strings=["Open Road - Night Owl", "Oslo", "Mail", "3 new", "Night Owl", "Open Road"], tsecs=754, tmode=1)
    px = T.render(T.theme_from_options(T.options()), st, k, 0x3FF)
    im = Image.new("RGB", (W, H))
    im.putdata([((c >> 11) * 255 // 31, (c >> 5 & 63) * 255 // 63, (c & 31) * 255 // 31) for c in px])
    if k == 4:
        im.paste(cover(T.COVER), (T.COVER_X, T.COVER_Y))
    return im


def menu_previews():
    s = Screen()
    for i in (-1, 1, 0):
        if not 0 <= AT + i < N:
            continue
        im = page(AT + i).resize((160, 86), Image.Resampling.BOX)
        q = QImage(im.tobytes(), 160, 86, 480, QImage.Format.Format_RGB888).copy()
        x, y = 80 + i * 176, 14
        s.p.setOpacity(1 if not i else .5)
        s.p.drawImage(QRectF(x, y, 160, 86), q)
        s.p.setOpacity(1)
        s.line(rounded(x - 2, y - 2, 164, 90, 2), CYAN if not i else DIM, 3 if not i else 1.5, cap=Qt.PenCapStyle.FlatCap)
    s.text(PAGES[AT][0], "screen", 22, W / 2, 136, WHITE, "centre")
    for k in range(N):
        x = W / 2 + (k - (N - 1) / 2) * min(16, 280 / N)
        s.draw(circle(x, 157, 5 if k == AT else 3), CYAN if k == AT else GREY)
    return s.done()


def menu_grid():
    s = Screen()
    small = N > 12                                                  # up to 21 pages in three rows
    for k in range(N):
        cx, cy = (31 + 43 * (k % 7), 21 + 39 * (k // 7)) if small else (35 + 50 * (k % 6), 33 + 52 * (k // 6))
        on = k == AT
        if on:
            r = 18 if small else 23
            s.draw(rounded(cx - r, cy - r, 2 * r, 2 * r, 8), CYAN)
        icon(s, PAGES[k][1], cx, cy, "#000000" if on else WHITE, CYAN if on else "#000000", .95 if small else 1.1)
    s.text(PAGES[AT][0], "screen", 23, 16, 151 if not small else 154, CYAN)
    count(s, 304, 151 if not small else 154)
    return s.done()


OPTIONS = (("List", menu_list, "Icons and names in rows. You see what comes next.", "Selection 4.5 ms, whole list moving 10 ms: 60 a second."),
           ("Knob", menu_dial, "One big name. The marks turn with your hand, one for each page.", "One picture 9 ms: 60 a second."),
           ("Previews", menu_previews, "Small pictures of the real pages pass by.", "One picture 8 to 9 ms: 60 a second. Each small page must be drawn first."),
           ("Grid", menu_grid, "Every page at once. Only the bright square moves.", "One picture 3 ms: 60 a second. The lightest of the four."))


def try_long(path, at):
    """Every page a screen can have (19), with the longest names: to look at, not for the sheet."""
    global PAGES, N, AT
    PAGES = PAGES[:2] + tuple(("Theme page %d" % n, str(n)) for n in range(2, 9)) + ALL
    N, AT = len(PAGES), at
    im = Image.new("RGB", (2 * W + 10, 2 * H + 10), "#777777")
    for i, o in enumerate(OPTIONS):
        im.paste(o[1](), ((i % 2) * (W + 10), (i // 2) * (H + 10)))
    im.resize((im.width * 2, im.height * 2), Image.Resampling.NEAREST).save(path)


def sheet():
    cell, top = 700, 62
    w, h = 40 + 2 * cell + 20, 30 + 2 * (top + 2 * H + 24 + H + 40)
    im, marks = Image.new("RGB", (w, h), "#e4e6e8"), []
    for i, (name, draw, line, cost) in enumerate(OPTIONS):
        x, y = 40 + (i % 2) * cell, 20 + (i // 2) * (top + 2 * H + 24 + H + 40)
        pic = draw()
        im.paste(pic.resize((2 * W, 2 * H), Image.Resampling.NEAREST), (x, y + top))
        yy = y + top + 2 * H + 24
        im.paste(pic, (x, yy))
        marks += [(str(i + 1), "bold", 34, x, y + 44, "#1c1f22"), (name, "bold", 20, x + 36, y + 44, "#1c1f22")]
        ty = yy + 30
        for text, kind, c in ((line, "bold", "#1c1f22"), (cost, "barlow", "#5d666b")):
            row = ""
            for word in text.split() + [None]:
                if word is None or width(row + " " + word, kind, 13) > 296:
                    marks.append((row, kind, 13, x + W + 20, ty, c))
                    ty += 25
                    row = word or ""
                else:
                    row = (row + " " + word).strip()
            ty += 12
    q = QImage(im.tobytes(), w, h, w * 3, QImage.Format.Format_RGB888).copy()
    p = QPainter(q)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    for t, kind, cap, x, base, c in marks:
        p.fillPath(words(t, kind, cap, x, base), QColor(c))
    p.end()
    q.save(OUT)


if __name__ == "__main__":
    try_long(sys.argv[1], int(sys.argv[2])) if len(sys.argv) > 2 else sheet()
