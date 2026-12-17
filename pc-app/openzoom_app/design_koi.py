"""The Koi Pond picture design (own artwork, drawn by the code here; see designs.py)."""
import math, random
from PIL import Image, ImageDraw, ImageFilter
from .designkit import CENTRE, HEIGHT, LEFT, RIGHT, SS, WIDTH, design, mix
from .designs import solid, blob, frost, band, grain, vignette, stars, line, wv, lift, hill, rimmed, SANS, CLOCKF


def _koi(L=30, H=14, phases=(0, 1.6, 3.1, 4.7), pattern="o"):
    """A koi seen from above, facing right; the tail swishes over the frames. o orange, w white, d dark, f fin (light), e eye."""
    frames = []
    for ph in phases:
        g = [["."] * L for _ in range(H)]
        yc = lambda x: (H - 1) / 2 + 1.3 * ((1 - x / (L - 1)) ** 2) * math.sin(ph) * 2.2
        for x in range(L):
            t = x / (L - 1)
            if t < 0.38:   # tail fork
                hw = 0.9 + (0.38 - t) * 7 if t > 0.12 else 0.5 + (0.38 - t) * 2
                fin = True
            else:
                hw = 3.4 * math.sin(min(1, (1 - t) / 0.62) * math.pi * 0.5) ** 0.7 if t < 0.95 else 1.2
                hw = max(hw, 1.0)
                fin = False
            if t < 0.16:   # forked tail: split in two lobes
                for sgn in (-1, 1):
                    yy = round(yc(x) + sgn * (0.16 - t) * -12 * 0 + sgn * (1.9 - t * 8))
                    if 0 <= yy < H:
                        g[yy][x] = "f"
                continue
            for y in range(H):
                if abs(y + 0.0 - yc(x)) <= hw:
                    g[y][x] = "f" if fin else "b"
        # colour pattern along the body
        for y in range(H):
            for x in range(L):
                if g[y][x] == "b":
                    t = x / (L - 1)
                    c = "o"
                    if pattern == "o":
                        c = "w" if (0.42 < t < 0.55) else "o"
                        if 0.62 < t < 0.76 and abs(y - yc(x)) < 1.4: c = "d"
                    elif pattern == "w":
                        c = "w"
                        if 0.5 < t < 0.7: c = "o"
                        if 0.78 < t < 0.9: c = "o"
                    else:
                        c = "d"
                        if 0.55 < t < 0.8: c = "w"
                        if 0.4 < t < 0.5 and abs(y - yc(x)) < 1.3: c = "o"
                    g[y][x] = c
        # pectoral fins
        for x in (13, 14):
            yy = int(round(yc(x) - 3.6)); y2 = int(round(yc(x) + 3.6))
            for y in (yy, y2):
                if 0 <= y < H and g[y][x] == ".": g[y][x] = "f"
        ey = int(round(yc(L - 3)))
        for y in (ey - 1, ey + 1):
            if 0 <= y < H and g[y][L - 3] != ".": g[y][L - 3] = "e"
        frames.append("\n".join("".join(r) for r in g))
    return tuple(frames)


KOI_A = _koi(pattern="o")
KOI_B = _koi(pattern="w")
KOI_C = _koi(pattern="d")
KOI_A_L = tuple("\n".join(r[::-1] for r in f.split("\n")) for f in KOI_A)
KOI_B_L = tuple("\n".join(r[::-1] for r in f.split("\n")) for f in KOI_B)
KOI_C_L = tuple("\n".join(r[::-1] for r in f.split("\n")) for f in KOI_C)

DRAGON = ("........e..\n"
          "ww.....e.ww\n"
          "www.bbbbwww\n"
          ".ww.b.....w\n"
          "...bb......\n"
          "....b......\n"
          "....b......\n"
          ".....b.....",
          "...........\n"
          "...w...w...\n"
          "..ww.e.ww..\n"
          "..wwbbbww..\n"
          "...wb.bw...\n"
          "....b......\n"
          "....b......\n"
          ".....b.....")
DRAGON = ("....e.....\n.ww.bb.ww.\nwwwwbbwwww\n.ww.bb.ww.\n....b.....\n....b.....\n....b.....\n.....b....",
          "....e.....\n..w.bb.w..\n.wwwbbwww.\n..w.bb.w..\n....b.....\n....b.....\n....b.....\n.....b....")
LOTUSP = ("..p..\n.ppp.\npqppp\n.ppp.\n..p..", ".pp..\nppqp.\n.pppp\n..pp.\n.....", "..pp.\n.ppp.\nppqpp\n.ppp.\n..p..", ".....\n.ppp.\npqppp\n.ppp.\n.....")


def pad(d, cx, cy, rx, ry, col, rim, notch, seed=0):
    d.ellipse([(cx - rx) * SS, (cy - ry) * SS, (cx + rx) * SS, (cy + ry) * SS], fill=rim)
    d.ellipse([(cx - rx + 0.6) * SS, (cy - ry + 0.5) * SS, (cx + rx - 0.6) * SS, (cy + ry - 0.5) * SS], fill=col)
    a = notch
    d.polygon([(cx * SS, cy * SS), ((cx + math.cos(a - 0.17) * rx * 1.4) * SS, (cy + math.sin(a - 0.17) * ry * 1.4) * SS),
               ((cx + math.cos(a + 0.17) * rx * 1.4) * SS, (cy + math.sin(a + 0.17) * ry * 1.4) * SS)], fill="#0a1f1c")
    d.line([(cx * SS, cy * SS), ((cx - math.cos(a) * rx * 0.8) * SS, (cy - math.sin(a) * ry * 0.8) * SS)], fill=mix(col, rim, 0.5), width=1)


