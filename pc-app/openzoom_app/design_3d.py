"""Event Horizon: a ray-traced black hole (tools/render_event_horizon.py) that tears a planet apart. The disk and the
falling pieces move by colour cycling."""

import functools
import math
import os
import struct

from PIL import Image

from . import screentheme as T
from .designkit import CENTRE, HEIGHT, RIGHT, SS, WIDTH, design
from .designs import CLOCKF, SANS

ASSET = os.path.join(os.path.dirname(__file__), "assets", "eventhorizon.png")
BAYER = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))


def _clamp(c):
    return tuple(max(0, min(255, int(round(v)))) for v in c)


def _add(a, b, t):
    return _clamp([x + y * t for x, y in zip(a, b)])


def _level(v, groups, x, y):
    """v (0 to 1) -> one of the light levels, dithered so that there are no bands."""
    return max(0, min(groups - 1, int(v * (groups - 1) + (BAYER[y & 3][x & 3] + 0.5) / 16)))


def _cycled(still, cells, colour, n, groups, keep=()):
    """A backdrop picture with colour cycling: still = the screen-sized picture, cells = {(x, y): (level, place)} the pixels
    that move, colour(level, place) their ramps of n places. -> (picture bytes, first palette index, the box that moves)."""
    first = 256 - n * groups
    still = still.convert("RGB")
    cut = still.quantize(first - len(keep), Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    pal = (cut.getpalette() + [0] * 768)[:3 * (first - len(keep))] + [v for c in keep for v in c]     # keep: small bright things
    holder = Image.new("P", (1, 1))
    holder.putpalette(pal + pal[:3] * (256 - first))
    q = still.quantize(palette=holder, dither=Image.Dither.FLOYDSTEINBERG)
    px = bytearray(q.tobytes())
    for (x, y), (g, p) in cells.items():
        px[y * WIDTH + x] = first + g * n + p % n
    cols = [tuple(pal[i:i + 3]) for i in range(0, 3 * first, 3)] + [colour(g, p) for g in range(groups) for p in range(n)]
    head = b"".join(struct.pack(">H", T.rgb565(*c)) for c in cols)
    xs, ys = [x for x, _ in cells], [y for _, y in cells]
    return head + bytes(px), first, (min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1)


def _cycle(k, pic, first, box, n, groups):
    k.pic = pic
    if k.o.get("motion", True):
        x, y, w, h = box
        k.widgets.append(T.Widget(T.T_CYCLE, x, y, 0, 1, w=w, h=h, fg=first, bg=n, alt=groups, aperiod=32))


def _screen(im):
    return im.resize((WIDTH, HEIGHT), Image.LANCZOS)


# ---------------------------------------------------------------- black hole and the planet it pulls apart
N = 32                                  # places of a colour ramp
PX, PY, PR = 279.0, 108.0, 31.0         # the planet
HOLE = (158.0, 98.0)
# the stream of pieces: from the planet's torn side, over the disk, into the hole (a cubic curve)
PATH = ((262.0, 106.0), (232.0, 84.0), (212.0, 138.0), (182.0, 108.0))


def _noise(x, y, seed=0):
    def h(i, j):
        v = math.sin(i * 127.1 + j * 311.7 + seed * 74.7) * 43758.5453
        return v - math.floor(v)
    i, j = math.floor(x), math.floor(y)
    fx, fy = x - i, y - j
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a = h(i, j) + (h(i + 1, j) - h(i, j)) * fx
    b = h(i, j + 1) + (h(i + 1, j + 1) - h(i, j + 1)) * fx
    return a + (b - a) * fy


def _planet(still):
    """Paints the planet over the still picture: stretched toward the hole, bitten open, hot inside. -> the crack pixels
    {(x, y): distance from the torn side}."""
    dx, dy = HOLE[0] - PX, HOLE[1] - PY
    d = math.hypot(dx, dy)
    ux, uy = dx / d, dy / d
    out, cracks, s = still.load(), {}, 4
    for y in range(int(PY - PR - 6), int(PY + PR + 7)):
        for x in range(int(PX - PR - 16), min(WIDTH, int(PX + PR + 3))):
            acc, cover, hot = [0.0, 0.0, 0.0], 0, 0
            for k in range(s * s):
                sx, sy = x + (k % s + .5) / s - PX, y + (k // s + .5) / s - PY
                a, b = sx * ux + sy * uy, -sx * uy + sy * ux          # along / across the pull
                if a > 0:                                             # drawn out to a point
                    a /= 1 + 0.45 * max(0.0, 1 - abs(b) / PR)
                r = math.hypot(a, b) / PR
                torn = a / PR - 0.42 - 0.55 * (_noise(b / 4.0, a / 9.0, 3) - 0.5) - 0.16 * _noise(b / 1.7, a / 3.0, 5)
                if r > 1 or torn > 0:
                    continue
                cover += 1
                nz = math.sqrt(max(0.0, 1 - r * r))
                light = max(0.0, (a / PR) * 0.75 + (-b / PR) * 0.25 + nz * 0.45)   # lit by the disk
                land = _noise(sx / 7.0 + 9, sy / 6.0, 1) * 0.7 + _noise(sx / 3.0, sy / 3.0, 2) * 0.3
                base = (52, 96, 128) if land < 0.5 else (128, 96, 74)
                c = [v * (0.45 + light * (1.05 + land * 0.6)) for v in base]
                c = [c[0] + 70 * light ** 3, c[1] + 34 * light ** 3, c[2]]
                crack = abs(_noise(sx / 5.0, sy / 5.0, 7) - 0.5)
                if torn > -0.22 or (crack < 0.035 and a > -PR * 0.45):
                    glow = 1.0 if torn > -0.1 else 0.7
                    c = [255 * glow, (150 if torn > -0.1 else 96) * glow, 40 * glow]
                    hot += 1
                acc = [p + q for p, q in zip(acc, c)]
            if cover:
                t = cover / (s * s)
                out[x, y] = tuple(int(min(255, acc[i] / cover) * t + out[x, y][i] * (1 - t)) for i in range(3))
                if hot * 2 > cover:
                    cracks[(x, y)] = math.hypot(x - PATH[0][0], y - PATH[0][1])
    return cracks


def _stream():
    """The falling pieces: {(x, y): (group, place)}. Every lane across the stream has its own spacing of pieces, and a
    piece moves one pixel along the curve at each step."""
    pts, length, last = [], 0.0, PATH[0]
    for i in range(401):
        t = i / 400
        q = [(1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3]
        at = tuple(sum(w * p[j] for w, p in zip(q, PATH)) for j in (0, 1))
        length += math.dist(at, last)
        pts.append((at, length, t))
        last = at
    cells = {}
    for y in range(70, 150):
        for x in range(170, 275):
            (ax, ay), s, t = min(pts, key=lambda p: (p[0][0] - x) ** 2 + (p[0][1] - y) ** 2)
            off = math.hypot(x - ax, y - ay)
            wide = 13.0 * (1 - t) + 2.0
            if off > wide:
                continue
            side = 1 if (x - ax) * 0.3 + (y - ay) > 0 else -1
            lane = int((off * side + 12) // 3)
            r = _noise(lane * 3.7, 0.5, 11)
            solid = _noise(x / 1.6, y / 1.6, 13) > 0.24 + 0.4 * off / wide        # ragged outlines, thinner outside
            if solid:
                cells[(x, y)] = (0 if t < 0.5 else 1, int(-s + r * N) % N)
    return cells


def _pieces(g, p):
    """The ramp of the stream: two pieces and a crumb in every 32 pixels, rock first, glowing near the hole."""
    big = {0: 1.0, 1: 1.0, 2: 0.9, 3: 0.75, 4: 0.55, 13: 0.9, 14: 0.7, 23: 0.6}.get(p, 0.0)
    dust, rock = ((34, 18, 14), (176, 134, 108)) if g == 0 else ((60, 22, 6), (255, 176, 84))
    return tuple(int(a + (b - a) * big) for a, b in zip(dust, rock))


@functools.lru_cache(None)
def _horizon(planet):
    im = Image.open(ASSET)
    pal, raw = im.getpalette(), im.tobytes()
    rgb = [tuple(pal[3 * i:3 * i + 3]) for i in range(256)]
    disk = {}                                    # the asset: 5 ramps of 40 from colour 56 up
    for i, v in enumerate(raw):
        if v >= 56:
            g, p = divmod(v - 56, 40)
            disk[(i % WIDTH, i // WIDTH)] = (g, round(p * N / 40) % N)
    still = im.convert("RGB")
    cracks = _planet(still) if planet else {}
    stream = _stream() if planet else {}
    cells = dict(disk)
    for at, (g, p) in stream.items():
        if at not in cracks:
            cells[at] = (5 + g, p)
    for at, dist in cracks.items():
        cells[at] = (6, int(dist * 2) % N)
    first = 256 - N * 7
    cut = still.quantize(first, Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    base = (cut.getpalette() + [0] * 768)[:3 * first]
    holder = Image.new("P", (1, 1))
    holder.putpalette(base + base[:3] * (256 - first))
    px = bytearray(still.quantize(palette=holder, dither=Image.Dither.FLOYDSTEINBERG).tobytes())
    for (x, y), (g, p) in cells.items():
        px[y * WIDTH + x] = first + g * N + p

    def ramp(g, p):
        if g < 5:
            return rgb[56 + g * 40 + round(p * 40 / N) % 40]
        return _pieces(g - 5, p)

    cols = [tuple(base[i:i + 3]) for i in range(0, 3 * first, 3)] + [ramp(g, p) for g in range(7) for p in range(N)]
    xs, ys = [x for x, _ in cells], [y for _, y in cells]
    box = (min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1)
    return b"".join(struct.pack(">H", T.rgb565(*c)) for c in cols) + bytes(px), first, box


def _black_hole(k, planet):
    pic, first, box = _horizon(planet)
    _cycle(k, pic, first, box, N, 7)
    k.motion("twinkle", "#ffffff", 8, 1, box=(0, 0, 320, 70), second="#ffd8b0")
    k.rows(SANS, 14, 80, 157, 12, 308, conn="#e8a868", date="#e0d2c4", value="#ffffff", battery="#efe6da", label="#a8978a",
           caps=("#000000", "#e8a868"), mid_at=RIGHT)
    k.clock(160, 27, 296, 38, CLOCKF, CENTRE, "#ffffff", big=(27, 46))


_LOOK = dict(text="#efe6da", dim="#a8978a", back=("#000000", "#140a06"), accent="#e8a868", caps="#e8a868")


@design("Event Horizon", **_LOOK)
def event_horizon(k):
    _black_hole(k, False)


@design("Planetfall", **_LOOK)
def planetfall(k):
    _black_hole(k, True)
