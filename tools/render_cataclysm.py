#!/usr/bin/env python3
"""Renders the artwork of the "Cataclysm" theme: a tilted black hole inside a ring of light, a molten asteroid breaking up towards it, and a
ship on its way out. Own code and art (Pillow only), on the light paths of render_black_hole_disk.py.

    python tools/render_cataclysm.py            (some minutes, on all processor cores)
    python tools/render_cataclysm.py still.png  (one picture, to look at)

Writes pc-app/openzoom_app/assets/cataclysm.png and cataclysm_disk.png, in the form of the black hole's."""
import math
import multiprocessing
import os
import random
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter

import render_blackhole as B
import render_black_hole_disk as D
import render_shepherd as S
from render_shepherd import dot, mix, noise, norm, smooth

W, H = D.W, D.H
if os.environ.get("ONE_FRAME"):
    D.FRAMES = 1
FRAMES, LOOP = D.FRAMES, 64
BOX = (40, 23, 280, 128)                                        # design_blackhole.py reads the same
HX, HY, TILT = 225.0, 84.0, math.radians(19)

# ---------------------------------------------------------------- the camera and the light of the hole
B.CX, B.CY, B.SHADOW_PX = HX, HY, 29.0
B.SE, B.CE = math.sin(math.radians(9.5)), math.cos(math.radians(9.5))
B.R_OUT = 19.0
B.FPX = B.SHADOW_PX / math.tan(B.ALPHA_C)
B.ALPHA_MAX = math.atan(math.hypot(B.CX, max(B.CY, H - B.CY)) / B.FPX) * 1.02
B.ALPHA_IDX = (B.NA - 1) / B.ALPHA_MAX
B._RAMP[:] = [(0.0, (0, 0, 0)), (0.10, (44, 14, 6)), (0.28, (128, 52, 20)), (0.50, (214, 112, 48)), (0.72, (250, 178, 108)), (0.90, (255, 222, 172)), (1.0, (255, 243, 220))]
D.ROLL, D.BEAM, D.FALL, D.HALO, D.EXPO, D.TURN = TILT, 1.3, 2.1, 0.80, 3.4, 0.42
D.THIN = True
D.K = 6                                                         # 36 samples a pixel, and a softer thin ring of light: it must not break into dots
D.RING = (0.46, 0.0062)
D.GLOW = ((1.4, 0.16), (6.0, 0.26), (20.0, 0.46))
B.build_stars = lambda: ({}, 1.0)                               # its own sky, below


def fbm(x, y, z, octaves=5):
    v, a, n = 0.0, 0.5, 0.0
    for _ in range(octaves):
        v += a * noise(x, y, z)
        n += a
        x, y, z, a = x * 2.07 + 11.3, y * 2.07 + 5.1, z * 2.07 + 7.7, a * 0.55
    return v / n


def sky(x, y):
    """A dusty blue nebula with dark lanes, and a warm trail of dust through the lower left."""
    wx, wy = x + 26 * (fbm(x / 46, y / 46, 3.1, 3) - 0.5), y + 26 * (fbm(x / 46, y / 46, 9.4, 3) - 0.5)
    cloud = smooth(0.46, 0.78, fbm(wx / 38, wy / 38, 1.7))
    lane = smooth(0.40, 0.62, fbm(wx / 20 + 40, wy / 20, 5.5))
    part = 0.35 + 0.65 * max(math.exp(-((x - 118) / 46) ** 2 - ((y - 74) / 24) ** 2), math.exp(-((x - 292) / 40) ** 2 - ((y - 146) / 30) ** 2))
    c = [4 + 2 * y / H, 5 + 2 * y / H, 10 + 4 * y / H]
    c = [a + b * cloud * (0.35 + 0.65 * lane) * part for a, b in zip(c, (92, 104, 150))]
    d = (y - 150 + (x - 20) * 0.42) / 15.0                              # along the way of the asteroid
    warm = math.exp(-d * d) * smooth(150, 20, x) * fbm(x / 13, y / 9, 2.2, 4) ** 2
    return [a + b * warm for a, b in zip(c, (330, 170, 84))]


D.SKY = sky


