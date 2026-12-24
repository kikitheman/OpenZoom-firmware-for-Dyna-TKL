"""Turns the portrait of Piri Piri, the owner's cat (pc-app/openzoom_app/assets/piripiri.png), into one-colour art for the white print.
White fur is printed solid, orange fur as stripes, dark eyes and nose stay bare. Usage: make_piri.py [PREVIEW.png]"""
import os, sys
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "..", "..", "pc-app", "openzoom_app", "assets", "piripiri.png")
# outline of the cat in the portrait's own pixels
CAT = [(42, 5), (47, 8), (52, 16), (57, 25), (63, 32), (70, 35), (80, 41), (92, 46), (107, 53), (117, 49), (128, 44.5), (139, 43), (144, 46), (145.5, 52), (144, 60),
       (139, 71), (134, 82), (127.5, 87), (127, 95), (124, 102), (117, 113), (109, 124), (99, 133), (94, 141), (89, 150), (76, 156), (60, 158), (42, 156), (24, 149), (11, 136),
       (4, 118), (2, 98), (4, 82), (12, 76.5), (21, 74), (22, 66), (28, 58), (31.5, 51), (32, 41), (36, 32), (36.5, 20), (38.5, 9)]
EYES = [((30, 75, 49, 96), (34.5, 75.5, 39, 79.5)), ((70.5, 91.5, 97, 112), (92, 98, 96, 102.5))]  # eye, and the light spot in it

NOSE = [(43, 120.5), (47, 119.5), (52, 120), (56.5, 121.5), (54, 125.5), (49.5, 129), (45.5, 126)]
LINES = [[(49, 128), (47.5, 131), (45, 133.5), (41, 133)], [(48, 131), (51, 135), (56, 137), (63, 135.5)],                       # mouth
         [(22, 76), (22.5, 88), (26, 103), (31, 118), (37, 131), (46, 140), (58, 143.5), (72, 142), (86, 138), (97, 133)]]    # cheek and chin


def curve(p):
    """A smooth line through the points."""
    p = [p[0], *p, p[-1]]
    return [tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3) for a, b, c, d in zip(*p[i:i + 4]))
            for i in range(len(p) - 3) for t in (j / 12 for j in range(13))]


def art(mm_wide, dot=0.05):
    """The art as a one-colour picture, `dot` mm per pixel."""
    k = mm_wide / 143.5 / dot  # pixels per portrait pixel
    px = 1 / k / dot           # portrait pixels per mm
    w, h = round(146 * k), round(161 * k)
    im = Image.open(SRC).convert("RGB")
    im = im.resize((round(172 * k), round(172 * k)), Image.LANCZOS).filter(ImageFilter.GaussianBlur(1.3 * k)).crop((0, 0, w, h))
    def shape(pts, grow=0):
        m = Image.new("L", (w, h), 0)
        ImageDraw.Draw(m).polygon([(x * k, y * k) for x, y in curve([*pts, pts[0]])], fill=255)
        return m.filter(ImageFilter.MinFilter(2 * round(grow / dot) + 1)) if grow else m
    whole, inner = shape(CAT), shape(CAT, 0.2)
    out = Image.new("L", (w, h), 0)
    a, b, c, s = out.load(), whole.load(), inner.load(), im.load()
    pitch = 0.42 / dot
    for y in range(h):
        for x in range(w):
            if not b[x, y]:
                continue
            r, g, bl = s[x, y]
            u, v = x / k, y / k
            light = (r * .3 + g * .59 + bl * .11) * (1 + 0.75 * min(1, max(0, (u - 45) / 55)) + 0.5 * min(1, max(0, (v - 118) / 30)))
            warm = (r - bl) / max(r, 1)
            if not c[x, y]:
                ink = 1
            elif warm > 0.36 or light < 62:
                ink = ((x + y) / 1.414 % pitch) / pitch < (0.6 if light > 112 else 0.4)
            else:
                ink = 1
            a[x, y] = 255 if ink else 0
    d = ImageDraw.Draw(out)
    line = max(3, round(0.2 / dot))
    d.rectangle([40 * k, 116 * k, 68 * k, 139 * k], fill=255)  # nose and mouth are drawn by hand
    d.polygon([(x * k, y * k) for x, y in NOSE], fill=0)
    for pts in LINES:
        d.line([(x * k, y * k) for x, y in curve(pts)], fill=0, width=line, joint="curve")
    for eye, spot in EYES:
        g = 0.22 / dot
        d.ellipse([eye[0] * k - g, eye[1] * k - g, eye[2] * k + g, eye[3] * k + g], fill=255)
        d.ellipse([q * k for q in eye], fill=0)
        d.ellipse([q * k for q in spot], fill=255)
    # drops ink and gaps the factory cannot print (about 0.15 mm)
    n = 2 * round(0.05 / dot) + 1
    return out.filter(ImageFilter.MinFilter(n)).filter(ImageFilter.MaxFilter(n)).filter(ImageFilter.MaxFilter(n)).filter(ImageFilter.MinFilter(n)).convert("1", dither=0)


if __name__ == "__main__":
    big, small = art(24), art(11.4)
    big.save(os.path.join(HERE, "piri_big.pbm"))
    small.save(os.path.join(HERE, "piri_small.pbm"))
    print(big.size, small.size)
    if len(sys.argv) > 1:
        p = Image.new("RGB", (1500, 900), (20, 60, 40))
        p.paste((255, 255, 255), (20, 20), big.convert("L").resize((big.width * 3 // 2, big.height * 3 // 2)))
        p.paste((255, 255, 255), (800, 20), small.convert("L").resize((small.width * 3, small.height * 3)))
        p.save(sys.argv[1])
