# SPDX-License-Identifier: GPL-3.0-or-later
"""Eight more looks for the keyboard's small screen (G to N), in the spirit of A and C: one calm picture with depth that lives with the hour.

    python make_options2.py [folder] [letter]  # writes homes-2-1x.png; with a letter only try-<letter>.png

Mockups only, drawn like those of make_options.py: 320 x 172 pixels, 16-bit colours. Every drawing is our own."""
from make_options import *                         # noqa: F401,F403
from make_options import BENCH, UBU
import make_options as M
from PIL import ImageChops, ImageOps

FONTS["light"] = (load(UBU, "Ubuntu-L"), "Light", .693)
FONTS["regular"] = (load(BENCH, "Barlow-Regular"), "Regular", .7)


# ---------------------------------------------------------------- tools
def noise(w, h, cells, seed, octaves=1):
    """Soft random clouds, 0 to 255; cells = how many across and down."""
    rnd, out = random.Random(seed), None
    for o in range(octaves):
        cx, cy = max(2, int(cells[0] * 2 ** o)), max(2, int(cells[1] * 2 ** o))
        im = Image.frombytes("L", (cx, cy), rnd.randbytes(cx * cy)).resize((w, h), Image.Resampling.BICUBIC)
        out = im if out is None else Image.blend(out, im, .5 ** o / sum(.5 ** i for i in range(o + 1)))
    return out


def put(s, im, x=0, y=0, w=W, h=H, clip=None, a=1.0, mode=None):
    """A picture with see-through parts onto the screen."""
    im = im.convert("RGBA")
    q = QImage(im.tobytes("raw", "BGRA"), im.width, im.height, im.width * 4, QImage.Format.Format_ARGB32)
    s.p.save()
    if clip is not None:
        s.p.setClipPath(clip)
    if mode:
        s.p.setCompositionMode(mode)
    s.p.setOpacity(a)
    s.p.drawImage(QRectF(x, y, w, h), q)
    s.p.restore()


ADD, TIMES = QPainter.CompositionMode.CompositionMode_Plus, QPainter.CompositionMode.CompositionMode_Multiply


def tint(mask, c):
    im = Image.new("RGBA", mask.size, QColor(c).getRgb()[:3] + (0,))
    im.putalpha(mask)
    return im


def grain(s, a, seed=1, cells=(320, 172), clip=None, octaves=1, dark="#000000", light="#ffffff"):
    """Texture: darker and lighter grains of strength a."""
    n = noise(W * 2, H * 2, cells, seed, octaves)
    put(s, tint(n.point([round(max(0, 128 - v) * 2 * a) for v in range(256)]), dark), clip=clip)
    put(s, tint(n.point([round(max(0, v - 128) * 2 * a) for v in range(256)]), light), clip=clip)


def rough(s, a, seed=1, cells=(160, 86), octaves=2, clip=None):
    """A surface with small bumps, lit from the upper left."""
    n = noise(W * 2, H * 2, cells, seed, octaves)
    d = ImageChops.subtract(n, ImageChops.offset(n, 2, 2), 1, 128)
    put(s, tint(d.point([min(255, round(max(0, 128 - v) * 4 * a)) for v in range(256)]), "#000000"), clip=clip)
    put(s, tint(d.point([min(255, round(max(0, v - 128) * 4 * a)) for v in range(256)]), "#ffffff"), clip=clip)


class Layer(Screen):
    """A see-through sheet to draw on; onto() puts it, blurred, on the screen."""
    def __init__(self, k=2):
        self.k = k
        self.q = QImage(W * k, H * k, QImage.Format.Format_ARGB32_Premultiplied)
        self.q.fill(0)
        self.p = QPainter(self.q)
        self.p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        self.p.scale(k, k)
        self.p.setPen(Qt.PenStyle.NoPen)

    def onto(self, s, blur=0, a=1.0, clip=None, mode=None):
        self.p.end()
        k = self.k
        im = Image.frombytes("RGBA", (W * k, H * k), bytes(self.q.constBits()), "raw", "RGBA", self.q.bytesPerLine())
        if blur:
            im = im.filter(ImageFilter.GaussianBlur(blur * k))
        data = im.tobytes()
        q = QImage(data, W * k, H * k, W * k * 4, QImage.Format.Format_ARGB32_Premultiplied)
        s.p.save()
        if clip is not None:
            s.p.setClipPath(clip)
        if mode:
            s.p.setCompositionMode(mode)
        s.p.setOpacity(a)
        s.p.drawImage(QRectF(0, 0, W, H), q)
        s.p.restore()


def curve(x, y, *segs):
    """A shape of bezier curves: each segment has 6 numbers, or 2 for a straight line."""
    p = QPainterPath(QPointF(x, y))
    for g in segs:
        p.lineTo(*g) if len(g) == 2 else p.cubicTo(*g)
    return p


def moved(p, x, y, k=1.0, mirror=False):
    return QTransform(-k if mirror else k, 0, 0, k, x, y).map(p)


def glow(s, x, y, r, c, a=1.0, core=0.0):
    g = QRadialGradient(x, y, r)
    for i in range(9):
        k = i / 8
        g.setColorAt(core + (1 - core) * k, colour(c, a * (1 - k) ** 2.2))
    s.draw(circle(x, y, r), QBrush(g))


def stars(s, n, seed, y1, x0=0, x1=W, c="#ffffff", big=.9, low=.25, keep=None):
    rnd = random.Random(seed)
    for _ in range(n):
        x, y, m = rnd.uniform(x0, x1), rnd.uniform(0, y1), rnd.random() ** 3
        if keep is None or keep(x, y):
            s.draw(circle(x, y, .45 + m * (big - .45)), c, low + (.98 - low) * m)


def moon(d, lit=1.0, seed=8, warm=True):
    """The moon as a ball: seas, small craters, soft edge between day and night. lit = the part in the light."""
    n = d * 3
    seas, fine = noise(n, n, (5, 5), seed, 3).load(), noise(n, n, (34, 34), seed + 1, 2).load()
    im = Image.new("RGBA", (n, n))
    px, r = im.load(), n / 2
    ci = 2 * lit - 1
    si = math.sqrt(max(0, 1 - ci * ci))
    top = (255, 246, 220) if warm else (240, 244, 255)
    for j in range(n):
        for i in range(n):
            x, y = (i + .5 - r) / r, (j + .5 - r) / r
            q = x * x + y * y
            if q > 1:
                continue
            z = math.sqrt(1 - q)
            sea = min(1, max(0, (seas[i, j] - 118) / 46))
            sea = sea * sea * (3 - 2 * sea)
            alb = .97 - .36 * sea + .07 * (fine[i, j] - 128) / 128
            sh = min(1, max(0, (x * si + z * ci) * (3.2 if lit < .97 else 1.6) + (.05 if lit < .97 else .25))) * (.80 + .20 * z)
            v = sh * alb
            e = min(1, (1 - math.sqrt(q)) * r / 1.5)
            px[i, j] = tuple(min(255, round(t * v + d * (1 - min(1, sh)) * alb)) for t, d in zip(top, (20, 34, 74))) + (round(255 * e),)
    return im


def pct(b):
    return "--%" if b is None else "%d%%" % b


# ---------------------------------------------------------------- G  night dial
G_GOLD, G_PALE = "#e9c983", "#fbeecb"


def g_sky(cx=160, cy=78, seed=12):
    s = Screen("#050b26")
    g = QRadialGradient(cx, cy, 215)
    for k, c in ((0, "#2450a6"), (.3, "#173a86"), (.62, "#0b1f57"), (1, "#040a24")):
        g.setColorAt(k, QColor(c))
    s.fill(QBrush(g), 0, 0, W, H)
    n = noise(W * 2, H * 2, (7, 4), seed, 4)       # the enamel is not even: clouds in the glass
    put(s, tint(n.point([round(max(0, v - 120) * .55) for v in range(256)]), "#5f8fe6"))
    put(s, tint(n.point([round(max(0, 120 - v) * .8) for v in range(256)]), "#020618"))
    stars(s, 210, seed + 3, H, c="#ffe9bd", big=1.0, low=.18)
    l = Layer()                                    # light on the glassy surface
    l.draw(curve(-20, -20, (-20, 70), (60, 48, 150, 20, 260, -20)), "#cfe0ff", .16)
    l.onto(s, 10)
    return s


def g_star(x, y, r, deg=0):
    t = at(x, y, deg)
    p = QPainterPath()
    for k, (a, b) in enumerate(((0, 1), (90, .62))):
        p = p.united(at(x, y, deg + a).map(poly((0, -r * b), (r * .13, 0), (0, r * b), (-r * .13, 0))))
    return p


def gold(y0, y1):
    return down((0, "#fff4d2"), (.45, "#e8c47a"), (.55, "#c89a4c"), (1, "#f6dea2"), y0=y0, y1=y1)


def leaf(s, cx, cy, deg, length, w):
    """A slim leaf-shaped hand of gold, one side in the shade."""
    t = at(cx, cy, deg)
    half = lambda k: curve(0, 13, (k * 1.5, 11), (k * 1.3, -length * .12), (k * w * .72, -length * .30, k * w * .62, -length * .62, 0, -length))
    a, b = half(-1), half(1)
    for p in (a, b):
        p.closeSubpath()
    s.soft(t.map(a.united(b)), "#00020f", .85, 1.8, 1.5, 3)
    lit = math.sin(math.radians(deg - 45)) > 0
    s.draw(t.map(a), "#fff6dc" if lit else "#c79a50")
    s.draw(t.map(b), "#c79a50" if lit else "#fff6dc")


def g_home(hour=10, minute=9, battery=64, link="USB", layer=1, age=.5, warn=False):
    cx, cy = 160, 86
    s = g_sky(cx, cy)
    s.soft(circle(cx, cy, 81).subtracted(circle(cx, cy, 77)), "#000214", .7, 1.6, 1, 2)
    s.line(circle(cx, cy, 79), G_GOLD, 1.3)
    for i in range(60):
        if i % 5:
            s.draw(circle(*at(cx, cy, i * 6).map(0.0, -73.5), .75), G_GOLD, .85)
    for i in range(12):
        t = at(cx, cy, i * 30)
        if i == 0:
            p = g_star(cx, cy - 66, 11)
            s.soft(p, "#000214", .7, 1.2, .8, 1.6)
            s.draw(p, "#fff3cf")
        elif i != 6:
            n = 15 if i % 3 == 0 else 12
            m = t.map(poly((0, -74), (2.7, -71), (0, -74 + n), (-2.7, -71)))
            s.soft(m, "#000214", .7, 1.1, .8, 1.6)
            s.draw(m, "#ffe9b4" if i < 7 else "#f1cd85")
            s.draw(t.map(poly((0, -74), (2.7, -71), (0, -74 + n))), "#a87a34" if i < 7 else "#fff3cf")
    # the moon behind its window: it wanders from left to right in one month
    wx, wy, wr = cx, 146, 33
    dome = circle(wx, wy, wr).intersected(rounded(wx - 40, wy - 40, 80, 35, 0))
    dome = dome.subtracted(circle(wx - wr + 7, wy, 12)).subtracted(circle(wx + wr - 7, wy, 12))
    s.draw(dome, down((0, "#020724"), (1, "#0d2358"), y0=wy - wr, y1=wy))
    s.p.save()
    s.p.setClipPath(dome)
    rnd = random.Random(5)
    for _ in range(26):
        s.draw(circle(rnd.uniform(wx - wr, wx + wr), rnd.uniform(wy - wr, wy), rnd.uniform(.35, .8)), G_PALE, rnd.uniform(.4, 1))
    x, y = at(wx, wy + 22, (age - .5) * 150).map(0.0, -40.0)
    glow(s, x, y, 24, "#ffe7ae", .5)
    put(s, moon(27, 1 if abs(age - .5) < .08 else 1 - abs(age - .5) * 1.7), x - 13.5, y - 13.5, 27, 27)
    s.p.restore()
    l = Layer(3)                                   # inner shade of the opening
    l.draw(rounded(wx - 50, wy - 50, 100, 60, 0).subtracted(dome.translated(0, 2.2)), "#00010a", .9)
    l.onto(s, 1.4, clip=dome)
    s.line(dome, G_GOLD, 1.5)
    # battery: a bead on its path at the left; layer: three beads at the right
    low = battery is not None and battery <= 15
    r, a0, a1 = 97, 255, 317
    box = QRectF(cx - r, cy - r, 2 * r, 2 * r)

    def track(a, b, c, w, al):
        p = QPainterPath()
        p.arcMoveTo(box, 90 - a)
        p.arcTo(box, 90 - a, a - b)
        s.line(p, c, w, al)
    track(a0, a1, "#a9c2f2", 1.1, .55)
    if battery is not None:
        b = a0 + (a1 - a0) * battery / 100
        track(a0, b, "#ff9a6a" if low else G_GOLD, 2.6, 1)
        x, y = at(cx, cy, b).map(0.0, -float(r))
        glow(s, x, y, 13, "#ff8a50" if low else "#ffe2a0", .75)
        s.draw(circle(x, y, 4.2), "#ffb48c" if low else "#fff3cf")
    track(43, 105, "#a9c2f2", 1.1, .55)
    for i in range(3):
        x, y = at(cx, cy, 105 - 31 * i).map(0.0, -float(r))
        if i + 1 == layer:
            glow(s, x, y, 13, "#ffe2a0", .75)
            s.draw(circle(x, y, 4.2), "#fff3cf")
        else:
            s.draw(circle(x, y, 2.6), "#122a66")
            s.line(circle(x, y, 2.6), "#a9c2f2", 1, .9)
    for t, x, al in ((pct(battery) if battery != 100 else "100", 16, "left"), (link, W - 16, "right")):
        w = words(t, "narrow", TEXT, x, 154, al)
        s.soft(w, "#000214", .8, 1.6, .5, 1)
        s.draw(w, "#ffc2a0" if low and al == "left" else G_PALE)
    leaf(s, cx, cy, (hour % 12) * 30 + minute / 2, 48, 13.5)
    leaf(s, cx, cy, minute * 6, 72, 10)
    s.draw(circle(cx, cy, 4), gold(cy - 4, cy + 4))
    s.draw(circle(cx, cy, 1.4), "#5c3d12")
    return s.done()


