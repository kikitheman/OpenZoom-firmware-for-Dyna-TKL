#!/usr/bin/env python3
"""Renders the spinning 3D hearts of the "Piri Piri" theme: a heart surface (Taubin's) ray-cast and lit, turned half a turn
in 32 steps (it looks the same from behind), in three sizes. Far hearts are dimmer and duller, for depth.

    python tools/render_hearts.py        (about a minute; writes pc-app/openzoom_app/assets/hearts.png)

The file holds one row of 32 frames for each size of SIZES, top to bottom."""
import math
import multiprocessing
import os

from PIL import Image

SIZES = ((38, 35), (26, 24), (16, 15))      # near, middle, far (design_piripiri.py reads the same)
FRAMES, K = 32, 5                           # K x K samples a pixel: also how soft the edge is
RAMPS = (                                   # dark rim -> body -> light, smooth between these
    ((0.0, (92, 6, 34)), (0.45, (206, 24, 74)), (0.78, (255, 84, 124)), (1.0, (255, 176, 196))),
    ((0.0, (86, 14, 40)), (0.45, (184, 42, 84)), (0.78, (232, 96, 130)), (1.0, (246, 170, 190))),
    ((0.0, (86, 32, 50)), (0.45, (146, 54, 82)), (0.78, (188, 92, 116)), (1.0, (214, 146, 162))),
)
SHINE = ((255, 244, 246), (252, 222, 228), (226, 178, 190))
LIGHT = (-0.45, 0.62, 0.64)                 # up, left, towards the eye


def field(x, y, z):
    """Negative inside. x right, y up, z towards the eye."""
    a = x * x + 2.25 * z * z + y * y - 1.0
    return a * a * a - x * x * y * y * y - 0.1125 * z * z * y * y * y


def normal(x, y, z, e=1e-4):
    n = [field(x + e, y, z) - field(x - e, y, z), field(x, y + e, z) - field(x, y - e, z), field(x, y, z + e) - field(x, y, z - e)]
    m = math.sqrt(sum(v * v for v in n)) or 1.0
    return [v / m for v in n]


def shade(u, v, turn):
    """The light (0 to 1) and the shine (0 to 1) of the ray through u, v of the view, or None where it misses."""
    c, s = math.cos(turn), math.sin(turn)
    at = lambda d: (u * c - d * s, v, u * s + d * c)          # view -> heart, which turns about the upright axis
    d, step = 1.5, 0.05
    while d > -1.5 and field(*at(d)) > 0:
        d -= step
    if d <= -1.5:
        return None
    lo, hi = d, d + step
    for _ in range(12):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if field(*at(mid)) > 0 else (mid, hi)
    nx, ny, nz = normal(*at(lo))
    n = (nx * c + nz * s, ny, -nx * s + nz * c)               # back into the view
    diff = max(0.0, sum(a * b for a, b in zip(n, LIGHT)))
    half = (LIGHT[0], LIGHT[1], LIGHT[2] + 1.0)
    m = math.sqrt(sum(a * a for a in half))
    spec = max(0.0, sum(a * b / m for a, b in zip(n, half))) ** 28
    rim = (1.0 - max(0.0, n[2])) ** 2
    bounce = max(0.0, -n[1]) * rim                            # a little light from below, at the edge
    sky = max(0.0, n[1]) * rim                                # and from the sky, along the upper edge
    return min(1.0, 0.14 + 0.22 * sky + 0.66 * diff + 0.10 * max(0.0, n[2]) + 0.30 * bounce), spec


def ramp(stops, t):
    for (p0, a), (p1, b) in zip(stops, stops[1:]):
        if t <= p1:
            f = (t - p0) / (p1 - p0)
            return tuple(x + (y - x) * f for x, y in zip(a, b))
    return stops[-1][1]


def frame(job):
    w, h, level, turn = job
    unit = 2.5 / w                                            # the view is 2.5 heart units wide
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    for py in range(h):
        for px in range(w):
            acc, hit = [0.0, 0.0, 0.0], 0
            for sy in range(K):
                for sx in range(K):
                    u = (px + (sx + 0.5) / K - w / 2) * unit
                    v = (h / 2 - py - (sy + 0.5) / K) * unit + 0.12
                    got = shade(u, v, turn)
                    if got:
                        hit += 1
                        gloss = min(1.0, 1.15 * got[1])
                        for i, (a, b) in enumerate(zip(ramp(RAMPS[level], got[0]), SHINE[level])):
                            acc[i] += a + (b - a) * gloss
            if hit:
                im.putpixel((px, py), tuple(round(c / hit) for c in acc) + (round(255 * hit / (K * K)),))
    return im


def main():
    wide = max(w for w, _ in SIZES)
    sheet = Image.new("RGBA", (wide * FRAMES, sum(h for _, h in SIZES)), (0, 0, 0, 0))
    with multiprocessing.Pool() as pool:
        y = 0
        for level, (w, h) in enumerate(SIZES):
            for i, im in enumerate(pool.map(frame, [(w, h, level, math.pi * i / FRAMES) for i in range(FRAMES)], 1)):
                sheet.paste(im, (i * w, y))
            y += h
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pc-app", "openzoom_app", "assets", "hearts.png")
    sheet.save(out, optimize=True)
    print(out)


if __name__ == "__main__":
    main()
