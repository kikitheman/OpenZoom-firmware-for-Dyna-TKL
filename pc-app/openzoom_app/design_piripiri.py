"""The Piri Piri picture design: one large portrait of the owner's cat on the right of the screen, and glossy 3D hearts that
turn as they float up at three depths.

The portrait (assets/piripiri.png, 172 x 172, 40 colours) is derived from the owner's own photo of their own cat: cropped,
softened, posterised and colour-reduced by tools-side code of this project (no third-party artwork). The hearts
(assets/hearts.png) are ray-cast by tools/render_hearts.py. Everything else is drawn by the code here; see designs.py."""
import os
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont
import math
from . import screentheme as T
from .designkit import LEFT, SS, WIDTH, HEIGHT, design
from .designs import grain, vignette, SANS, CLOCKF

ASSET = os.path.join(os.path.dirname(__file__), "assets", "piripiri.png")
HEARTS = os.path.join(os.path.dirname(__file__), "assets", "hearts.png")
HEART_SIZES, HEART_FRAMES = ((38, 35), (26, 24), (16, 15)), 32        # tools/render_hearts.py's sheet: near, middle, far
PX = 166                                    # where the portrait's left edge sits on the screen
# each floating heart: (depth, left edge of its lane on the screen, speed, first frame). Far first, so near ones pass in front.
FLOAT = ((2, 2, 5, 3), (2, 94, 6, 9), (2, 176, 4, 13), (2, 296, 6, 6), (1, 44, 9, 11), (1, 282, 8, 2), (0, 158, 13, 0))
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
    lit from above, a shadow under the lid line and a fine curved lash line. One frame: the open eye is the picture."""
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
                lid.putpixel((px, py), tuple(round(v / cov) for v in acc) + (round(255 * cov / (K * K)),))
    return [lid]


def _heart_frames(depth):
    """The turning heart of a depth as pictures."""
    sheet = Image.open(HEARTS).convert("RGBA")
    w, h = HEART_SIZES[depth]
    y = sum(s[1] for s in HEART_SIZES[:depth])
    return [sheet.crop((i * w, y, (i + 1) * w, y + h)) for i in range(HEART_FRAMES)]


def _lane(width):
    """The box width for a rising picture `width` wide whose sway (6 pixels either way) is never cut: the screen picks its place
    across the box from a fixed number of the copy (screentheme._sprite_at), so take a width where that lands away from both sides."""
    r = 2654435761
    a = (r ^ r >> 15) & 0xFFFF
    spare = next(n for n in range(12, 64) if 6 <= a % (n + 1) <= n - 6)
    return width + spare, a % (spare + 1)


def _backdrop_hearts(im):
    """Large, faint, out-of-focus hearts far behind everything."""
    layer = Image.new("L", im.size, 0)
    d = ImageDraw.Draw(layer)
    for cx, cy, r, a in ((34, 112, 17, 46), (112, 140, 27, 38), (150, 92, 10, 52), (78, 8, 13, 30), (176, 24, 15, 34)):
        pts = []
        for i in range(72):
            t = 2 * math.pi * i / 72
            x = 16 * math.sin(t) ** 3
            y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
            pts.append(((cx + x * r / 16) * SS, (cy - y * r / 16) * SS))
        d.polygon(pts, fill=a)
    layer = layer.filter(ImageFilter.GaussianBlur(SS * 2.2))
    return Image.composite(Image.new("RGB", im.size, "#ff6f94"), im, layer)


def _script_font():
    """A handwriting font of this PC, or None (the picture then has no name)."""
    for name in ("segoesc.ttf", "Inkfree.ttf"):
        path = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", name)
        if os.path.isfile(path):
            return path
    return None


def _name(im, path, text="Piri Piri"):
    """Her name in a handwriting font, with a soft shadow, under the clock."""
    if not path:
        return im
    font = ImageFont.truetype(path, 25 * SS)
    for colour, dx, blur, alpha in (("#12060c", 1, 1.6, 1.0), ("#ffc3d2", 0, 0.0, 1.0)):
        m = Image.new("L", im.size, 0)
        ImageDraw.Draw(m).text(((14 + dx) * SS, (127 + dx) * SS), text, font=font, fill=round(255 * alpha), anchor="lm")
        if blur:
            m = m.filter(ImageFilter.GaussianBlur(SS * blur))
        im = Image.composite(Image.new("RGB", im.size, colour), im, m)
    return im


def _portrait(im):
    """The photo portrait over the background, its left side and bottom edge fading into the dark."""
    p = Image.open(ASSET).convert("RGB")
    p = ImageEnhance.Color(ImageEnhance.Brightness(p).enhance(1.02)).enhance(1.18)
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
    return Image.composite(Image.new("RGB", im.size, "#1c0a14"), im, m)


@design("Piri Piri", text="#fff6f4", dim="#ffd9df", back=("#7a2e48", "#24101c"), accent="#ff9db6", caps="#ffd870")
def piripiri(k):
    im = k.gradient([(0, "#1d0a16"), (0.5, "#3a1428"), (1, "#5a2430")], 0)
    im = k.glow(im, 252, 74, 210, "#c8664a", 0.55)       # warm light behind her
    im = k.glow(im, 40, 176, 150, "#8a2048", 0.45)
    im = _backdrop_hearts(im)
    im = _portrait(im)
    im = _shade(im)
    im = vignette(im, 0.3)
    im = _name(im, _script_font())
    im = grain(im, 3, 1)
    k.paint(im)
    k.motion("twinkle", "#ffe9c0", 3, 1, 8, box=(96, 126, 70, 24), second="#ffb4c0")
    for depth, x, speed, first in FLOAT:
        w = HEART_SIZES[depth][0]
        box, col = _lane(w)
        left = max(0, min(320 - box, x - col))
        k.sprite(_heart_frames(depth), {}, "rise", 1, speed, box=(left, 0, box, 172), pace=1, first=2 * first)
    for cx, cy, hw in EYES:                  # both eyes blink together; a heart rises from each when it opens
        k.sprite(_blink_frames(_fur(im, cx, cy, hw), hw), {}, "blink", 1, 30, box=(cx - EW // 2, round(cy - EY), EW, EH))
    k.rows(SANS, 14, 94, 157, 12, 308, conn="#ffb6c8", date="#fff0f0", value="#ffffff", battery="#fff6f4", label="#ffd9df",
           caps=("#2a0814", "#ffd870"), mid_at=LEFT)
    k.clock(12, 22, 160, 60, CLOCKF, LEFT, "#ffffff")