def g_light(value=65):
    """The value is how much of the moon is lit."""
    s = g_sky(92, 86, 31)
    glow(s, 92, 86, 60 + 50 * value / 100, "#dfe9ff", .10 + .40 * value / 100, .3)
    put(s, moon(124, value / 100), 30, 24, 124, 124)
    w = words(str(value), "regular", 66, W - 20, 119, "right")
    s.soft(w, "#000214", .7, 2.5, 1, 2)
    s.draw(w, down((0, "#fffaf0"), (1, "#f0d9a4"), y0=53, y1=119))
    return s.done()


def g_list(before="Notifications", now="Now playing", after="Timer"):
    """A constellation: one star for each page, the chosen one shines."""
    s = g_sky(70, 86, 47)
    pts = ((56, -22), (28, 34), (40, 86), (26, 140), (52, 196))
    p = QPainterPath(QPointF(*pts[0]))
    for q in pts[1:]:
        p.lineTo(*q)
    s.line(p, "#cfdcff", 1, .55)
    for x, y in (pts[1], pts[3]):
        glow(s, x, y, 10, "#cfdcff", .6)
        s.draw(circle(x, y, 2.8), "#eaf0ff")
    x, y = pts[2]
    glow(s, x, y, 34, "#ffe2a0", .8)
    s.draw(g_star(x, y, 19), "#fff3cf")
    s.draw(circle(x, y, 4.2), "#ffffff")
    s.text(before, "regular", TEXT, 62, 46, "#b9c9f2")
    w = words(now, "barlow", 24, 64, 98)
    s.soft(w, "#000214", .8, 2, .5, 1)
    s.draw(w, "#fff3cf")
    s.text(after, "regular", TEXT, 62, 152, "#b9c9f2")
    return s.done()


# ---------------------------------------------------------------- H  light dial
H_INK, H_RED = "#1c2433", "#d8401f"


def h_base(cx=216, cy=86):
    s = Screen("#ddd5c6")
    g = QRadialGradient(cx - 60, -20, 330)
    for k, c in ((0, "#fbf8f1"), (.4, "#efe9dd"), (.75, "#d9d0c0"), (1, "#bfb4a1")):
        g.setColorAt(k, QColor(c))
    s.fill(QBrush(g), 0, 0, W, H)
    grain(s, .055, 4, (640, 344))
    grain(s, .03, 5, (120, 64), octaves=2)
    return s


def h_slot(s, x, y, w, h, r=3):
    """An opening cut into the plate."""
    p = rounded(x, y, w, h, r)
    s.draw(rounded(x - 1.6, y - 1.6, w + 3.2, h + 3.2, r + 1.6), down((0, "#a89c88"), (1, "#ffffff"), y0=y - 2, y1=y + h + 2))
    return p


def h_shade(s, p, x, y, w, h, a=.55, d=2.5):
    l = Layer(3)
    l.draw(rounded(x - 30, y - 30, w + 60, h + 60, 0).subtracted(p.translated(.6, d)), "#1a120a", a)
    l.onto(s, 1.8, clip=p)


def sword(s, cx, cy, deg, length, w, c1="#46526a", c2="#10151f"):
    t = at(cx, cy, deg)
    a = poly((0, -length), (-w / 2, -length + w * 1.1), (-w / 2 * .72, 12), (0, 12))
    b = poly((0, -length), (w / 2, -length + w * 1.1), (w / 2 * .72, 12), (0, 12))
    s.soft(t.map(a.united(b)), "#3a2c18", .55, 1.7, 2, 3.4)
    lit = math.sin(math.radians(deg - 45)) > 0
    s.draw(t.map(a), c1 if lit else c2)
    s.draw(t.map(b), c2 if lit else c1)


def h_home(hour=10, minute=9, second=36, battery=64, link="USB", layer=1, day="Thu 24", night=False):
    cx, cy, r = 218, 86, 79
    s = h_base(cx, cy)
    # the dial is turned into the plate: fine rings that catch the light
    s.draw(circle(cx, cy, r + 1.8), down((0, "#8f8370"), (.5, "#cfc5b3"), (1, "#ffffff"), y0=cy - r, y1=cy + r))
    g = QConicalGradient(cx, cy, 20)
    for i in range(41):
        k = (.5 + .5 * math.cos(4 * math.pi * i / 40)) ** 1.6
        g.setColorAt(i / 40, QColor(lerp("#ddd7cb", "#fffefa", k)))
    face = circle(cx, cy, r)
    s.draw(face, QBrush(g))
    for i in range(34):
        q = 12 + i * 1.62
        s.line(circle(cx, cy, q), "#6d6350" if i % 2 else "#ffffff", .7, .20 if i % 2 else .55)
    h_shade(s, face, cx - r, cy - r, 2 * r, 2 * r, .45, 2.5)
    s.draw(circle(cx, cy, r - 1).subtracted(circle(cx, cy, 67)), "#f7f3ea", .75)
    s.line(circle(cx, cy, 67), H_INK, .8, .7)
    s.line(circle(cx, cy, 74.5), H_INK, .8, .7)
    for i in range(60):
        s.draw(at(cx, cy, i * 6).map(rounded(-.55 if i % 5 else -1.1, -74.5, 1.1 if i % 5 else 2.2, 7.5, 0)), H_INK, .9)
    lume = []
    for i in range(12):
        t = at(cx, cy, i * 30)
        for dx in (-3.2, 3.2) if i == 0 else (0,):
            w, n = 4.4, 17 if i % 3 == 0 else 13
            m = t.map(rounded(dx - w / 2, -65, w, n, .5))
            lume.append(m)
            s.soft(m, "#3a2c18", .5, 1, 1, 1.8)
            s.draw(m, "#1a2130")
            s.draw(t.map(rounded(dx - w / 2 + .5, -64.4, 1.1, n - 1.2, .3)), "#8794ab")
    # the column at the left: day, battery band, percent, link
    x, y, w, h = 17, 58, 104, 15
    p = h_slot(s, x, y, w, h)
    low = battery is not None and battery <= 15
    s.draw(p, "#f6f1e6")
    if battery is not None:
        s.p.save()
        s.p.setClipPath(p)
        s.fill(down((0, "#e2603c" if low else "#4a5f86"), (.35, "#d8401f" if low else "#2b3d60"), (1, "#8a2510" if low else "#141f36"), y0=y, y1=y + h), x, y, w * battery / 100, h)
        s.p.restore()
    h_shade(s, p, x, y, w, h, .6, 2.5)
    for i in range(11):
        s.draw(rounded(x + 1 + i * (w - 2) / 10 - .5, y + h + 4, 1, 6 if i % 5 == 0 else 3.5, 0), H_INK, .85)
    s.text(day, "narrow", TEXT, 16, 44, H_INK)
    s.text(pct(battery) if battery != 100 else "100", "narrow", TEXT, 16, 113, "#b52c10" if low else H_INK)
    s.text(link, "narrow", TEXT, 16, 152, H_INK)
    for i in range(3):
        c = circle(92 + i * 13, 140, 3.6)
        s.draw(c, H_INK if i + 1 == layer else "#f6f1e6")
        s.line(c, H_INK, 1, .9)
    if night:                                      # the lamp is off: only what stored light glows
        s.p.fillRect(QRectF(0, 0, W, H), QBrush(colour("#0a1322", .90)))
        green = "#c4f7d3"
        l = Layer()
        for m in lume:
            l.draw(m, "#6fe0a0")
        l.onto(s, 3.5, .8)
        for m in lume:
            s.draw(m, green)
        for t, b in ((day, 44), (pct(battery), 113), (link, 152)):
            s.text(t, "narrow", TEXT, 16, b, "#ffb39c" if low and b == 113 else "#b9d8c6")
        if battery:
            s.draw(rounded(x, y, w * battery / 100, h, 3), "#ff8a66" if low else "#7fbf9c")
        s.line(rounded(x, y, w, h, 3), "#7fbf9c", 1, .7)
        for i in range(3):
            s.draw(circle(92 + i * 13, 140, 3.6 if i + 1 == layer else 1.6), "#b9d8c6")
        for d, n, k in (((hour % 12) * 30 + minute / 2, 45, 7.5), (minute * 6, 69, 6)):
            sword(s, cx, cy, d, n, k, green, "#8ddcae")
        s.draw(circle(cx, cy, 4), "#8ddcae")
        return s.done()
    sword(s, cx, cy, (hour % 12) * 30 + minute / 2, 45, 7.5)
    sword(s, cx, cy, minute * 6, 69, 6)
    t = at(cx, cy, second * 6)
    n = t.map(poly((-.7, 17), (-.6, -72), (.6, -72), (.7, 17)).united(circle(0, 15, 4)))
    s.soft(n, "#3a2c18", .45, 1.5, 2.6, 4.2)
    s.draw(n, H_RED)
    s.draw(circle(cx, cy, 4), H_RED)
    s.draw(circle(cx, cy, 1.5), "#ffe9df")
    return s.done()


def h_light(value=65):
    """A printed band slides behind a window; the red line is fixed."""
    s = h_base(160, 40)
    w = words(str(value), "barlow", 58, 160, 74, "centre")
    s.soft(w, "#ffffff", .9, .6, .8, 1)
    s.draw(w, H_INK)
    sun(s, 38, 46, 4.5, H_INK)
    sun(s, W - 40, 46, 8, H_INK)
    x, y, w, h = 10, 96, 300, 58
    p = h_slot(s, x, y, w, h, 5)
    s.draw(p, down((0, "#b6ab98"), (.14, "#efe9dc"), (.5, "#ffffff"), (.86, "#efe9dc"), (1, "#b6ab98"), x0=x, x1=x + w, y0=0, y1=0))
    s.p.save()
    s.p.setClipPath(p)
    for v in range(0, 101):
        a = (v - value) * 7.2 / 150               # the band lies on a drum
        if abs(a) < 1.45:
            px, k = 160 + 150 * math.sin(a), math.cos(a)
            n = 17 if v % 10 == 0 else 12 if v % 5 == 0 else 7
            s.draw(rounded(px - .7 * k, y, 1.4 * k, n, 0), H_INK, .35 + .65 * k)
            if v % 10 == 0:
                f = words(str(v), "narrow", TEXT, 0, 0, "centre")
                s.draw(QTransform(k, 0, 0, 1, px, y + 49).map(f), lerp("#8d8371", H_INK, max(0, k * 1.6 - .6)))
    s.p.restore()
    h_shade(s, p, x, y, w, h, .6, 3)
    n = rounded(159, y - 5, 2.2, h + 5, .6)
    s.soft(n, "#3a2c18", .5, 1.3, 2, 1.5)
    s.draw(n, H_RED)
    return s.done()


def h_list(before="Notifications", now="Now playing", after="Timer"):
    """The names are printed on a drum behind the window, like the days on a day wheel."""
    s = h_base(160, 60)
    x, y, w, h = 34, 10, 272, 152
    p = h_slot(s, x, y, w, h, 6)
    s.draw(p, down((0, "#8b806d"), (.16, "#cfc6b5"), (.36, "#fbf8f0"), (.5, "#ffffff"), (.64, "#fbf8f0"), (.84, "#cfc6b5"), (1, "#8b806d"), y0=y, y1=y + h))
    s.p.save()
    s.p.setClipPath(p)
    for a in (-.75, -.25, .25, .75):
        yy = 86 + 76 * math.sin(a * 1.05) / math.sin(1.05) * .98
        s.draw(rounded(x, yy, w, 1, 0), "#5a4d38", .35)
        s.draw(rounded(x, yy + 1, w, 1, 0), "#ffffff", .5)
    for name, cy, k, cap in ((before, 37, .90, TEXT), (now, 86, 1, 25), (after, 135, .90, TEXT)):
        f = words(name, "barlow", cap, 0, cap / 2)
        s.draw(QTransform(1, 0, 0, k, 47, cy).map(f), H_INK if k == 1 else "#3a4050")
    s.p.restore()
    h_shade(s, p, x, y, w, h, .6, 4)
    n = poly((12, 76), (30, 86), (12, 96))
    s.soft(n, "#3a2c18", .45, 1.3, 1, 2)
    s.draw(n, H_RED)
    return s.done()


