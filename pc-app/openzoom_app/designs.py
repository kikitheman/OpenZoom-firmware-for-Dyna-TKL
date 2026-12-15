"""The main screen designs: each paints its background picture and places the live parts (designkit.py). All artwork is drawn
by the code here; check a change with  python tools/design_preview.py OUTDIR"""
import math
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from .designkit import CENTRE, HEIGHT, LEFT, RIGHT, SS, WIDTH, design, mix     # noqa: F401  (for the designs)


def _grain(im, seed, amp):
    """Fine even noise, amp levels either way, on a canvas-sized image."""
    rnd = random.Random(seed)
    w, h = im.size
    tex = Image.new("L", (w, h))
    tex.putdata([128 + rnd.randint(-amp, amp) for _ in range(w * h)])
    return ImageChops.add(im, Image.merge("RGB", (tex, tex, tex)), 1.0, -128)


def _brushed(im, seed, amp):
    """Fine horizontal streaks, like brushed metal, on a canvas-sized image."""
    rnd = random.Random(seed)
    w, h = im.size
    rows = [128 + rnd.randint(-amp, amp) for _ in range(h)]
    tex = Image.new("L", (w, h))
    tex.putdata([rows[y] for y in range(h) for _ in range(w)])
    tex = tex.filter(ImageFilter.GaussianBlur(1.5))
    return ImageChops.add(im, Image.merge("RGB", (tex, tex, tex)), 1.0, -128)


def _vignette(im, amount):
    """Darkens the corners of a canvas-sized image by amount (0 to 1)."""
    w, h = im.size
    m = Image.new("L", (WIDTH, HEIGHT), round(255 * (1 - amount)))
    ImageDraw.Draw(m).ellipse([-WIDTH * 0.2, -HEIGHT * 0.3, WIDTH * 1.2, HEIGHT * 1.3], fill=255)
    m = m.filter(ImageFilter.GaussianBlur(14)).resize((w, h), Image.BICUBIC)
    return Image.composite(im, Image.new("RGB", (w, h), "#000000"), m)


def _stars(d, rnd, n, x0, x1, y0, y1, colour):
    for _ in range(n):
        x, y = rnd.uniform(x0, x1), rnd.uniform(y0, y1)
        r = rnd.choice((0.4, 0.5, 0.6, 0.8))
        d.ellipse([(x - r) * SS, (y - r) * SS, (x + r) * SS, (y + r) * SS], fill=colour)


def _pine(d, cx, base, h, w, colour):
    """A pine of three tiers standing on base (screen pixels)."""
    for top, bottom, half in ((base - h, base - h * 0.35, w * 0.5),
                              (base - h * 0.72, base - h * 0.12, w * 0.7),
                              (base - h * 0.42, base, w * 0.95)):
        d.polygon([(cx * SS, top * SS), ((cx + half) * SS, bottom * SS), ((cx - half) * SS, bottom * SS)], fill=colour)


def _skyline(d, seed, colour, lo, hi, widths, windows=None):
    """Buildings of random widths and heights (screen pixels) down to the bottom edge; windows lit in colour windows."""
    r = random.Random(seed)
    x = -4.0
    while x < WIDTH + 4:
        w = r.uniform(*widths)
        top = r.uniform(lo, hi)
        d.rectangle([x * SS, top * SS, (x + w) * SS - 1, HEIGHT * SS], fill=colour)
        if windows:
            for wy in range(int(top) + 5, HEIGHT - 4, 6):
                for wx in range(int(x) + 3, int(x + w) - 2, 4):
                    if r.random() < 0.3:
                        c = mix(colour, windows, r.uniform(0.25, 0.6))
                        d.rectangle([wx * SS, wy * SS, (wx + 2) * SS - 1, (wy + 3) * SS - 1], fill=c)
        x += w + r.uniform(0, 2)


