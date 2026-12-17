"""The Night Train picture design (own artwork, drawn by the code here; see designs.py)."""
import math, random
from PIL import Image, ImageDraw, ImageFilter
from .designkit import CENTRE, HEIGHT, LEFT, RIGHT, SS, WIDTH, design, mix
from .designs import solid, blob, frost, band, grain, vignette, stars, line, wv, lift, hill, rimmed, SANS, CLOCKF, SHOOTER


def _train():
    """A steam engine (right) pulling a lit carriage, 32 x 20, four frames: smoke puffs rise and drift back, the wheels turn."""
    W, H = 32, 20
    base = [["."] * W for _ in range(H)]

    def put(x, y, c):
        if 0 <= x < W and 0 <= y < H:
            base[y][x] = c

    def box(x0, y0, x1, y1, c):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                put(x, y, c)
    # carriage x 0..13
    box(0, 9, 13, 9, "r")                    # roof
    box(0, 10, 13, 16, "m")
    box(0, 10, 13, 10, "e")
    box(0, 16, 13, 16, "d")
    for x0 in (2, 6, 10):
        box(x0, 12, x0 + 2, 14, "y")
        put(x0 + 1, 13, "Y")
    box(14, 15, 15, 15, "d")                 # coupling
    # engine x 16..31
    box(16, 8, 22, 8, "r")                   # cab roof
    box(16, 9, 22, 16, "n")
    box(18, 11, 20, 13, "y")
    put(19, 12, "Y")
    box(23, 11, 30, 16, "n")                 # boiler
    box(23, 11, 30, 11, "f")
    box(23, 16, 31, 16, "d")
    box(24, 9, 25, 10, "n")                  # dome
    box(27, 8, 28, 10, "d")                  # chimney
    box(26, 7, 29, 7, "d")
    put(31, 13, "Y")                         # headlamp
    put(31, 14, "d")
    box(30, 15, 31, 16, "d")
    # wheels + rails
    frames = []
    spokes = [[(0, -1), (0, 1)], [(1, -1), (-1, 1)], [(1, 0), (-1, 0)], [(1, 1), (-1, -1)]]
    puffs = [
        [(28, 5, 1), (26, 2, 2)],
        [(27, 4, 1), (26, 2, 2), (24, 0, 1)],
        [(27, 3, 2), (25, 1, 2), (22, 0, 1)],
        [(28, 5, 1), (26, 3, 2), (23, 1, 2), (21, 0, 1)],
    ]
    for f in range(4):
        g = [r[:] for r in base]

        def p(x, y, c):
            if 0 <= x < W and 0 <= y < H:
                g[y][x] = c
        for cx, r in ((3, 2), (10, 2), (19, 2), (27, 2), (24, 1), (30, 1)):
            cy = 18
            r = 1 if r == 1 else 2
            for y in range(cy - r, cy + r + 1):
                for x in range(cx - r, cx + r + 1):
                    if (x - cx) ** 2 + (y - cy) ** 2 <= r * r + 1:
                        p(x, y, "w")
            if r == 2:
                dx, dy = spokes[f][0]
                p(cx + dx, cy + dy, "s")
                p(cx - dx, cy - dy, "s")
        for x in range(W):
            p(x, 19, "t")
        # smoke
        for (x, y, r) in puffs[f]:
            c = "g" if y > 1 else "h"
            for yy in range(y - r + 1, y + 1):
                for xx in range(x - r, x + r):
                    p(xx, yy, c)
        frames.append("\n".join("".join(r) for r in g))
    return frames


TRAIN = _train()
TRAIN_LEG = {"r": "#5a3a4c", "m": "#2c3a62", "e": "#4a5c90", "d": "#141a34", "y": "#ffd58a", "Y": "#fff2c8", "n": "#3a2a44", "f": "#58405c",
             "w": "#0e1226", "s": "#3a4268", "t": "#28325a", "g": "#6c7498", "h": "#aab0cc"}

OWL = ("o...b...b...o\noo..bbbbb..oo\nooo.bebeb.ooo\n.ooobbbbbooo.\n..oo.bbb.oo..\n...o.bbb.o...\n.....bdb.....\n......d......",
       "....b...b....\n....bbbbb....\noo..bebeb..oo\noooobbbbboooo\n.ooo.bbb.ooo.\n..o..bbb..o..\n.....bdb.....\n......d......",
       "....b...b....\n....bbbbb....\n....bebeb....\n..o.bbbbb.o..\n.oo.bbbbb.oo.\nooo..bbb..ooo\noo...bdb...oo\no.....d.....o")
OWL_LEG = {"o": "#6e6890", "b": "#aaa2c4", "e": "#ffe27a", "d": "#3e3a60"}


