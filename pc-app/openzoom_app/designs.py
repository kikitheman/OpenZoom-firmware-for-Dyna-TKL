"""The main screen designs: each paints its background picture and places the live parts (designkit.py). All artwork is drawn
by the code here; check a change with  python tools/design_preview.py OUTDIR

Five designs in a macOS-inspired style (quiet colour, soft depth, frosted glass bars, light type) and three older ones
(City night, Sakura, Synthwave). Every design has something moving: dots that fall, rise, drift, twinkle or rain behind the live parts."""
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
    k.motion("drift", "#ffe2a0", 7, 2, 7, box=(0, 70, 320, 90), second="#fff4c8")       # fireflies
    k.motion("drift", "#c8e8d8", 10, 1, 4, box=(0, 36, 320, 100))                          # motes in the mist
    k.sprite(BIRD, {"w": "#12342f"}, "float", 2, 6, box=(0, 38, 320, 40))                  # birds crossing the valley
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
    k.motion("rise", "#5ad0ff", 10, 2, 8, box=(0, 30, 320, 140), second="#ff6ad0")      # glowing specks rising through the ribbons
    k.motion("twinkle", "#ffffff", 8, 1)
    k.sprite(list(ORB), {"c": "#3a60ff", "w": "#c8f0ff"}, "bob", 4, 1, box=(0, 34, 320, 100))                       # glowing orbs hanging in the ribbons
    k.sprite([SHIP], {"a": "#5ad0ff", "b": "#dfe8ff", "w": "#ffffff"}, "right", 1, 30, box=(0, 40, 320, 7), trail=46,
             trail_colour="#ff6ad0", trail_row=2)                                                             # a small ship with an ion trail
    k.sprite([SHIP], {"a": "#c050ff", "b": "#e8d8ff", "w": "#ffffff"}, "left", 1, 22, box=(0, 130, 320, 7), trail=40,
             trail_colour="#5ad0ff", trail_row=2)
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
    k.motion("twinkle", "#ffffff", 22, 1, box=(0, 0, 320, 110), second="#c8c0ff")
    k.motion("twinkle", "#e8e4ff", 5, 2, box=(0, 0, 320, 90))
    k.sprite([SHOOTER], {"w": "#ffffff"}, "streak", 1, 26, box=(0, 0, 320, 90))                  # a shooting star now and then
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
    k.motion("drift", "#9dffd8", 8, 2, 8, box=(0, 40, 320, 70))                      # sparks in the aurora
    k.motion("twinkle", "#ffffff", 14, 1, box=(0, 28, 320, 70), second="#b0ffe0")
    k.sprite([SHOOTER], {"w": "#d8fff0"}, "streak", 1, 22, box=(0, 28, 320, 70))                 # a shooting star now and then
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
    k.motion("rain", "#2fbf5e", 12, 1, 22, box=(10, 34, 300, 130))               # code rain behind the text
    k.sprite(list(INVADER), {"a": "#1f9a4c"}, "fall", 3, 5, box=(12, 34, 296, 130))                   # a few little invaders marching down through the code
    mono = "consola.ttf,lucon.ttf,cour.ttf"
    k.rows(mono, 18, 112, 154, 64, 306, conn="#e8ecef", date="#e8ecef", value="#5af78e", battery="#e8ecef", label="#8a949e", caps=("#14161a", "#5af78e"))
    k.clock(160, 40, 284, 66, "consolab.ttf,consola.ttf,cour.ttf", CENTRE, "#5af78e", big=(38, 82))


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



# ---- pictures that move (k.sprite): drawn here in letters, one letter a colour
def _cycle():
    """A light cycle seen from the side, facing right: glowing wheels and edges (a), a dark body (d) and a white core (w)."""
    W, H = 30, 10
    g = [["."] * W for _ in range(H)]
    for cx in (3.6, 26.4):                                         # two glowing wheels
        for y in range(H):
            for x in range(W):
                if 2.2 <= math.hypot(x + 0.5 - cx, y + 0.5 - 6.0) <= 3.7:
                    g[y][x] = "a"
    for x in range(7, 24):                                           # the low body, its top edge lit
        g[4][x] = "a"
        g[5][x] = "d"
        g[6][x] = "d" if 9 < x < 22 else "."
    for y, (x0, x1) in ((1, (11, 17)), (2, (9, 20)), (3, (8, 22))):  # the rider's canopy leaning forward
        for x in range(x0, x1 + 1):
            g[y][x] = "a" if y == 1 or x in (x0, x1) else "d"
    for x in range(12, 19):
        g[2][x] = "w"
    for x in range(22, 27):                                          # the front fork down to the wheel
        g[4 if x < 25 else 5][x] = "a"
    for x in range(4, 9):
        g[5][x] = "a"                                                # the swing arm
    return "\n".join("".join(r) for r in g)


