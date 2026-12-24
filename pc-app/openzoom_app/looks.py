# SPDX-License-Identifier: GPL-3.0-or-later
"""The Glass and Calm looks of the screen's own pages (option bp_look; the screen firmware's looks.h draws the same pixels).

A page in one of these looks is an OZT1 image like any other. New in it: the background B_MADE (glass: the status page out of focus, darker; calm: nearly black),
panels lying on it (T_PANEL), a ring for the timer (T_RING), and the letters of assets/fonts/barlow-look.ozf in place of the system letters. gen_sysimg.py writes
these pages into the firmware."""
import functools
import os

from . import sysfont

PLAIN, GLASS, CALM = 0, 1, 2
NAMES = ("Classic", "Glass", "Calm")
B_MADE = 10                              # screentheme.B_MADE
SIGNS = 6                                # the font number of the big pictures: weather and cat
SOFT = 0x800                             # widget flag: round bars over the background; names as words ("Focus", "December")
BY_LAYER, BY_LINK = 1, 2                 # a panel's slot: it is lit while the layer, the link, is `dec`
BELL, LINK, LAYERS, TIMER, NOTE = (chr(128 + i) for i in range(5))
COLOURS = {GLASS: dict(ink="#ffffff", dim="#b9c3cc", accent="#9fd8c6", warn="#f0c48e", bad="#f2a49b", cat="#0b0f13", eyes="#f0d264", back="#10181c"),
           CALM: dict(ink="#eceeed", dim="#8d9698", accent="#8fcfba", warn="#e6bd7c", bad="#ffaca4", cat="#c9d0d2", eyes="#16191b", back="#121516")}
COVER_X = 9                              # the album cover stands on the left in these looks (screen.c)
RUNNING = 9                              # the place of running text (font sysfont.BODY); the others are a widget's scale
_UP = {1: 13, 2: 15, 3: 16, 4: 21, 5: 31, 6: 36, 7: 50, RUNNING: 16}     # from the top of a letter's box to the line it stands on


@functools.lru_cache(1)
def letters() -> "sysfont.SystemFont":
    with open(os.path.join(sysfont.FONTS, "barlow-look.ozf"), "rb") as f:
        return sysfont.unpack(f.read())


# ---------------------------------------------------------------- the background, as looks.h makes it

def isqrt(v):
    r, bit = 0, 1 << 30
    while bit > v:
        bit >>= 2
    while bit:
        if v >= r + bit:
            v -= r + bit
            r = (r >> 1) + bit
        else:
            r >>= 1
        bit >>= 2
    return r


def box_sd(x, y, bx, by, bw, bh, r):
    """How far the middle of pixel x, y lies outside a rounded box, in 1/16 pixel (less than 0: inside). r: 1/16 pixel."""
    qx = abs(2 * x + 1 - 2 * bx - bw) * 8 - (bw * 8 - r)
    qy = abs(2 * y + 1 - 2 * by - bh) * 8 - (bh * 8 - r)
    return (isqrt(qx * qx + qy * qy) if qx > 0 and qy > 0 else max(qx, qy)) - r


def cover(sd):
    return 0 if sd >= 8 else 16 if sd <= -8 else 8 - sd


