"""The Mesa Dusk picture design (own artwork, drawn by the code here; see designs.py)."""
import math, random
from PIL import Image, ImageDraw, ImageFilter
from .designkit import CENTRE, HEIGHT, LEFT, RIGHT, SS, WIDTH, design, mix
from .designs import solid, blob, frost, band, grain, vignette, stars, line, wv, lift, hill, rimmed, SANS, CLOCKF


def _weed():
    """A tumbleweed 9x9: a tangled ball of twigs, turned a little further in each frame."""
    frames = []
    for n in range(4):
        g = [["."] * 9 for _ in range(9)]
        for y in range(9):
            for x in range(9):
                r = math.hypot(x - 4, y - 4)
                if 3.0 <= r <= 4.3:
                    g[y][x] = "t"
        a0 = n * math.pi / 8
        for j in range(3):
            a = a0 + j * math.pi / 3
            for s in range(-30, 31):
                t = s / 8
                x, y = round(4 + t * math.cos(a)), round(4 + t * math.sin(a))
                if 0 <= x < 9 and 0 <= y < 9 and math.hypot(x - 4, y - 4) < 3.6:
                    g[y][x] = "u" if g[y][x] == "." else g[y][x]
        for (x, y) in ((1, 2), (7, 6), (2, 7), (6, 1)):
            if n % 2 and g[y][x] == "t":
                g[y][x] = "u"
        frames.append("\n".join("".join(r) for r in g))
    return frames


WEED = _weed()
HAWK = ("a.........a\n.aa.....aa.\n..aaa.aaa..\n....aaa....\n...........",
        "...........\n.aaaa.aaaa.\n...aaaaa...\n....aaa....\n...........",
        "...........\n....aaa....\n..aaaaaaa..\n.aa..a..aa.\na....a....a",
        "...........\n.aaaa.aaaa.\n...aaaaa...\n....aaa....\n...........")
_T = ["..............................",
      "...........................s..",
      "..........................ss..",
      "....................dd...ddd..",
      "dddddddd dddddddd dddddddddddd",
      "dwdwdwdd dwdwdwdd dwdddwdddddd",
      "dddddddd dddddddd dddddddddddd",
      ".oo..oo. .oo..oo. .oo.oo.oo..."]
HAWK = tuple("\n".join("".join(c * 2 for c in r) + "\n" + "".join(c * 2 for c in r) for r in f.split("\n")) for f in HAWK)
TRAIN = "\n".join(r.replace(" ", ".") for r in _T)
assert len({len(r) for r in TRAIN.split("\n")}) == 1


@design("Mesa Dusk", text="#fff3e6", dim="#e8c4c8", back=("#2a1840", "#a8506a"), accent="#ffc890", caps="#ffc890")
def mesa_dusk(k):
    im = k.gradient([(0, "#1c1642"), (0.34, "#42285e"), (0.6, "#6c3466"), (0.76, "#b85a6a"), (0.88, "#f09a74")], 90)
    im = k.glow(im, 205, 124, 120, "#ffa070", 0.45)
    im = k.glow(im, 205, 124, 40, "#ffd8a0", 0.45)
    d = ImageDraw.Draw(im)
    stars(d, 4, 26, 0, 320, 0, 62, "#fff0e0")
    # the sun, big and soft, half sunk behind the far mesas
    cx, cy, r = 205, 124, 22
    sun = Image.new("L", im.size, 0)
    ImageDraw.Draw(sun).ellipse([(cx - r) * SS, (cy - r) * SS, (cx + r) * SS, (cy + r) * SS], fill=235)
    sun = sun.filter(ImageFilter.GaussianBlur(1.2 * SS))
    im = Image.composite(solid(im, "#ffdca4"), im, sun)
    # layered mesas, far to near, each a flat-topped silhouette
    def mesas(seed, base, hi, w, colour, haze=None):
        rnd = random.Random(seed)
        pts, x = [], -10.0
        while x < WIDTH + 10:
            ww = rnd.uniform(*w)
            top = base - rnd.uniform(hi * 0.3, hi)
            sl = rnd.uniform(4, 9)
            pts += [(x, base + 4), (x + 1, base - 1), (x + sl * 0.6, top + 3), (x + sl, top), (x + ww - sl, top), (x + ww - sl * 0.6, top + 3), (x + ww - 1, base - 1), (x + ww, base + 4)]
            x += ww + rnd.uniform(-2, 8)
        m = Image.new("L", im.size, 0)
        ImageDraw.Draw(m).polygon([(a * SS, b * SS) for a, b in pts] + [(WIDTH * SS, HEIGHT * SS), (0, HEIGHT * SS)], fill=255)
        return Image.composite(solid(im, colour), im, m.filter(ImageFilter.GaussianBlur(0.4 * SS)))
    im = mesas(2, 130, 22, (30, 60), "#b0587a")
    im = k.panel(im, 0, 112, 320, 24, 2, "#f0907a", alpha=0.18)
    im = mesas(5, 140, 24, (36, 70), "#7a3a74")
    im = k.panel(im, 0, 120, 320, 24, 2, "#c0607a", alpha=0.15)
    im = mesas(9, 152, 20, (40, 80), "#4a2a62")
    im = mesas(14, 164, 14, (50, 90), "#2a1a44")
    d = ImageDraw.Draw(im)
    rn = random.Random(3)
    for _ in range(14):      # saguaro silhouettes on the near ground
        x = rn.uniform(8, 312)
        h = rn.uniform(6, 10)
        d.rectangle([x * SS, (168 - h) * SS, (x + 1.2) * SS, 172 * SS], fill="#170f2c")
        d.rectangle([(x - 2.2) * SS, (168 - h * 0.6) * SS, (x - 1) * SS, (168 - h * 0.3) * SS], fill="#170f2c")
    im = k.panel(im, 0, 138, 320, 34, 0, "#150c28", alpha=0.5)
    im = vignette(im, 0.25)
    k.paint(im)
    k.motion("drift", "#f6c8a0", 10, 1, 8, box=(0, 70, 320, 90))           # dust motes in the low light
    k.motion("twinkle", "#fff0e0", 14, 1, box=(0, 0, 320, 56))              # the first stars
    k.sprite(HAWK, {"a": "#1a0f2e"}, "float", 2, 12, box=(80, 100, 240, 14))  # a hawk riding the thermals
    k.sprite([TRAIN], {"d": "#241638", "w": "#ffc878", "s": "#8a6a8a", "o": "#14102a"}, "right", 1, 5, box=(0, 123, 320, 8))
    k.sprite(WEED, {"t": "#8a5a40", "u": "#c28a58"}, "right", 1, 28, box=(0, 160, 320, 9))
    k.rows("seguisb.ttf,segoeui.ttf,arial.ttf", 17, 98, 156, 14, 306, conn="#ffd0a0", date="#fff0e4", value="#ffffff", battery="#fff3e6", label="#f0d0d0",
           caps=("#2a1840", "#ffc890"))
    k.clock(160, 28, 292, 60, "segoeuisl.ttf,segoeui.ttf,arial.ttf", CENTRE, "#ffffff", big=(28, 78))