def gas(r, az, t):
    """The density of the gas at loop time t: long thin threads, which farther out stand apart until only a few are left."""
    total = 0.0
    for age in (t, t - 1.0):
        a = az - 2 * math.pi * D.TURN * (6.0 / r) ** 1.5 * age
        c, s = math.cos(a), math.sin(a)
        q = r + 0.35 * (noise(1.2 * c + 5, 1.2 * s + 5, r * 0.5) - 0.5) * r / 6                 # they are not perfect circles
        n = 0.40 * (noise(1.3 * c + 20, 1.3 * s + 20, q * 1.1) - 0.5) + 0.44 * (noise(2.4 * c + 40, 2.4 * s + 40, q * 2.6 + 50) - 0.5)
        n += 0.40 * (noise(3.6 * c + 70, 3.6 * s + 70, q * 5.0 + 90) - 0.5) + 0.14 * (noise(11 * c + 70, 11 * s + 70, q * 4.0 + 30) - 0.5)
        total += n * (1.0 - t if age >= 0 else t)
    total /= math.sqrt(t * t + (1.0 - t) ** 2)
    out = smooth(7.0, 17.0, r)
    return math.exp(4.5 * total) * smooth(-0.42 + 0.50 * out, 0.05 + 0.42 * out, total) * (1.0 + 1.6 * out)


D.gas = gas


