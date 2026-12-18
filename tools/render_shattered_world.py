#!/usr/bin/env python3
"""Renders the artwork of the "Shattered World" theme: the black hole of render_black_hole_disk.py tearing a living planet apart. Its near
side is drawn out and cracked down to the glowing inside; rocks and hot dust leave the wound and fall around the hole. Own code and art.

    python tools/render_shattered_world.py      (a few minutes, on all processor cores)

Writes pc-app/openzoom_app/assets/shattered.png and shattered_disk.png, in the form of the black hole's. Everything closes after FRAMES
pictures: each piece is one of several on the same way, and takes the place of the next one when the loop starts again."""
import math
import multiprocessing
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter

import render_black_hole_disk as D
import render_shepherd as S
from render_shepherd import dot, mix, noise, norm, smooth

W, H, FRAMES = D.W, D.H, D.FRAMES
PX, PY, PR = 60.0, 115.0, 30.0                                  # the planet on the screen
SIZE, K = 90, 4                                                 # its picture, K x K samples a pixel
HX, HY = 232.0, 94.0                                            # the hole
BOX = (12, 38, 308, 114)                                        # design_blackhole.py reads the same
SUN, FILL = norm((0.80, 0.22, 0.56)), norm((-0.5, 0.45, 0.74))  # the light of the disk, and faint starlight from the other side
LAVA = ((0.0, (40, 4, 2)), (0.3, (170, 34, 6)), (0.6, (255, 120, 20)), (0.85, (255, 214, 110)), (1.0, (255, 250, 225)))


def lava(t):
    t = max(0.0, min(1.0, t))
    for (a, c), (b, d) in zip(LAVA, LAVA[1:]):
        if t <= b:
            return mix(c, d, (t - a) / (b - a))
    return LAVA[-1][1]


_r = random.Random(12)
PLATES = [(norm((_r.gauss(0, 1) + 0.25, _r.gauss(0, 1), _r.gauss(0, 1) + 0.3)), _r.random()) for _ in range(54)]


def plate(u):
    """The piece of crust at direction u -> (its random number, distance to the next crack)."""
    u = norm([a + 0.16 * (noise(u[0] * 4 + i * 7, u[1] * 4, u[2] * 4) - 0.5) for i, a in enumerate(u)])      # cracks are not straight
    best, second, own = -2.0, -2.0, 0.0
    for c, number in PLATES:
        d = dot(u, c)
        if d > best:
            best, second, own = d, best, number
        elif d > second:
            second = d
    return own, math.acos(max(-1.0, min(1.0, second))) - math.acos(max(-1.0, min(1.0, best)))


def wound(u):
    """0 where the planet is whole, 1 where it is torn open, towards the hole."""
    return smooth(0.62, 0.90, u[0] + 0.22 * (noise(u[0] * 5 + 3, u[1] * 5 + 3, u[2] * 5 + 3) - 0.5))


def field(p):
    m = math.sqrt(dot(p, p))
    if m < 0.3:
        return -1.0
    u = (p[0] / m, p[1] / m, p[2] / m)
    pull = max(0.0, u[0])
    rad = 1.0 + 0.30 * pull ** 3                                         # drawn out towards the hole
    if m > rad + 0.25:
        return m - rad
    number, edge = plate(u)
    strain = smooth(-0.35, 0.8, u[0])
    rad += 0.17 * strain ** 2 * (number - 0.25)                          # pieces lift off
    rad -= (0.05 + 0.10 * strain) * (1.0 - smooth(0.0, 0.03 + 0.10 * strain, edge))
    return m - rad + 0.24 * wound(u)


