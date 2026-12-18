#!/usr/bin/env python3
"""Renders the artwork of the outer space theme "Shepherd Moon": a ringed gas giant that turns, its moon and tumbling rocks, all
ray-cast here with one light (up and to the left). Own code and own art, Pillow only.

    python tools/render_shepherd.py      (a few minutes, on all processor cores)

Writes pc-app/openzoom_app/assets/shepherd.png, the 320 x 172 background with the planet standing still, and shepherd_sprites.png:
the turning planet (with the rings in front of it), the rocks and the moon, one row of FRAMES pictures each (SHEET)."""
import math
import multiprocessing
import os
import random

from PIL import Image

W, H = 320, 172
ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pc-app", "openzoom_app", "assets")

# ---- design_shepherd.py reads the same
CX, CY, R = 248.0, 91.0, 53.0                       # the planet's centre and radius on the screen
SIDE = 108                                          # the planet's picture; its top left corner is PX, PY
PX, PY = int(CX) - SIDE // 2, int(CY) - SIDE // 2
REPEATS = 6                                         # the surface repeats this often around the planet: FRAMES pictures turn it by one repeat
FRAMES = 64
SHEET = (("planet", SIDE), ("near", 96), ("moon", 64), ("mid", 44), ("far", 24))      # name, size: the sheet's rows


def norm(v):
    m = math.sqrt(sum(a * a for a in v)) or 1.0
    return tuple(a / m for a in v)


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


LIGHT = norm((-0.62, 0.46, 0.55))                   # x right, y up, z towards the eye
TILT, ROLL = math.radians(19), math.radians(15)     # the ring plane: seen from a little above, its right side higher
POLE = norm((-math.sin(ROLL) * math.cos(TILT), math.cos(ROLL) * math.cos(TILT), math.sin(TILT)))
E1 = norm(cross((0.0, 0.0, 1.0), POLE))             # two directions in the ring plane
E2 = cross(E1, POLE)

NIGHT = (9, 11, 22)