@design("Dusk hills", text="#fff4e8", dim="#e8b8b0", back=("#1c1238", "#5a2a50"), accent="#ffc890")
def dusk_hills(k):
    im = k.gradient([(0, "#1d1446"), (0.45, "#6a2c66"), (0.75, "#d8604e"), (1, "#f2a65a")], 90)
    im = k.glow(im, 232, 122, 70, "#ffd9a0", 0.75)
    d = ImageDraw.Draw(im)
    d.ellipse([(232 - 17) * SS, (116 - 17) * SS, (232 + 17) * SS, (116 + 17) * SS], fill="#ffe9c4")
    for colour, pts in (("#74305a", [(0, 124), (50, 106), (105, 126), (165, 108), (226, 130), (284, 98), (320, 108)]),
                        ("#4a2148", [(0, 138), (70, 122), (140, 142), (215, 126), (270, 140), (320, 130)]),
                        ("#1e1030", [(0, 150), (90, 140), (180, 152), (250, 143), (320, 150)])):
        d.polygon([(x * SS, y * SS) for x, y in pts] + [(320 * SS, 172 * SS), (0, 172 * SS)], fill=colour)
    k.paint(im)
    k.motion("twinkle", "#ffe9d0", 14, 1, box=(0, 0, 320, 60))
    k.motion("drift", "#ffc890", 8, 2, 14, box=(0, 118, 320, 50))
    s = k.font("seguisb.ttf,segoeui.ttf,arial.ttf", 19)
    k.connection(12, 8, s, LEFT, "#ffc890")
    k.spot("spot_top", 150, 8, 110, s, CENTRE, "#fff4e8")
    k.battery(273, 8, s, RIGHT, "#fff4e8")
    k.battery_icon(308, 11, "#fff4e8")
    k.clock(160, 34, 296, 62, "segoeuisl.ttf,segoeui.ttf,arial.ttf", CENTRE, "#ffffff")
    k.weekday(12, 98, s, LEFT, "#ffe0c8")
    k.date(60, 98, s, LEFT, "#ffe0c8")
    k.spot("spot_mid", 308, 98, 100, s, RIGHT, "#ffffff")
    k.layer(12, 149, s, LEFT, "#d8b0c0")
    k.caps(92, 149, s, LEFT, "#1e1030", "#ffc890")
    k.spot("spot_low", 200, 149, 100, s, CENTRE, "#fff4e8")
    k.system(308, 149, s, RIGHT, "#d8b0c0")


