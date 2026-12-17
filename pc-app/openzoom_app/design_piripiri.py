"""The Piri Piri picture design: one large portrait of the owner's cat, face and shoulders on the right of the screen.

The portrait (assets/piripiri.png, 172 x 172, 40 colours) is derived from the owner's own photo of their own cat: cropped,
softened, posterised and colour-reduced by tools-side code of this project (no third-party artwork). Everything else (the warm
dark background, the fade of the portrait into it, the drifting hearts and sparkles) is drawn by the code here; see designs.py."""
import os
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
import math
from .designkit import CENTRE, LEFT, SS, WIDTH, HEIGHT, design
from .designs import grain, vignette, SANS, CLOCKF

ASSET = os.path.join(os.path.dirname(__file__), "assets", "piripiri.png")
PX = 166                                    # where the portrait's left edge sits on the screen
HEART = ("pp.pp\nppppp\n.ppp.\n..p..",)
EYES = ((206, 85, 11), (249, 101, 15))      # her two eyes on the screen: centre of the dark pupil and half the width of the closed lid (found in the portrait)
EW, EH, EY, LH = 32, 32, 21.5, 10.5         # a blink picture: width, height, the row of the eye's centre in it, half the lid's height


def _fur(im, cx, cy, hw, n=24):
    """The fur colour all round an eye (just outside the lid), as a list of n colours by angle."""
    out = []
    for i in range(n):
        a = 2 * math.pi * i / n
        x, y = cx + (hw + 1.6) * math.cos(a), cy + (LH + 1.6) * math.sin(a)
        x, y = min(WIDTH - 1, max(0, x)), min(HEIGHT - 1, max(0, y))
        out.append(im.getpixel((int(x * SS), int(y * SS)))[:3])
    return out