def planet_row(py):
    """One row of the planet in every frame: [(r, g, b, share)] a pixel."""
    unit, hits = 1.0 / PR, []
    for px in range(SIZE):
        for s in range(K * K):
            x, y = (px + (s % K + 0.5) / K - SIZE / 2) * unit, (SIZE / 2 - py - (s // K + 0.5) / K) * unit
            z, end = 1.25, -0.4
            while z > end and field((x, y, z)) > 0:
                z -= 0.05
            if z <= end:
                continue
            lo, hi = z, z + 0.05
            for _ in range(6):
                m = (lo + hi) / 2
                lo, hi = (lo, m) if field((x, y, m)) > 0 else (m, hi)
            p, e = (x, y, lo), 0.02
            f0 = field(p)
            n = norm((field((x + e, y, lo)) - f0, field((x, y + e, lo)) - f0, field((x, y, lo + e)) - f0))
            u = norm(p)
            number, edge = plate(u)
            strain, open_ = smooth(-0.35, 0.8, u[0]), wound(u)
            q = (u[0] * 1.7 + 11, u[1] * 1.7 + 4, u[2] * 1.7 + 8)
            land = noise(*q) + 0.5 * noise(q[0] * 2.3, q[1] * 2.3, q[2] * 2.3) + 0.25 * noise(q[0] * 5.1, q[1] * 5.1, q[2] * 5.1)
            detail = noise(u[0] * 14, u[1] * 14, u[2] * 14)
            if land > 0.92:
                c = mix((58, 112, 52), (168, 140, 88), smooth(0.95, 1.2, land + 0.2 * (detail - 0.5)))
            else:
                c = mix((14, 44, 112), (36, 116, 170), smooth(0.70, 0.92, land))
            c = mix(c, (232, 240, 248), smooth(0.80, 0.92, abs(u[1]) + 0.1 * (detail - 0.5)))
            cloud = smooth(0.52, 0.74, noise(u[0] * 2.6 + 30, u[1] * 5.4 + 30, u[2] * 2.6 + 30) * 0.65 + noise(u[0] * 8 + 60, u[1] * 13 + 60, u[2] * 8 + 60) * 0.4)
            c = mix(c, (240, 244, 250), 0.85 * cloud * (1.0 - strain))
            c = mix(c, (84, 58, 48), 0.80 * strain)                        # scorched near the wound
            c = tuple(v * (0.82 + 0.36 * detail) for v in c)
            day, dim = max(0.0, dot(n, SUN)), max(0.0, dot(n, FILL))
            rim = (1.0 - max(0.0, u[2])) ** 3 * (1.0 - strain)
            lit = [v * (1.25 * day * a + 0.34 * dim * b) + r * rim * 0.55 for v, a, b, r in zip(c, (1.0, 0.82, 0.62), (0.75, 0.9, 1.2), (70, 130, 230))]
            crack = 1.0 - smooth(0.0, 0.035 + 0.11 * strain, edge)
            heat = max(crack * (0.30 + 0.62 * strain) * smooth(-0.75, -0.1, u[0]), 0.92 * open_)
            hits.append((px, lit, heat, noise(u[0] * 6 + 5, u[1] * 6 + 5, u[2] * 6 + 5), noise(u[0] * 3 + 8, u[1] * 3 + 8, u[2] * 3 + 8) * 2))
    out = []
    for f in range(FRAMES):
        row = [[0.0, 0.0, 0.0, 0] for _ in range(SIZE)]
        for px, lit, heat, grain, phase in hits:
            c = lit
            if heat > 0.03:                                                 # the glow breathes, every place at its own time
                h = heat * (0.80 + 0.35 * grain + 0.16 * math.sin(2 * math.pi * (f / FRAMES + phase)))
                c = [a * (1.0 - min(1.0, 1.3 * heat)) + b * min(1.0, 1.5 * heat) for a, b in zip(lit, lava(h))]
            r = row[px]
            for i in range(3):
                r[i] += min(255.0, c[i])
            r[3] += 1
        out.append([(r[0] / r[3], r[1] / r[3], r[2] / r[3], r[3] / (K * K)) if r[3] else (0, 0, 0, 0.0) for r in row])
    return out


# ---------------------------------------------------------------- what falls
def way(u, spread):
    """Where a piece is at u (0: leaves the planet, 1: gone) -> (x, y). Slow at first, then around the near side of the hole and in."""
    s = u ** 1.5
    far = (HX - PX - 0.72 * PR) * (1.0 - s) + 21.0 * s
    ang = math.pi * (1.0 - 1.16 * s ** 2.1)
    lift = (far / (HX - PX)) ** 1.6
    return HX + far * math.cos(ang) + spread * 0.3 * (1.0 - s), HY + far * math.sin(ang) * 0.24 + (PY - HY) * lift + spread * (0.30 + 0.70 * (1.0 - s))


ROCK, TURNS = 40, 48


def rock_job(job):
    seed, i = job
    S.LIGHT = norm((0.72, 0.30, 0.62))
    return S.body_frame(ROCK, S.facets(seed, 6), S.craters(seed + 1, 8, 0.10, 0.36, 2), 2 * math.pi / 3 * i / TURNS, (1.14, 0.9, 1.1), 0.5 + seed % 3, (122, 88, 70), 1.0)


def trains():
    """[(kind, loops on the way, start, spread, size, seed)]: the pieces and the dust."""
    rnd, out = random.Random(77), []
    for i in range(4):
        out.append(("rock", 4, (i + 0.15) / 4, rnd.uniform(-11, 11), rnd.uniform(12, 18), i % 3))
    for i in range(11):
        out.append(("rock", 3, (i + rnd.random()) / 11, rnd.uniform(-17, 17), rnd.uniform(3.5, 8), i % 3))
    for i in range(420):
        out.append(("dust", rnd.choice((2, 3, 3)), rnd.random(), rnd.gauss(0, 8.0), 0.18 + 0.75 * rnd.random() ** 3, 0))
    return out


def frame_job(job):
    f, base, planet, rocks = job
    im = Image.frombytes("RGB", (W, H), base)
    k = 4
    hot = Image.new("RGB", (W * k, H * k))                                 # glowing things add their light
    draw = ImageDraw.Draw(hot)
    stones = []
    for kind, loops, at, spread, size, seed in TRAINS:
        for j in range(loops):
            u = ((f / FRAMES + at) % 1.0 + j) / loops
            x, y = way(u, spread)
            gone = 1.0 - smooth(0.88, 0.99, u)
            heat = 0.30 + 0.62 * smooth(0.25, 0.9, u)
            if kind == "dust":
                x1, y1 = way(max(0.0, u - 0.012 - 0.012 * u), spread)           # drawn out along the way
                c = tuple(round(v * gone * (0.35 + 0.6 * size) * smooth(0.0, 0.05, u)) for v in lava(heat))
                wide = size * k * (0.9 + 0.3 * u)
                draw.line([(x1 * k, y1 * k), (x * k, y * k)], fill=c, width=max(1, round(wide)))
            else:
                stones.append((size * (1.0 - 0.70 * u ** 1.4), x, y, u, gone, heat, seed, int(TURNS * (u * loops * (1 + seed % 2) + at)) % TURNS))
    hot = hot.resize((W, H), Image.BOX)
    for radius, part in ((1.2, 0.8), (4.0, 0.7)):
        hot = ImageChops.add(hot, hot.filter(ImageFilter.GaussianBlur(radius)).point(lambda v, part=part: round(v * part)))
    im = ImageChops.screen(im, hot)
    for size, x, y, u, gone, heat, seed, turn in sorted(stones):
        side = size * 1.32
        rock = rocks[seed][turn]
        n = max(3, math.ceil(side) + 2)
        x0, y0 = math.floor(x - n / 2), math.floor(y - n / 2)
        scale = ROCK / side                                                # exact place and size: each pixel averages its part of the big picture
        big = rock.convert("RGBa").transform((n * 4, n * 4), Image.AFFINE, (scale / 4, 0, ROCK / 2 - (x - x0) * scale, 0, scale / 4, ROCK / 2 - (y - y0) * scale), Image.BILINEAR)
        small = big.resize((n, n), Image.BOX).convert("RGBA")
        edge = small.getchannel("A")
        h = smooth(0.15, 0.95, u)                                           # it starts to glow, its dark side last
        body = small.convert("RGB").point([min(255, round(v * (1.0 - 0.25 * h) + a * h * (0.35 + 0.65 * v / 255))) for a in (190, 74, 12) for v in range(256)])
        im.paste(body, (x0, y0), edge.point(lambda v, gone=gone: round(v * gone)))
    ox, oy = round(PX - SIZE / 2), round(PY - SIZE / 2)
    px = im.load()
    light = Image.new("RGB", (W, H))
    lp = light.load()
    for v in range(SIZE):
        for x, (r, g, b, a) in enumerate(planet[v]):
            if a:
                under = px[ox + x, oy + v]
                px[ox + x, oy + v] = tuple(min(255, round(p + (q - p) * a)) for p, q in zip(under, (r, g, b)))
                if r > 150 and r > 1.5 * b:
                    lp[ox + x, oy + v] = (round((r - 90) * a), round(max(0, g - 70) * a), round(max(0, b - 90) * a))
    for radius, part in ((2.0, 0.45), (7.0, 0.55)):                           # the glow of the wound
        im = ImageChops.screen(im, light.filter(ImageFilter.GaussianBlur(radius)).point(lambda v, part=part: round(v * part)))
    return im.tobytes()


TRAINS = trains()


def main():
    base = D.render()
    with multiprocessing.Pool() as pool:
        rows = pool.map(planet_row, range(SIZE), 1)
        flat = pool.map(rock_job, [(seed, i) for seed in (11, 23, 37) for i in range(TURNS)], 1)
        rocks = [flat[i * TURNS:(i + 1) * TURNS] for i in range(3)]
        done = pool.map(frame_job, [(f, base[f], [r[f] for r in rows], rocks) for f in range(FRAMES)], 1)
    D.save(done, BOX, "shattered")


if __name__ == "__main__":
    main()
