"""The main screen designs: each paints its background picture and places the live parts (designkit.py). All artwork is drawn
by the code here; check a change with  python tools/design_preview.py OUTDIR

Five designs in a macOS-inspired style: quiet colour, soft depth, frosted glass bars, light type."""
import math
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from .designkit import CENTRE, HEIGHT, LEFT, RIGHT, SS, WIDTH, design, mix     # noqa: F401  (for the designs)

SANS = SB = "seguisb.ttf,segoeui.ttf,arial.ttf"
CLOCKF = SEMI = "segoeuisl.ttf,segoeui.ttf,arial.ttf"


def solid(im, colour):
    return Image.new("RGB", im.size, colour)


def rrect_mask(im, x, y, w, h, r, fill=255):
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([x * SS, y * SS, (x + w) * SS - 1, (y + h) * SS - 1], r * SS, fill=fill)
    return m


def blob(im, cx, cy, rx, ry, colour, alpha=0.6, blur=20):
    """A soft coloured ellipse (screen px) -> new image."""
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).ellipse([(cx - rx) * SS, (cy - ry) * SS, (cx + rx) * SS, (cy + ry) * SS], fill=round(255 * alpha))
    m = m.filter(ImageFilter.GaussianBlur(blur * SS))
    return Image.composite(solid(im, colour), im, m)


def frost(im, x, y, w, h, r, tint="#ffffff", alpha=0.14, blur=5, edge=0.35, edge_colour="#ffffff", shadow=0.0):
    """Frosted glass: blurs what is behind the rounded box, tints it, adds a hairline edge and an optional drop shadow."""
    m = rrect_mask(im, x, y, w, h, r)
    if shadow:
        sh = Image.new("L", im.size, 0)
        sh.paste(m.point(lambda v: round(v * shadow)), (0, 2 * SS))
        sh = sh.filter(ImageFilter.GaussianBlur(3 * SS))
        im = Image.composite(solid(im, "#000000"), im, sh)
    out = Image.composite(im.filter(ImageFilter.GaussianBlur(blur * SS)), im, m)
    out = Image.composite(solid(im, tint), out, m.point(lambda v: round(v * alpha)))
    if edge:
        o = Image.new("L", im.size, 0)
        ImageDraw.Draw(o).rounded_rectangle([x * SS, y * SS, (x + w) * SS - 1, (y + h) * SS - 1], r * SS, outline=round(255 * edge), width=SS)
        out = Image.composite(solid(im, edge_colour), out, o)
    return out


def band(k, im, top, bottom, stops, angle=0, alpha=1.0, blur=0.5, step=2):
    """A shape between two curves top(x) and bottom(x) (screen px), filled with a gradient (stops as k.gradient) -> new image."""
    xs = list(range(-4, WIDTH + 5, step))
    pts = [(x * SS, top(x) * SS) for x in xs] + [(x * SS, bottom(x) * SS) for x in reversed(xs)]
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).polygon(pts, fill=round(255 * alpha))
    if blur:
        m = m.filter(ImageFilter.GaussianBlur(blur * SS))
    return Image.composite(k.gradient(stops, angle), im, m)