@design("Night Train", text="#f2f0ff", dim="#aab4dc", back=("#070b1e", "#1a2850"), accent="#ffd58a", caps="#ffd58a")
def night_train(k):
    im = k.gradient([(0, "#060a1c"), (0.4, "#101c44"), (0.62, "#26386a"), (0.78, "#4a5688")], 90)
    d = ImageDraw.Draw(im)
    stars(d, 5, 40, 4, 316, 30, 84, "#c8d4f4")
    stars(d, 11, 12, 4, 316, 30, 80, "#ffffff")
    # a big soft moon low on the left
    im = k.glow(im, 268, 104, 70, "#b8c4ec", 0.32)
    im = k.glow(im, 268, 104, 40, "#f0e8d0", 0.45)
    d = ImageDraw.Draw(im)
    d.ellipse([(268 - 21) * SS, (104 - 21) * SS, (268 + 21) * SS, (104 + 21) * SS], fill="#f6efd8")
    for cx, cy, r, c in ((261, 98, 5, "#e6dcc0"), (276, 110, 4, "#e8dec4"), (266, 114, 3, "#ecE2c8"), (277, 96, 2.5, "#e8dec4")):
        d.ellipse([(cx - r) * SS, (cy - r) * SS, (cx + r) * SS, (cy + r) * SS], fill=c)
    im = im.filter(ImageFilter.GaussianBlur(0.4 * SS))
    far = wv(113, (5, 40, 0.8), (3, 17, 2.1))
    im = rimmed(k, im, far, lambda x: 190, [(0, "#32447a"), (1, "#1c2858")], "#6a7ab8", 0.4)
    # a small town on the far hill
    d = ImageDraw.Draw(im)
    r = random.Random(12)
    x = 14.0
    while x < 190:
        w = r.uniform(6, 10)
        h = r.uniform(4, 8)
        by = far(x + w / 2) + 2
        col = r.choice(("#161f44", "#141c3e", "#18224a"))
        d.rectangle([x * SS, (by - h) * SS, (x + w) * SS, by * SS], fill=col)
        d.polygon([((x - 1) * SS, (by - h) * SS), ((x + w / 2) * SS, (by - h - r.uniform(3, 5)) * SS), ((x + w + 1) * SS, (by - h) * SS)], fill=col)
        for wx in (x + 2, x + w - 3):
            if r.random() < 0.7:
                d.rectangle([wx * SS, (by - h + 2) * SS, (wx + 1.2) * SS, (by - h + 3.8) * SS], fill=mix("#a07a40", "#ffd890", r.random()))
        x += w + r.uniform(1, 4)
    cx = 106                                  # a church spire
    by = far(cx) + 2
    d.rectangle([(cx - 2.5) * SS, (by - 12) * SS, (cx + 2.5) * SS, by * SS], fill="#161f44")
    d.polygon([((cx - 3) * SS, (by - 12) * SS), (cx * SS, (by - 22) * SS), ((cx + 3) * SS, (by - 12) * SS)], fill="#161f44")
    d.rectangle([(cx - 0.6) * SS, (by - 9) * SS, (cx + 0.6) * SS, (by - 6.5) * SS], fill="#ffd890")
    mid = wv(128, (4, 46, 2.2), (2, 19, 0.4))
    im = rimmed(k, im, mid, lambda x: 190, [(0, "#1a2652"), (1, "#0e1636")], "#4a5a98", 0.4)
    # mist in the valley
    im = band(k, im, lift(mid, -6), lift(mid, 8), [(0, "#6a78b0"), (1, "#6a78b0")], 90, 0.14, 5)
    # the line: embankment, rails, sleepers
    emb = wv(139.5, (0.6, 60, 1.0))
    im = band(k, im, emb, lambda x: 190, [(0, "#0c1230"), (1, "#080c22")], 90, 1.0, 0.4)
    im = line(im, 0, 139.8, 320, 139.8, "#5a68a0", 0.55, 0.8)
    d = ImageDraw.Draw(im)
    for x in range(0, 320, 4):
        d.rectangle([x * SS, 141 * SS, (x + 2) * SS, 142 * SS], fill="#161e44")
    im = band(k, im, lambda x: 145 + 2 * math.sin(x / 31), lambda x: 190, [(0, "#0a1030"), (1, "#050818")], 90, 1.0, 0.5)
    d = ImageDraw.Draw(im)
    # fence posts and trees along the foreground
    r = random.Random(7)
    for colour, base, tall in (("#04071a", 160, 16),):
        x = -4.0
        while x < 330:
            hh = r.uniform(tall * 0.5, tall)
            half = hh * 0.26
            for top, bot, hf in ((base - hh - 6, base - hh * 0.35 - 6, half * 0.5), (base - hh * 0.8 - 6, base - hh * 0.1 - 6, half * 0.8), (base - hh * 0.5 - 6, base - 6, half)):
                d.polygon([(x * SS, top * SS), ((x + hf) * SS, bot * SS), ((x - hf) * SS, bot * SS)], fill=colour)
            x += r.uniform(9, 17)
    d = ImageDraw.Draw(im)
    r = random.Random(3)
    for _ in range(14):                       # small lit cottage windows low down
        x = r.uniform(6, 314)
        d.rectangle([x * SS, 148.4 * SS, (x + 1.4) * SS, 149.8 * SS], fill=mix("#a07a40", "#ffd890", r.random()))
    im = frost(im, 0, 0, 320, 28, 0, "#050818", 0.3, 5, edge=0)
    im = vignette(im, 0.2)
    k.paint(im)
    k.motion("twinkle", "#ffffff", 14, 1, box=(0, 0, 320, 90), second="#c8d4f8")
    k.motion("drift", "#d4f27a", 9, 2, 6, box=(0, 118, 320, 50), second="#fff0a0")      # fireflies
    k.motion("twinkle", "#a8d870", 6, 1, box=(0, 150, 320, 20))                          # crickets in the grass
    k.sprite([SHOOTER], {"w": "#ffffff"}, "streak", 1, 20, box=(0, 0, 320, 80))
    k.sprite(OWL, OWL_LEG, "float", 1, 9, box=(0, 80, 320, 30))
    k.sprite(TRAIN, TRAIN_LEG, "right", 1, 14, box=(0, 120, 320, 20))
    k.rows(SANS, 15, 112, 157, 12, 308, conn="#ffd58a", date="#e8ecff", value="#ffffff", battery="#f2f0ff", label="#b4bce4", caps=("#070b1e", "#ffd58a"))
    k.clock(160, 34, 296, 62, CLOCKF, CENTRE, "#ffffff", big=(30, 80))