# ---------------------------------------------------------------- I  cockpit instrument
I_CREAM, I_AMBER = "#f3e9cf", "#ffb347"


def i_panel(night=False):
    s = Screen("#1e1f20")
    s.fill(down((0, "#2c2d2e"), (.5, "#202122"), (1, "#151617")), 0, 0, W, H)
    rough(s, .15, 21, (250, 134), 2)
    for x, y in ((9, 9), (W - 9, 9), (9, H - 9), (W - 9, H - 9)):
        s.draw(circle(x, y, 6), "#000000", .6)
        s.draw(circle(x, y + .4, 5), down((0, "#6b6d6e"), (1, "#2a2b2c"), y0=y - 5, y1=y + 5))
        s.draw(at(x, y, x * 1.3 + y).map(rounded(-4, -.8, 8, 1.6, 0)), "#0c0c0c")
    return s


def i_well(s, x, y, w, h, r=5):
    """An opening with a turned metal rim."""
    s.soft(rounded(x - 5, y - 5, w + 10, h + 10, r + 4), "#000000", .7, 3, 0, 2)
    s.draw(rounded(x - 4, y - 4, w + 8, h + 8, r + 4), down((0, "#5b5d5f"), (.5, "#333537"), (1, "#18191a"), y0=y - 4, y1=y + h + 4))
    s.draw(rounded(x - 2, y - 2, w + 4, h + 4, r + 2), down((0, "#070707"), (1, "#47494b"), y0=y - 2, y1=y + h + 2))
    return rounded(x, y, w, h, r)


def i_drum(s, x, y, w, h, d, turn=0.0, cap=58, c=I_CREAM, sky="#232322", digits="0123456789"):
    """One number drum: the figure in front, its neighbours bending away above and below. turn 0..1 towards the next figure."""
    s.p.save()
    s.p.setClipRect(QRectF(x, y, w, h))
    s.fill(down((0, "#020202"), (.18, "#111110"), (.5, sky), (.82, "#111110"), (1, "#020202"), y0=y, y1=y + h), x, y, w, h)
    if d is not None:
        i, r, cy = digits.index(d), h * .56, y + h / 2
        for j in (-1, 0, 1, 2):
            a = (j - turn) * -1.02                 # the next figure comes from above
            if abs(a) < 1.4:
                f = words(digits[(i + j) % len(digits)], "barlow", cap, 0, cap / 2, "centre")
                k = math.cos(a)
                s.draw(QTransform(1, 0, 0, k, x + w / 2, cy + r * 1.18 * math.sin(a)).map(f), lerp("#050505", c, k ** 1.5))
    s.fill(down((0, colour("#ffffff", 0)), (.40, colour("#ffffff", .0)), (.46, colour("#ffffff", .10)), (.52, colour("#ffffff", 0)), y0=y, y1=y + h), x, y, w, h)
    s.p.restore()