def lotus(im, cx, cy, s):
    d = ImageDraw.Draw(im)
    for ang0, col in ((0, "#cfa6b8"), (1, "#e4bccb")):
        for i in range(8 if ang0 == 0 else 6):
            a = i * (math.tau / (8 if ang0 == 0 else 6)) + ang0 * 0.4
            rr = s if ang0 == 0 else s * 0.68
            px, py = cx + math.cos(a) * rr * 0.55, cy + math.sin(a) * rr * 0.4
            pts = [(cx, cy), (cx + math.cos(a - 0.45) * rr, cy + math.sin(a - 0.45) * rr * 0.72),
                   (cx + math.cos(a) * rr * 1.15, cy + math.sin(a) * rr * 0.82), (cx + math.cos(a + 0.45) * rr, cy + math.sin(a + 0.45) * rr * 0.72)]
            d.polygon([(x * SS, y * SS) for x, y in pts], fill=col if ang0 == 0 else mix(col, "#fff4f0", 0.5))
    d.ellipse([(cx - s * 0.2) * SS, (cy - s * 0.15) * SS, (cx + s * 0.2) * SS, (cy + s * 0.15) * SS], fill="#f0d078")


@design("Koi Pond", text="#f2f8ee", dim="#a8c8b0", back=("#071c1a", "#1a4a40"), accent="#f4a050", caps="#f4a050")
def koi(k):
    im = k.gradient([(0, "#06191a"), (0.5, "#0d2c28"), (1, "#123a32")], 70)
    im = k.glow(im, 70, 40, 120, "#2c6a58", 0.4)
    im = k.glow(im, 270, 130, 90, "#1f5a4c", 0.4)
    # caustic light bands under the surface
    rnd = random.Random(5)
    for i in range(7):
        im = blob(im, rnd.uniform(0, 320), rnd.uniform(10, 165), rnd.uniform(30, 60), rnd.uniform(5, 10), "#3a8a70", 0.16, 8)
    d = ImageDraw.Draw(im)
    # lily pads
    pads = [(110, 76, 12, 9, 0.6), (300, 78, 11, 8, 3.8), (292, 138, 14, 10, 2.2), (18, 118, 12, 9, 5.4), (236, 62, 8, 6, 1.1),
            (150, 142, 9, 6.5, 4.4), (60, 64, 7, 5, 2.9), (206, 128, 10, 7, 0.2), (250, 16, 7, 5, 5.0), (170, 112, 6, 4.5, 1.9)]
    for cx, cy, rx, ry, a in pads:
        pad(d, cx, cy, rx, ry, mix("#2f6a3e", "#3f8a4e", (cx % 7) / 7), "#4c9a58", a)
    lotus(im, 296, 134, 7); lotus(im, 110, 74, 6.5); lotus(im, 150, 140, 5)
    d = ImageDraw.Draw(im)
    # ripples
    rip = Image.new("L", im.size, 0); rd = ImageDraw.Draw(rip)
    for cx, cy, r in ((200, 120, 22), (200, 120, 14), (110, 52, 17), (110, 52, 10), (260, 36, 13), (50, 90, 12)):
        rd.ellipse([(cx - r) * SS, (cy - r * 0.45) * SS, (cx + r) * SS, (cy + r * 0.45) * SS], outline=70, width=SS)
    rip = rip.filter(ImageFilter.GaussianBlur(SS * 0.5))
    im = Image.composite(solid(im, "#9ed8c0"), im, rip)
    im = k.panel(im, 0, 148, 320, 24, 0, "#04120f", alpha=0.35)
    im = vignette(im, 0.35)
    k.paint(im)
    k.motion("drift", "#c8f0d8", 8, 1, 4, box=(0, 0, 320, 172))
    k.motion("rise", "#ffe8b0", 6, 1, 6, box=(0, 30, 320, 130), second="#bfeede")
    k.sprite(LOTUSP, {"p": "#f0b8c8", "q": "#fff0f0"}, "float", 3, 5, box=(0, 30, 320, 110))
    k.sprite(KOI_A, {"o": "#f08a3a", "w": "#fff2e4", "d": "#2a2230", "f": "#f8b878", "b": "#f08a3a", "e": "#1a1018"}, "right", 1, 7, box=(0, 66, 320, 14))
    k.sprite(KOI_B_L, {"o": "#e8603a", "w": "#fbf6ee", "d": "#2a2230", "f": "#e8e0d8", "b": "#fbf6ee", "e": "#1a1018"}, "left", 1, 5, box=(0, 116, 320, 14))
    k.sprite(KOI_C, {"o": "#f08a3a", "w": "#f4ece0", "d": "#2e2a3a", "f": "#5a566a", "b": "#2e2a3a", "e": "#e8e0d0"}, "right", 1, 4, box=(0, 36, 320, 14))
    k.sprite(DRAGON, {"w": "#a8e8f0", "b": "#3aa8b8", "e": "#f08a8a"}, "bob", 1, 12, box=(210, 78, 40, 30))
    k.rows("seguisb.ttf,segoeui.ttf,arial.ttf", 17, 94, 157, 12, 308, conn="#f4c890", date="#e8f4e8", value="#ffffff", battery="#f2f8ee", label="#a8c8b0",
           caps=("#04120f", "#f4a050"), mid_at=RIGHT)
    k.clock(160, 28, 292, 56, "segoeuisl.ttf,segoeui.ttf,arial.ttf", CENTRE, "#ffffff")