def blur(px):
    """The status page out of focus: 21 x 12 colours, 16 pixels apart, column by column, three bytes each (menu.h mn_blur)."""
    from .screentheme import HEIGHT, WIDTH
    g = [[None] * 12 for _ in range(21)]
    for j in range(21):
        for k in range(12):
            r = gr = b = 0
            for i in range(16):
                x, y = min(WIDTH - 1, max(0, 16 * j + 4 * (i & 3) - 6)), min(HEIGHT - 1, max(0, 16 * k + 4 * (i >> 2) - 6))
                c = px[y * WIDTH + x]
                r, gr, b = r + (c >> 11), gr + (c >> 5 & 63), b + (c & 31)
            g[j][k] = [r * 255 // 496, gr * 255 // 1008, b * 255 // 496]
    for n in range(2 * 33 * 3):
        c, line = n % 3, n // 3 % 33
        cells = [(i, line) for i in range(21)] if line < 12 else [(line - 12, i) for i in range(12)]
        was = g[cells[0][0]][cells[0][1]][c]
        for i, (a, b) in enumerate(cells):
            now = g[a][b][c]
            after = g[cells[i + 1][0]][cells[i + 1][1]][c] if i + 1 < len(cells) else now
            g[a][b][c] = (was + 2 * now + after + 2) // 4
            was = now
    out = bytearray()
    for j in range(21):
        for k in range(12):
            c = g[j][k]
            l = (c[0] * 77 + c[1] * 150 + c[2] * 29) >> 8
            far = j * j * 6 + (k + 2) * (k + 2) * 13
            glow = (2560 - far) // 10 if far < 2560 else 0
            glow = glow * (60 - l) // 60 if l < 60 else 0
            for v, deep, light in zip(c, (7, 9, 12), (34, 52, 66)):
                d = (v - l) * 346
                d = -(-d >> 8) if d < 0 else d >> 8                      # C divides towards zero
                out.append(max(0, min(255, ((l + d) * 143 >> 8) + deep + (light * glow >> 8))))
    return bytes(out)


_TOP, _LOW, _LIT = (0x18, 0x1B, 0x1D), (0x0D, 0x0F, 0x10), (0x8F, 0xCF, 0xBA)        # calm: the background's two ends, a lit panel
_DOTS = (0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5)


@functools.lru_cache(24)
def made(look, panels, grid) -> tuple:
    """The whole background, row by row. panels: ((x, y, w, h, radius, lit), ...); grid: blur() or None."""
    from .screentheme import HEIGHT, WIDTH
    out = []
    for y in range(HEIGHT):
        if look == GLASS and grid:
            k, f = y >> 4, y & 15
            cells = [[grid[36 * j + 3 * k + i] * (16 - f) + grid[36 * j + 3 * k + 3 + i] * f for i in range(3)] for j in range(21)]
            row = [[a * (16 - (x & 15)) + b * (x & 15) for a, b in zip(cells[x >> 4], cells[(x >> 4) + 1])] for x in range(WIDTH)]
        else:
            one = [(a * (171 - y) + b * y) * 256 // 171 for a, b in zip(_TOP, _LOW)]
            row = [list(one) for _ in range(WIDTH)]
        for bx, by, bw, bh, r, lit in panels:
            if not by - 6 <= y < by + bh + 9:
                continue
            for x in range(max(0, bx - 6), min(WIDTH, bx + bw + 6)):
                sd = box_sd(x, y, bx, by, bw, bh, 16 * r)
                cov, v = cover(sd), row[x]
                if look == GLASS and cov < 16:
                    s = 96 - max(0, box_sd(x, y, bx, by + 2, bw, bh, 16 * r))
                    if s > 0:
                        s = (66 * s * s // 9216) * (16 - cov) >> 4
                        for i in range(3):
                            v[i] -= v[i] * s >> 8
                if not cov:
                    continue
                rim = cov - cover(sd + 16)
                if look == GLASS:
                    d = min(256, max(0, (y - by) * 256 // bh))
                    a = 141 - (105 * d // 115 if d < 115 else 105 + 16 * (d - 115) // 141)
                    w = min(256, (cov * (67 if lit else 33) + rim * a) >> 4)
                    to = (65280,) * 3
                else:
                    w = (cov * 41 + rim * 190 if lit else rim * 33) >> 4
                    to = [c << 8 for c in _LIT] if lit else (65280,) * 3
                for i in range(3):
                    v[i] += (to[i] - v[i]) * w >> 8
        for x, (r, g, b) in enumerate(row):
            d = _DOTS[(y & 3) * 4 + (x & 3)]
            out.append(min(31, (r + d * 128) >> 11) << 11 | min(63, (g + d * 64) >> 10) << 5 | min(31, (b + d * 128) >> 11))
    return tuple(out)


def panels_of(widgets, s) -> tuple:
    from . import screentheme as T
    lit = lambda w: w.slot == BY_LAYER and s.layer == w.dec or w.slot == BY_LINK and s.conn == w.dec
    return tuple((w.x, w.y, w.w, w.h, w.flags & 255, bool(lit(w))) for w in widgets if w.type == T.T_PANEL)


# ---------------------------------------------------------------- drawing (cv: screentheme._Canvas)

def _mix(bg, fg, level):
    from .screentheme import _blend
    return _blend(bg, fg, level, 256)


def bar(cv, w, pct, col):
    fill, r = max(w.h, w.w * pct // 100) if pct else 0, 8 * w.h
    for y in range(w.y, w.y + w.h):
        for x in range(w.x, w.x + w.w):
            c = _mix(cv.under(x, y), w.bg, 3 * cover(box_sd(x, y, w.x, w.y, w.w, w.h, r)))
            cv.px[y * 320 + x] = _mix(c, col, 16 * cover(box_sd(x, y, w.x, w.y, fill, w.h, r))) if fill else c


def ring_part(s) -> int:
    """How much of the ring is lit, of 256: the time left, or the seconds of a stopwatch."""
    if s.tmode == 1:
        return s.tsecs % 60 * 256 // 60
    return min(256, s.tsecs * 256 // s.ttotal) if s.tmode and s.ttotal else 0


def _sin(a):
    from .screentheme import sin256
    return sin256(a & 255)


def ring(cv, w, s):
    part, r, t = ring_part(s), 16 * w.w, 8 * w.h
    ex, ey = _tdiv(r * _sin(part), 127), -_tdiv(r * _sin(part + 64), 127)
    lo, hi = (r - t - 24) ** 2, (r + t + 24) ** 2
    out = w.w + w.h // 2 + 2
    for y in range(w.y - out, w.y + out + 1):
        py = 16 * (y - w.y)
        for x in range(w.x - out, w.x + out + 1):
            px = 16 * (x - w.x)
            q = px * px + py * py
            if not lo <= q <= hi:
                continue
            cov = cover(abs(isqrt(q) - r) - t)
            c = _mix(cv.under(x, y), w.bg, 3 * cov)
            if part:
                right, past = px >= 0, ex * py - ey * px > 0            # past: clockwise behind the end
                on = cov if part >= 256 or ((right and not past) if part <= 128 else (right or not past)) else 0
                if part < 256:
                    on = max(on, cover(isqrt(px * px + (py + r) ** 2) - t), cover(isqrt((px - ex) ** 2 + (py - ey) ** 2) - t))
                c = _mix(c, w.fg, 16 * on)
            cv.px[y * 320 + x] = c


def _tdiv(a, b):
    return -(-a // b) if a < 0 else a // b


def spectrum(cv, w, bands):
    from .screentheme import _blend
    n, gap = w.dec, w.scale
    bw = (w.w - gap * (n - 1)) // n
    off = (w.w - (bw * n + gap * (n - 1))) // 2
    s1, s2, foot = w.h * w.warn // 100, w.h * w.crit // 100, w.y + w.h
    for k in range(n):
        high = max(3, (bands[k] if k < len(bands) else 0) * w.h // 255)
        bx, r = w.x + off + k * (bw + gap), 8 * min(bw, high)
        for y in range(foot - high, foot):
            up = foot - 1 - y
            col = w.fg if up < s1 else _blend(w.fg, w.alt, up - s1, s2 - s1) if up < s2 else _blend(w.alt, w.alt2, up - s2, w.h - s2)
            for x in range(bx, bx + bw):
                cv.px[y * 320 + x] = _mix(cv.under(x, y), col, 16 * cover(box_sd(x, y, bx, foot - high, bw, high, r)))


def signs(cv, x, y, a, col_a, b=0, col_b=0):
    """Up to two of the big pictures over each other."""
    from .screentheme import _blend, _levels
    f = letters().fonts[7]
    (gw, da), (_, db) = f.glyphs[a], f.glyphs[b]
    ia, ib = _levels(da, 4, gw, f.height, False)[0], _levels(db, 4, gw, f.height, False)[0] if b else None
    for j in range(f.height):
        for i in range(gw):
            c = cv.under(x + i, y + j)
            if ia[j * gw + i]:
                c = _blend(c, col_a, ia[j * gw + i], 15)
            if ib and ib[j * gw + i]:
                c = _blend(c, col_b, ib[j * gw + i], 15)
            cv.px[(y + j) * 320 + x + i] = c


def round_cover(cv, px, x0, y0, n, r=12):
    """The album cover with round corners: px(i) is its pixel."""
    from .screentheme import _blend
    for i in range(n * n):
        x, y = x0 + i % n, y0 + i // n
        cv.px[y * 320 + x] = _blend(cv.under(x, y), px(i), cover(box_sd(x, y, x0, y0, n, n, 16 * r)), 16)


# ---------------------------------------------------------------- the pages

class Page:
    """Collects widgets; y is the line the letters stand on."""

    def __init__(self, look):
        from . import screentheme as T
        self.T, self.look, self.c = T, look, {k: T.hex565(v) for k, v in COLOURS[look].items()}
        self.ws = [T.Widget(T.T_BACKDROP, w=look, fg=self.c["back"], bg=self.c["back"], flags=T.B_MADE)]

    def add(self, kind, x, y, place, fg, align=0, flags=0, **more):
        body = place == RUNNING
        self.ws.append(self.T.Widget(kind, x, y - _UP[place], sysfont.BODY if body else 0, 1 if body else place, align, fg=self.c.get(fg, fg), bg=self.c["back"],
                                     alt=more.pop("alt", self.c["warn"]), alt2=more.pop("alt2", self.c["bad"]), flags=flags | self.T.F_TRANS, **more))

    def text(self, x, y, place, t, fg="ink", align=0):
        self.add(self.T.T_TEXT, x, y, place, fg, align, text=t)

    def val(self, x, y, place, slot, unit="", fg="ink", align=0, flags=0, **more):
        self.add(self.T.T_VALUE, x, y, place, fg, align, flags, slot=self.T.SLOTS[slot], text=unit, **more)

    def panel(self, x, y, w, h, r=12, by=0, which=0):
        self.ws.append(self.T.Widget(self.T.T_PANEL, x, y, w=w, h=h, flags=r, slot=by, dec=which))

    def bar(self, x, y, w, slot, warn=0, crit=0, fg="accent", h=5, track="ink"):
        self.ws.append(self.T.Widget(self.T.T_BAR, x, y, w=w, h=h, fg=self.c.get(fg, fg), bg=self.c.get(track, track), alt=self.c["warn"] if warn else self.c.get(fg, fg),
                                     alt2=self.c["bad"] if crit else self.c.get(fg, fg), slot=self.T.SLOTS[slot], warn=warn, crit=crit, flags=SOFT))


def builtin(k, look) -> list:
    """The widgets of built-in page k (screentheme.BUILTIN_NAMES) in this look."""
    p = Page(look)
    T, W = p.T, p.T.Widget
    if k == 0:
        for x, name in ((10, "cpu"), (164, "gpu")):
            p.panel(x, 10, 146, 88)
            p.text(x + 14, 34, 2, name.upper(), "dim")
            p.val(x + 132, 34, 2, name + "_temp", "\x7f", "dim", T.RIGHT, warn=65, crit=80)
            p.val(x + 14, 73, 5, name + "_load", "%")
            p.bar(x + 14, 82, 118, name + "_load", 70, 90)
        for x, label, slot, unit, more in ((16, "RAM", "ram_pct", "%", dict(warn=75, crit=90)), (70, "SSD", "disk_pct", "%", dict(warn=85, crit=95)), (126, "CPU fan", "cpu_fan", "", {}),
                                           (192, "GPU fan", "gpu_fan", "", {}), (258, "MB/s", "net_down", "", dict(dec=1))):
            p.text(x, 126, 1, label, "dim")
            p.val(x, 151, 3, slot, unit, **more)
    elif k == 1:
        p.add(T.T_STRING, 18, 32, 2, "dim", slot=T.STR_WEATHER, dec=20)
        p.val(16, 95, 7, "wx_temp", "\x7f", warn=30, crit=38)
        p.ws.append(W(T.T_ICON, 192, 6, SIGNS, fg=p.c["ink"], bg=p.c["back"], slot=T.SLOTS["wx_code"]))
        p.panel(10, 110, 300, 52)
        for x, label, slot, unit in ((24, "High", "wx_hi", "\x7f"), (82, "Low", "wx_lo", "\x7f"), (138, "Humid", "wx_hum", "%"), (218, "Wind", "wx_wind", " km/h")):
            p.text(x, 129, 1, label, "dim")
            p.val(x, 152, 3, slot, unit)
    elif k == 2:
        p.text(16, 40, 4, BELL, "accent")
        p.val(50, 40, 4, "notif_count", " new")
        p.panel(10, 58, 300, 104)
        p.add(T.T_STRING, 26, 96, 3, "ink", slot=T.STR_NOTIF, dec=27)
        p.add(T.T_STRING, 26, 130, RUNNING, "dim", slot=T.STR_NOTIF_SUM, dec=29)
    elif k == 3:
        p.panel(COVER_X, 9, T.COVER, T.COVER)
        p.text(COVER_X + T.COVER // 2, 96, 4, NOTE, "dim", T.CENTRE)
        p.add(T.T_STRING, 176, 50, 4, "ink", slot=T.STR_TITLE, dec=11)
        p.add(T.T_STRING, 176, 76, 2, "dim", slot=T.STR_ARTIST, dec=16)
        p.bar(176, 112, 134, "media_progress")
        p.val(176, 142, 2, "media_pos", fg="dim", flags=1)
        p.val(310, 142, 2, "media_left", fg="dim", align=T.RIGHT, flags=1)
    elif k == 4:
        p.ws.append(W(T.T_RING, 84, 86, w=60, h=6, fg=p.c["accent"], bg=p.c["ink"]))
        p.text(84, 95, 4, TIMER, "ink", T.CENTRE)
        p.add(T.T_TIMER, 168, 56, 2, "dim", flags=2 | SOFT)
        p.add(T.T_TIMER, 166, 103, 6, "ink")
        p.add(T.T_TIMER, 168, 131, 2, "dim", flags=4 | SOFT)
    elif k == 5:
        p.ws.append(W(T.T_RECT, 18, 142, w=136, h=1, fg=T.rgb565(104, 114, 120)))
        p.ws.append(W(T.T_PET, 42, 48, SIGNS, fg=p.c["cat"], bg=p.c["eyes"], slot=T.SLOTS["wpm"]))
        p.text(178, 42, 2, "Words a minute", "dim")
        p.val(176, 87, 6, "wpm")
        p.text(178, 118, 2, "Keys", "dim")
        p.val(177, 144, 4, "keys")
    elif k == 6:
        p.ws.append(W(T.T_SPECTRUM, 14, 16, 0, 7, w=292, h=140, fg=p.c["accent"], bg=p.c["back"], alt=p.c["warn"], alt2=p.c["bad"], flags=SOFT, dec=T.SPECTRUM_BARS, warn=60, crit=85))
    elif k == 7:
        p.panel(14, 18, 122, 136, 16)
        p.add(T.T_WEEKDAY, 75, 47, 3, "accent", T.CENTRE, SOFT)
        p.add(T.T_DATE, 75, 124, 7, "ink", T.CENTRE, 4)
        p.add(T.T_DATE, 156, 66, 4, "ink", flags=8 | SOFT)
        p.add(T.T_DATE, 156, 95, 4, "dim", flags=16)
        p.add(T.T_WEEK, 156, 132, 3, "accent", text="Week ")
    elif k == 8:
        for i in range(4):
            p.panel(12 + 75 * i, 26, 71, 88, 14, BY_LAYER, i + 1)
            p.add(T.T_LAYER, 47 + 75 * i, 87, 6, "ink" if look == GLASS else "accent", T.CENTRE, dec=i + 1, alt=p.c["back"], alt2=p.c["dim"])
        p.text(16, 151, 4, LAYERS, "accent")
        p.add(T.T_LAYER, 50, 149, 3, "ink", text="Layer ")
    else:
        for i, link in enumerate((1, 2, 3, 4, 5)):
            p.panel(9 + 61 * i, 34, 57, 72, 13, BY_LINK, link)
            p.add(T.T_CONN, 37 + 61 * i, 77, 3, "ink" if look == GLASS else "accent", T.CENTRE, SOFT, dec=link, alt=p.c["back"], alt2=p.c["dim"])
        p.text(14, 147, 4, LINK, "accent")
        p.add(T.T_CONN, 46, 145, 3, "ink", flags=SOFT)
    return p.ws


EXTRA = ("Uploading", "No picture", "Installing")      # pages of the screen that no menu lists: while a picture or theme comes in, and the picture page without one


def extra(n, look) -> list:
    """The widgets of page EXTRA[n]."""
    p = Page(look)
    T = p.T
    if n == 0:                               # what comes in is in the place of a track's title, how much of it in the place of its progress
        p.add(T.T_STRING, 22, 48, 3, "dim", slot=T.STR_TITLE, dec=30)
        p.val(20, 107, 7, "media_progress", "%")
        p.bar(22, 126, 276, "media_progress", h=8)
    elif n == 2:                             # a new firmware goes into place: the bar is where the upload's was (screen.c, fwu_bar fills it)
        p.text(22, 48, 3, "Installing firmware", "dim")
        p.text(22, 107, 4, "Keep the cable in")
        p.bar(22, 126, 276, "media_progress", h=8)
    else:
        p.panel(40, 46, 240, 80, 14)
        p.text(160, 83, 4, "No picture yet", align=T.CENTRE)
        p.text(160, 108, 2, "Send one with the app", "dim", T.CENTRE)
    return p.ws


def of(img) -> int:
    """The look a page image is made for, 0 = classic."""
    from . import screentheme as T
    try:
        first = T.parse(img)[2][:1]
    except T.ThemeError:
        return 0
    return first[0].w if first and first[0].type == T.T_BACKDROP and first[0].flags == B_MADE else 0


def theme(look, widgets):
    from . import screentheme as T
    return T.Theme(T.hex565(COLOURS[look]["back"]), 0, widgets)


def _own(o, keys, name):
    """The user's own colour for this option, or None while the whole set is the one the app starts with."""
    from . import screentheme as T
    changed = any(str(o[k]).lower() != T.DEFAULT_OPTIONS[k] for k in keys)
    return T.hex565(o[name]) if changed else None


def spectrum_colours(o) -> list:
    """The three colours of the bars: the user's, or those of the look."""
    from . import screentheme as T
    keys, look = ("sp_c1", "sp_c2", "sp_c3"), int(o.get("bp_look", GLASS))
    now = [str(o.get(k) or T.DEFAULT_OPTIONS[k]).lower() for k in keys]
    return [COLOURS[look][c] for c in ("accent", "warn", "bad")] if look and now == [T.DEFAULT_OPTIONS[k] for k in keys] else now


def now_playing(o, artist, title, rows) -> list:
    """The page the PC makes for a track (screentheme.now_playing_widgets has the same options)."""
    from . import nowplaying_colour_sets as D, screentheme as T
    p, L = Page(int(o["bp_look"])), letters()
    mine = lambda k, other: next((c for c in (_own(o, D.KEYS[:6], k),) if c is not None), p.c[other])
    x, width = (176, 134) if o["np_cover"] else (20, 280)
    if o["np_cover"]:
        p.panel(COVER_X, 9, T.COVER, T.COVER)
        p.text(COVER_X + T.COVER // 2, 96, 4, NOTE, "dim", T.CENTRE)
    nothing = not (artist or title)
    low = 146
    place = {2: 2, 3: 3, 4: 4}[max(2, min(4, int(o["np_time_size"])))]
    times = [s for s, k in (("media_pos", "np_elapsed"), ("media_left", "np_left")) if o[k] and not nothing]
    side = len(times) == 2 and L.width("-59:59", 0, place) * 2 + 8 <= width
    for i, s in enumerate(times if side else reversed(times)):
        right = side and i == 1
        p.val(x + width if right else x, low, place, s, fg=mine("np_c5" if s == "media_left" else "np_c3", "dim"), align=T.RIGHT if right else T.LEFT, flags=1)
        if not side or right:
            low -= _UP[place] + 6
    if o["np_bar"] and not nothing:
        p.bar(x, low - 6, width, "media_progress", fg=mine("np_c4", "accent"), track=mine("np_c6", "ink"))
        low -= 18
    wide = lambda k: lambda t: L.width(t, 0, k)
    title = "Nothing playing" if nothing else title
    y = 22
    if not o["np_rows"] and not nothing:
        p.add(T.T_STRING, x, 46, 4, mine("np_c2", "ink"), slot=T.STR_TITLE, dec=width // 12)
        if o["np_artist"] and artist:
            p.add(T.T_STRING, x, 72, 2, mine("np_c1", "dim"), slot=T.STR_ARTIST, dec=width // 8)
        return p.ws
    below = 24 if o["np_artist"] and artist else 0
    for k, pitch in ((4, 25), (3, 20)):
        n = min(rows, max(1, (low - y - below) // pitch))
        lines, cut = T.wrap(title, width, wide(k), T.TEXT_MAX)
        if k == 3 or (len(lines) <= min(n, 3) and not cut):
            break
    for r in T._cut(lines, n, width, wide(k), T.TEXT_MAX):
        y += pitch
        p.text(x, y, k, r, mine("np_c2", "ink"))
    if below:
        p.text(x, y + 23, 2, T._one(artist, width, wide(2), T.TEXT_MAX), mine("np_c1", "dim"))
    return p.ws


_PITCH = 21


def _message(p, y, rows, fg="dim"):
    if rows:
        p.ws.append(p.T.Widget(p.T.T_PARA, 26, y - _UP[RUNNING], sysfont.BODY, 1, h=_PITCH, fg=p.c[fg], bg=p.c["back"], text="\n".join(rows), flags=p.T.F_TRANS))


def _body(t):
    from . import screentheme as T
    return T.wrap(t, 268, letters().width, T._ROW_MAX)[0]


def notifications(o, items, n) -> list:
    """The overview of the notifications page; n: rows of the newest message."""
    from . import screentheme as T
    p, L, show = Page(int(o["bp_look"])), letters(), o["nt_show"]
    wide = lambda k: lambda t: L.width(t, 0, k)
    p.text(16, 40, 4, BELL, "accent")
    p.text(50, 40, 4, "%d new" % len(items) if items else "Nothing new")
    if items and show != T.NOTIF_APP:
        p.text(304, 39, 2, "Fn+Enter", "dim", T.RIGHT)
    if not items:
        return p.ws
    p.panel(10, 54, 300, 110)
    app, title, body = items[0]
    if show == T.NOTIF_APP:
        counts = {}
        for a, _, _ in items:
            counts[a] = counts.get(a, 0) + 1
        for i, (a, c) in enumerate(sorted(counts.items(), key=lambda kv: -kv[1])[:4]):
            p.text(26, 80 + 24 * i, 3, T._one("%d  %s" % (c, a), 268, wide(3), T.TEXT_MAX))
        return p.ws
    p.text(26, 77, 1, T._one(app, 268, wide(1), T.TEXT_MAX), "accent")
    p.text(26, 100, 3, T._one(title or app, 268, wide(3), T.TEXT_MAX))
    if show == T.NOTIF_SENDER:
        _message(p, 124, [T._one("%s: %s" % (a, t) if t else a, 268, L.width, T._ROW_MAX) for a, t, _ in items[1:1 + min(n, 2)]])
    else:
        _message(p, 124, T._cut(_body(body), min(n, 2), 268, L.width, T._ROW_MAX))
    return p.ws


def notification(o, place, app, title, rows) -> list:
    """One notification, to read; place: "2/5"."""
    from . import screentheme as T
    p, L = Page(int(o["bp_look"])), letters()
    p.text(20, 30, 3, T._one(app, 270 - L.width(place, 0, 2), lambda t: L.width(t, 0, 3), T.TEXT_MAX), "accent")
    p.text(304, 30, 2, place, "dim", T.RIGHT)
    p.panel(10, 42, 300, 122)
    if title:
        p.text(26, 66, 3, T._one(title, 268, lambda t: L.width(t, 0, 3), T.TEXT_MAX))
    _message(p, 90 if title else 68, rows, "ink")
    return p.ws


class Ready:
    """A finished page with the methods screentheme.notification_pages uses."""

    def __init__(self, look, widgets):
        from . import screentheme as T
        self.T, self.look, self.ws = T, look, widgets

    def build(self):
        return theme(self.look, self.ws).build()

    def fits(self):
        return all(len(w.text) <= 255 for w in self.ws) and len(self.build()) <= self.T.PC_PAGE_MAX

    def wrap(self, t):
        return _body(t)

    def cut(self, rows, n):
        return self.T._cut(rows, n, 268, letters().width, self.T._ROW_MAX)


READ_ROWS = (4, 5)                       # rows of a message on such a page: under a title, without one