def i_gauge(s, cx, cy, r, k, a0=-125, a1=125, red=.15, marks=10, needle=I_AMBER, night=False):
    s.soft(circle(cx, cy, r + 5), "#000000", .7, 3, 0, 2)
    s.draw(circle(cx, cy, r + 4), down((0, "#5b5d5f"), (.5, "#333537"), (1, "#18191a"), y0=cy - r, y1=cy + r))
    s.draw(circle(cx, cy, r + 1.5), down((0, "#050505"), (1, "#47494b"), y0=cy - r, y1=cy + r))
    s.draw(circle(cx, cy, r), down((0, "#0c0c0c"), (1, "#1f1f1e"), y0=cy - r, y1=cy + r))
    if red:
        p = QPainterPath()
        b = QRectF(cx - r + 5, cy - r + 5, 2 * r - 10, 2 * r - 10)
        p.arcMoveTo(b, 90 - a0)
        p.arcTo(b, 90 - a0, -(a1 - a0) * red)
        s.line(p, "#e2452a", 4, 1, Qt.PenCapStyle.FlatCap)
    for i in range(marks * 2 + 1):
        n = 10 if i % (marks if marks == 10 else marks // 2) == 0 else 7 if i % 2 == 0 else 4
        s.draw(at(cx, cy, a0 + (a1 - a0) * i / (marks * 2)).map(rounded(-.9 if i % 2 == 0 else -.5, -r + 3, 1.8 if i % 2 == 0 else 1, n, 0)), I_CREAM)
    if k is not None:
        t = at(cx, cy, a0 + (a1 - a0) * k)
        n = t.map(poly((0, -r + 5), (-2.4, -r * .45), (-2, 9), (2, 9), (2.4, -r * .45)))
        s.soft(n, "#000000", .8, 1.6, 1.2, 2.6)
        s.draw(n, needle)
    s.draw(circle(cx, cy, 6), down((0, "#4a4b4c"), (1, "#101010"), y0=cy - 6, y1=cy + 6))


def i_lamp(s, x, y, w, h, t, on, c="#ffbe55", kind="narrow", cap=TEXT, align="centre"):
    """A legend that lights up from behind."""
    p = i_well(s, x, y, w, h, 3)
    tx = x + w / 2 if align == "centre" else x + 10
    if on:
        s.soft(rounded(x, y, w, h, 3), c, .55, 7)
        g = QRadialGradient(x + w / 2, y + h / 2, w * .62)
        g.setColorAt(0, QColor(lerp(c, "#ffffff", .55)))
        g.setColorAt(1, QColor(c))
        s.draw(p, QBrush(g))
        s.text(t, kind, cap, tx, y + (h + cap) / 2, "#231402", align)
    else:
        s.draw(p, down((0, "#0d0d0d"), (1, "#1b1b1a"), y0=y, y1=y + h))
        s.text(t, kind, cap, tx, y + (h + cap) / 2, "#5b584f", align)


def i_home(time="1009", battery=64, link="USB", turn=0.0, night=False):
    s = i_panel()
    x, y, w, h = 20, 22, 198, 88
    p = i_well(s, x, y, w, h)
    s.draw(p, "#000000")
    c = "#ffcf8c" if night else I_CREAM
    for i, dx in enumerate((1, 46, 104, 149)):
        i_drum(s, x + dx + 1, y, 44, h, time[i], turn if i == 3 else 0, 60, c, "#2a1c0c" if night else "#262625")
    for dy in (-13, 13):
        s.draw(circle(x + 99, y + h / 2 + dy, 4), c)
    h_shade(s, p, x, y, w, h, .9, 4)
    low = battery is not None and battery <= 15
    i_gauge(s, 268, 62, 37, None if battery is None else battery / 100)
    s.text(pct(battery) if battery != 100 else "100", "narrow", TEXT, 268, 146, "#ff9a7a" if low else c, "centre")
    if link in ("USB", "2.4G") or link.startswith("BT"):
        for i, t in enumerate(("USB", "2.4G", link if link.startswith("BT") else "BT")):
            i_lamp(s, 19 + i * 68, 122, 63, 32, t, t == link)
    if night:                                      # the lamps in the rim of the panel
        s.p.fillRect(QRectF(0, 0, W, H), QBrush(colour("#1a0500", .16)))
        l = Layer()
        l.draw(rounded(16, 14, 206, 12, 4), "#ff9a3c", .9)
        l.draw(rounded(234, 14, 68, 10, 4), "#ff9a3c", .8)
        l.onto(s, 13, .55, mode=ADD)
    return s.done()


def i_light(value=65):
    s = i_panel()
    cx, cy, r = 98, 98, 76
    i_gauge(s, cx, cy, r, value / 100, -118, 118, 0, 10)
    sun(s, cx - 34, cy + 45, 3.4, I_CREAM)
    sun(s, cx + 33, cy + 45, 5.6, I_CREAM)
    t = "%3d" % value if value == 100 else "%2d" % value
    n = len(t)
    w = 104 / n - 1
    x, y, h = 198, 42, 88
    p = i_well(s, x, y, 105, h)
    s.draw(p, "#000000")
    for i, d in enumerate(t):
        i_drum(s, x + i * (w + 1.5), y, w, h, None if d == " " else d, 0, 60 if n == 2 else 44)
    h_shade(s, p, x, y, 105, h, .9, 4)
    return s.done()


def i_list(before="Notifications", now="Now playing", after="Timer"):
    """A selector knob: it points to the page, whose name is lit."""
    s = i_panel()
    cx, cy = 14, 86
    for y in (32, 140):
        s.line(curve(cx + 48, 86 + (y - 86) * .62, (72, y), (80, y)), I_CREAM, 1.6, .9)
    s.line(curve(cx + 56, 86, (78, 86)), I_CREAM, 1.6, .9)
    k = circle(cx, cy, 45)
    s.soft(k, "#000000", .85, 7, 4, 8)
    s.draw(k, down((0, "#4d4f51"), (1, "#0e0e0f"), y0=41, y1=131))
    for i in range(60):
        a = i * 6
        s.draw(at(cx, cy, a).map(rounded(-1.2, -45, 2.4, 7, .8)), lerp("#0b0b0b", "#6a6c6e", .5 + .5 * math.cos(math.radians(a + 40))))
    g = QConicalGradient(cx, cy, 60)
    for i in range(25):
        g.setColorAt(i / 24, QColor(lerp("#1d1e1f", "#5d6062", (.5 + .5 * math.cos(4 * math.pi * i / 24)) ** 2)))
    s.draw(circle(cx, cy, 36), QBrush(g))
    s.draw(rounded(cx + 8, 83, 32, 6, 1.5), I_CREAM)
    s.text(before, "narrow", TEXT, 90, 44, I_CREAM)
    i_lamp(s, 82, 65, 226, 42, now, True, cap=TEXT, kind="narrow", align="left")
    s.text(after, "narrow", TEXT, 90, 152, I_CREAM)
    return s.done()


# ---------------------------------------------------------------- J  lighthouse
J_CREAM, J_LAMP = "#fff3da", "#ffd98a"


def sweep(s, x, y, pts, c, a, blur, length):
    """A beam of light: strongest at the lamp."""
    l = Layer()
    g = QRadialGradient(x, y, length)
    for k, v in ((0, 1), (.15, .72), (.45, .36), (1, 0)):
        g.setColorAt(k, colour(c, a * v))
    l.draw(poly((x, y), *pts), QBrush(g))
    l.onto(s, blur)


def j_sea(s, y0, top, bottom, light, seed=3, a=.5):
    """Water: darker towards us, the light of the sky broken into short lines that grow nearer."""
    s.fill(down((0, top), (.4, lerp(top, bottom, .7)), (1, bottom), y0=y0, y1=H), 0, y0, W, H - y0)
    rnd = random.Random(seed)
    for _ in range(230):
        k = rnd.random() ** 1.6
        y = y0 + 1 + k * (H - y0 - 2)
        w = (3 + 26 * k) * rnd.uniform(.5, 1.3)
        x = rnd.uniform(-10, W + 10)
        p = curve(x - w / 2, y, (x - w / 4, y - .3 - 1.1 * k, x + w / 4, y - .3 - 1.1 * k, x + w / 2, y), (x + w / 4, y + .3 + .3 * k, x - w / 4, y + .3 + .3 * k, x - w / 2, y))
        up = rnd.random() < .62
        s.draw(p, light if up else "#02040c", rnd.uniform(.05, .30) * a * (1.6 - k) if up else rnd.uniform(.1, .35))


def j_path(s, x, y0, c, a=1.0, spread=9, seed=5):
    """The lamp mirrored in the water."""
    rnd = random.Random(seed)
    l = Layer()
    for _ in range(90):
        k = rnd.random() ** 1.3
        y = y0 + k * (H - y0)
        w = (4 + 14 * k) * rnd.uniform(.5, 1.2)
        l.draw(rounded(x + rnd.gauss(0, spread * (.35 + k)) - w / 2, y, w, .8 + 1.0 * k, .6), c, a * rnd.uniform(.25, .85) * (1 - .6 * k))
    l.onto(s, .5)


def j_tower(s, x, base, top, lamp=1.0, c="#ffdf9a", night=.35):
    """Whitewashed tower, last daylight from the left."""
    wb, wt = 17, 10.5
    mid = lambda y: wt + (wb - wt) * ((y - top) / (base - top)) ** 1.35
    body = QPainterPath(QPointF(x - wt, top))
    ys = [top + (base - top) * i / 14 for i in range(15)]
    for y in ys:
        body.lineTo(x - mid(y), y)
    for y in reversed(ys):
        body.lineTo(x + mid(y), y)
    body.closeSubpath()
    side = lambda a, b, d: down((0, lerp(a, "#000010", night * .5)), (.22, lerp(b, "#000010", night * .25)), (.62, lerp(a, "#000010", night + .15)), (1, lerp(d, "#000010", night + .2)), x0=x - wb, x1=x + wb, y0=0, y1=0)
    s.draw(body, side("#d9cfcf", "#fff0df", "#4c4a68"))
    rnd = random.Random(2)
    s.p.save()
    s.p.setClipPath(body)
    h = base - top
    s.fill(side("#a8433c", "#d9665a", "#3b1c33"), x - 30, top + h * .30, 60, h * .24)
    for _ in range(60):                            # weather on the plaster
        yy = rnd.uniform(top, base)
        s.draw(rounded(x + rnd.uniform(-17, 15), yy, rnd.uniform(1, 5), .7, .2), "#1b1830", rnd.uniform(.05, .22))
    s.p.restore()
    for yy, dx in ((top + h * .16, -2), (top + h * .64, 2)):
        s.draw(rounded(x + dx - 2, yy, 4, 7, 2), "#2a1f33")
        s.draw(rounded(x + dx - 1.3, yy + .8, 2.6, 5.4, 1.3), c, .95)
    # gallery, lamp room, roof
    s.draw(poly((x - wt - 1, top), (x + wt + 1, top), (x + wt + 5, top - 4), (x - wt - 5, top - 4)), "#2a2438")
    s.draw(rounded(x - wt - 6, top - 5.5, 2 * wt + 12, 2, .6), "#574c62")
    for i in range(9):
        s.draw(rounded(x - wt - 5 + i * (2 * wt + 9.4) / 8, top - 11.5, .7, 6.5, 0), "#1d1930")
    s.draw(rounded(x - wt - 5.6, top - 12, 2 * wt + 11.2, .9, .3), "#1d1930")
    ly = top - 14
    room = rounded(x - 7, ly - 9, 14, 18, 1)
    s.draw(room, down((0, lerp("#3a3040", c, .55 * lamp + .2)), (.5, lerp("#6a5548", "#fffbe8", min(1, lamp + .1))), (1, lerp("#3a3040", c, .7 * lamp + .15)), y0=ly - 9, y1=ly + 9))
    for dx in (-7, -2.6, 1.8, 6.2):
        s.draw(rounded(x + dx, ly - 9, .8, 18, 0), "#1d1930", .85)
    s.draw(curve(x - 10, ly - 8.6, (x - 8, ly - 15, x - 4, ly - 18.5, x, ly - 19), (x + 4, ly - 18.5, x + 8, ly - 15, x + 10, ly - 8.6)), side("#7c322f", "#b9524a", "#2c1526"))
    s.draw(circle(x, ly - 20, 1.8), "#3a2030")
    s.draw(rounded(x - .4, ly - 26, .8, 6, 0), "#1d1930")
    return x, ly


def j_rock(s, x0, y0, x1, seed=6, c="#1a1428", edge="#8a5a6a"):
    rnd = random.Random(seed)
    pts, x = [], x0
    while x < x1:
        k = (x - x0) / (x1 - x0)
        pts.append((x, y0 + 26 * (1 - min(1, k * 2.6)) ** 1.4 + rnd.uniform(-2.2, 2.2)))
        x += rnd.uniform(4, 9)
    p = poly((x0 - 14, H + 2), *pts, (x1 + 4, y0), (x1 + 4, H + 2))
    s.draw(p, down((0, lerp(c, edge, .35)), (.35, c), (1, lerp(c, "#000000", .5)), y0=y0 - 4, y1=H))
    rough(s, .30, seed, (46, 30), 3, clip=p)
    top = QPainterPath(QPointF(*pts[0]))
    for q in pts[1:]:
        top.lineTo(*q)
    s.line(top, edge, 1, .7)
    l = Layer()                                    # foam at its foot
    for i in range(26):
        fx = x0 - 26 + rnd.uniform(0, 34)
        l.draw(rounded(fx, H - 34 + (x0 + 8 - fx) * .9 + rnd.uniform(-3, 5), rnd.uniform(5, 15), 1.2, .6), "#e6def0", rnd.uniform(.2, .6))
    l.onto(s, .7)
    return p


def j_home(time="10:09", battery=64, link="USB", when="dusk", boat=False, foot=None):
    s = Screen("#0d1538")
    y0 = 119
    if when == "storm":
        s.fill(down((0, "#0b1018"), (.5, "#1f2b3a"), (1, "#3f4d5a"), y0=0, y1=y0), 0, 0, W, y0)
        n = noise(W * 2, y0 * 2, (5, 5), 41, 5)
        put(s, tint(n.point([round(max(0, v - 105) * 1.1) for v in range(256)]), "#5b6b7c"), 0, 0, W, y0)
        put(s, tint(n.point([round(min(255, max(0, 128 - v) * 3.2)) for v in range(256)]), "#05080d"), 0, 0, W, y0)
    elif when == "night":
        s.fill(down((0, "#040818"), (.6, "#0c1738"), (1, "#24386a"), y0=0, y1=y0), 0, 0, W, y0)
        stars(s, 130, 9, 105, c="#f2f2ff", big=1.0)
    else:
        s.fill(down((0, "#111a44"), (.36, "#2a2f6c"), (.66, "#5d4680"), (.82, "#95506f"), (.90, "#c56f70"), (1, "#f3a671"), y0=0, y1=y0), 0, 0, W, y0)
        stars(s, 34, 9, 40, c="#ffffff", big=.8)
        n = noise(W * 2, y0 * 2, (5, 22), 17, 4)   # long thin evening clouds, lit from below
        fade = Image.linear_gradient("L").resize((W * 2, y0 * 2))
        put(s, tint(ImageChops.multiply(n.point([round(min(255, max(0, v - 132) * 3.4)) for v in range(256)]), fade), "#ff9f86"), 0, 0, W, y0, a=.62)
        put(s, tint(ImageChops.multiply(n.point([round(min(255, max(0, 118 - v) * 2.2)) for v in range(256)]), ImageOps.invert(fade)), "#0a1030"), 0, 0, W, y0, a=.8)
    x, ly = 271, 33
    lamp = .35 if battery is not None and battery <= 15 else 1
    c = "#ff9d5c" if lamp < 1 else J_LAMP
    warm = {"dusk": ("#a8647c", "#0c1330", "#ffb48c"), "night": ("#243a6c", "#040817", "#7f9ad6"), "storm": ("#3c4a56", "#080d13", "#c4d2dc")}[when]
    j_sea(s, y0, *warm, a=1.0 if when != "storm" else 1.5)
    if when == "dusk":
        j_path(s, 90, y0, "#ffcf9a", .55, 26)
    sweep(s, x, ly, ((-30, -34), (-30, 32)), "#fff0c0", .85 if lamp == 1 else .42, 2.2, 330 if lamp == 1 else 190)
    sweep(s, x, ly, ((W + 60, ly - 4), (W + 60, ly + 26)), "#fff0c0", .7 * lamp, 2.2, 120)
    if boat:                                       # a message: a boat with a light comes in
        bx, by = 158, 146
        t = at(bx, by, 0)
        t.scale(1.35, 1.35)
        j_path(s, bx + 2, by + 2, "#ffd27a", .9, 4, 8)
        part = lambda q, c: s.draw(t.map(q), c)
        part(poly((-13, -4), (15, -4), (10, 2), (-9, 2)), "#0c0a1a")
        part(rounded(-13, -4.6, 28, 1, .3), "#d98a6c")
        part(rounded(-6, -10, 10, 5.6, 1), "#e9dccb")
        part(rounded(-4, -8.6, 6, 2.8, .4), "#ffcf6a")
        part(rounded(6, -17, 1, 13, 0), "#0c0a1a")
        x1, y1 = t.map(6.5, -17.0)
        glow(s, x1, y1, 15, "#ffd27a", .95)
        s.draw(circle(x1, y1, 2.2), "#fff6d8")
    if when == "storm":
        rnd = random.Random(2)
        for _ in range(110):
            a, b, m = rnd.uniform(-10, W + 20), rnd.uniform(-6, H), rnd.uniform(6, 13)
            p = QPainterPath(QPointF(a, b))
            p.lineTo(a - m * .42, b + m)
            s.line(p, "#cfdbe6", .7, rnd.uniform(.12, .4))
    j_rock(s, 236, 124, W + 4, c="#181326" if when != "storm" else "#11161d", edge={"dusk": "#c47a78", "night": "#4a5c94", "storm": "#71808c"}[when])
    j_path(s, 226, 134, c, .5 * lamp, 5, 12)
    glow(s, x, ly, 60 if lamp == 1 else 30, "#ffe6a8", .55 * lamp + .1)
    j_tower(s, x, 128, 47, lamp, c, .22 if when == "dusk" else .48)
    glow(s, x, ly, 22, "#fffbe6", .95 * lamp, .05)
    w = words(time, "barlow", 62, 14, 107)
    s.soft(w, "#0a0c24", .8, 3.4, .5, 1.5)
    s.draw(w, J_CREAM)
    for t, tx, al in ((foot or link, 16, "left"), (pct(battery), W - 16, "right")):
        w = words(t, "narrow", TEXT, tx, 156, al)
        s.soft(w, "#05060f", .8, 2.2, 0, .5)
        s.draw(w, "#ffb48c" if lamp < 1 and al == "right" else J_CREAM)
    return s.done()


def j_light(value=65):
    """Close to the lamp: the light gets wider and stronger with the value."""
    k = value / 100
    s = Screen("#0a1030")
    s.fill(down((0, "#080e28"), (1, "#26305e")), 0, 0, W, H)
    stars(s, 60, 21, 150, c="#dfe6ff")
    cx, cy = 88, 88
    glow(s, cx, cy, 60 + 210 * k, "#ffdc90", .30 + .5 * k)
    for sg in (1, -1):
        sweep(s, cx, cy, ((cx + sg * 300, cy - 20 - 66 * k), (cx + sg * 300, cy + 20 + 66 * k)), "#fff0c0", .25 + .5 * k, 3, 300)
    # lamp room: roof, posts, the ribbed lens
    s.draw(curve(30, 26, (40, 0, 62, -14, 88, -16), (114, -14, 136, 0, 146, 26)), down((0, "#7c322f"), (.3, "#b9524a"), (.7, "#6e2a30"), (1, "#2c1526"), x0=30, x1=146, y0=0, y1=0))
    s.draw(rounded(26, 24, 124, 8, 2), down((0, "#6d5a62"), (1, "#221a2c"), y0=24, y1=32))
    glass = rounded(36, 32, 104, 116, 0)
    s.draw(glass, "#ffe6a8", .10 + .22 * k)
    s.p.save()
    s.p.setClipPath(rounded(48, 36, 80, 108, 34))
    lens = lerp("#5a4a50", "#ffe7ad", .25 + .75 * k)
    s.fill(down((0, lerp(lens, "#3a2c50", .55)), (.5, lerp(lens, "#ffffff", .3 * k)), (1, lerp(lens, "#3a2c50", .55)), x0=48, x1=128, y0=0, y1=0), 48, 36, 80, 108)
    for i in range(1, 13):                         # rings of cut glass, finer away from the middle
        d = 9 + 4.2 * i - .05 * i * i
        for sg in (1, -1):
            s.draw(rounded(40, cy + sg * d - (1.6 if sg > 0 else 0), 96, 1.6, 0), "#3a2440", .55 - .25 * k)
            s.draw(rounded(40, cy + sg * d + (0 if sg > 0 else -1.0), 96, .9, 0), "#fffbe8", .35 + .4 * k)
    s.p.restore()
    s.line(rounded(48, 36, 80, 108, 34), "#4a3030", 1.6, .8)
    glow(s, cx, cy, 26 + 34 * k, "#fffdf2", .55 + .45 * k, .12 + .15 * k)
    for px in (34, 68, 104, 138):
        s.draw(rounded(px - 1.7, 30, 3.4, 120, 0), down((0, "#574a52"), (1, "#17121f"), x0=px - 2, x1=px + 2, y0=0, y1=0))
    s.draw(rounded(24, 146, 128, 7, 2), down((0, "#6d5a62"), (1, "#221a2c"), y0=146, y1=153))
    s.fill(down((0, "#d9cfcf"), (.25, "#fff0df"), (.7, "#8d82a0"), (1, "#3b3858"), x0=36, x1=140, y0=0, y1=0), 36, 153, 104, 20)
    w = words(str(value), "barlow", 66 if value < 100 else 54, W - 18, 120, "right")
    s.soft(w, "#0a0c24", .8, 4, .5, 1)
    s.draw(w, "#ffffff")
    return s.done()


def j_list(before="Notifications", now="Now playing", after="Timer"):
    """The beam falls on the chosen name."""
    s = Screen("#0a1030")
    s.fill(down((0, "#0a1130"), (.7, "#262c62"), (1, "#43386e")), 0, 0, W, H)
    stars(s, 70, 33, 160, c="#dfe6ff", big=.8)
    x, ly = 292, 86
    l = Layer()
    l.draw(poly((x, ly - 11), (-12, 57), (-12, 116), (x, ly + 11)), down((0, colour("#ffe39c", .97)), (.7, colour("#fff0c2", .96)), (1, colour("#fffbea", 1)), x0=-10, x1=x, y0=0, y1=0))
    l.onto(s, 1.6)
    sweep(s, x, ly, ((W + 60, 70), (W + 60, 102)), "#fff0c0", .8, 2, 90)
    glow(s, x, ly, 70, "#ffe6a8", .6)
    j_tower(s, x, 196, 100, 1, J_LAMP, .35)
    glow(s, x, ly, 24, "#fffbe6", .95, .05)
    s.text(before, "barlow", TEXT, 16, 42, "#dfe2f6")
    s.text(now, "barlow", 25, 16, 98.5, "#2a1a08")
    s.text(after, "barlow", TEXT, 16, 154, "#dfe2f6")
    return s.done()


# ---------------------------------------------------------------- K  paper cut
K_CREAM, K_PLUM = "#f7ecd9", "#431a33"
K_SETS = {   # behind, hill behind, sheet with the time, three waves, small text
    "day": (("#35152c", "#6e2438"), "#8f3140", K_CREAM, ("#f0c3a0", "#d8744f", K_PLUM), "#fbeeda"),
    "evening": (("#2a1440", "#4a1c4c"), "#6d2650", "#f3b48c", ("#dd7a5e", "#9c3f55", "#33163a"), "#ffe6cc"),
    "night": (("#ffc163", "#ffe3a0"), "#ffd27e", "#1d2b52", ("#2c3f70", "#172344", "#0c142c"), "#f3e3c0"),
}


def paper(s, p, c, seed, blur=3.2, dy=3.4, a=.5, dx=1.4, edge=.55):
    """One sheet: soft shadow below, fibres, a light cut edge on top."""
    s.soft(p, "#1b0812", a, blur, dx, dy)
    s.soft(p, "#1b0812", a * .7, .9, .5, 1)
    s.draw(p, c)
    grain(s, .05, seed, (320, 172), clip=p, octaves=2)
    grain(s, .035, seed + 1, (90, 260), clip=p)
    s.p.save()
    s.p.setClipPath(p)
    s.line(p, "#ffffff", 1.5, edge)
    s.p.restore()


def wave(y, amp, n, phase, tilt=0.0):
    p = QPainterPath(QPointF(-6, H + 8))
    for i in range(0, 167):
        x = -6 + i * 2
        p.lineTo(x, y + tilt * (x / W - .5) - amp * math.sin(x / W * 6.283 * n + phase) - amp * .3 * math.sin(x / W * 6.283 * n * 1.9 + phase * 2))
    p.lineTo(W + 6, H + 8)
    p.closeSubpath()
    return p


def cut(s, text, cap, x, base, sheet, night, back, hill, seed, align="centre", kind="bold"):
    """A sheet with figures cut out of it; behind it lie deeper sheets, or at night a lamp."""
    w = words(text, kind, cap, x, base, align)
    s.fill(down((0, back[0]), (1, back[1]), y0=base - cap, y1=base), 0, 0, W, H)
    if not night:
        paper(s, wave(base - cap * .40, 7, 1.3, .8), hill, seed + 9, 3, 3)
    hole = QPainterPath()
    hole.addRect(QRectF(-8, -8, W + 16, H + 16))
    hole = hole.subtracted(w)
    if night:
        put(s, tint(noise(W, H, (6, 4), 3, 2).point([round(max(0, v - 110) * .8) for v in range(256)]), "#ff9a3c"))
        s.soft(hole, "#a8480a", .55, 2.2, .8, 2)
    paper(s, hole, sheet, seed, 2.6, 3, .85 if not night else .25)
    if night:                                      # light spills over the edge of the paper
        l = Layer()
        l.draw(w, "#ffb050", .9)
        l.onto(s, 7, .55, clip=hole, mode=ADD)
    return w


def plane(s, x, y, k=1.0, deg=-14):
    """A folded paper plane."""
    t = at(x, y, deg)
    t.scale(k, k)
    whole = t.map(poly((30, 0), (-22, -14), (-13, 1), (-16, 15), (-5, 6)))
    s.soft(whole, "#1b0812", .55, 3, 3, 8)
    s.draw(t.map(poly((30, 0), (-13, 1), (-16, 15))), "#c9b8a2")
    s.draw(t.map(poly((30, 0), (-22, -14), (-13, 1))), "#ffffff")
    s.draw(t.map(poly((30, 0), (-13, 1), (-5, 6))), "#a08c78")
    s.draw(t.map(poly((30, 0), (-5, 6), (6, 13))), "#efe4d4")


def k_home(time="10:09", battery=64, link="USB", when="day", mail=False):
    back, hill, sheet, w, ink = K_SETS[when]
    s = Screen(K_PLUM)
    night = when == "night"
    cut(s, time, 76, 160, 97, sheet, night, back, hill, 3)
    paper(s, wave(114, 4.5, 1.5, 2.1, 6), w[0], 13)
    paper(s, wave(121.5, 4, 1.8, .2, -5), w[1], 23)
    paper(s, wave(130, 2.6, 1.3, 3.6), w[2], 33)
    if mail:                                       # a message has landed
        p = QPainterPath(QPointF(40, 14))
        p.cubicTo(90, -4, 120, 26, 152, 122)
        plane(s, 158, 141, 1.25, -12)
    low = battery is not None and battery <= 15
    for t, x, al, c in ((link, 16, "left", ink), (pct(battery), W - 16, "right", "#ffb08a" if low else ink)):
        w2 = words(t, "bold", TEXT, x, 163, al)
        s.soft(w2, "#000000", .5, 1, .5, 1)
        s.draw(w2, c)
    return s.done()


def k_light(value=65):
    """Rings cut one behind the other; the opening and the lamp behind it grow with the value."""
    k = value / 100
    s = Screen(K_PLUM)
    cx, cy = 90, 86
    s.fill(lerp("#7a3a2c", "#fff3c4", k), 0, 0, W, H)
    glow(s, cx, cy, 34 + 30 * k, "#ffffff", .35 + .6 * k, .1)
    cs = ("#d8744f", "#b04a48", "#8a2f44", "#642642", K_PLUM)
    rmin = 9 + 34 * k

    def ring(r, seed):
        rnd = random.Random(seed)
        o = [(rnd.uniform(.012, .035), f, rnd.uniform(0, 6)) for f in (2, 3, 5)]
        p = QPainterPath()
        for i in range(121):
            a = i / 120 * 2 * math.pi
            q = r * (1 + sum(m * math.sin(f * a + b) for m, f, b in o))
            (p.lineTo if i else p.moveTo)(cx + q * math.cos(a), cy + q * math.sin(a))
        p.closeSubpath()
        return p
    full = QPainterPath()
    full.addRect(QRectF(-8, -8, W + 16, H + 16))
    for i in range(5):
        r = rmin + (74 - rmin) * (i / 5) ** .85 + 2
        c = lerp(cs[4 - i], lerp(cs[4 - i], "#ffcf8a", .55), k * (1 - i / 5))
        paper(s, full.subtracted(ring(r, 40 + i)), c if i else lerp("#f0a070", "#ffd9a0", k), 50 + i * 3, 2.4, 2.8, .55)
    l = Layer()
    glow(l, cx, cy, rmin * 1.7 + 6, "#ffe9a8", .25 + .75 * k, .25)
    l.onto(s, 1, mode=ADD)
    top = full.subtracted(ring(76, 60)).subtracted(words(str(value), "bold", 62 if value < 100 else 52, W - 20, 117 if value < 100 else 112, "right"))
    s.draw(rounded(178, 30, 142, 110, 0), down((0, K_SETS["day"][0][0]), (1, K_SETS["day"][0][1]), y0=50, y1=120))
    paper(s, top, K_CREAM, 90, 3, 3.4, .8)
    return s.done()


def k_list(before="Notifications", now="Now playing", after="Timer"):
    """Strips of paper; the chosen one is pulled out."""
    s = Screen(K_PLUM)
    s.fill(K_PLUM, 0, 0, W, H)
    paper(s, wave(-20, 0, 1, 0), "#6e2438", 5)
    paper(s, wave(8, 3, 1.1, .4).subtracted(rounded(-10, 70, 400, 200, 0)), "#f0c3a0", 15, 3, 3)
    paper(s, wave(113, 3, 1.2, 2.4), "#f0c3a0", 25, 3, -1, .4)
    tab = curve(-10, 58, (70, 56, 180, 60, 300, 56), (308, 56, 312, 60, 311, 66), (314, 80, 308, 96, 311, 108), (311, 114, 307, 117, 300, 116), (180, 119, 80, 114, -10, 117))
    paper(s, tab, "#fffaf0", 35, 5, 5, .7)
    s.draw(circle(292, 87, 5.5), K_PLUM)
    s.text(before, "bold", TEXT, 16, 43, "#4c1c30")
    s.text(now, "bold", 26, 16, 100, "#35152c")
    s.text(after, "bold", TEXT, 16, 153, "#4c1c30")
    return s.done()


# ---------------------------------------------------------------- L  window with a cat
L_CREAM = "#fdf3df"


def cat_sit(turned=False):
    """Seen from behind, 48 wide, 88 high, standing on y = 0; with turned = it looks round at us."""
    hx = -3 if not turned else 0
    body = curve(-25, 0, (-31, -14, -27, -36, -13, -50), (-10, -56, 10, -56, 13, -50), (27, -36, 31, -14, 25, 0), (12, 2.5, -12, 2.5, -25, 0))
    head = curve(hx - 14.5, -62, (hx - 16, -68, hx - 15, -72, hx - 13.5, -75), (hx - 14, -80, hx - 14.5, -86, hx - 13.5, -90), (hx - 9.5, -87, hx - 6, -83.5, hx - 4.5, -80.5),
                 (hx - 1.5, -81.3, hx + 1.5, -81.3, hx + 4.5, -80.5), (hx + 6, -83.5, hx + 9.5, -87, hx + 13.5, -90), (hx + 14.5, -86, hx + 14, -80, hx + 13.5, -75),
                 (hx + 15, -72, hx + 16, -68, hx + 14.5, -62), (hx + 12, -52, hx + 6, -48.5, hx, -48.5), (hx - 6, -48.5, hx - 12, -52, hx - 14.5, -62))
    return body.united(head).united(curve(hx - 9, -56, (-16, -48, -18, -44, -19, -38), (19, -38), (18, -44, 14, -50, hx + 9, -56))).simplified()


def cat_tail(x, y):
    p = QPainterPath(QPointF(x + 18, y - 5))
    p.cubicTo(x + 34, y - 2, x + 37, y + 8, x + 33, y + 19)
    p.cubicTo(x + 31, y + 26, x + 24, y + 28, x + 21, y + 24)
    st = QPainterPathStroker()
    st.setWidth(6.6)
    st.setCapStyle(Qt.PenCapStyle.RoundCap)
    return st.createStroke(p)


def cat_fur(s, p, c, rim, side=-1, a=.85):
    """Black, not flat: light along one edge, a little shine on the back."""
    s.draw(p, c)
    s.p.save()
    s.p.setClipPath(p)
    l = Layer(3)
    full = QPainterPath()
    full.addRect(QRectF(-20, -20, W + 40, H + 40))
    l.draw(full.subtracted(p.translated(-side * 2.6, 1.6)), rim, a)
    l.onto(s, 1.5, clip=p)
    s.p.restore()


def cat_face(s, x, y, eye="#e9d94a", look=0):
    for sg in (-1, 1):
        ex, ey = x + sg * 6.1, y - 66
        e = curve(ex - 4.1, ey + .6 * sg, (ex - 2.4, ey - 3.6, ex + 2.4, ey - 3.6, ex + 4.1, ey - .6 * sg), (ex + 2.2, ey + 3.3, ex - 2.2, ey + 3.3, ex - 4.1, ey + .6 * sg))
        glow(s, ex, ey, 8, eye, .28)
        s.draw(e, down((0, "#b8a71f"), (1, "#f8f08a"), y0=ey - 3, y1=ey + 3))
        s.p.save()
        s.p.setClipPath(e)
        pu = QPainterPath()
        pu.addEllipse(QPointF(ex + look, ey), 1.35, 3.1)
        s.draw(pu, "#0a0a0c")
        s.p.restore()
        s.draw(circle(ex + look - 1, ey - 1.3, .75), "#ffffff")
        s.draw(poly((x + sg * 11.4, y - 86), (x + sg * 7, y - 81), (x + sg * 11.6, y - 78.5)), "#5a4148")
        for i, d in enumerate((-1.6, .6, 2.8)):
            p = QPainterPath(QPointF(x + sg * 5, y - 58.6 + i))
            p.quadTo(x + sg * 12, y - 60 + d, x + sg * 19, y - 58.5 + d * 1.5)
            s.line(p, "#e8e6ea", .45, .6)
    s.draw(curve(x - 1.9, y - 61.6, (x - 1, y - 62.4, x + 1, y - 62.4, x + 1.9, y - 61.6), (x + .9, y - 60, x - .9, y - 60, x - 1.9, y - 61.6)), "#8f6a70")
    p = QPainterPath(QPointF(x - 3.4, y - 57.6))
    p.quadTo(x - 1.4, y - 56.4, x, y - 58.4)
    p.quadTo(x + 1.4, y - 56.4, x + 3.4, y - 57.6)
    s.line(p, "#6a5a62", .7, .9)


def cat_sleep(s, x, y, c, rim, side=-1):
    """Rolled up, 84 wide, the head on its paws."""
    body = curve(x - 34, y, (x - 40, y - 20, x - 20, y - 38, x + 8, y - 37), (x + 34, y - 36, x + 47, y - 20, x + 43, y - 6), (x + 41, y + 1, x + 30, y + 1, x - 34, y))
    cat_fur(s, body, c, rim, side)
    hx, hy = x - 27, y - 14
    head = curve(hx - 14, hy + 3, (hx - 16, hy - 5, hx - 14, hy - 9, hx - 12, hy - 11), (hx - 13, hy - 16, hx - 13, hy - 20, hx - 12, hy - 22), (hx - 8, hy - 20, hx - 5, hy - 17, hx - 3.5, hy - 14.5),
                 (hx + 2, hy - 15, hx + 4, hy - 14.6, hx + 5.5, hy - 14), (hx + 8, hy - 17, hx + 11, hy - 19.5, hx + 14.5, hy - 20), (hx + 15, hy - 16, hx + 14.5, hy - 11, hx + 13, hy - 8), (hx + 16, hy - 2, hx + 14, hy + 6, hx + 8, hy + 11), (hx + 2, hy + 14.5, hx - 11, hy + 14, hx - 14, hy + 3))
    s.soft(head, "#000000", .6, 2.5, 2, 1)
    cat_fur(s, head, lerp(c, "#ffffff", .03), rim, side)
    for ex in (hx - 6.5, hx + 5.5):
        p = QPainterPath(QPointF(ex - 3.2, hy - 1))
        p.quadTo(ex, hy + 2, ex + 3.2, hy - 1)
        s.line(p, "#a59a86", .9, .95)
    s.draw(circle(hx - .6, hy + 4, 1.2), "#8f6a70")
    p = QPainterPath(QPointF(x + 40, y - 8))
    p.cubicTo(x + 34, y + 3, x + 6, y + 4, x - 12, y - 2)
    st = QPainterPathStroker()
    st.setWidth(7)
    st.setCapStyle(Qt.PenCapStyle.RoundCap)
    tail = st.createStroke(p)
    s.soft(tail, "#000000", .7, 1.6, 0, -1.2, clip=body)
    cat_fur(s, tail, lerp(c, "#ffffff", .035), rim, side, .6)


L_OUT = {"day": ("#a9cfe6", "#e9f1ea", "#fff6dc"), "evening": ("#5e6ea8", "#f0a67c", "#ffd9a0"), "night": ("#080e24", "#1b2850", "#38406e"), "rain": ("#465562", "#66757f", "#7a878d")}


def l_garden(s, when, y1, seed=5):
    """What lies behind the glass: out of focus, so that the time stays in front."""
    a, b, c = L_OUT[when]
    s.fill(down((0, a), (.6, b), (1, c), y0=0, y1=y1), 0, 0, W, y1)
    rnd = random.Random(seed)
    if when == "night":
        stars(s, 50, 4, 60, c="#eef0ff", big=.9)
        far, near = Layer(), Layer()
        x = -5
        while x < W:
            w, h = rnd.uniform(16, 34), rnd.uniform(16, 46)
            far.draw(rounded(x, y1 - 14 - h, w, 100, 0), "#141d3e")
            for i in range(int(w * h / 46)):
                far.draw(rounded(x + 2 + 4.6 * rnd.randrange(max(1, int(w / 4.6) - 0)), y1 - 11 - h + 5.6 * rnd.randrange(max(1, int(h / 5.6))), 2.3, 2.9, 0), rnd.choice(("#ffce7a", "#ffdf9f", "#ffb765", "#bcd2ff")), rnd.uniform(.45, 1))
            x += w + rnd.uniform(-2, 7)
        far.onto(s, .9)
        for _ in range(17):                        # street lamps, far out of focus
            q = circle(rnd.uniform(0, W), y1 - rnd.uniform(3, 22), rnd.uniform(3, 7))
            c = rnd.choice(("#ffb95e", "#ffd48a", "#ff8f6a", "#9fc0ff"))
            near.draw(q, c, .38)
            near.line(q, c, .8, .45)
        near.onto(s, .5)
        return
    l = Layer()
    tone = {"day": ("#a9c4a6", "#7fa877", "#53804f", "#8fb56a"), "evening": ("#b98f94", "#96707f", "#6d5068", "#d79a6c"), "rain": ("#64756d", "#4f6259", "#394c45", "#5b7061")}[when]
    l.draw(ridge(y1 - 34, 9, 8)[0], tone[0])
    l.onto(s, 3)
    l = Layer()
    for _ in range(80):                            # crowns of trees
        x, r = rnd.uniform(-10, W + 10), rnd.uniform(7, 16)
        y = y1 - 16 - 14 * math.sin(x / 47) ** 2 + rnd.uniform(-9, 14)
        l.draw(circle(x, y, r), lerp(rnd.choice(tone[1:3]), tone[3], rnd.random() * .5), .9)
    l.onto(s, 3.4)
    l = Layer()
    for _ in range(60 if when != "rain" else 16):  # sun between the leaves
        x, r = rnd.uniform(0, W), rnd.uniform(1.6, 5)
        l.draw(circle(x, y1 - rnd.uniform(4, 44), r), "#fffbe0" if when == "day" else "#ffd49a" if when == "evening" else "#d4dee0", rnd.uniform(.12, .5))
    l.onto(s, 1.1)


def l_frame(s, y1, when, blind=None):
    """Painted frame and wooden sill, lit from outside."""
    wood = {"day": ("#a06a42", "#5c3520"), "evening": ("#8c5138", "#46241c"), "night": ("#3c2a2c", "#1c1318"), "rain": ("#6d523f", "#35251d")}[when]
    paint = {"day": ("#ffffff", "#cfd3d2"), "evening": ("#e9c4ae", "#8d6a70"), "night": ("#3d4668", "#1b2140"), "rain": ("#c3c9ca", "#7d888c")}[when]
    l = Layer()                                    # light falls from the window onto the sill
    s.fill(down((0, wood[0]), (.16, lerp(wood[0], wood[1], .35)), (.2, wood[1]), (1, lerp(wood[1], "#000000", .45)), y0=y1, y1=H), 0, y1, W, H - y1)
    n = noise(W * 2, (H - y1) * 2, (3, 26), 12, 3)
    put(s, tint(n.point([round(min(255, max(0, 128 - v) * 1.5)) for v in range(256)]), "#120805"), 0, y1, W, H - y1)
    put(s, tint(n.point([round(min(255, max(0, v - 132) * .5)) for v in range(256)]), "#ffd9a8"), 0, y1, W, H - y1)
    s.fill(QBrush(colour("#ffffff", .5 if when != "night" else .16)), 0, y1, W, 1)
    s.fill(QBrush(colour("#000000", .5)), 0, y1 + 9, W, 1.4)
    for x, w, d in ((-2, 9, 1), (W - 7, 9, -1)):
        s.fill(down((0, paint[1] if d > 0 else paint[0]), (1, paint[0] if d > 0 else paint[1]), x0=x, x1=x + w, y0=0, y1=0), x, 0, w, y1)
        s.fill(QBrush(colour("#000000", .3)), x + w if d > 0 else x - 1.2, 0, 1.2, y1)
    s.fill(down((0, paint[1]), (1, paint[0]), y0=0, y1=6), 0, 0, W, 6)
    s.fill(QBrush(colour("#000000", .3)), 0, 6, W, 1.2)
    del l


def l_drops(s, y1, n=150, seed=7):
    """Rain on the glass: each drop has a dark and a light side."""
    rnd = random.Random(seed)
    for _ in range(n):
        x, y, r = rnd.uniform(9, W - 9), rnd.uniform(8, y1 - 4), .7 + 2.1 * rnd.random() ** 2.4
        s.draw(circle(x, y, r), down((0, colour("#25333c", .55)), (1, colour("#f2f8fa", .75)), y0=y - r, y1=y + r))
        s.draw(circle(x - r * .3, y - r * .35, r * .28), "#ffffff", .9)
    for _ in range(9):
        x, y, m = rnd.uniform(16, W - 16), rnd.uniform(0, 60), rnd.uniform(20, 60)
        s.draw(rounded(x - .7, y, 1.4, m, .7), down((0, colour("#eaf2f5", 0)), (1, colour("#eaf2f5", .5)), y0=y, y1=y + m))
        s.draw(circle(x, y + m, 2), down((0, colour("#25333c", .5)), (1, colour("#ffffff", .85)), y0=y + m - 2, y1=y + m + 2))


def l_home(time="10:09", battery=64, link="USB", when="day", cat="sit", note=None):
    s = Screen("#000000")
    y1 = 128
    l_garden(s, when, y1)
    dark = when in ("night", "rain")
    if when == "night":
        glow(s, 34, 22, 30, "#dfe6ff", .5)
        put(s, moon(20, 1), 24, 12, 20, 20)
    if when == "rain":
        l_drops(s, y1)
    ink = {"day": "#16323c", "evening": "#2b1230", "night": "#fdf3df", "rain": "#ffffff"}[when]
    w = words(time, "barlow", 60, 18, 100)
    s.soft(w, "#ffffff" if not dark else "#0a101c", .75 if not dark else .8, 5)
    s.draw(w, ink)
    l_frame(s, y1, when)
    rim = {"day": "#dfe9e2", "evening": "#ffc08a", "night": "#7f9be0", "rain": "#b9c6cc"}[when]
    c = {"day": "#15151a", "evening": "#160f18", "night": "#07080f", "rain": "#121419"}[when]
    x, y = 272, 134
    if cat == "sleep":
        x = 264
        shadow = QPainterPath()
        shadow.addEllipse(QPointF(x + 4, y + 1), 48, 4)
        s.soft(shadow, "#000000", .7, 2.5)
        cat_sleep(s, x, y, c, rim)
    else:
        shadow = QPainterPath()
        shadow.addEllipse(QPointF(x, y + 1), 32, 4)
        s.soft(shadow, "#000000", .7, 2.5)
        cat_fur(s, moved(cat_sit(cat == "look"), x, y), c, rim, -1, .7)
        if cat == "look":
            cat_face(s, x, y, look=-.6)
            for sg in (-1, 1):
                paw = QPainterPath()
                paw.addEllipse(QPointF(x + sg * 7, y - 1), 6.4, 4)
                cat_fur(s, paw, lerp(c, "#ffffff", .05), rim, -1, .4)
    low = battery is not None and battery <= 15
    for t, tx, al in ((note or link, 16, "left"), (pct(battery), W - 58 if cat != "sleep" else W - 16, "right")):
        w = words(t, "narrow", TEXT, tx, 164, al)
        s.soft(w, "#000000", .7, 1.4, .4, 1)
        s.draw(w, "#ffb08a" if low and al == "right" else L_CREAM)
    if cat != "sleep":
        cat_fur(s, cat_tail(x, y), c, rim, -1, .7)
    return s.done()


def l_light(value=65):
    """The blind goes up with the value."""
    k = value / 100
    s = Screen("#000000")
    y1 = 128
    l_garden(s, "day", y1, 9)
    glow(s, 60, 20, 150, "#fffbe0", .8 * k)
    l_frame(s, y1, "day")
    b = 8 + (y1 - 18) * (1 - k)
    p = rounded(7, 0, W - 14, b, 0)
    s.soft(rounded(7, 0, W - 14, b + 5, 0), "#1a2028", .5, 3, 0, 3)
    s.draw(p, down((0, "#c9bfa9"), (1, "#efe6d2"), y0=0, y1=b + 1))
    grain(s, .06, 3, (320, 90), clip=p)
    grain(s, .05, 4, (90, 172), clip=p)
    s.draw(rounded(7, b, W - 14, 5, 1.5), down((0, "#b08a5c"), (1, "#5c3f22"), y0=b, y1=b + 5))
    s.line(curve(180, b + 5, (180, b + 17)), "#6d5a42", 1)
    s.draw(circle(180, b + 19.5, 3.2), "#8a6236")
    if k < .98:                                    # less light, darker room
        s.p.fillRect(QRectF(0, 0, W, H), QBrush(colour("#1a1420", .24 * (1 - k))))
    shadow = QPainterPath()
    shadow.addEllipse(QPointF(258, 135), 48, 4)
    s.soft(shadow, "#000000", .7, 2.5)
    cat_sleep(s, 254, 134, "#15151a", "#f3ead2" if k > .4 else "#9a94a0")
    w = words(str(value), "barlow", 56, 22, 116)
    s.soft(w, "#ffffff", .7, 4)
    s.draw(w, "#16232c")
    return s.done()


def l_list(before="Notifications", now="Now playing", after="Timer"):
    """Three shelves; the cat sits on the chosen one, in the light of the lamp."""
    s = Screen("#cbb491")
    s.fill(down((0, "#b1987a"), (1, "#a08767")), 0, 0, W, H)
    g = QRadialGradient(170, 84, 190)
    for k, a in ((0, .95), (.45, .6), (1, 0)):
        g.setColorAt(k, colour("#ffe9bd", a))
    lamp = QPainterPath()
    lamp.addEllipse(QPointF(170, 84), 230, 46)
    l = Layer()
    l.draw(lamp, "#ffeccb", 1)
    l.onto(s, 13)
    grain(s, .05, 6, (200, 108), octaves=2)
    for y in (52, 112, 170):
        s.soft(rounded(-10, y, W + 20, 7, 0), "#2a1608", .6, 4, 1, 6)
        s.fill(down((0, "#c08a58"), (.25, "#8a5732"), (1, "#4a2a16"), y0=y, y1=y + 7), 0, y, W, 7)
        s.fill(QBrush(colour("#ffe3b8", .6)), 0, y, W, .9)
    s.text(before, "barlow", TEXT, 16, 43, "#24150b")
    s.text(now, "bold", 24, 16, 102, "#24150b")
    s.text(after, "barlow", TEXT, 16, 160, "#24150b")
    x, y = 288, 113
    p = moved(cat_sit(True), x, y, .62)
    s.soft(p, "#2a1608", .4, 4, 4, 2)
    st = QPainterPathStroker()
    st.setWidth(4.6)
    st.setCapStyle(Qt.PenCapStyle.RoundCap)
    t = QPainterPath(QPointF(x + 10, y - 3))
    t.cubicTo(x + 21, y, x + 20, y + 14, x + 14, y + 23)
    cat_fur(s, st.createStroke(t), "#121116", "#ffe3b8", -1, .5)
    cat_fur(s, p, "#121116", "#ffe3b8", -1, .7)
    for sg in (-1, 1):
        ex, ey = x + sg * 3.8, y - 41
        e = QPainterPath()
        e.addEllipse(QPointF(ex, ey), 2.4, 2)
        s.draw(e, "#f0e25a")
        s.draw(rounded(ex - .55, ey - 1.8, 1.1, 3.6, .5), "#0a0a0c")
    return s.done()


# ---------------------------------------------------------------- M  northern lights
M_WHITE = "#f4fbff"
M_LIGHTS = {   # lower edge, middle, upper end of the curtains
    "green": ((96, 255, 176), (40, 190, 170), (120, 70, 210)), "blue": ((120, 190, 255), (90, 120, 250), (170, 70, 220)),
    "red": ((255, 120, 96), (220, 60, 90), (120, 30, 90)),
}


def lights(w, h, kind, power, seed=2, to=1.0, curtains=((.80, .10, .9, 1.0), (.50, .09, 1.35, .62))):
    """Curtains of light: a sharp lower edge, rays that fade upwards. to = how far across they reach (0 to 1)."""
    a, b, c = M_LIGHTS[kind]
    acc = [[0.0, 0.0, 0.0] for _ in range(w * h)]
    for n, (base, sway, freq, gain) in enumerate(curtains):
        rays = noise(w, 2, (46, 2), seed + n, 2).load()
        slow = noise(w, 2, (7, 2), seed + 10 + n).load()
        for x in range(w):
            u = x / w
            by = h * (base + sway * math.sin(6.28 * freq * u + n * 2 + .6) + sway * .45 * math.sin(6.28 * freq * 2.3 * u + n))
            lng = h * (.20 + .34 * slow[x, 0] / 255)
            i = gain * power * (.16 + 1.25 * (rays[x, 0] / 255) ** 2) * (.35 + .9 * slow[x, 0] / 255)
            i *= 1 / (1 + math.exp((u - to) * 46)) if to < 1 else 1
            for y in range(h):
                d = by - y
                v = i * (math.exp(-(d / 6.5) ** 2) if d < 0 else math.exp(-d / lng) * (1 - .25 * math.exp(-d / 3)))
                if v > .004:
                    t = min(1, max(0, d / (lng * 1.9)))
                    p, q, r = (a, b, t * 2) if t < .5 else (b, c, t * 2 - 1)
                    o = acc[y * w + x]
                    for m in range(3):
                        o[m] += v * (p[m] + (q[m] - p[m]) * r)
    im = Image.new("RGB", (w, h))
    im.putdata([tuple(min(255, round(255 * (1 - math.exp(-m / 210)))) for m in o) for o in acc])
    return im.filter(ImageFilter.GaussianBlur(.6))


def m_land(kind="green", power=1.0, seed=2, to=1.0, milky=False, y0=122, tent=True, curtains=None, shoot=False):
    """Sky, a black range of hills and a lake that mirrors it all."""
    s = Screen("#02040c")
    s.fill(down((0, "#02050f"), (.6, "#081a30"), (1, "#16384e"), y0=0, y1=y0), 0, 0, W, y0)
    if milky:
        n = ImageChops.multiply(noise(W * 2, H * 2, (9, 9), 5, 4), noise(W * 2, H * 2, (3, 3), 8, 2)).point([round(max(0, v - 46) * 1.5) for v in range(256)])
        band = Layer()
        band.draw(poly((40, 130), (120, 130), (300, -10), (200, -10)), "#ffffff")
        band.p.end()
        m = Image.frombytes("RGBA", (W * 2, H * 2), bytes(band.q.constBits())).getchannel("A").filter(ImageFilter.GaussianBlur(30))
        put(s, tint(ImageChops.multiply(n, m), "#9db4ff"))
        stars(s, 520, 31, y0, c="#e6ecff", big=.75, low=.15, keep=lambda x, y: abs(x - (230 - y * 1.25 + 20)) < 60)
    stars(s, 170, 14, y0, c="#eef4ff", big=.95, low=.2)
    if power:
        put(s, lights(W, y0, kind, power, seed, to, **({"curtains": curtains} if curtains else {})), 0, 0, W, y0, mode=ADD)
    if shoot:
        x, y = 208, 8
        p = poly((x, y), (x + 72, y + 24), (x + 71, y + 26))
        l = Layer(3)
        l.draw(p, down((0, colour("#ffffff", 0)), (1, "#ffffff"), x0=x, x1=x + 72, y0=0, y1=0))
        l.onto(s, .3)
        glow(s, x + 71, y + 25, 9, "#ffffff", .9)
    far, _ = ridge(y0 - 10, 8, 19, 1.5)
    s.draw(far, down((0, "#0a1a2a"), (1, "#050d18"), y0=y0 - 22, y1=y0))
    near, edge = ridge(y0 - 2, 3, 61, 2.0)
    trees = QPainterPath()
    rnd = random.Random(12)
    for i in range(46):
        x = rnd.choice((rnd.uniform(-4, 70), rnd.uniform(228, W + 4)))
        trees.addPath(pine(x, edge(x) + 2, rnd.uniform(6, 15)))
    trees.setFillRule(Qt.FillRule.WindingFill)
    s.draw(near, "#02060c")
    s.draw(trees, "#02060c")
    s.p.end()                                      # the lake: the same picture upside down, darker, with small waves
    im = Image.frombytes("RGB", (W * SS, H * SS), bytes(s.q.constBits()), "raw", "BGRX", s.q.bytesPerLine()).resize((W, H), Image.Resampling.BOX)
    s.p = QPainter(s.q)
    s.p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    s.p.scale(SS, SS)
    s.p.setPen(Qt.PenStyle.NoPen)
    lake = Image.new("RGB", (W, H - y0))
    rnd = random.Random(3)
    for y in range(H - y0):
        src = max(0, y0 - 1 - round(y * 1.9))
        row = im.crop((0, src, W, src + 1))
        row = ImageChops.offset(row, round((1 + y * .11) * math.sin(y * 1.9) + rnd.uniform(-1, 1)), 0)
        lake.paste(row.point([round(v * (.66 - .006 * y)) for v in range(256)] * 3), (0, y))
    put(s, lake.filter(ImageFilter.GaussianBlur(.7)), 0, y0, W, H - y0)
    s.fill(down((0, colour("#8fd0d8", .25)), (1, colour("#8fd0d8", 0)), y0=y0, y1=y0 + 2), 0, y0, W, 2)
    if tent:                                       # someone sleeps there, the light is on
        x, y = 214, y0 + 1
        glow(s, x, y - 3, 17, "#ff9d3c", .55)
        s.draw(poly((x - 8, y), (x - 1, y - 9), (x + 8, y)), down((0, "#ffd27a"), (1, "#f07f22"), y0=y - 9, y1=y))
        s.draw(poly((x - 1, y - 9), (x + 1.6, y), (x - 2.6, y)), "#7a2f0c")
        l = Layer()
        l.draw(rounded(x - 5, y + 1, 10, 9, 3), "#ff9d3c", .5)
        l.onto(s, 1.6)
    return s


def m_words(s, t, kind, cap, x, base, al="left", c=M_WHITE, a=.62, blur=3.0):
    w = words(t, kind, cap, x, base, al)
    s.soft(w, "#010409", a, blur)
    s.draw(w, c)


def m_home(time="10:09", battery=64, link="USB", kind=None, milky=False, shoot=False, note=None):
    low = battery is not None and battery <= 15
    kind = kind or ("red" if low else "blue" if link.startswith("BT") else "green")
    s = m_land(kind, .28 + .62 * (battery or 0) / 100, milky=milky, shoot=shoot, curtains=((.62, .13, .8, 1.0), (.34, .10, 1.3, .5)))
    m_words(s, time, "ubuntu" if False else "regular", 70, 160, 104, "centre", a=.75, blur=4)
    m_words(s, note or link, "regular", TEXT, 16, 157, c="#e6f4fa", a=.8)
    m_words(s, pct(battery), "regular", TEXT, W - 16, 157, "right", "#ffb7a0" if low else "#e6f4fa", a=.8)
    return s.done()


def m_light(value=65):
    """The lights come from the left and reach as far as the value."""
    s = m_land("green", 1.0, 6, value / 100 * 1.02, tent=False, curtains=((.55, .12, .7, 1.05), (.30, .08, 1.2, .5)))
    m_words(s, str(value), "regular", 80, 160, 108, "centre", a=.8, blur=5)
    for i in range(11):
        s.draw(rounded(16 + 28.7 * i - .6, 148 if i % 5 else 143, 1.2, 9 if i % 5 else 14, .5), M_WHITE, .95 if i * 10 <= value else .35)
    x = 16 + 287 * value / 100
    glow(s, x, 150, 14, "#8dffce", .8)
    s.draw(circle(x, 150, 4), "#eafff5")
    return s.done()


def m_list(before="Notifications", now="Now playing", after="Timer"):
    """One ribbon of light lies behind the chosen name."""
    s = Screen("#02040c")
    s.fill(down((0, "#040a1c"), (1, "#081a2e")), 0, 0, W, H)
    stars(s, 190, 14, H, c="#eef4ff", big=.9, low=.2)
    im = lights(W, 100, "green", 1.05, 9, curtains=((.84, .04, .8, 1.15), (.62, .06, 1.4, .35)))
    fade = Image.linear_gradient("L").resize((W, 100)).point([min(255, v * 2) for v in range(256)])
    put(s, ImageChops.multiply(im, Image.merge("RGB", (fade,) * 3)), 0, 24, W, 100, mode=ADD)
    m_words(s, before, "regular", TEXT, 16, 42, c="#a9bfd2", a=.6)
    m_words(s, now, "barlow", 26, 16, 101, c="#ffffff", a=.85, blur=3.5)
    m_words(s, after, "regular", TEXT, 16, 155, c="#a9bfd2", a=.6)
    return s.done()


# ---------------------------------------------------------------- N  sunlit wall
N_SETS = {   # wall in the light, wall in the shade, direction and length of the shadows, brass
    "morning": ("#fbe9c8", "#a9a3a4", (1.0, .62), 15, ("#38291e", "#1c130c")),
    "evening": ("#ffc487", "#94799a", (-1.0, .42), 15, ("#3a2119", "#1c0e0a")),
    "grey": ("#c9ced0", "#a7afb4", (.5, .8), 6, ("#36363a", "#1d1d20")),
    "night": ("#ffd9a0", "#2a3152", (.0, 1.0), 13, ("#3a2716", "#1a0f07")),
}


def n_leaf(x, y, deg, n, w):
    return at(x, y, deg).map(curve(0, 0, (n * .25, -w, n * .7, -w * .8, n, 0), (n * .7, w * .7, n * .25, w, 0, 0)))


def n_branch(l, x, y, deg, size, seed, c, a):
    """The shadow of a branch in front of the window."""
    rnd = random.Random(seed)
    t = at(x, y, deg)
    p = QPainterPath(QPointF(0, 0))
    p.cubicTo(size * .3, size * .10, size * .6, -size * .06, size, size * .05)
    pen = QPen(colour(c, a), 2.4)
    l.p.strokePath(t.map(p), pen)
    for i in range(11):
        k = .12 + .86 * i / 10
        q = p.pointAtPercent(k)
        for sg in (-1, 1):
            if rnd.random() < .9:
                f = n_leaf(q.x(), q.y(), sg * rnd.uniform(28, 74), rnd.uniform(.17, .27) * size, rnd.uniform(.035, .055) * size)
                l.draw(t.map(f), c, a)
    f = n_leaf(size, size * .05, 6, size * .2, size * .045)
    l.draw(t.map(f), c, a)


def n_bird(l, x, y, k, c):
    """A small bird seen from the side, looking to the right."""
    b = curve(-9, -3, (-13, -8, -9, -16, 0, -18), (1, -24, 8, -27, 12.5, -22.5), (18.5, -20.5), (13, -18.4), (13.5, -9, 8, -1, -1, 0), (-5, .3, -8, -.8, -9, -3))
    tail = curve(-7, -10, (-27, 3), (-25, 6), (-5, -1))
    l.draw(moved(b.united(tail), x, y, k), c, .97)
    for dx in (0, 4):
        l.line(curve(x + dx * k, y - 1.5, (x + (dx + .6) * k, y + 3)), c, 1.3, .97)


def n_wall(when, window=None, bird=False, leaves=True, slant=.34):
    """Plaster, and on it the light of a window with the shadows of what stands outside."""
    lit, shade, _, _, _ = N_SETS[when]
    s = Screen(lit)
    s.fill(down((0, lerp(lit, "#ffffff", .22)), (1, lerp(lit, "#8a6a4a", .12)), x0=0, x1=W, y0=0, y1=H), 0, 0, W, H)
    if when == "night":                            # a lamp above, outside the picture
        s.fill(shade, 0, 0, W, H)
        g = QRadialGradient(160, -26, 205)
        for k, a in ((0, 1), (.35, .97), (.62, .80), (.82, .36), (1, 0)):
            g.setColorAt(k, colour(lerp("#fff0c8", "#f0a85c", k), a))
        t = QTransform(1.28, 0, 0, 1, 160 - 160 * 1.28, 0)
        b = QBrush(g)
        b.setTransform(t)
        s.fill(b, 0, 0, W, H)
    else:
        l = Layer()
        full = QPainterPath()
        full.addRect(QRectF(-20, -20, W + 40, H + 40))
        panes = QPainterPath()
        for x, y, w, h in (window or ((22, -30, 118, 104), (150, -30, 190, 104), (22, 84, 118, 120), (150, 84, 190, 120))):
            panes.addPath(QTransform(1, 0, -slant if when != "evening" else slant * .9, 1, 26 if when != "evening" else -34, 0).map(rounded(x, y, w, h, 0)))
        l.draw(full.subtracted(panes), shade, .93 if when != "grey" else .55)
        l.onto(s, 2.4 if when != "grey" else 14)
        if leaves and when != "grey":
            l = Layer()
            if when == "morning":
                n_branch(l, 334, -4, 158, 170, 9, shade, .80)
                if not bird:
                    n_branch(l, 246, 186, 194, 132, 4, shade, .85)
            else:
                n_branch(l, 336, 20, 170, 150, 4, shade, .80)
                n_branch(l, -20, 168, -16, 130, 9, shade, .7)
            l.onto(s, 1.7)
            if bird:                               # a message: its shadow is a little sharper, it sits close to the glass
                l = Layer()
                c = lerp(shade, "#3a3046", .35)
                l.line(curve(250, 180, (226, 160, 190, 158, 108, 163)), c, 2.6, .95)
                l.line(curve(206, 159.5, (200, 166, 196, 170, 186, 176)), c, 1.8, .95)
                for x, y, d, n in ((228, 165, -60, 20), (216, 161, 60, 17), (122, 162, 200, 18), (112, 163, 150, 15), (196, 170, 160, 16)):
                    l.draw(n_leaf(x, y, d, n, n * .2), c, .95)
                n_bird(l, 160, 161, 1.5, c)
                l.onto(s, .8)
    rough(s, .10, 14, (150, 82), 3)
    grain(s, .05, 15, (320, 172))
    return s


def n_brass(s, p, when, y0, y1, depth=4, long=1.0):
    """Metal figures that stand off the wall and throw a shadow."""
    lit, shade, (dx, dy), n, (c1, c2) = N_SETS[when]
    n *= long
    u = QPainterPath()
    u.setFillRule(Qt.FillRule.WindingFill)
    l = Layer()
    dark = lerp(shade, "#1c1420", .50 if when != "night" else .25)
    for i in range(int(n * 1.5)):                  # the shadow runs along the wall
        k = i / 1.5
        l.draw(p.translated(dx * k, dy * k), lerp(dark, dark, 0), 1)
    l.onto(s, 1.3, .66 if when != "grey" else .4)
    s.soft(p, "#140c08", .5, 1.2, dx * 2.4, dy * 2.4 + .6)
    for i in range(6, 0, -1):                      # thickness
        s.draw(p.translated(dx * i * depth / 9, dy * i * depth / 9 + .1 * i), lerp("#0f0906", c2, .5 + .08 * i))
    s.draw(p, down((0, lerp(c1, lit, .16)), (.5, c1), (1, c2), y0=y0, y1=y1))
    s.p.save()
    s.p.setClipPath(p)
    h = y1 - y0                                    # the wall and the sky mirrored in dull metal
    s.draw(p, down((0, colour("#ffe2b0", .22)), (.30, colour("#ffe2b0", .05)), (.46, colour("#ffe2b0", .20)), (.50, colour("#000000", .18)), (1, colour("#ffd9a0", .12)), y0=y0, y1=y0 + h, x0=0, x1=30))
    l = Layer(3)
    full = QPainterPath()
    full.addRect(QRectF(-20, -20, W + 40, H + 40))
    l.draw(full.subtracted(p.translated(1.1 if dx >= 0 else -1.1, 1.2)), lerp(lit, "#ffffff", .3), .95)
    l.onto(s, .4)
    s.p.restore()


def n_paint(s, p, when, c=None):
    """Small words: flat metal close to the wall, so that they stay sharp."""
    (dx, dy), n = N_SETS[when][2], N_SETS[when][3]
    s.soft(p, "#2a1a20", .55, .9, dx * n * .16, dy * n * .16 + .3)
    s.draw(p, c or lerp(N_SETS[when][4][1], "#000000", .1))


def n_home(time="10:09", battery=64, link="USB", when="morning", bird=False, note=None):
    s = n_wall(when, bird=bird)
    p = words(time, "bold", 72, 160, 100, "centre")
    n_brass(s, p, when, 28, 100)
    low = battery is not None and battery <= 15
    for t, x, al in ((note or link, 18, "left"), (pct(battery), W - 18, "right")):
        w = words(t, "bold", TEXT, x, 152, al)
        if when == "night":
            s.soft(w, "#0a0c1c", .7, 1.4, 0, 1.2)
            s.draw(w, "#ffb08a" if low and al == "right" else "#ffe3b4")
        else:
            n_paint(s, w, when, "#8c2414" if low and al == "right" else None)
    return s.done()


def n_light(value=65):
    """The patch of sun grows across the wall."""
    k = value / 100
    x = 12 + 296 * k
    s = n_wall("morning", ((-60, -30, 60 + x * .5 - 4, 112), (x * .5 + 4, -30, x * .5 - 4, 112), (-60, 92, 60 + x * .5 - 4, 120), (x * .5 + 4, 92, x * .5 - 4, 120)), leaves=False, slant=.12)
    p = words(str(value), "bold", 84, 160, 118, "centre")
    n_brass(s, p, "morning", 34, 118)
    return s.done()


def n_list(before="Notifications", now="Now playing", after="Timer"):
    """A strip of sun lies on the chosen name."""
    s = n_wall("morning", ((-60, 57, 500, 60),), leaves=False, slant=0)
    l = Layer()
    n_branch(l, 336, 70, 172, 92, 9, N_SETS["morning"][1], .75)
    l.onto(s, 1.5, clip=rounded(0, 58, W, 58, 0))
    for t, cap, b in ((before, TEXT, 42), (now, 26, 100), (after, TEXT, 154)):
        w = words(t, "bold", cap, 18, b)
        if b == 100:
            n_paint(s, w, "morning")
        else:
            s.soft(w, "#ffffff", .35, .5, .5, .8)
            s.draw(w, "#2e2420")
    return s.done()


# ---------------------------------------------------------------- for the sheets
NAMES = (("G", "Night dial"), ("H", "Light dial"), ("I", "Cockpit"), ("J", "Lighthouse"), ("K", "Paper cut"), ("L", "Window with a cat"), ("M", "Northern lights"), ("N", "Sunlit wall"))
MAIN = {"G": (g_home, g_light, g_list), "H": (h_home, h_light, h_list), "I": (i_home, i_light, i_list), "J": (j_home, j_light, j_list),
        "K": (k_home, k_light, k_list), "L": (l_home, l_light, l_list), "M": (m_home, m_light, m_list), "N": (n_home, n_light, n_list)}
SAY = {"G": "Gold hands on a night sky. The moon in its window is tonight's moon.", "H": "A bright dial, with day, battery and link beside it. The hands glow at night.",
       "I": "Number drums and a needle in a black instrument panel.", "J": "The coast at dusk, even by day. The lamp turns weak when the battery is low.",
       "K": "Sheets of cut paper with real shadows. At night a lamp shines from behind.", "L": "A black cat at the window. It turns round when a message comes.",
       "M": "Northern lights over a lake. Their strength is the battery, their colour the link.", "N": "Metal figures on a wall. Light and shadow move with the hour."}


class _More(dict):
    """Three more situations for each, drawn when asked for."""
    HOW = {
        "G": lambda: [("Late evening, battery low", g_home(22, 48, 9, "2.4G")), ("Bluetooth, layer 2, a young moon", g_home(16, 28, 88, "BT 1", 2, .22)), ("Brightness 20", g_light(20))],
        "H": lambda: [("Night", h_home(22, 48, night=True)), ("Battery low, Bluetooth, layer 2", h_home(16, 28, 51, 9, "BT 1", 2)), ("Brightness 20", h_light(20))],
        "I": lambda: [("The minute turns", i_home("1009", turn=.5)), ("Night, battery low", i_home("2248", 9, "2.4G", night=True)), ("Brightness full", i_light(100))],
        "J": lambda: [("Storm, battery low", j_home("16:28", 9, "2.4G", "storm")), ("A message: a boat comes in", j_home("19:32", 58, foot="1 new", boat=True)), ("Night, Bluetooth", j_home("22:48", 88, "BT 1", "night"))],
        "K": lambda: [("Night: a lamp behind the paper", k_home("22:48", 58, when="night")), ("Evening, battery low", k_home("19:32", 9, "2.4G", "evening")), ("A message has landed", k_home("11:26", 62, mail=True))],
        "L": lambda: [("Night", l_home("22:48", 58, when="night", cat="sleep")), ("A message: it looks at you", l_home("16:28", 60, when="evening", cat="look", note="1 new")), ("Rain, Bluetooth", l_home("14:36", 88, "BT 1", "rain"))],
        "M": lambda: [("Bluetooth", m_home("22:48", 88, "BT 1")), ("A message: a shooting star", m_home("23:15", 30, milky=True, shoot=True, note="1 new")), ("Battery low", m_home("19:32", 9, "2.4G"))],
        "N": lambda: [("Evening", n_home("17:42", 51, "2.4G", "evening")), ("Night, lamp on", n_home("22:48", 88, "BT 1", "night")), ("A message: a bird lands", n_home("11:26", 62, bird=True, note="1 new"))],
    }

    def __missing__(self, k):
        self[k] = self.HOW[k]()
        return self[k]


MORE = _More()

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else OUT
    os.makedirs(out, exist_ok=True)
    if len(sys.argv) > 2:
        k = sys.argv[2]
        sheet([[f() for f in MAIN[k]], [p for _, p in MORE[k]]], 2, os.path.join(out, "try-%s.png" % k))
        sys.exit()
    homes = [MAIN[k][0]() for k, _ in NAMES]
    sheet([homes[:4], homes[4:]], 1, os.path.join(out, "homes-2-1x.png"))