@design("Graphite", text="#f3f5f8", dim="#9aa3ae", back=("#1f2227", "#2b2f36"), accent="#ff8a3d", caps="#ff8a3d")
def graphite(k):
    im = k.gradient([(0, "#50565f"), (0.16, "#2c3037"), (0.8, "#202328"), (1, "#3a3f47")], 90)        # brushed metal
    im = _brushed(im, 7, 7)
    glass = k.gradient([(0, "#08090b"), (0.5, "#121418"), (1, "#1b1e23")], 90)                         # sunk behind it: the clock
    glass = k.glow(glass, 160, 124, 120, "#ff7a2a", 0.22)
    glass = k.panel(glass, 0, 0, 320, 62, 0, "#ffffff", alpha=0.03)
    hole = Image.new("L", im.size, 0)
    ImageDraw.Draw(hole).rounded_rectangle([10 * SS, 32 * SS, 310 * SS, 116 * SS], 10 * SS, fill=255)
    shade = hole.filter(ImageFilter.GaussianBlur(3 * SS))
    im = Image.composite(Image.new("RGB", im.size, "#0c0d0f"), im, shade.point(lambda v: v * 6 // 10))
    im = Image.composite(glass, im, hole)
    im = k.panel(im, 10, 32, 300, 84, 10, "#000000", alpha=0, line="#8a929e", line_alpha=0.45)
    d = ImageDraw.Draw(im)
    for x in range(30, 291, 5):                                                                         # a fine scale under the clock
        major = (x - 30) % 25 == 0
        d.line([(x * SS, 112 * SS), (x * SS, (105 if major else 109) * SS)], fill="#ff8a3d" if major else "#5a616b", width=SS)
    for x in (110, 196):
        d.line([(x * SS, 124 * SS), (x * SS, 164 * SS)], fill="#14161a", width=SS)
        d.line([((x + 1) * SS, 124 * SS), ((x + 1) * SS, 164 * SS)], fill="#4c525b", width=SS)
    k.paint(im)
    s = k.font("bahnschrift.ttf,segoeui.ttf,arial.ttf", 18)
    k.connection(14, 8, s, LEFT, "#ffa060")
    k.spot("spot_top", 160, 8, 110, s, CENTRE, "#f3f5f8")
    k.battery(271, 8, s, RIGHT, "#f3f5f8")
    k.battery_icon(306, 10, "#f3f5f8")
    k.clock(160, 34, 280, 68, "bahnschrift.ttf,segoeui.ttf,arial.ttf", CENTRE, "#ffffff")
    k.weekday(14, 124, s, LEFT, "#c3cad3")
    k.spot("spot_mid", 153, 124, 82, s, CENTRE, "#ffffff")
    k.date(306, 124, s, RIGHT, "#c3cad3")
    k.layer(14, 147, s, LEFT, "#c3cad3")
    k.caps(206, 147, s, LEFT, "#121316", "#ff8a3d")
    k.spot("spot_low", 153, 147, 82, s, CENTRE, "#ffffff")
    k.system(306, 147, s, RIGHT, "#c3cad3")


@design("Glass", text="#ffffff", dim="#cfe0ff", back=("#0a1233", "#2a1656"), accent="#9fe8ff")
def glass(k):
    im = k.gradient([(0, "#0a1233"), (1, "#140f2c")], 70)
    im = k.glow(im, 36, 34, 110, "#2466d6", 0.85)
    im = k.glow(im, 292, 40, 105, "#7a3fe0", 0.8)
    im = k.glow(im, 200, 168, 110, "#10a99c", 0.7)
    im = k.panel(im, 10, 6, 300, 32, 14, "#ffffff", alpha=0.14, line="#ffffff", line_alpha=0.4)
    im = k.panel(im, 10, 42, 300, 70, 20, "#ffffff", alpha=0.12, line="#ffffff", line_alpha=0.3)
    im = k.panel(im, 10, 116, 300, 50, 16, "#ffffff", alpha=0.12, line="#ffffff", line_alpha=0.3)
    k.paint(im)
    k.motion("drift", "#ffffff", 8, 3, 10, second="#9fe8ff")
    s = k.font("segoeui.ttf,arial.ttf", 18)
    sb = k.font("seguisb.ttf,segoeui.ttf,arial.ttf", 18)
    k.connection(24, 12, sb, LEFT, "#bfe9ff")
    k.spot("spot_top", 100, 12, 80, s, CENTRE, "#ffffff")
    k.spot("spot_low", 212, 12, 80, s, CENTRE, "#ffffff")
    k.battery(296, 12, sb, RIGHT, "#ffffff")
    k.clock(160, 46, 276, 62, "candaral.ttf,candara.ttf,arial.ttf", CENTRE, "#ffffff")
    k.weekday(24, 123, s, LEFT, "#cfe0ff")
    k.date(296, 123, s, RIGHT, "#cfe0ff")
    k.layer(24, 142, s, LEFT, "#cfe0ff")
    k.caps(96, 142, s, LEFT, "#0a1233", "#9fe8ff")
    k.spot("spot_mid", 160, 142, 90, s, CENTRE, "#ffffff")
    k.system(296, 142, s, RIGHT, "#cfe0ff")


@design("Aurora", text="#f4fff9", dim="#b4e6d6", back=("#050b1c", "#0d2a3a"), accent="#7dffc4")
def aurora(k):
    sky = k.gradient([(0, "#030616"), (0.6, "#0a1c38"), (1, "#123a48")], 90).resize((WIDTH, HEIGHT), Image.BICUBIC)
    rnd = random.Random(11)
    rays = [rnd.random() for _ in range(84)]
    curtains = []                                # each hangs from a wavy lower edge, with rays that fade upwards
    for low, high, base, amp, ph, tall, power in (("#3dffae", "#5a5cff", 100, 12, 0.4, 34, 0.62), ("#2be0c8", "#a050ff", 74, 10, 2.7, 26, 0.42)):
        curtains.append((tuple(int(low[i:i + 2], 16) for i in (1, 3, 5)), tuple(int(high[i:i + 2], 16) for i in (1, 3, 5)), base, amp, ph, tall, power))
    raw = sky.tobytes()
    px = list(zip(raw[::3], raw[1::3], raw[2::3]))
    for x in range(WIDTH):
        n, f = x // 4, (x % 4) / 4
        ray = rays[n] + (rays[n + 1] - rays[n]) * f
        for low, high, base, amp, ph, tall, power in curtains:
            edge = base + amp * math.sin(x / 46 + ph) + 5 * math.sin(x / 19 + 2 * ph)
            t = tall * (0.65 + 0.7 * ray)
            for y in range(HEIGHT):
                up = edge - y
                a = math.exp(up / 4) if up < 0 else math.exp(-up / t)
                a *= power * (0.6 + 0.4 * ray)
                if a > 0.01:
                    m = min(1, max(0, up / (1.6 * t)))
                    p = px[y * WIDTH + x]
                    px[y * WIDTH + x] = tuple(min(255, round(p[i] + (low[i] + (high[i] - low[i]) * m) * a)) for i in range(3))
    sky.putdata(px)
    im = sky.resize((WIDTH * SS, HEIGHT * SS), Image.BICUBIC)
    im = k.panel(im, 0, 28, 320, 62, 0, "#030616", alpha=0.22)
    im = im.filter(ImageFilter.GaussianBlur(SS))
    d = ImageDraw.Draw(im)
    _stars(d, random.Random(4), 34, 4, 316, 3, 60, "#b8cfe8")
    d.polygon([(x * SS, y * SS) for x, y in ((0, 140), (60, 126), (120, 138), (190, 122), (260, 137), (320, 125), (320, 172), (0, 172))], fill="#0a2430")
    r2 = random.Random(5)
    for colour, base, tall, step in (("#061820", 162, (22, 34), (9, 14)), ("#020a10", 174, (26, 42), (12, 19))):
        x = -4.0
        while x < 330:
            _pine(d, x, base, r2.uniform(*tall), r2.uniform(9, 13), colour)
            x += r2.uniform(*step)
        d.rectangle([0, min(171, base - 4) * SS, 320 * SS, 172 * SS], fill=colour)
    k.paint(im)
    k.motion("twinkle", "#ffffff", 18, 1, box=(0, 0, 320, 70), second="#b0ffe0")
    s = k.font("seguisb.ttf,segoeui.ttf,arial.ttf", 18)
    k.connection(12, 7, s, LEFT, "#8dffcc")
    k.spot("spot_top", 160, 7, 110, s, CENTRE, "#f4fff9")
    k.battery(273, 7, s, RIGHT, "#f4fff9")
    k.battery_icon(308, 10, "#f4fff9")
    k.clock(160, 27, 296, 66, "segoeuisl.ttf,segoeui.ttf,arial.ttf", CENTRE, "#ffffff")
    k.weekday(12, 112, s, LEFT, "#d8fff0")
    k.spot("spot_mid", 160, 112, 90, s, CENTRE, "#ffffff")
    k.date(308, 112, s, RIGHT, "#d8fff0")
    k.layer(12, 148, s, LEFT, "#a8d8cc")
    k.caps(92, 148, s, LEFT, "#050b1c", "#7dffc4")
    k.spot("spot_low", 200, 148, 80, s, CENTRE, "#f4fff9")
    k.system(308, 148, s, RIGHT, "#a8d8cc")


@design("Synthwave", text="#fff2fb", dim="#ffa6dc", back=("#14002a", "#3a0a52"), accent="#2ef2ff", caps="#ff3ea5")
def synthwave(k):
    im = k.gradient([(0, "#12002a"), (0.5, "#3a0b52"), (0.63, "#8a1a66"), (0.64, "#1a0630"), (1, "#0a0118")], 90)
    im = k.glow(im, 160, 108, 80, "#ff3d8b", 0.45)
    d = ImageDraw.Draw(im)
    cx, cy, r = 160, 108, 45
    for y in range(64, 108):
        if y >= 84 and y % 5 in (0, 1):             # slits in the lower half of the sun
            continue
        half = math.sqrt(r * r - (y + 0.5 - cy) ** 2)
        d.rectangle([(cx - half) * SS, y * SS, (cx + half) * SS - 1, (y + 1) * SS - 1],
                    fill=mix("#ffd27a", "#ff3d8b", (y - 64) / 44))
    mask = Image.new("L", im.size, 0)
    md = ImageDraw.Draw(mask)
    for j in range(-6, 7):
        md.line([(160 * SS, 108 * SS), ((160 + j * 46) * SS, 172 * SS)], fill=120, width=SS)
    for i in range(1, 9):
        y = 108 + 64 * (i / 8) ** 1.8
        md.line([(0, y * SS), (320 * SS, y * SS)], fill=140, width=SS)
    mask = mask.filter(ImageFilter.GaussianBlur(SS * 0.6))
    im = Image.composite(Image.new("RGB", im.size, "#2ef2ff"), im, mask)
    im = k.panel(im, 0, 112, 320, 60, 2, "#12002a", alpha=0.5)
    k.paint(im)
    k.motion("twinkle", "#ffd8ff", 16, 1, box=(0, 0, 320, 62))
    s = k.font("segoeui.ttf,arial.ttf", 18)
    sb = k.font("seguisb.ttf,segoeui.ttf,arial.ttf", 18)
    k.connection(12, 6, sb, LEFT, "#2ef2ff")
    k.spot("spot_top", 160, 6, 110, s, CENTRE, "#fff2fb")
    k.battery(308, 6, sb, RIGHT, "#fff2fb")
    k.clock(160, 24, 300, 40, "consola.ttf,consolas.ttf,arial.ttf", CENTRE, "#fff2fb")
    k.weekday(12, 118, s, LEFT, "#2ef2ff")
    k.caps(60, 118, s, LEFT, "#fff2fb", "#ff3ea5")
    k.spot("spot_mid", 160, 118, 90, s, CENTRE, "#fff2fb")
    k.date(308, 118, s, RIGHT, "#ffa6dc")
    k.layer(12, 144, s, LEFT, "#ffa6dc")
    k.spot("spot_low", 160, 144, 90, s, CENTRE, "#fff2fb")
    k.system(308, 144, s, RIGHT, "#ffa6dc")


@design("Paper", text="#2a2420", dim="#7a6d60", back=("#f4efe6", "#e6dccb"), accent="#b8583a", caps="#b8583a")
def paper(k):
    im = k.gradient([(0, "#f8f4ec"), (1, "#eae1d1")], 110)
    im = _grain(im, 3, 2)
    im = _vignette(im, 0.10)
    d = ImageDraw.Draw(im)
    d.rectangle([14 * SS, 9 * SS, 18 * SS - 1, 13 * SS - 1], fill="#b8583a")
    d.line([(14 * SS, 30 * SS), (306 * SS, 30 * SS)], fill="#b8583a", width=SS)
    d.line([(14 * SS, 117 * SS), (306 * SS, 117 * SS)], fill="#cbbda8", width=SS)
    k.paint(im)
    s = k.font("corbel.ttf,calibri.ttf,arial.ttf", 18)
    k.weekday(24, 8, s, LEFT, "#2a2420")
    k.system(160, 8, s, CENTRE, "#7a6d60")
    k.date(306, 8, s, RIGHT, "#b8583a")
    k.clock(14, 36, 292, 76, "georgia.ttf,cambria.ttf,arial.ttf", LEFT, "#2a2420")
    k.spot("spot_top", 14, 124, 90, s, LEFT, "#2a2420")
    k.spot("spot_mid", 160, 124, 90, s, CENTRE, "#2a2420")
    k.spot("spot_low", 306, 124, 90, s, RIGHT, "#2a2420")
    k.connection(14, 148, s, LEFT, "#8f3f25")
    k.layer(72, 148, s, LEFT, "#7a6d60")
    k.caps(150, 148, s, LEFT, "#f8f4ec", "#b8583a")
    k.battery(306, 148, s, RIGHT, "#2a2420")


@design("Cockpit", text="#f4f1e8", dim="#9aa6ad", back=("#0a0f14", "#1a222a"), accent="#ffb020", caps="#ffb020")
def cockpit(k):
    im = k.gradient([(0, "#1c242c"), (0.4, "#0c1116"), (1, "#040608")], 90)
    im = k.glow(im, 160, 30, 150, "#1f5a78", 0.35)
    lit, d = Image.new("RGB", im.size, "#000000"), None
    d = ImageDraw.Draw(lit)                       # a rev counter over the whole width: bars that rise and turn from blue to red
    n = 62
    for i in range(n):
        t = i / (n - 1)
        x = 12 + i * 296 / n
        top = 31 - 11 * t ** 1.7 + 11
        colour = mix("#2aa8e0", "#ffb020", min(1, t / 0.62)) if t < 0.62 else mix("#ffb020", "#ff3a30", min(1, (t - 0.62) / 0.3))
        d.polygon([((x + 1.5) * SS, top * SS), ((x + 4.5) * SS, top * SS), ((x + 3) * SS, 50 * SS), (x * SS, 50 * SS)], fill=colour)
    im = ImageChops.screen(im, lit.filter(ImageFilter.GaussianBlur(4 * SS)).point(lambda v: v * 8 // 10))
    im = ImageChops.screen(im, lit)
    d = ImageDraw.Draw(im)
    d.line([(12 * SS, 53 * SS), (308 * SS, 53 * SS)], fill="#5a6872", width=SS)
    im = k.panel(im, 8, 118, 304, 48, 9, "#8fb8d0", alpha=0.08, line="#8fb8d0", line_alpha=0.28)
    k.paint(im)
    s = k.font("bahnschrift.ttf,segoeui.ttf,arial.ttf", 18)
    k.connection(14, 7, s, LEFT, "#ffc050")
    k.spot("spot_top", 160, 7, 110, s, CENTRE, "#f4f1e8")
    k.battery(271, 7, s, RIGHT, "#f4f1e8")
    k.battery_icon(306, 9, "#f4f1e8")
    k.clock(160, 55, 296, 62, "bahnschrift.ttf,segoeui.ttf,arial.ttf", CENTRE, "#ffffff")
    k.weekday(18, 123, s, LEFT, "#b8c6cf")
    k.spot("spot_mid", 160, 123, 90, s, CENTRE, "#ffc050")
    k.date(302, 123, s, RIGHT, "#b8c6cf")
    k.layer(18, 144, s, LEFT, "#b8c6cf")
    k.caps(96, 144, s, LEFT, "#0a0f14", "#ffb020")
    k.spot("spot_low", 200, 144, 90, s, CENTRE, "#f4f1e8")
    k.system(302, 144, s, RIGHT, "#b8c6cf")


@design("City night", text="#fff7ee", dim="#c9c2ff", back=("#07061a", "#3a2256"), accent="#ffd27a", caps="#ffd27a")
def city_night(k):
    im = k.gradient([(0, "#0b0a2c"), (0.45, "#2c1c5c"), (0.72, "#8a3a74"), (0.9, "#e07a6a"), (1, "#f0a070")], 90)
    im = k.glow(im, 92, 128, 110, "#ff9a7a", 0.45)
    d = ImageDraw.Draw(im)
    _skyline(d, 3, "#5c2f6c", 104, 128, (12, 22))
    im = Image.blend(im, k.gradient([(0, "#0b0a2c"), (1, "#c05a78")], 90), 0.18)          # haze between the rows
    d = ImageDraw.Draw(im)
    _skyline(d, 8, "#34204f", 118, 144, (14, 24), "#ffb070")
    _skyline(d, 13, "#120e2c", 136, 150, (18, 34))
    r = random.Random(21)
    for _ in range(46):                                                                    # lit windows above and below the last row of text
        x, y = r.randrange(2, 316, 5), r.choice((139, 143, 167))
        if im.getpixel((x * SS, (y - 2) * SS))[0] < 30:
            d.rectangle([x * SS, y * SS, (x + 2) * SS - 1, (y + 2) * SS - 1], fill=mix("#6a4030", "#ffd890", r.random()))
    k.paint(im)
    k.motion("twinkle", "#ffffff", 16, 1, box=(0, 0, 320, 64))
    k.motion("rain", "#c8b8ff", 14, 1, 26, box=(0, 0, 320, 130))
    s = k.font("seguisb.ttf,segoeui.ttf,arial.ttf", 18)
    k.connection(14, 8, s, LEFT, "#ffd890")
    k.spot("spot_top", 160, 8, 110, s, CENTRE, "#fff7ee")
    k.battery(271, 8, s, RIGHT, "#fff7ee")
    k.battery_icon(306, 11, "#fff7ee")
    k.clock(160, 28, 292, 60, "segoeuisl.ttf,segoeui.ttf,arial.ttf", CENTRE, "#ffffff")
    k.weekday(14, 88, s, LEFT, "#ffe6dc")
    k.spot("spot_mid", 160, 88, 90, s, CENTRE, "#ffffff")
    k.date(306, 88, s, RIGHT, "#ffe6dc")
    k.layer(14, 147, s, LEFT, "#d8ccf0")
    k.caps(94, 147, s, LEFT, "#07061a", "#ffd27a")
    k.spot("spot_low", 200, 147, 90, s, CENTRE, "#fff7ee")
    k.system(306, 147, s, RIGHT, "#d8ccf0")


@design("Mono", text="#f5f5f5", dim="#7c7c7c", back=("#000000", "#000000"), accent="#ff6a2b", caps="#ff6a2b")
def mono(k):
    im, d = k.canvas("#000000")
    d.rectangle([14 * SS, 8 * SS, 18 * SS - 1, 12 * SS - 1], fill="#ff6a2b")
    d.line([(14 * SS, 27 * SS), (306 * SS, 27 * SS)], fill="#262626", width=SS)
    d.line([(14 * SS, 126 * SS), (306 * SS, 126 * SS)], fill="#262626", width=SS)
    k.paint(im)
    s = k.font("segoeui.ttf,arial.ttf", 17)
    k.weekday(24, 8, s, LEFT, "#f5f5f5")
    k.system(160, 8, s, CENTRE, "#7c7c7c")
    k.date(306, 8, s, RIGHT, "#f5f5f5")
    k.clock(160, 28, 304, 94, "bahnschrift.ttf,arial.ttf", CENTRE, "#f5f5f5")
    k.spot("spot_top", 14, 130, 90, s, LEFT, "#f5f5f5")
    k.spot("spot_mid", 160, 130, 90, s, CENTRE, "#f5f5f5")
    k.spot("spot_low", 306, 130, 90, s, RIGHT, "#f5f5f5")
    k.connection(14, 150, s, LEFT, "#ff6a2b")
    k.layer(84, 150, s, LEFT, "#ff6a2b")
    k.caps(150, 150, s, LEFT, "#000000", "#ff6a2b")
    k.battery(306, 150, s, RIGHT, "#7c7c7c")


@design("Sakura", text="#fff6f6", dim="#ffd0dc", back=("#3a2148", "#a04a70"), accent="#ffd0dc", caps="#ffc0d0")
def sakura(k):
    im = k.gradient([(0, "#2e1d4a"), (0.4, "#7a3a6e"), (0.7, "#d8708a"), (1, "#f8b8a8")], 90)
    im = k.glow(im, 160, 104, 120, "#ffd8c8", 0.55)
    d = ImageDraw.Draw(im)
    slope = lambda x: 62 * (1 / (1 + (abs(x - 160) / 62) ** 1.7))                       # a lone volcano with a snow cap
    d.polygon([(x * SS, (142 - slope(x)) * SS) for x in range(0, 321, 2) if abs(x - 160) > 7 or x % 4 == 0] + [(320 * SS, 172 * SS), (0, 172 * SS)], fill="#6a3f78")
    cap = [(x, 142 - slope(x)) for x in range(130, 191, 2)]
    d.polygon([(x * SS, y * SS) for x, y in cap] + [(x * SS, y * SS) for x, y in ((190, 109), (183, 104), (177, 112), (169, 103), (161, 113), (153, 103), (145, 111), (138, 104), (130, 109))], fill="#f6d8dc")
    mist = Image.new("L", im.size, 0)
    ImageDraw.Draw(mist).ellipse([-40 * SS, 126 * SS, 360 * SS, 158 * SS], fill=150)
    im = Image.composite(Image.new("RGB", im.size, "#f0a8b0"), im, mist.filter(ImageFilter.GaussianBlur(7 * SS)))
    d = ImageDraw.Draw(im)
    r = random.Random(9)
    for colours, base, size in ((("#a84c7c", "#b85a88", "#98406f"), 152, (7, 12)), (("#4a1f48", "#552552", "#40193f"), 166, (10, 16))):   # blossoming trees
        for x in range(-6, 330, 5):
            q = r.uniform(*size)
            y = base + 5 * math.sin(x / 23) + r.uniform(-2, 4)
            d.ellipse([(x - q) * SS, (y - q) * SS, (x + q) * SS, (y + q) * SS], fill=r.choice(colours))
        d.rectangle([0, (base + 6) * SS, 320 * SS, 172 * SS], fill=colours[0])
    for _ in range(80):
        x, y, q = r.uniform(0, 320), r.uniform(140, 150), r.uniform(0.6, 1.3)
        d.ellipse([(x - q) * SS, (y - q) * SS, (x + q) * SS, (y + q) * SS], fill=r.choice(("#ffc0d4", "#ffd8e0", "#f090b0")))
    im = k.panel(im, 0, 148, 320, 24, 0, "#3a1538", alpha=0.45)
    k.paint(im)
    k.motion("fall", "#ffc4d6", 14, 3, 16, second="#fff0f4")
    s = k.font("seguisb.ttf,segoeui.ttf,arial.ttf", 18)
    k.connection(12, 8, s, LEFT, "#ffd0dc")
    k.spot("spot_top", 160, 8, 110, s, CENTRE, "#fff6f6")
    k.battery(273, 8, s, RIGHT, "#fff6f6")
    k.battery_icon(308, 11, "#fff6f6")
    k.clock(160, 24, 292, 56, "candaral.ttf,segoeuil.ttf,arial.ttf", CENTRE, "#ffffff")
    k.weekday(12, 84, s, LEFT, "#ffffff")
    k.spot("spot_mid", 60, 84, 60, s, LEFT, "#ffffff")
    k.date(308, 84, s, RIGHT, "#ffffff")
    k.layer(12, 149, s, LEFT, "#ffd0dc")
    k.caps(94, 149, s, LEFT, "#3a1538", "#ffc0d0")
    k.spot("spot_low", 200, 149, 90, s, CENTRE, "#fff6f6")
    k.system(308, 149, s, RIGHT, "#ffd0dc")


@design("Deep sea", text="#f0fbff", dim="#a8d8e8", back=("#03233c", "#0a5a70"), accent="#8af0e8", caps="#ffd880")
def deep_sea(k):
    im = k.gradient([(0, "#127488"), (0.3, "#0a5878"), (0.7, "#052c4c"), (1, "#021226")], 90)
    rays = Image.new("L", im.size, 0)
    d = ImageDraw.Draw(rays)
    for x, w, lean, a in ((60, 16, -46, 70), (118, 30, -30, 60), (182, 18, 6, 75), (236, 34, 34, 60), (292, 14, 58, 55)):
        d.polygon([(x * SS, -4 * SS), ((x + w) * SS, -4 * SS), ((x + 2.2 * w + lean) * SS, 150 * SS), ((x + lean - w) * SS, 150 * SS)], fill=a)
    fade = k.gradient([(0, "#ffffff"), (0.85, "#000000"), (1, "#000000")], 90).convert("L")
    rays = ImageChops.multiply(rays.filter(ImageFilter.GaussianBlur(5 * SS)), fade)
    im = Image.composite(Image.new("RGB", im.size, "#b8fff4"), im, rays)
    im = k.panel(im, 0, 0, 320, 92, 0, "#04395a", alpha=0.25).filter(ImageFilter.GaussianBlur(2 * SS))
    d = ImageDraw.Draw(im)

    def fish(x, y, n, colour):
        d.ellipse([(x - n) * SS, (y - n * 0.36) * SS, (x + n) * SS, (y + n * 0.36) * SS], fill=colour)
        d.polygon([((x + n * 0.75) * SS, y * SS), ((x + n * 1.55) * SS, (y - n * 0.45) * SS), ((x + n * 1.35) * SS, y * SS), ((x + n * 1.55) * SS, (y + n * 0.45) * SS)], fill=colour)
    for x, y, n in ((226, 122, 5), (240, 117, 4.4), (243, 127, 4.6), (256, 121, 4), (259, 131, 3.8), (272, 125, 3.4), (214, 130, 4)):
        fish(x, y, n, "#0b5a7c")
    r = random.Random(6)
    for colour, base, tall, step in (("#053a56", 154, (20, 38), (17, 34)), ("#021828", 166, (16, 32), (22, 44))):   # kelp on two ridges
        d.polygon([(x * SS, (base + 5 * math.sin(x / 37 + base)) * SS) for x in range(0, 321, 8)] + [(320 * SS, 172 * SS), (0, 172 * SS)], fill=colour)
        x = r.uniform(4, 14)
        while x < 320:
            h, ph = r.uniform(*tall), r.uniform(0, 6)
            pts = [((x + 3 * math.sin(t / 6 + ph) * t / h) * SS, (base + 4 - t) * SS) for t in range(0, int(h), 2)]
            d.line(pts, fill=colour, width=round(2.2 * SS), joint="curve")
            for q, (a, b) in enumerate(pts[2:-1:2]):
                o = 5 * SS if q % 2 else -5 * SS
                d.ellipse([min(a, a + o), b - 1.2 * SS, max(a, a + o), b + 1.2 * SS], fill=colour)
            x += r.uniform(*step)
    k.paint(im)
    k.motion("rise", "#a8f0f4", 14, 3, 14, box=(0, 20, 320, 140), second="#e8ffff")
    k.motion("rise", "#70c8dc", 10, 2, 9, box=(0, 20, 320, 140))
    s = k.font("seguisb.ttf,segoeui.ttf,arial.ttf", 18)
    k.connection(12, 7, s, LEFT, "#f0fbff")
    k.spot("spot_top", 160, 7, 110, s, CENTRE, "#ffffff")
    k.battery(273, 7, s, RIGHT, "#ffffff")
    k.battery_icon(308, 10, "#ffffff")
    k.clock(160, 27, 292, 62, "segoeuisl.ttf,segoeui.ttf,arial.ttf", CENTRE, "#ffffff")
    k.weekday(12, 92, s, LEFT, "#c8f0f8")
    k.spot("spot_mid", 160, 92, 90, s, CENTRE, "#ffffff")
    k.date(308, 92, s, RIGHT, "#c8f0f8")
    k.layer(12, 149, s, LEFT, "#a8d8e8")
    k.caps(94, 149, s, LEFT, "#021226", "#ffd880")
    k.spot("spot_low", 200, 149, 90, s, CENTRE, "#f0fbff")
    k.system(308, 149, s, RIGHT, "#a8d8e8")