def grain(im, seed=1, amp=2):
    rnd = random.Random(seed)
    w, h = im.size
    tex = Image.new("L", (w // 4, h // 4))
    tex.putdata([128 + rnd.randint(-amp, amp) for _ in range((w // 4) * (h // 4))])
    tex = tex.resize((w, h), Image.NEAREST)
    return ImageChops.add(im, Image.merge("RGB", (tex, tex, tex)), 1.0, -128)


def brushed(im, seed=7, amp=7):
    rnd = random.Random(seed)
    w, h = im.size
    rows = [128 + rnd.randint(-amp, amp) for _ in range(h)]
    tex = Image.new("L", (w, h))
    tex.putdata([rows[y] for y in range(h) for _ in range(w)])
    tex = tex.filter(ImageFilter.GaussianBlur(1.5))
    return ImageChops.add(im, Image.merge("RGB", (tex, tex, tex)), 1.0, -128)


def vignette(im, amount=0.3):
    w, h = im.size
    m = Image.new("L", (WIDTH, HEIGHT), round(255 * (1 - amount)))
    ImageDraw.Draw(m).ellipse([-WIDTH * 0.2, -HEIGHT * 0.3, WIDTH * 1.2, HEIGHT * 1.3], fill=255)
    m = m.filter(ImageFilter.GaussianBlur(14)).resize((w, h), Image.BICUBIC)
    return Image.composite(im, Image.new("RGB", (w, h), "#000000"), m)


def stars(d, seed, n, x0, x1, y0, y1, colour):
    rnd = random.Random(seed)
    for _ in range(n):
        x, y, r = rnd.uniform(x0, x1), rnd.uniform(y0, y1), rnd.choice((0.4, 0.5, 0.6, 0.8))
        d.ellipse([(x - r) * SS, (y - r) * SS, (x + r) * SS, (y + r) * SS], fill=colour)


def line(im, x0, y0, x1, y1, colour, alpha=0.5, width=1):
    o = Image.new("L", im.size, 0)
    ImageDraw.Draw(o).line([(x0 * SS, y0 * SS), (x1 * SS, y1 * SS)], fill=round(255 * alpha), width=max(1, round(width * SS)))
    return Image.composite(solid(im, colour), im, o)


def wv(base, *waves):
    """curve(x) = base + sum amp*sin(x/len + phase)"""
    return lambda x: base + sum(a * math.sin(x / l + p) for a, l, p in waves)


def lift(f, dy):
    return lambda x: f(x) + dy


def hill(base, amp, f1, p1, f2=0.0, p2=0.0, a2=0.0):
    return lambda x: base + amp * math.sin(x / f1 + p1) + a2 * math.sin(x / f2 + p2 if f2 else 0)


def rimmed(k, im, top, bottom, stops, rim, rim_alpha=0.55, rim_w=1.4):
    im = band(k, im, top, bottom, stops, 90, blur=0.4)
    return band(k, im, top, lambda x: top(x) + rim_w, [(0, rim), (1, rim)], 0, alpha=rim_alpha, blur=0.6)


@design("Sequoia", text="#f2f6e8", dim="#b8d0b8", back=("#0e2a28", "#2a5a48"), accent="#ffd890")
def sequoia(k):
    im = k.gradient([(0, "#0b2a2e"), (0.4, "#1f5a52"), (0.72, "#5e8e7e"), (0.9, "#b8b890")], 90)
    im = k.glow(im, 250, 104, 110, "#f0d8a0", 0.5)
    im = k.glow(im, 250, 104, 34, "#f8e8c0", 0.55)
    layers = [
        (wv(104, (10, 38, 0.5), (5, 17, 2.0)), "#285c54", "#1f504c"),
        (wv(116, (11, 46, 1.9), (4, 19, 0.6)), "#245a52", "#1a4a46"),
        (wv(130, (10, 40, 3.4), (5, 15, 1.2)), "#1e4e48", "#143a38"),
        (wv(146, (8, 52, 0.2), (4, 21, 2.7)), "#143a38", "#0c2a2a"),
    ]
    for i, (top, c0, c1) in enumerate(layers):
        im = band(k, im, top, lambda x: 190, [(0, c0), (0.5, c1), (1, c1)], 90, 1.0, 0.6)
        if i < 3:   # fog bleeding over the layer's foot
            f = layers[i + 1][0]
            im = band(k, im, lift(f, -14), lift(f, 6), [(0, "#b8d4c4"), (1, "#b8d4c4")], 90, 0.10, 6)
    im = frost(im, 0, 0, 320, 30, 0, "#0a2022", 0.38, 6, edge=0)
    im = line(im, 0, 30, 320, 30, "#ffffff", 0.18)
    k.paint(im)
    k.rows(SANS, 15, 112, 157, 12, 308, conn="#ffd890", date="#ffffff", value="#ffffff", battery="#f2f6e8", label="#d8e8d0", caps=("#0c2a2a", "#ffd890"))
    k.clock(160, 34, 296, 62, CLOCKF, CENTRE, "#fffaf0", big=(30, 80))


@design("Ventura", text="#f4f8ff", dim="#a8c4f0", back=("#050a24", "#1a1450"), accent="#5ad0ff")
def ventura(k):
    im = k.gradient([(0, "#040a22"), (0.6, "#0a1244"), (1, "#1a0e48")], 40)
    im = blob(im, 60, 150, 110, 40, "#1a60d0", 0.35, 20)
    im = blob(im, 270, 40, 90, 40, "#8a30c8", 0.3, 20)
    rib = [
        (wv(96, (22, 70, 0.2), (7, 28, 1.0)), wv(112, (24, 66, 0.6), (7, 30, 1.4)), [(0, "#1a70d0"), (0.5, "#2a60f0"), (1, "#b040d8")], 0.5),
        (wv(80, (26, 80, 1.6), (6, 24, 0.3)), wv(94, (26, 78, 2.0), (6, 24, 0.9)), [(0, "#18a0d8"), (0.5, "#3a50f0"), (1, "#e050b8")], 0.45),
        (wv(122, (18, 60, 2.8), (6, 26, 0.5)), wv(138, (20, 58, 3.2), (6, 26, 1.1)), [(0, "#3a60ff"), (0.5, "#9040f0"), (1, "#ff60b0")], 0.5),
        (wv(60, (20, 90, 3.0), (5, 22, 2.0)), wv(70, (20, 88, 3.3), (5, 22, 2.4)), [(0, "#40a0ff"), (1, "#c050ff")], 0.35),
    ]
    for t, b, st, a in rib:
        im = band(k, im, t, b, st, 0, a, 1.2, 2)
    # bright edge lines on two ribbons
    for t, c in ((rib[0][0], "#9ae8ff"), (rib[1][0], "#b0c8ff")):
        pts = [(x * SS, t(x) * SS) for x in range(-4, 325, 2)]
        m = Image.new("L", im.size, 0)
        ImageDraw.Draw(m).line(pts, fill=90, width=SS, joint="curve")
        im = Image.composite(solid(im, c), im, m.filter(ImageFilter.GaussianBlur(SS * 0.6)))
    im = frost(im, 0, 0, 320, 30, 0, "#05081c", 0.5, 6, edge=0)
    im = line(im, 0, 30, 320, 30, "#9ab8ff", 0.2)
    im = frost(im, 0, 142, 320, 30, 0, "#05081c", 0.5, 6, edge=0)
    im = line(im, 0, 142, 320, 142, "#9ab8ff", 0.2)
    k.paint(im)
    k.rows(SANS, 15, 112, 157, 12, 308, conn="#6ae0ff", date="#e8f0ff", value="#ffffff", battery="#f4f8ff", label="#b8d0f8", caps=("#050a24", "#5ad0ff"))
    k.clock(160, 34, 296, 62, CLOCKF, CENTRE, "#ffffff", big=(30, 80))


@design("Big Sur Night", text="#f4f2ff", dim="#a9a6d8", back=("#0d0a2a", "#2a2060"), accent="#9d8cff")
def big_sur_night(k):
    im = k.gradient([(0, "#070622"), (0.45, "#1b1550"), (0.72, "#3b2a7a"), (1, "#5a3f94")], 90)
    im = k.glow(im, 280, 50, 70, "#8a7ad8", 0.22)
    d = ImageDraw.Draw(im)
    stars(d, 3, 46, 4, 316, 34, 100, "#c9c6ff")
    stars(d, 9, 14, 4, 316, 34, 90, "#ffffff")
    # moon with a soft halo and a crescent shade
    im = k.glow(im, 288, 46, 34, "#d8d4ff", 0.30)
    d = ImageDraw.Draw(im)
    d.ellipse([(288 - 7) * SS, (46 - 7) * SS, (288 + 7) * SS, (46 + 7) * SS], fill="#f2f0ff")
    d.ellipse([(288 - 3) * SS, (46 - 9) * SS, (288 + 11) * SS, (46 + 5) * SS], fill="#251c60")
    im = im.filter(ImageFilter.GaussianBlur(0.5 * SS))
    far = lambda x: 100 + 9 * math.sin(x / 38 + 0.6) + 4 * math.sin(x / 17 + 2)
    mid = lambda x: 121 + 10 * math.sin(x / 47 + 2.4) + 3 * math.sin(x / 21)
    near = lambda x: 141 + 7 * math.sin(x / 55 + 4.1) + 2 * math.sin(x / 23 + 1)
    im = rimmed(k, im, far, lambda x: 180, [(0, "#4a3b92"), (1, "#2a2068")], "#a79bff", 0.5)
    im = rimmed(k, im, mid, lambda x: 180, [(0, "#322a78"), (1, "#1a1550")], "#8272e0", 0.5)
    im = rimmed(k, im, near, lambda x: 180, [(0, "#1b1650"), (1, "#0c0a2c")], "#5f52bb", 0.55)
    im = frost(im, 0, 0, 320, 28, 0, "#0a0828", 0.45, blur=4, edge=0)
    im = line(im, 0, 28, 320, 28, "#ffffff", 0.14, 0.7)
    k.paint(im)
    k.rows(SB, 14, 110, 157, 12, 308, conn="#b8acff", date="#ece9ff", value="#ffffff", battery="#f4f2ff", label="#b8b4ec", caps=("#0c0a2c", "#b8acff"))
    k.clock(160, 34, 296, 62, SEMI, CENTRE, "#ffffff", big=(34, 78))


@design("Northern", text="#f4fff9", dim="#a8dccb", back=("#050b1c", "#0d2a3a"), accent="#7dffc4")
def northern(k):
    sky = k.gradient([(0, "#030616"), (0.6, "#0a1c38"), (1, "#123a48")], 90)
    for cx, cy, rx, ry, c, a in ((70, 70, 90, 24, "#2bd9a0", 0.55), (170, 56, 110, 20, "#3a7dff", 0.5), (260, 74, 80, 22, "#a060ff", 0.5)):
        sky = blob(sky, cx, cy, rx, ry, c, a, 16)
    sky = blob(sky, 120, 80, 140, 16, "#7dffc4", 0.28, 10)
    im = frost(sky, 0, 0, 320, 28, 0, "#030616", 0.35, blur=5, edge=0)
    d = ImageDraw.Draw(im)
    stars(d, 4, 40, 4, 316, 30, 92, "#c9dcf0")
    d.polygon([(x * SS, y * SS) for x, y in ((0, 142), (60, 128), (125, 140), (195, 124), (262, 139), (320, 127), (320, 172), (0, 172))], fill="#0a2430")
    r2 = random.Random(5)
    for colour, base, tall, step in (("#061820", 162, (22, 34), (9, 14)), ("#020a10", 174, (26, 42), (12, 19))):
        x = -4.0
        while x < 330:
            for top, bottom, half in ((base - tall[0] * 1.0, base - tall[0] * 0.3, 5), (base - tall[0] * 0.7, base - tall[0] * 0.1, 7), (base - tall[0] * 0.4, base, 9)):
                d.polygon([(x * SS, top * SS), ((x + half) * SS, bottom * SS), ((x - half) * SS, bottom * SS)], fill=colour)
            x += r2.uniform(*step)
        d.rectangle([0, min(171, base - 4) * SS, 320 * SS, 172 * SS], fill=colour)
    k.paint(im)
    k.motion("twinkle", "#ffffff", 14, 1, box=(0, 28, 320, 70), second="#b0ffe0")
    k.rows(SB, 14, 118, 157, 12, 308, conn="#7dffc4", date="#d8fff0", value="#ffffff", battery="#f4fff9", label="#a8d8cc", caps=("#050b1c", "#7dffc4"))
    k.clock(160, 34, 296, 66, SEMI, CENTRE, "#ffffff", big=(30, 90))


@design("Terminal window", text="#e8ecef", dim="#8a949e", back=("#1d1f23", "#26292e"), accent="#5af78e", caps="#5af78e")
def terminal_window(k):
    im = k.gradient([(0, "#2c2f6a"), (1, "#6a2f70")], 40)                         # a desktop behind the window
    im = blob(im, 40, 20, 80, 50, "#3aa0ff", 0.4, 18)
    im = blob(im, 290, 150, 90, 50, "#ff6a8a", 0.4, 18)
    win = rrect_mask(im, 6, 4, 308, 164, 11)
    sh = Image.new("L", im.size, 0)
    sh.paste(win.point(lambda v: v * 6 // 10), (0, 3 * SS))
    im = Image.composite(solid(im, "#000000"), im, sh.filter(ImageFilter.GaussianBlur(4 * SS)))
    body = k.gradient([(0, "#1a1c20"), (1, "#14161a")], 90)
    im = Image.composite(body, im, win)
    bar = rrect_mask(im, 6, 4, 308, 28, 11)
    bar.paste(rrect_mask(im, 6, 18, 308, 14, 0), (0, 0), rrect_mask(im, 6, 18, 308, 14, 0))
    tb = k.gradient([(0, "#4a4d54"), (1, "#34363c")], 90)
    im = Image.composite(tb, im, bar)
    d = ImageDraw.Draw(im)
    d.line([(6 * SS, 32 * SS), (314 * SS, 32 * SS)], fill="#0c0d10", width=SS)
    for i, c in enumerate(("#ff5f57", "#febc2e", "#28c840")):
        cx = 22 + i * 15
        d.ellipse([(cx - 4.5) * SS, 14 * SS, (cx + 4.5) * SS, 23 * SS], fill=c)
    o = Image.new("L", im.size, 0)
    ImageDraw.Draw(o).rounded_rectangle([6 * SS, 4 * SS, 314 * SS - 1, 168 * SS - 1], 11 * SS, outline=90, width=SS)
    im = Image.composite(solid(im, "#8a8f98"), im, o)
    k.paint(im)
    mono = "consola.ttf,lucon.ttf,cour.ttf"
    k.rows(mono, 18, 112, 154, 64, 306, conn="#e8ecef", date="#e8ecef", value="#5af78e", battery="#e8ecef", label="#8a949e", caps=("#14161a", "#5af78e"))
    k.clock(160, 40, 284, 66, "consolab.ttf,consola.ttf,cour.ttf", CENTRE, "#5af78e", big=(38, 82))
