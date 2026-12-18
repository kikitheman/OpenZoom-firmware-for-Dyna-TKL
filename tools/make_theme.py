#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Makes a screen theme (.ozt) from a background picture and a series of rendered pictures, the way Black Hole is made.
Guide: docs/make-complex-themes.md. Needs Python 3.10+ and Pillow (pip install pillow).

    python tools/make_theme.py                                        (a demo: a turning planet)
    python tools/make_theme.py --name "My Planet" --background sky.png --frames renders --at 180,30 --width 128

The theme goes into "OpenZoom themes" in your home folder (the app lists it as "My: <name>"), with a preview GIF next to it."""
import argparse
import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pc-app"))

from PIL import Image                                               # noqa: E402

from openzoom_app import designkit as K, private_themes, screentheme as T      # noqa: E402
from openzoom_app.designs import CLOCKF, SANS                       # noqa: E402

W, H = K.WIDTH, K.HEIGHT
MOST, TILE = 64, 128                                                # frames, and pixels a moving picture may be wide or high


def load_frames(folder, width):
    """The PNG files of a folder by name: at most 64, spread evenly, as RGBA pictures `width` pixels wide."""
    files = sorted(f for f in os.listdir(folder) if f.lower().endswith(".png"))
    if not files:
        sys.exit("No PNG files in " + folder)
    if len(files) > MOST:
        files = [files[i * len(files) // MOST] for i in range(MOST)]
    out = []
    for f in files:
        with Image.open(os.path.join(folder, f)) as im:
            im = im.convert("RGBa")                                 # scaled with the edges in mind
            w = width or im.width
            out.append(im.resize((w, max(1, round(im.height * w / im.width))), Image.LANCZOS).convert("RGBA"))
    if len({im.size for im in out}) != 1:
        sys.exit("All pictures in the folder must have the same size.")
    return out


def tiles(frames, x, y, strip):
    """Cuts the series into upright strips (each gets 254 colours of its own) and trims what is see-through in every frame.
    -> [(box on the screen, frames)]"""
    w, h = frames[0].size
    if x < 0 or y < 0 or x + w > W or y + h > H:
        sys.exit("The moving part (%d x %d at %d,%d) does not fit on the %d x %d screen." % (w, h, x, y, W, H))
    out = []
    for left in range(0, w, strip):
        for top in range(0, h, TILE):
            cut = [im.crop((left, top, min(w, left + strip), min(h, top + TILE))) for im in frames]
            boxes = [b for b in (im.getchannel("A").getbbox() for im in cut) if b]
            if not boxes:
                continue
            a, b, c, d = (f(q) for f, q in zip((min, min, max, max), zip(*boxes)))
            out.append(((x + left + a, y + top + b, c - a, d - b), [im.crop((a, b, c, d)) for im in cut]))
    return out


# ---------------------------------------------------------------- the demo: everything is computed here, change it and look
def demo_sky():
    im = Image.new("RGB", (W, H))
    im.putdata([(int(6 + 16 * y / H), int(8 + 10 * y / H), int(20 + 30 * y / H)) for y in range(H) for x in range(W)])
    rnd = random.Random(4)
    for _ in range(90):
        v = rnd.randrange(60, 220)
        im.putpixel((rnd.randrange(W), rnd.randrange(H)), (v, v, min(255, v + 25)))
    return im


def bumps(lon, lat):
    """A surface that closes after one turn: the sum of a few waves around the planet."""
    v = 0.0
    for n, m, a, b in ((1, 2, 0.4, 1.0), (2, 3, 1.9, 0.8), (3, 5, 4.0, 0.6), (5, 4, 2.7, 0.45), (8, 9, 0.9, 0.3), (13, 11, 5.1, 0.2)):
        v += b * math.sin(n * lon + a + 1.3 * math.sin(m * lat + a))
    return v


def demo_frames(size=112, count=MOST):
    """A lit planet that turns once in `count` frames, so the last picture leads back to the first."""
    sun, r, out = (-0.62, -0.45, 0.64), size / 2 - 1, []
    spots = []
    for j in range(size):
        for i in range(size):
            x, y = (i + 0.5 - size / 2) / r, (j + 0.5 - size / 2) / r
            d = math.hypot(x, y)
            if d < 1 + 1 / r:
                k = min(1.0, 0.9999 / max(d, 1e-9))
                z = math.sqrt(max(0.0, 1 - (x * k) ** 2 - (y * k) ** 2))
                light = max(0.0, x * k * sun[0] + y * k * sun[1] + z * sun[2])
                rim = (1 - z) ** 3 * (0.25 + light)
                spots.append((i, j, math.atan2(x * k, z), math.asin(max(-1.0, min(1.0, y * k))), 0.05 + 1.05 * light, rim,
                              round(255 * min(1.0, max(0.0, (1 - d) * r + 0.5)))))
    for f in range(count):
        im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        px, turn = im.load(), 2 * math.pi * f / count
        for i, j, lon, lat, light, rim, alpha in spots:
            v = bumps(lon + turn, lat)
            if v > 0.35:
                c = (150 + 30 * v, 112 + 18 * v, 70)
            else:
                c = (24, 62 + 14 * v, 120 + 24 * v)
            if abs(lat) > 1.15 - 0.06 * v:
                c = (225, 232, 240)
            px[i, j] = tuple(max(0, min(255, int(q * light + e * rim))) for q, e in zip(c, (90, 150, 255))) + (alpha,)
        out.append(im)
    return out


# ---------------------------------------------------------------- the theme
def build(name, back, frames, at, pace=1, strip=40, clock=(12, 25, 146, 46), stars=10, accent="#ffb060"):
    """-> the bytes of the theme."""
    parts = tiles(frames, at[0], at[1], strip)

    @K.design(name, text="#f2eee8", dim="#a8a29a", back=("#05060c", "#181420"), accent=accent, caps=accent)
    def look(k):
        k.pic = T.picture(back.convert("RGB"))                      # 1. the still background: full colour
        if stars:
            k.motion("twinkle", "#ffffff", stars, 1, 8, box=(0, 0, W, H // 2), second="#ffd8b0")       # 2. dots
        for box, cut in parts:                                      # 3. the moving part: plays its frames in its place
            k.sprite(cut, {}, "spin", box=box, pace=pace)
        k.rows(SANS, 14, 84, 157, 12, 308, conn=accent, date="#f2eee8", value="#ffffff", battery="#f2eee8", label="#a8a29a",
               caps=("#100c08", accent), mid_at=K.LEFT)             # 4. the text, always on top
        k.clock(*clock, CLOCKF, K.LEFT, "#ffffff")

    theme, missing = K.build(dict(T.DEFAULT_OPTIONS, **T.PRESETS[name]))
    blob = theme.build()                                            # says so if the theme is over the screen's 2 MB
    T.parse(blob)
    return blob


def preview(blob, path, count):
    """A GIF of `count` steps of 50 ms, drawn the way the screen draws it."""
    shots = []
    for i in range(count):
        st = T.State(ms=i * T_STEP, sod=13 * 3600 + 7 * 60 + 9 + i * T_STEP // 1000)
        shots.append(T.to_image(T.render(blob, st, 0)).convert("RGB").resize((W * 2, H * 2), Image.NEAREST))
    shots[0].save(path, save_all=True, append_images=shots[1:], duration=T_STEP, loop=0)


T_STEP = 50


def numbers(n):
    def parse(text):
        v = tuple(int(q) for q in text.split(","))
        if len(v) != n:
            raise argparse.ArgumentTypeError("%d whole numbers with commas" % n)
        return v
    return parse


def main(argv=None):
    ap = argparse.ArgumentParser(description="Makes a screen theme from a background and a series of pictures (docs/make-complex-themes.md).")
    ap.add_argument("--name", default="Demo Planet")
    ap.add_argument("--background", help="a picture; it is cropped to 320 x 172")
    ap.add_argument("--frames", help="a folder of PNG pictures with a see-through background, in the order of their names")
    ap.add_argument("--at", type=numbers(2), default=(192, 30), help="x,y of the moving part's top left corner")
    ap.add_argument("--width", type=int, help="scale the pictures to this many screen pixels")
    ap.add_argument("--pace", type=int, default=1, help="steps of 50 ms each picture stays (1 = fastest)")
    ap.add_argument("--clock", type=numbers(4), default=(12, 25, 146, 46), help="x,y,width,height of the clock")
    ap.add_argument("--stars", type=int, default=10, help="twinkling dots, 0 to 32")
    ap.add_argument("--out", default=str(private_themes.folder()), help="folder for the theme")
    a = ap.parse_args(argv)
    if a.background:
        from PIL import ImageOps
        with Image.open(a.background) as im:
            back = ImageOps.fit(im.convert("RGB"), (W, H), Image.LANCZOS)
    else:
        back = demo_sky()
    frames = load_frames(a.frames, a.width) if a.frames else demo_frames(a.width or 112)
    try:
        blob = build(a.name, back, frames, a.at, a.pace, clock=a.clock, stars=a.stars)
    except T.ThemeError as e:
        sys.exit(str(e))
    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, a.name + ".ozt")
    with open(path, "wb") as f:
        f.write(blob)
    gif = os.path.join(a.out, a.name + " preview.gif")
    preview(blob, gif, min(128, len(frames) * a.pace))
    print("%s: %d KB of %d, %d pictures, %.1f s a loop" % (path, len(blob) // 1024, T.MAX_IMAGE // 1024, len(frames), len(frames) * a.pace * 0.05))
    print("preview: " + gif)
    return 0


if __name__ == "__main__":
    sys.exit(main())