def _blink_frames(fur, hw):
    """Frame 0 is the closed eyelid: the fur round the eye carried smoothly over it (so its rim melts into the face), a soft bulge
    lit from above, a shadow under the lid line and a fine curved lash line. Frames 1 to 3 are a heart rising (the open eye is the picture)."""
    n, cx, cy, K = len(fur), EW / 2.0, EY, 4
    lid = Image.new("RGBA", (EW, EH), (0, 0, 0, 0))
    avg = tuple(sum(c[i] for c in fur) / n for i in range(3))
    for py in range(EH):
        for px in range(EW):
            acc, cov = [0.0, 0.0, 0.0], 0
            for sy in range(K):
                for sx in range(K):
                    x, y = px + (sx + 0.5) / K, py + (sy + 0.5) / K
                    nx, ny = (x - cx) / hw, (y - cy) / LH
                    r2 = nx * nx + ny * ny
                    if r2 > 1:
                        continue
                    r, a = math.sqrt(r2), math.atan2(ny, nx) % (2 * math.pi)
                    f = a / (2 * math.pi) * n
                    i0 = int(f) % n
                    t = f - int(f)
                    edge = tuple(fur[i0][c] * (1 - t) + fur[(i0 + 1) % n][c] * t for c in range(3))
                    base = tuple(edge[c] * r ** 2 + avg[c] * (1 - r ** 2) for c in range(3))      # smooth: the colour of the rim at the rim, the mean inside
                    k = 1 + 0.16 * (1 - r2) * (-ny * 0.8 + 0.2) - 0.20 * max(0.0, ny - 0.1) * (1 - r2) ** 0.5       # lit from above, a shade below
                    line = cy + 0.30 * LH * (1 - nx * nx) + 1.0                                   # the closed lid line, curved like a smile
                    d = abs(y - line)
                    dark = max(0.0, 1 - d / 0.95) * 0.85 * (1 - abs(nx) ** 5) + max(0.0, 1 - d / 2.6) * 0.14 * (y > line)
                    col = tuple(min(255, max(0, base[c] * k)) * (1 - dark) + (46, 28, 18)[c] * dark for c in range(3))
                    for c in range(3):
                        acc[c] += col[c]
                    cov += 1
            if cov:
                lid.putpixel((px, py), tuple(round(v / cov) for v in acc) + (255 if cov * 2 >= K * K else 0,))
    out = [lid]
    for rise in (10, 5, 0):                  # the heart climbs while the eye is open
        fr = Image.new("RGBA", (EW, EH), (0, 0, 0, 0))
        for dy, row in enumerate(("pp.pp", "ppppp", ".ppp.", "..p..")):
            for dx, c in enumerate(row):
                if c == "p":
                    for ey in (0, 1):
                        for ex in (0, 1):
                            fr.putpixel((EW // 2 - 5 + 2 * dx + ex, rise + 2 * dy + ey), (244, 144, 156, 255))
        out.append(fr)
    return out


SPARK = ("..y..\n.....\nyyWyy\n.....\n..y..", "..y..\n..y..\nyyWyy\n..y..\n..y..", "..y..\n.....\n.yWy.\n.....\n..y..")


def _portrait(im):
    """The photo portrait over the background, its left side and bottom edge fading into the dark."""
    p = Image.open(ASSET).convert("RGB")
    p = ImageEnhance.Brightness(p).enhance(0.94)
    p = p.resize((172 * SS, 172 * SS), Image.LANCZOS).filter(ImageFilter.GaussianBlur(SS * 0.35))
    m = Image.new("L", (WIDTH, HEIGHT), 0)
    d = ImageDraw.Draw(m)
    w = 172
    for x in range(w):                       # soft left edge: 0 at the border, full after 48 pixels
        t = min(1.0, x / 48.0)
        d.line([(PX + x, 0), (PX + x, HEIGHT)], fill=round(255 * t * t * (3 - 2 * t)))
    m = m.resize(im.size, Image.BICUBIC)
    full = Image.new("RGB", im.size)
    full.paste(p, (PX * SS, 0))
    return Image.composite(full, im, m)


def _shade(im):
    """Soft dark bands at the top and bottom, for the rows of small text over the portrait."""
    m = Image.new("L", (1, HEIGHT))
    for y in range(HEIGHT):
        a = max(0.88 * max(0.0, 1 - y / 46.0) ** 1.0, 0.6 * max(0.0, (y - 128) / 44.0) ** 1.1)
        m.putpixel((0, y), round(255 * a))
    m = m.resize(im.size, Image.BICUBIC)
    return Image.composite(Image.new("RGB", im.size, "#1a110e"), im, m)


@design("Piri Piri", text="#fff6ea", dim="#ffe6cc", back=("#8a4a1e", "#2a1c18"), accent="#ffb4c0", caps="#ffd870")
def piripiri(k):
    im = k.gradient([(0, "#1e1512"), (0.55, "#2c1d17"), (1, "#3a2418")], 0)
    im = k.glow(im, 245, 80, 220, "#8a5030", 0.35)
    im = _portrait(im)
    # warm shade on the left for the clock and rows, and a little dark along the bottom
    im = k.panel(im, 0, 0, 150, 172, 0, "#1a110e", alpha=0.25)
    im = _shade(im)
    im = vignette(im, 0.3)
    im = grain(im, 3, 1)
    k.paint(im)
    k.motion("twinkle", "#ffe9c0", 8, 1, 8, box=(4, 100, 150, 46), second="#ffb4c0")
    k.sprite(HEART, {"p": "#f4909c"}, "rise", 2, 6, box=(138, 60, 20, 80))
    k.sprite(SPARK, {"y": "#ffe27a", "W": "#fffbe8"}, "bob", 2, 10, box=(132, 30, 50, 100))
    for cx, cy, hw in EYES:                  # both eyes blink together; a heart rises from each when it opens
        k.sprite(_blink_frames(_fur(im, cx, cy, hw), hw), {}, "blink", 1, 30, box=(cx - EW // 2, round(cy - EY), EW, EH))
    k.rows(SANS, 14, 110, 157, 12, 308, conn="#ffd0a8", date="#fff0e0", value="#ffffff", battery="#fff6ea", label="#ffe6cc",
           caps=("#2a1408", "#ffd870"))
    k.clock(12, 22, 160, 60, CLOCKF, LEFT, "#ffffff")