def smooth(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


# ---------------------------------------------------------------- the rings (radius in planet radii)
def ring_density(r):
    if r < 1.26 or r > 2.16:
        return 0.0
    d = 0.30 if r < 1.50 else 0.93 if r < 1.86 else 0.0 if r < 1.93 else 0.68
    if 2.075 < r < 2.095:
        d = 0.08
    d *= 1.0 + 0.16 * math.sin(r * 61) + 0.12 * math.sin(r * 149 + 1.3)
    d *= smooth(1.26, 1.31, r) * (1.0 - smooth(2.13, 2.16, r))
    return min(0.97, max(0.0, d))


def ring_colour(r):
    base = mix((150, 122, 108), (226, 208, 176), smooth(1.40, 1.66, r))
    base = mix(base, (170, 166, 170), smooth(1.90, 2.05, r))
    k = 1.0 + 0.10 * math.sin(r * 97 + 2.0) + 0.07 * math.sin(r * 211)
    return tuple(min(255.0, c * k) for c in base)


def ring_hit(x, y):
    """The ring point on the view ray through x, y (planet radii): (z, radius)."""
    z = -(POLE[0] * x + POLE[1] * y) / POLE[2]
    return z, math.sqrt(x * x + y * y + z * z)


def in_planet_shadow(p):
    b = dot(p, LIGHT)
    miss = dot(p, p) - b * b                       # squared distance of the light ray from the centre
    return smooth(1.05, 0.95, miss) if b < 0 else 0.0


# ---------------------------------------------------------------- the planet
# The colour of each latitude (radians, colour), south to north, blended between.
STOPS = ((-1.6, (92, 104, 122)), (-1.12, (122, 130, 140)), (-0.98, (150, 104, 78)), (-0.78, (214, 180, 136)), (-0.6, (176, 110, 76)),
         (-0.42, (228, 204, 166)), (-0.24, (236, 220, 190)), (-0.1, (184, 118, 80)), (0.06, (150, 86, 62)), (0.2, (222, 176, 122)),
         (0.38, (238, 222, 192)), (0.56, (206, 150, 100)), (0.74, (160, 98, 72)), (0.92, (206, 182, 150)), (1.06, (128, 134, 142)), (1.6, (88, 102, 124)))
STORMS = ((-0.33, 2.1, 0.95, 0.085, (196, 84, 58)), (0.47, 4.6, 0.60, 0.05, (250, 240, 220)), (-0.66, 5.2, 0.5, 0.045, (246, 232, 208)))
#        latitude, longitude, half width, half height, colour


def band(lat):
    for (a, c), (b, d) in zip(STOPS, STOPS[1:]):
        if lat < b:
            return mix(c, d, smooth(a, b, lat))
    return STOPS[-1][1]


def planet(x, y, turn):
    """The planet at x, y (planet radii, inside its disc), turned by `turn` -> (z, colour)."""
    z = math.sqrt(max(0.0, 1.0 - x * x - y * y))
    p = (x, y, z)
    lat = math.asin(max(-1.0, min(1.0, dot(p, POLE))))
    lon = (math.atan2(dot(p, E2), dot(p, E1)) - turn) * REPEATS
    c, s = math.cos(lon), math.sin(lon)                                  # noise on a ring: it closes without a seam
    la = lat + 0.07 * (noise(1.2 * c + 5, 1.2 * s + 5, lat * 7 + 9) - 0.5) + 0.028 * (noise(2.6 * c + 9, 2.6 * s + 9, lat * 19 + 20) - 0.5)
    col = band(la)
    k = 1.0 + 0.34 * (noise(1.1 * c + 3, 1.1 * s + 3, la * 30 + 40) - 0.5) + 0.22 * (noise(3.4 * c + 7, 3.4 * s + 7, la * 62 + 90) - 0.5)
    for slat, slon, w, h, tint in STORMS:
        d = (lon - slon + math.pi) % (2 * math.pi) - math.pi
        r = math.hypot(d / w, (lat - slat) / h)
        if r < 1.5:
            m = 1.0 - smooth(0.75, 1.25, r)
            col = mix(col, tint, 0.8 * m)
            k += m * 0.16 * math.sin(r * 9 + math.atan2((lat - slat) / h, d / w) * 2) + 0.22 * math.exp(-((r - 1.18) / 0.14) ** 2)
    diff = dot(p, LIGHT)
    day = smooth(-0.14, 0.42, diff) * (0.26 + 0.84 * max(0.0, diff) ** 0.8) * (0.78 + 0.22 * z ** 0.5) * k
    t = -dot(p, POLE) / dot(LIGHT, POLE)                                 # the rings' shadow
    if t > 0:
        q = tuple(a + t * b for a, b in zip(p, LIGHT))
        day *= 1.0 - 0.74 * ring_density(math.sqrt(dot(q, q)))
    col = tuple(n + v * max(0.0, day) for n, v in zip(NIGHT, col))
    return z, mix(col, (170, 190, 232), min(1.0, (1.0 - z) ** 2.2 * 0.6 * smooth(-0.2, 0.6, diff)))


def rings_over(x, y, zs, col):
    """The rings at x, y over the colour of what is at depth zs."""
    zr, r = ring_hit(x, y)
    d = ring_density(r)
    if d and zr > zs:
        lum = 0.84 * (1.0 - 0.90 * in_planet_shadow((x, y, zr))) + 0.10
        col = mix(col, tuple(min(255.0, v * lum) for v in ring_colour(r)), d)
    return col


def planet_frame(i):
    k = 4
    im = Image.new("RGBA", (SIDE, SIDE), (0, 0, 0, 0))
    for v in range(SIDE):
        for u in range(SIDE):
            acc, hit = [0.0, 0.0, 0.0], 0
            for a in range(k):
                for b in range(k):
                    x, y = (PX + u + (a + 0.5) / k - CX) / R, (CY - PY - v - (b + 0.5) / k) / R
                    if x * x + y * y < 1.0:
                        z, c = planet(x, y, 2 * math.pi / REPEATS * i / FRAMES)
                        acc = [p + q for p, q in zip(acc, rings_over(x, y, z, c))]
                        hit += 1
            if hit:                                                       # the rim is mixed with the still sky here: solid, so all colours go to the planet
                if hit < k * k:
                    for j in range(k * k):
                        x, y = PX + u + (j % k + 0.5) / k, PY + v + (j // k + 0.5) / k
                        if math.hypot(x - CX, CY - y) >= R:
                            acc = [p + q for p, q in zip(acc, pixel(x, y))]
                im.putpixel((u, v), tuple(min(255, max(0, round(p / (k * k)))) for p in acc) + (255,))
    return im


# ---------------------------------------------------------------- the sky
def sky(x, y):
    base = mix((3, 4, 11), (7, 9, 22), smooth(0, H, y))
    d = (y - (150 - x * 0.42)) / 34.0                                    # a faint band of far gas and stars across the sky
    n = 0.6 + 0.25 * math.sin(x * 0.061 + y * 0.043) + 0.18 * math.sin(x * 0.137 - y * 0.11 + 2) + 0.12 * math.sin(x * 0.31 + y * 0.23)
    glow = math.exp(-d * d) * n
    base = tuple(b + g * glow for b, g in zip(base, (15, 11, 27)))
    r = math.hypot(x - 180, y - 36)                                      # a soft light where the sun is, off the upper left
    g = math.exp(-(r / 60.0) ** 2)
    return tuple(b + c * g for b, c in zip(base, (11, 11, 18)))


def pixel(x, y):
    """One sample of the still picture at screen x, y."""
    px, py = (x - CX) / R, (CY - y) / R
    col = sky(x, y)
    rr = math.hypot(px, py)
    if 1.0 <= rr < 1.16:                                                  # the thin air around the lit limb
        lit = smooth(-0.35, 0.75, (px * LIGHT[0] + py * LIGHT[1]) / rr)
        col = mix(col, (150, 178, 226), min(1.0, math.exp(-(rr - 1.0) / 0.035) * lit * 0.75))
    zs = -9.0
    if rr < 1.0:
        zs, col = planet(px, py, 0.0)
    return rings_over(px, py, zs, col)


def backdrop():
    k = 3
    rgb = [[None] * W for _ in range(H)]
    for y in range(H):
        for x in range(W):
            acc = [0.0, 0.0, 0.0]
            for sy in range(k):
                for sx in range(k):
                    c = pixel(x + (sx + 0.5) / k, y + (sy + 0.5) / k)
                    for i in range(3):
                        acc[i] += c[i]
            rgb[y][x] = [v / (k * k) for v in acc]
    rnd = random.Random(21)
    for _ in range(230):                                                  # stars, none over the planet and its rings
        x, y = rnd.randrange(W), rnd.randrange(H)
        px, py = (x + 0.5 - CX) / R, (CY - y - 0.5) / R
        if math.hypot(px, py) < 1.12 or ring_density(ring_hit(px, py)[1]):
            continue
        b = rnd.random() ** 3
        c = rnd.choice(((200, 214, 255), (255, 236, 214), (230, 232, 240)))
        rgb[y][x] = list(mix(rgb[y][x], c, 0.16 + 0.60 * b))
    for y in range(H):                                                    # darker where the rows of small text are
        shade = max(0.55 * max(0.0, 1 - y / 36.0), 0.62 * smooth(132, 160, y))
        for x in range(W):
            rgb[y][x] = [v * (1 - shade) + n * shade for v, n in zip(rgb[y][x], (3, 4, 11))]
    return rgb


# ---------------------------------------------------------------- rocks and the moon
def noise(x, y, z):
    """Smooth random blotches, 0 to 1."""
    xi, yi, zi = math.floor(x), math.floor(y), math.floor(z)
    f = [v * v * (3 - 2 * v) for v in (x - xi, y - yi, z - zi)]
    out = 0.0
    for i in range(8):
        cx, cy, cz = xi + (i & 1), yi + (i >> 1 & 1), zi + (i >> 2)
        h = (cx * 374761393 + cy * 668265263 + cz * 1274126177) & 0xFFFFFFFF
        h = ((h ^ h >> 13) * 1103515245) & 0xFFFFFFFF
        out += (h >> 16) / 65535 * (f[0] if i & 1 else 1 - f[0]) * (f[1] if i & 2 else 1 - f[1]) * (f[2] if i & 4 else 1 - f[2])
    return out


def facets(seed, n):
    """The flat faces of a broken rock: (normal, distance from the middle), repeated three times around the upright axis,
    so a turn of a third looks like a whole one."""
    rnd = random.Random(seed)
    out = [((0.12, 0.99, 0.0), 0.92), ((-0.1, -0.99, 0.05), 0.90)]
    for j in range(n):
        y = -0.75 + 1.5 * (j + rnd.random()) / n
        a0, dist = rnd.uniform(0, 2 * math.pi / 3), rnd.uniform(0.74, 1.04)
        ring = math.sqrt(1 - y * y)
        for i in range(3):
            a = a0 + 2 * math.pi * i / 3
            out.append(((ring * math.cos(a), y, ring * math.sin(a)), dist))
    return [(norm(c), d) for c, d in out]


def craters(seed, n, small, large, rare):
    """n craters of random places; their radius runs from small to large, the more seldom the larger (rare)."""
    rnd = random.Random(seed)
    return [(norm((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))), small + (large - small) * rnd.random() ** rare) for _ in range(n)]


def body_frame(size, shape, holes, turn, squash, lean, base, gain):
    """One picture of a lumpy body. squash = its half sizes, lean = how far its axis is tipped."""
    k = 4                                                                 # k x k samples a pixel: also how soft the edge is
    ca, sa, cl, sl = math.cos(turn), math.sin(turn), math.cos(lean), math.sin(lean)

    def to_body(p):                                                       # tip the axis, then turn about it
        x, y, z = p[0] * cl + p[1] * sl, -p[0] * sl + p[1] * cl, p[2]
        return (x * ca - z * sa) / squash[0], y / squash[1], (x * sa + z * ca) / squash[2]

    def to_view(c):
        v = (c[0] * squash[0] * ca + c[2] * squash[2] * sa, c[1] * squash[1], -c[0] * squash[0] * sa + c[2] * squash[2] * ca)
        return (v[0] * cl - v[1] * sl, v[0] * sl + v[1] * cl, v[2])

    def field(p):
        q = to_body(p)
        m = math.sqrt(dot(q, q))
        if m < 1e-6:
            return -1.0
        if not shape:                                                     # a ball (the moon)
            return m - 1.0
        u = (q[0] / m, q[1] / m, q[2] / m)
        rad, soft = 1.22, 26.0                                            # a soft minimum of the faces: edges a little worn
        total = math.exp(-soft * rad)
        for c, d in shape:
            v = dot(u, c)
            if v > 0.05:
                total += math.exp(-soft * min(3.0, d / v))
        rad = -math.log(total) / soft
        rad += 0.050 * (noise(u[0] * 3.3, u[1] * 3.3, u[2] * 3.3) - 0.5)
        return m - rad

    top = 1.45
    unit = 2.0 * (1.32 if shape else 1.18) / size
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    for py in range(size):
        for px in range(size):
            acc, hit = [0.0, 0.0, 0.0], 0
            for sy in range(k):
                for sx in range(k):
                    x = (px + (sx + 0.5) / k - size / 2) * unit
                    y = (size / 2 - py - (sy + 0.5) / k) * unit
                    if x * x + y * y > top * top:
                        continue
                    z, step = math.sqrt(top * top - x * x - y * y), 0.09
                    end = -z
                    while z > end and field((x, y, z)) > 0:
                        z -= step
                    if z <= end:
                        continue
                    lo, hi = z, z + step
                    for _ in range(7):
                        m = (lo + hi) / 2
                        lo, hi = (lo, m) if field((x, y, m)) > 0 else (m, hi)
                    p, e = (x, y, lo), 0.02
                    f0 = field(p)
                    n = norm((field((x + e, y, lo)) - f0, field((x, y + e, lo)) - f0, field((x, y, lo + e)) - f0))
                    q = norm(to_body(p))
                    tone = 0.66 + 0.46 * noise(q[0] * 2.6, q[1] * 2.6, q[2] * 2.6) + 0.22 * noise(q[0] * 6, q[1] * 6, q[2] * 6)
                    tone += 0.20 * (noise(q[0] * 15, q[1] * 15, q[2] * 15) - 0.5) + 0.14 * (noise(q[0] * 34, q[1] * 34, q[2] * 34) - 0.5)
                    bend = [0.0, 0.0, 0.0]
                    for c, rad in holes:                                  # a crater: a darker floor, a bright rim, a lit far wall
                        d = math.sqrt(sum((a - b) ** 2 for a, b in zip(q, c))) / rad
                        if d >= 1.3:
                            continue
                        tone *= 1.0 - 0.20 * smooth(1.0, 0.6, d) + 0.16 * math.exp(-((d - 1.0) / 0.14) ** 2)
                        if d < 1.0:                                       # the normal leans towards the crater's middle
                            way = [a - b for a, b in zip(to_view(c), p)]
                            along = dot(way, n)
                            way = norm([a - along * b for a, b in zip(way, n)])
                            bend = [a + 0.75 * d * b for a, b in zip(bend, way)]
                    rough = [0.0, 0.0, 0.0]                               # the grain of the surface stands out where the light grazes it
                    for scale, depth in ((9.0, 0.30), (21.0, 0.34), (44.0, 0.22)):
                        here = noise(q[0] * scale, q[1] * scale, q[2] * scale)
                        slope = [noise(q[0] * scale + 0.3 * (i == 0), q[1] * scale + 0.3 * (i == 1), q[2] * scale + 0.3 * (i == 2)) - here for i in range(3)]
                        rough = [a - depth / 0.3 * (1.0 if shape else 0.42) * b for a, b in zip(rough, to_view(slope))]
                    along = dot(rough, n)
                    n = norm([a + b + c - along * a for a, b, c in zip(n, bend, rough)])
                    diff = max(0.0, dot(n, LIGHT))
                    back = (1.0 - max(0.0, n[2])) ** 2 * max(0.0, dot(n, (0.8, -0.5, 0.2)))      # light thrown back by the planet
                    for i in range(3):
                        acc[i] += base[i] * tone * (0.10 + 1.06 * diff) * gain + (52, 34, 24)[i] * back * gain + (8, 10, 20)[i]
                    hit += 1
            if hit:
                im.putpixel((px, py), tuple(min(255, round(v / hit)) for v in acc) + (round(255 * hit / (k * k)),))
    return im


ROCKS = {"near": (11, 22, (156, 132, 116), 0.96, (1.14, 0.90, 1.14), 0.55),                # seed, craters, colour, gain, half sizes, lean
         "mid": (23, 14, (140, 122, 116), 0.80, (1.10, 0.94, 1.10), -0.7),
         "far": (37, 8, (128, 120, 132), 0.60, (1.10, 0.92, 1.10), 0.4)}


def job(todo):
    name, size, i = todo
    if name == "backdrop":
        im = Image.new("RGB", (W, H))
        im.putdata([tuple(min(255, max(0, round(v))) for v in c) for row in backdrop() for c in row])
        return im
    if name == "planet":
        return planet_frame(i)
    if name == "moon":
        return body_frame(size, [], craters(5, 60, 0.07, 0.43, 2.6), 0.7 + 2 * math.pi * i / FRAMES, (1.12, 1.12, 1.12), 0.0, (182, 180, 190), 1.0)
    seed, holes, base, gain, squash, lean = ROCKS[name]
    return body_frame(size, facets(seed, 7), craters(seed + 1, holes, 0.09, 0.39, 2), 2 * math.pi / 3 * i / FRAMES, squash, lean, base, gain)


def main():
    sheet, at, y = Image.new("RGBA", (SIDE * FRAMES, sum(s for _, s in SHEET)), (0, 0, 0, 0)), {}, 0
    for name, size in SHEET:
        at[name] = y
        y += size
    todo = [("backdrop", 0, 0)] + [(name, size, i) for name, size in SHEET for i in range(FRAMES)]
    with multiprocessing.Pool() as pool:
        for (name, size, i), im in zip(todo, pool.imap(job, todo, 1)):
            if name == "backdrop":
                im.save(os.path.join(ASSETS, "shepherd.png"), optimize=True)
            else:
                sheet.paste(im, (i * size, at[name]))
    sheet.save(os.path.join(ASSETS, "shepherd_sprites.png"), optimize=True)


if __name__ == "__main__":
    main()
