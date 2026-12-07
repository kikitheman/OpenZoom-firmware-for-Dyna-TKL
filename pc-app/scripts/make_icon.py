"""Draws the OpenZoom app icon (own artwork, GPL-3.0-or-later): a dark rounded tile with a teal screen bar and
a grid of keys. Writes openzoom_app/assets/openzoom.ico (16..256 px) and openzoom.png.  Run: python scripts/make_icon.py"""
import os
from PIL import Image, ImageDraw

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "openzoom_app", "assets")
BG, TEAL, KEY = (13, 15, 19, 255), (45, 212, 191, 255), (148, 163, 184, 255)


def draw(n):
    s = 8  # supersample, then shrink for smooth edges
    N = n * s
    im = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, N - 1, N - 1), radius=N * 0.22, fill=BG)
    m = N * 0.14
    # screen (the keyboard's display) and the volume knob
    d.rounded_rectangle((m, m, N * 0.66, N * 0.40), radius=N * 0.06, fill=TEAL)
    cx, cy, r = N * 0.80, (m + N * 0.40) / 2, N * 0.115
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=KEY)
    d.ellipse((cx - r * 0.45, cy - r * 0.45, cx + r * 0.45, cy + r * 0.45), fill=BG)
    # key rows (five columns) and a space bar
    gap = N * 0.04
    top, bottom = N * 0.48, N * 0.86
    kh = (bottom - top - 2 * gap) / 3
    w = N - 2 * m
    for r_ in range(3):
        y = top + r_ * (kh + gap)
        if r_ < 2:
            kw = (w - 4 * gap) / 5
            for c in range(5):
                x = m + c * (kw + gap)
                d.rounded_rectangle((x, y, x + kw, y + kh), radius=N * 0.03, fill=TEAL if (r_, c) == (0, 4) else KEY)
        else:
            d.rounded_rectangle((m + w * 0.12, y, N - m - w * 0.12, y + kh), radius=N * 0.03, fill=KEY)
    return im.resize((n, n), Image.LANCZOS)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    sizes = [16, 20, 24, 32, 40, 48, 64, 128, 256]
    big = draw(256)
    big.save(os.path.join(OUT, "openzoom.png"))
    big.save(os.path.join(OUT, "openzoom.ico"), sizes=[(x, x) for x in sizes],
             append_images=[draw(x) for x in sizes if x != 256])
    print("written", OUT)