def finish(job):
    """As in render_black_hole_disk.py, but crisper, and the glow stays out of the black middle."""
    raw, shade, cap = job
    im = Image.frombytes("RGB", (W, H), raw)
    sharp = im.filter(ImageFilter.UnsharpMask(0.8, 28, 0))
    bright, glow = im.point(lambda v: max(0, v - 80)), Image.new("RGB", (W, H))
    for radius, part in D.GLOW:
        glow = ImageChops.screen(glow, bright.filter(ImageFilter.GaussianBlur(radius)).point(lambda v, part=part: round(v * part)))
    px, gl = bytearray(sharp.tobytes()), glow.tobytes()
    for i in range(W * H):
        away = math.hypot(i % W + 0.5 - HX, i // W + 0.5 - HY)
        lit = 1.0 if away > 30 else smooth(20.0, 90.0, B.lum(raw[3 * i:3 * i + 3]))
        c = [v + g * lit * (1.0 - v / 255.0) for v, g in zip(px[3 * i:3 * i + 3], gl[3 * i:3 * i + 3])]
        c = [v * shade[i] for v in c]
        lum = B.lum(c)
        k = min(1.0, cap[i] / lum) if lum else 1.0
        px[3 * i:3 * i + 3] = bytes(min(255, round(v * k)) for v in c)
    return bytes(px)


D.finish = finish


# ---------------------------------------------------------------- the asteroid
AX, AY, AR, SIZE, KA = 80.0, 117.0, 25.0, 70, 5
SUN, FILL = norm((0.80, 0.46, 0.34)), norm((-0.62, 0.48, 0.45))        # the disk lights it from the right; a faint blue from the nebula
_r = random.Random(41)
PLATES = [(norm((_r.gauss(0, 1), _r.gauss(0, 1), _r.gauss(0, 1) + 0.35)), _r.random()) for _ in range(30)]
FACES = [(norm((_r.gauss(0, 1), _r.gauss(0, 1), _r.gauss(0, 1))), _r.uniform(0.70, 1.0)) for _ in range(30)]
PITS = [(norm(c), size) for c, size in (((-0.42, 0.50, 0.80), 0.30), ((-0.10, -0.62, 0.80), 0.24), ((-0.75, -0.15, 0.66), 0.22), ((0.12, 0.80, 0.58), 0.20),
                                        ((-0.30, 0.02, 0.97), 0.17), ((-0.55, -0.60, 0.60), 0.16), ((0.30, -0.80, 0.50), 0.15), ((-0.15, 0.30, 0.95), 0.10))]      # craters: place, radius
TORN = norm((0.62, 0.22, 0.75))                                     # the middle of the hole in its side
LAVA = ((0.0, (30, 6, 3)), (0.30, (146, 24, 6)), (0.58, (240, 86, 14)), (0.82, (255, 178, 62)), (1.0, (255, 250, 226)))


def lava(t):
    t = max(0.0, min(1.0, t))
    for (a, c), (b, d) in zip(LAVA, LAVA[1:]):
        if t <= b:
            return mix(c, d, (t - a) / (b - a))
    return LAVA[-1][1]


def crust(u):
    """At direction u -> (the plate's number, distance to the next crack, how far the side is torn open 0..1)."""
    v = norm([a + 0.30 * (noise(u[0] * 3 + i * 9, u[1] * 3, u[2] * 3) - 0.5) + 0.12 * (noise(u[0] * 9 + i * 9, u[1] * 9, u[2] * 9) - 0.5) for i, a in enumerate(u)])
    best, second, own = -2.0, -2.0, 0.0
    for c, number in PLATES:
        d = dot(v, c)
        if d > best:
            best, second, own = d, best, number
        elif d > second:
            second = d
    return own, math.acos(max(-1.0, min(1.0, second))) - math.acos(max(-1.0, min(1.0, best))), smooth(0.86, 0.97, dot(v, TORN))


def field(p):
    m = math.sqrt(dot(p, p))
    if m < 0.25:
        return -1.0
    u = (p[0] / m, p[1] / m, p[2] / m)
    if m > 1.32:
        return m - 1.2
    total = 1e-12
    for c, d in FACES:
        v = dot(u, c)
        if v > 0.3:
            total += math.exp(-30.0 * d / v)
    rad = min(1.06, -math.log(total) / 30.0) + 0.13
    rad += 0.13 * (noise(u[0] * 4.2, u[1] * 4.2, u[2] * 4.2) - 0.5) + 0.08 * (noise(u[0] * 9.5, u[1] * 9.5, u[2] * 9.5) - 0.5)
    for c, size in PITS:
        v = dot(u, c)
        if v > 0.90:
            d = math.sqrt(max(0.0, 2.0 - 2.0 * v)) / size
            if d < 1.5:                                                 # a bowl with a raised rim
                rad += size * (0.16 * math.exp(-((d - 1.05) / 0.17) ** 2) - 0.36 * (1.0 - smooth(0.25, 1.0, d)))
    number, edge, torn = crust(u)
    near = smooth(-0.1, 0.9, dot(u, TORN))
    rad += 0.10 * near * (number - 0.3)
    rad -= (0.05 + 0.10 * near) * (1.0 - smooth(0.0, 0.035 + 0.06 * near, edge))
    return m - rad + 0.30 * torn


def rock_row(job):
    py, turn = job
    unit, row = 1.0 / AR, []
    ca, sa = math.cos(turn), math.sin(turn)
    for px in range(SIZE):
        acc, hit, glow = [0.0, 0.0, 0.0], 0, 0.0
        for s in range(KA * KA):
            x, y = (px + (s % KA + 0.5) / KA - SIZE / 2) * unit, (SIZE / 2 - py - (s // KA + 0.5) / KA) * unit
            if x * x + y * y > 1.75:
                continue
            x, y = x * ca - y * sa, x * sa + y * ca
            z, end = 1.3, -0.5
            while z > end:
                f = field((x, y, z))
                if f <= 0:
                    break
                z -= max(0.035, 0.45 * f)
            if z <= end:
                continue
            lo, hi = z, z + 0.06
            for _ in range(6):
                m = (lo + hi) / 2
                lo, hi = (lo, m) if field((x, y, m)) > 0 else (m, hi)
            p, e = (x, y, lo), 0.025
            f0 = field(p)
            n = [field((x + e, y, lo)) - f0, field((x, y + e, lo)) - f0, field((x, y, lo + e)) - f0]
            u, flat = norm(p), norm(n)
            lit, t = 1.0, 0.05                                          # does something stand between here and the disk? soft at the edge of the shadow
            while t < 0.75 and lit > 0.02:
                d = field([a + b * t for a, b in zip(p, SUN)])
                lit = min(lit, max(0.0, 0.5 + 7.0 * d / t))
                t += max(0.05, 0.6 * d)
            lit = min(1.0, lit)
            open_ = 1.0 - min(1.0, sum(max(0.0, d - field([a + b * d for a, b in zip(p, flat)])) * w for d, w in ((0.05, 5.0), (0.13, 2.6), (0.28, 1.3))))      # narrow places are darker
            for scale, depth in ((7.0, 0.008), (15.0, 0.007), (31.0, 0.003)):              # rough stone
                here = noise(u[0] * scale, u[1] * scale, u[2] * scale)
                for i in range(3):
                    v = [a * scale + 0.35 * (i == j) for j, a in enumerate(u)]
                    n[i] -= depth * (noise(*v) - here) / 0.35 * 2.0
            n = norm(n)
            number, edge, torn = crust(u)
            near = smooth(-0.25, 0.85, dot(u, TORN))
            tone = (0.62 + 0.5 * noise(u[0] * 5 + 3, u[1] * 5, u[2] * 5)) * (0.82 + 0.3 * number) * (0.8 + 0.4 * noise(u[0] * 19, u[1] * 19, u[2] * 19))
            day, dim = max(0.0, dot(n, SUN)) ** 0.9 * lit, (0.35 + 0.65 * max(0.0, dot(n, FILL))) * open_
            c = [b * tone * (day * w + dim * f) * (0.45 + 0.55 * open_) + 2 for b, w, f in zip((122, 113, 107), (2.15, 1.60, 1.18), (0.20, 0.25, 0.36))]
            to = [1.18 * a - b for a, b in zip(TORN, p)]                # the molten inside lights the edges around it
            far = math.sqrt(dot(to, to)) or 1e-6
            warm = 0.75 * max(0.0, dot(n, to) / far + 0.15) / (1.0 + (far / 0.34) ** 2)
            c = [a + tone * warm * b for a, b in zip(c, (255, 112, 34))]
            rim = max(0.0, 1.0 - n[2]) ** 3 * smooth(0.1, 0.9, n[0] * 0.83 + n[1] * 0.55)       # the light of the disk along the edge
            c = [a + b * rim for a, b in zip(c, (210, 124, 62))]
            crack = 1.0 - smooth(0.0, 0.03 + 0.075 * near, edge)
            heat = max(crack * (0.16 + 0.76 * near) * smooth(-0.45, 0.10, dot(u, TORN)), torn * (0.62 + 0.55 * noise(u[0] * 8, u[1] * 8, u[2] * 8)))
            if heat > 0.04:
                part = min(1.0, 1.5 * heat)
                c = [a * (1 - part) + b * part for a, b in zip(c, lava(heat * 1.05))]
            c = [a + b * near * 0.12 * max(0.0, 1 - 2.5 * edge) for a, b in zip(c, (255, 110, 30))]
            acc = [a + min(255.0, b) for a, b in zip(acc, c)]
            glow += heat
            hit += 1
        row.append((acc[0] / hit, acc[1] / hit, acc[2] / hit, hit / (KA * KA), glow / hit) if hit else (0, 0, 0, 0.0, 0.0))
    return row


# ---------------------------------------------------------------- stones: the same rough look, small
ROCK, TURNS = 40, 48


def stone_job(job):
    seed, i = job
    S.LIGHT = norm((0.80, 0.46, 0.36))
    return S.body_frame(ROCK, S.facets(seed, 7), S.craters(seed + 1, 8, 0.10, 0.36, 2), 2 * math.pi / 3 * i / TURNS, (1.2, 0.85, 1.05), 0.5 + seed % 3, (150, 134, 122), 1.35)


# ---------------------------------------------------------------- the ship: flat pieces in space, lit and painted back to front
def ship(level, flame):
    """-> an RGBA picture, 44 x 36. level = a small rocking angle, flame 0..1."""
    w, h, k = 44, 36, 8
    sun, fill = norm((-0.55, 0.62, 0.56)), norm((0.4, 0.5, 0.75))
    yaw, pitch, roll = math.radians(158), math.radians(58), math.radians(-14) + level

    def view(p):
        x, y, z = p                                                     # x forward, y left, z up
        y, z = y * math.cos(roll) - z * math.sin(roll), y * math.sin(roll) + z * math.cos(roll)
        x, y = x * math.cos(yaw) - y * math.sin(yaw), x * math.sin(yaw) + y * math.cos(yaw)
        return x, z * math.cos(pitch) + y * math.sin(pitch), z * math.sin(pitch) - y * math.cos(pitch)
    grey, dark, light, red = (176, 180, 188), (92, 96, 106), (214, 216, 220), (190, 92, 52)
    faces = []
    for s in (1, -1):
        faces += [([(13, 0, 0.6), (4, 2.4 * s, 0.8), (4, 0, 3.0)], light), ([(4, 0, 3.0), (4, 2.4 * s, 0.8), (-9, 3.2 * s, 0.8), (-9, 0, 3.4)], grey),
                  ([(13, 0, 0.6), (4, 2.4 * s, 0.8), (4, 0, -0.9)], dark), ([(4, 2.4 * s, 0.8), (-9, 3.2 * s, 0.8), (-9, 0, -1.2), (4, 0, -0.9)], dark),
                  ([(3, 2.4 * s, 0.8), (-3, 9.5 * s, 0.1), (-8, 10.5 * s, 0.1), (-8, 3.0 * s, 0.9)], grey), ([(-3, 9.5 * s, 0.1), (-1, 10.0 * s, 0.1), (-9.5, 11.2 * s, 0.1), (-8, 10.5 * s, 0.1)], red),
                  ([(0.8, 4.3 * s, 0.75), (-0.6, 5.9 * s, 0.6), (-7, 6.2 * s, 0.6), (-7, 4.2 * s, 0.85)], dark),
                  ([(-3, 3.4 * s, 1.0), (-3, 5.6 * s, 1.0), (-3, 4.5 * s, 2.6)], light), ([(-3, 4.5 * s, 2.6), (-3, 5.6 * s, 1.0), (-10.5, 5.7 * s, 0.9), (-10.5, 4.5 * s, 2.7)], grey),
                  ([(-3, 4.5 * s, 2.6), (-3, 3.4 * s, 1.0), (-10.5, 3.3 * s, 0.9), (-10.5, 4.5 * s, 2.7)], light), ([(-10.5, 3.3 * s, 0.9), (-10.5, 5.7 * s, 0.9), (-10.5, 4.5 * s, 2.7)], (255, 170, 90)),
                  ([(-5, 0.6 * s, 3.2), (-9, 0.8 * s, 3.4), (-10.5, 1.6 * s, 6.2), (-8.6, 1.4 * s, 6.0)], light)]
        faces.append(([(6.4, 0.9 * s, 2.0), (3.2, 1.2 * s, 2.5), (2.4, 0, 3.2), (6.6, 0, 2.4)], (40, 66, 96)))
    im = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    at = lambda p: ((w / 2 - 2 + p[0] * 1.28) * k, (h / 2 - p[1] * 1.28) * k)
    todo = []
    for points, colour in faces:
        v = [view(p) for p in points]
        a, b = [q - p for p, q in zip(v[0], v[1])], [q - p for p, q in zip(v[0], v[2])]
        n = norm(S.cross(a, b))
        if n[2] < 0:
            n = tuple(-q for q in n)
        shade = 1.0 if colour[0] == 255 else 0.07 + 0.95 * max(0.0, dot(n, sun)) ** 1.2 + 0.14 * max(0.0, dot(n, fill))
        shine = max(0.0, dot(n, norm((sun[0], sun[1], sun[2] + 1.0)))) ** 18 * (colour[0] != 255)
        warm = max(0.0, dot(n, norm((-0.8, 0.45, 0.1)))) * (colour[0] != 255)             # from the disk
        colour_ = tuple(min(255, round(c * (shade + 0.5 * warm * w) + 120 * shine)) for c, w in zip(colour, (1.5, 0.85, 0.4)))
        todo.append((sum(p[2] for p in v) / len(v) + (0.8 if colour in (red, (40, 66, 96)) else 0.0), [at(p) for p in v], colour_))
    for _, v, colour in sorted(todo, key=lambda t: t[0]):
        draw.polygon(v, fill=colour + (255,))
        draw.line(v + v[:1], fill=tuple(round(c * 0.62) for c in colour) + (255,), width=2)
    grain, r = im.load(), random.Random(3)                                  # panels: blocks of slightly other grey, with seams
    tones = [[r.uniform(0.93, 1.06) for _ in range(64)] for _ in range(64)]
    for y in range(im.height):
        for x in range(im.width):
            p = grain[x, y]
            if p[3]:
                a, b = (x + y // 3) // 13, (y - x // 3) // 11 + 20
                v = tones[a % 64][b % 64] * (0.86 if (x + y // 3) % 13 == 0 or (y - x // 3) % 11 == 0 else 1.0)
                grain[x, y] = tuple(min(255, round(q * v)) for q in p[:3]) + (255,)
    hot = Image.new("RGB", im.size)
    d = ImageDraw.Draw(hot)
    for s in (1, -1):
        a, b = at(view((-10.8, 4.5 * s, 1.5))), at(view((-17 - 4 * flame, 4.5 * s, 1.5)))
        nx, ny = a[1] - b[1], b[0] - a[0]
        m = math.hypot(nx, ny)
        for wide, long, colour in ((1.5, 1.7, (74, 30, 12)), (1.4, 1.0, (170, 72, 22)), (1.1, 0.6, (255, 160, 70)), (0.75, 0.34, (255, 246, 222))):
            q = [a[i] + (b[i] - a[i]) * long for i in (0, 1)]
            e = (nx / m * wide * k, ny / m * wide * k)
            d.polygon([(a[0] + e[0], a[1] + e[1]), tuple(q), (a[0] - e[0], a[1] - e[1])], fill=colour)
    size = (w, h)
    hot = hot.filter(ImageFilter.GaussianBlur(3)).resize(size, Image.BOX)
    hot = ImageChops.add(hot, hot.filter(ImageFilter.GaussianBlur(2.4)).point(lambda v: min(255, round(v * 1.5))))
    fade = Image.new("L", size)                                         # the glow ends softly at the edge of this little picture
    fade.putdata([round(255 * min(1.0, min(x, w - 1 - x, y, h - 1 - y) / 8.0)) for y in range(h) for x in range(w)])
    hot = ImageChops.multiply(hot, Image.merge("RGB", (fade,) * 3))
    return im.convert("RGBa").resize(size, Image.BOX).convert("RGBA"), hot


# ---------------------------------------------------------------- one picture
def turned(dx, dy):
    """From the plane of the disk (dx along it, dy down) to the screen."""
    return HX + dx * math.cos(TILT) + dy * math.sin(TILT), HY - dx * math.sin(TILT) + dy * math.cos(TILT)


def way(u, spread, lift):
    """A piece's place at u (0: leaves the asteroid, 1: gone): a spray that narrows into the near edge of the disk."""
    s = u ** 1.25
    start = (AX + 13, AY - 6)
    ang = math.pi * (1.0 - 0.80 * max(0.0, (s - 0.30) / 0.70) ** 1.3)
    far = 100 * (1 - max(0.0, (s - 0.30) / 0.70)) + 30 * max(0.0, (s - 0.30) / 0.70)
    x, y = turned(far * math.cos(ang), far * math.sin(ang) * 0.20)
    m = smooth(0.0, 0.42, s)
    narrow = 1.0 - 0.80 * smooth(0.05, 0.55, s)
    opening = smooth(0.0, 0.16, s)
    return start[0] + (x - start[0]) * m + spread * 0.35 * opening * narrow, start[1] + (y - start[1]) * m + spread * opening * narrow - lift * math.sin(math.pi * min(1.0, s * 1.6)) * (s < 0.625)


def trains():
    rnd, out = random.Random(5), []
    for i in range(3):
        out.append(("rock", 4, (i + 0.2) / 3, rnd.uniform(-16, 16), rnd.uniform(5.5, 8), i % 3, rnd.uniform(-2, 8)))
    for i in range(16):
        out.append(("rock", rnd.choice((3, 4)), rnd.random(), rnd.uniform(-26, 24), 1.5 + 3.2 * rnd.random() ** 2, i % 3, rnd.uniform(-4, 10)))
    for i in range(420):
        out.append(("dust", rnd.choice((2, 3, 4)), rnd.random(), rnd.gauss(0, 9.5), 0.14 + 0.62 * rnd.random() ** 4, 0, rnd.uniform(-2, 7)))
    return out


TRAINS = trains()
LOOSE = ((97, 88, 6.5, 0, 0.1), (106, 146, 5.5, 1, 0.4), (132, 148, 7.5, 2, 0.7), (59, 90, 3.2, 1, 0.2), (119, 92, 4.2, 2, 0.9), (52, 137, 2.8, 0, 0.5), (146, 130, 3.4, 0, 0.3))
SHIP = (286, 116)


def wisps(f):
    """Thin threads of gas that leave the ring and sway."""
    k, rnd = 4, random.Random(9)
    im = Image.new("RGB", (W * k, H * k))
    d = ImageDraw.Draw(im)
    for i in range(90):
        a0, r0, out_, span = rnd.choice((0.2, 3.3, rnd.uniform(0, 6.28))) + rnd.gauss(0, 0.5), rnd.uniform(1.4, 2.1), rnd.uniform(0.2, 1.8) ** 1.2, rnd.uniform(0.7, 1.9)
        power, phase = rnd.uniform(0.25, 1.0), rnd.random()
        sway = 0.05 * math.sin(2 * math.pi * (f / LOOP + phase))
        last, n = None, 46
        for j in range(n + 1):
            s = j / n
            a = a0 + span * s + sway * s
            r = 29.0 * (r0 + out_ * s ** 1.8 + 0.05 * math.sin(9 * s + i + 2 * math.pi * f / LOOP) * s)
            x, y = r * math.cos(a) * (1.0 + 0.55 * abs(math.cos(a)) * s), r * math.sin(a) * 0.95
            p = turned(x, y)
            p = (p[0] * k, p[1] * k)
            if last:
                run = 0.65 + 0.35 * math.sin(2 * math.pi * (2 * s - f / LOOP + phase))
                v = power * (1 - s) ** 1.1 * smooth(0.0, 0.18, s) * run
                d.line([last, p], fill=tuple(round(c * v) for c in (255, 138, 70)), width=2 if s < 0.4 else 1)
            last = p
    im = im.resize((W, H), Image.BOX)
    return ImageChops.add(im, im.filter(ImageFilter.GaussianBlur(1.3)).point(lambda v: round(v * 0.9)))


def frame_job(job):
    f, base, rows, stones = job
    k, t = 4, f / LOOP
    im = ImageChops.screen(Image.frombytes("RGB", (W, H), base), wisps(f))
    hot = Image.new("RGB", (W * k, H * k))
    draw = ImageDraw.Draw(hot)
    solid = []
    for kind, loops, at, spread, size, seed, lift in TRAINS:
        for j in range(loops):
            u = ((t + at) % 1.0 + j) / loops
            x, y = way(u, spread, lift)
            gone = 1.0 - smooth(0.80, 0.98, u)
            if kind == "dust":
                x1, y1 = way(max(0.0, u - 0.008 - 0.030 * u), spread, lift)
                c = tuple(round(v * gone * min(1.0, 0.30 + 0.9 * size) * smooth(0.0, 0.04, u)) for v in mix(lava(0.66), (255, 196, 130), smooth(0.2, 0.6, u)))
                draw.line([(x1 * k, y1 * k), (x * k, y * k)], fill=c, width=max(1, round(size * k * 1.2)))
            else:
                solid.append((size * (1.0 - 0.5 * u), x, y, u, gone, seed, int(TURNS * (u * loops * (1 + seed % 2) + at)) % TURNS))
    hot = hot.resize((W, H), Image.BOX)
    smoke = hot.filter(ImageFilter.GaussianBlur(3.4)).point([min(255, round(v * g)) for g in (1.5, 1.05, 0.8) for v in range(256)])
    im = ImageChops.screen(im, ImageChops.add(hot, smoke))
    for x, y, size, seed, at in LOOSE:
        solid.append((size, x + 1.6 * math.sin(2 * math.pi * (t + at)), y + 1.2 * math.cos(2 * math.pi * (t + at)), 0.0, 1.0, seed, int(TURNS * (t + at)) % TURNS))

    def stone(size, x, y, u, gone, seed, turn):
        side = size * 1.32
        n = max(3, math.ceil(side) + 2)
        x0, y0, scale = math.floor(x - n / 2), math.floor(y - n / 2), ROCK / side
        big = stones[seed][turn].convert("RGBa").transform((n * 4, n * 4), Image.AFFINE, (scale / 4, 0, ROCK / 2 - (x - x0) * scale, 0, scale / 4, ROCK / 2 - (y - y0) * scale), Image.BILINEAR)
        small = big.resize((n, n), Image.BOX).convert("RGBA")
        h = smooth(0.25, 0.9, u)
        body = small.convert("RGB").point([min(255, round(v * (1 - 0.25 * h) + a * h * (0.3 + 0.7 * v / 255))) for a in (180, 84, 28) for v in range(256)])
        im.paste(body, (x0, y0), small.getchannel("A").point(lambda v: round(v * gone)))
    for s in sorted(solid):
        stone(*s)
    ox, oy = round(AX - SIZE / 2), round(AY - SIZE / 2)
    px, light = im.load(), Image.new("RGB", (W, H))
    lp = light.load()
    for v, row in enumerate(rows):
        for x, (r, g, b, a, heat) in enumerate(row):
            if a:
                beat = 1.0 + heat * 0.10 * math.sin(2 * math.pi * (t + x / 31 + v / 23))
                px[ox + x, oy + v] = tuple(min(255, round(p + (min(255, q * beat) - p) * a)) for p, q in zip(px[ox + x, oy + v], (r, g, b)))
                if heat > 0.12:
                    lp[ox + x, oy + v] = tuple(round(min(1.0, heat * beat) * a * q) for q in (235, 108, 34))
    for radius, part in ((1.6, 0.40), (5.0, 0.60), (12.0, 0.55)):
        im = ImageChops.screen(im, light.filter(ImageFilter.GaussianBlur(radius)).point(lambda v, part=part: round(v * part)))
    body, flame = ship(0.06 * math.sin(2 * math.pi * t), 0.5 + 0.5 * math.sin(2 * math.pi * 7 * t) * math.cos(2 * math.pi * 3 * t))
    sx, sy = SHIP[0] - 22, SHIP[1] - 18 + round(1.2 * math.sin(2 * math.pi * t))
    im.paste(body, (sx, sy), body)
    im.paste(ImageChops.screen(im.crop((sx, sy, sx + 44, sy + 36)), flame), (sx, sy))
    return im.tobytes()


def quiet(x, y):
    """Where text stands: the top row, the clock and the weekday on the left, the two corners of the low row."""
    top = 1.0 - max(0.0, y - 20.0) / 12.0
    clock = 1.0 - math.hypot(max(0.0, x - 160.0) / 22.0, max(0.0, y - 84.0) / 12.0)
    low = 1.0 - max(0.0, 148.0 - y) / 10.0
    return max(0.0, min(1.0, max(top, clock, low)))


D.quiet = quiet


def stars():
    """[(x, y, light, colour)]: still ones, as points of light with a soft edge."""
    rnd = random.Random(31)
    return [(rnd.uniform(0, W), rnd.uniform(0, H), 0.10 + 0.9 * rnd.random() ** 5, rnd.choice(((255, 255, 255), (200, 216, 255), (255, 226, 196)))) for _ in range(330)]


def main():
    still = sys.argv[1:2]
    if still:
        os.environ["ONE_FRAME"] = "1"
        D.FRAMES = 1
    frames = range(D.FRAMES)
    base = D.render()
    k, dots = 4, Image.new("RGB", (W * 4, H * 4))
    d = ImageDraw.Draw(dots)
    for x, y, v, c in stars():
        if math.hypot(x - HX, y - HY) < 34:
            continue
        r = 0.45 + 0.35 * v
        d.ellipse([(x - r) * k, (y - r) * k, (x + r) * k, (y + r) * k], fill=tuple(round(q * v) for q in c))
    dots = dots.resize((W, H), Image.BOX)
    bright = dots.point(lambda v: max(0, v - 70))
    dots = ImageChops.add(dots, bright.filter(ImageFilter.GaussianBlur(1.1)).point(lambda v: min(255, round(v * 1.1))))      # soft light around the bright ones
    base = [ImageChops.composite(ImageChops.screen(Image.frombytes("RGB", (W, H), b), dots), Image.frombytes("RGB", (W, H), b),
                                 Image.frombytes("RGB", (W, H), b).convert("L").point(lambda v: 255 if v < 46 else 0)).tobytes() for b in base]
    with multiprocessing.Pool() as pool:
        flat = pool.map(rock_row, [(py, 0.07 * math.sin(2 * math.pi * f / LOOP)) for f in frames for py in range(SIZE)], 1)
        small = pool.map(stone_job, [(seed, i) for seed in (11, 23, 37) for i in range(TURNS)], 1)
        stones = [small[i * TURNS:(i + 1) * TURNS] for i in range(3)]
        done = pool.map(frame_job, [(f, base[f], flat[f * SIZE:(f + 1) * SIZE], stones) for f in frames], 1)
    if still:
        Image.frombytes("RGB", (W, H), done[0]).save(still[0])
    else:
        D.save(done, BOX, "cataclysm", 7)


if __name__ == "__main__":
    main()