CYCLE = _cycle()
SHOOTER = "....w\n...ww\n..ww.\n.ww..\nww..."              # a shooting star going down to the left
PETALS = ("pp...\nppp..\nppq..\n.pp..\n.....", "..pp.\n.ppp.\npqpp.\nppp..\n.p...", ".....\n.ppp.\npqppp\n.ppp.\n.....", ".pp..\n.ppp.\n.qppp\n..ppp\n...p.")
BIRD = ("w.....w\n.w...w.\n..www..", ".......\nwwwwwww\n...w...", ".w...w.\nw.www.w\n.......")
SHIP = ".....aa.......\n..aabbbbbw....\naabbbbbbbwwww.\n..aabbbbbw....\n.....aa......."
ORB = ("..c..\n.cwc.\ncwwwc\n.cwc.\n..c..", ".ccc.\ncwwwc\ncwwwc\ncwwwc\n.ccc.", "..c..\n.cwc.\ncwwwc\n.cwc.\n..c..")
INVADER = ("..a.....a..\n...a...a...\n..aaaaaaa..\n.aa.aaa.aa.\naaaaaaaaaaa\na.aaaaaaa.a\na.a.....a.a\n...aa.aa...",
           "..a.....a..\na..a...a..a\na.aaaaaaa.a\naaa.aaa.aaa\naaaaaaaaaaa\n.aaaaaaaaa.\n..a.....a..\n.a.......a.")
PLANE = ("..rr...\nwwwwwww\n..ww...", "..rr...\nwwwwwww\n..ww...")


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
    k.motion("rise", "#2ef2ff", 8, 2, 14, box=(0, 100, 320, 70), second="#ff3ea5")  # sparks off the road
    k.motion("twinkle", "#ffd8ff", 16, 1, box=(0, 0, 320, 62))
    k.sprite([CYCLE], {"a": "#2ef2ff", "d": "#123a8a", "w": "#ffffff"}, "right", 1, 34, box=(0, 114, 320, 10), trail=70,
             trail_colour="#2ef2ff", trail_row=5)                                    # light cycles, one blue and one orange, with their light walls
    k.sprite([CYCLE], {"a": "#ff8a2a", "d": "#6a2a0a", "w": "#fff0d0"}, "left", 1, 26, box=(0, 159, 320, 10), trail=70,
             trail_colour="#ff8a2a", trail_row=5)
    k.rows("seguisb.ttf,segoeui.ttf,arial.ttf", 15, 128, 154, 12, 308, conn="#2ef2ff", date="#ffd0ec", value="#ffffff", battery="#fff2fb", label="#ffa6dc",
           caps=("#fff2fb", "#d02080"))
    k.clock(160, 27, 300, 38, "consola.ttf,consolas.ttf,arial.ttf", CENTRE, "#fff2fb")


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
    k.motion("drift", "#ffd27a", 8, 2, 6, box=(0, 90, 320, 60))                   # lit windows and lamps drifting by
    k.motion("twinkle", "#ffffff", 16, 1, box=(0, 0, 320, 64))
    k.motion("rain", "#c8b8ff", 14, 1, 26, box=(0, 0, 320, 130))
    k.sprite([SHOOTER], {"w": "#ffffff"}, "streak", 1, 30, box=(0, 0, 320, 70))                          # a shooting star now and then
    k.sprite(PLANE, {"w": "#d8d0f0", "r": "#ff4a4a"}, "right", 1, 12, box=(0, 12, 320, 3))                # a plane with a blinking light
    k.rows("seguisb.ttf,segoeui.ttf,arial.ttf", 17, 98, 156, 14, 306, conn="#ffd890", date="#fff0e8", value="#ffffff", battery="#fff7ee", label="#d8ccf0",
           caps=("#07061a", "#ffd27a"))
    k.clock(160, 28, 292, 60, "segoeuisl.ttf,segoeui.ttf,arial.ttf", CENTRE, "#ffffff", big=(28, 78))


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
    k.motion("fall", "#ffd8e4", 10, 2, 24)                                         # small petals, quicker and far
    k.sprite(PETALS, {"p": "#ffb0c8", "q": "#fff0f4"}, "fall", 6, 13)                # petals that turn and sway as they fall
    k.sprite(PETALS, {"p": "#ffd0dc", "q": "#ffffff"}, "fall", 4, 9)
    k.rows("seguisb.ttf,segoeui.ttf,arial.ttf", 17, 94, 157, 12, 308, conn="#ffd0dc", date="#fff0f2", value="#ffffff", battery="#fff6f6", label="#ffd0dc",
           caps=("#3a1538", "#ffc0d0"), mid_at=RIGHT)
    k.clock(160, 28, 292, 56, "candaral.ttf,segoeuil.ttf,arial.ttf", CENTRE, "#ffffff")

# More designs, one file each (they use the helpers above).
from . import (design_deepsea, design_orbit, design_mesa, design_rainstreet, design_koi, design_arcade, design_winter,  # noqa: E402,F401
                design_hovercity, design_retromac, design_nighttrain, design_piripiri, design_blackhole, design_3d, design_shepherd)
