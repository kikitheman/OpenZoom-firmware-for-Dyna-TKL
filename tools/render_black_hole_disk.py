#!/usr/bin/env python3
"""Renders the artwork of the "Black Hole" theme: a black hole whose glowing gas really orbits, inner parts faster than outer ones,
bent into an arch over the shadow by its gravity. The light paths come from the ray tracer of render_blackhole.py (own code, Pillow only).

    python tools/render_black_hole_disk.py      (a few minutes, on all processor cores)

Writes pc-app/openzoom_app/assets/blackhole.png (the 320 x 172 background, the disk as in the first picture) and
blackhole_disk.png: FRAMES pictures of the box BOX, side by side in rows of ROW; pixels that never change are see-through.

The gas: a fixed pattern of streaks is carried along by the orbital speed. Two copies, half a loop apart, fade into each other, so the last
picture runs into the first without a jump however much the inner disk has been wound up."""
import math
import multiprocessing
import os
import random

from PIL import Image, ImageChops, ImageFilter

import render_blackhole as B
from render_shepherd import noise, smooth

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pc-app", "openzoom_app", "assets")
W, H = B.W, B.H
B.CX, B.CY, B.SHADOW_PX = 232.0, 94.0, 26.0
B.FPX = B.SHADOW_PX / math.tan(B.ALPHA_C)
B.ALPHA_MAX = math.atan(math.hypot(B.CX, max(B.CY, H - B.CY)) / B.FPX) * 1.02
B.ALPHA_IDX = (B.NA - 1) / B.ALPHA_MAX

FRAMES, ROW = 64, 8                     # design_blackhole.py reads the same
BOX = (106, 38, 214, 100)               # x, y, w, h: what may move
K = 4                                   # K x K samples a pixel
TURN = 0.50                             # how much of a circle the gas at radius 6 goes in one loop (3.2 s)
EXPO = 6.0
ROLL, BEAM, FALL = 0.0, 2.4, 2.7        # how far the picture is turned; how much brighter the gas is that comes towards us; how fast it dims outwards
HALO = 0.0                              # the light of the arch, repeated below the hole (not physics: there it is only a thin line)
GLOW = ((2.0, 0.22), (7.0, 0.30))      # the bloom around bright gas: (radius, strength)
ROUGH = 4.2                             # the contrast of the streaks
RING = (0.85, 0.0012)                   # the thin ring of light at the shadow: its strength and width (radians)
THIN = False                            # the outer edge of the disk lets the sky through
SKY = None                              # a function (x, y) -> (r, g, b) for the sky, instead of the plain haze


def paths(py):
    """Every sample of one row: ([(radius, azimuth, light)] where it meets the disk, the sky and ring light (r, g, b))."""
    row, cr, sr = [], math.cos(ROLL), math.sin(ROLL)
    for px in range(W):
        for s in range(K * K):
            sx = (px + (s % K + 0.5) / K - B.CX) / B.FPX
            sy = (B.CY - (py + (s // K + 0.5) / K)) / B.FPX
            sx, sy = sx * cr + sy * sr, sy * cr - sx * sr
            hits, light = trace(sx, sy, px + (s % K + 0.5) / K, py + (s // K + 0.5) / K)
            if HALO and sy < 0:
                hits += [(r, az, e * HALO) for r, az, e in trace(sx, -sy, None, None)[0] if math.cos(az) < 0]
            row.append((hits, light))
    return row


def trace(sx, sy, at_x, at_y):
    """One light path, sx and sy from the hole in units of the focal length -> ([(radius, azimuth, light)], light of the sky and the ring)."""
    rho = math.hypot(sx, sy) or 1e-9
    alpha = math.atan(rho)
    rs, n, esc, phi_inf, b = TAB[min(B.NA - 1, int(alpha * B.ALPHA_IDX + 0.5))]
    e2 = (-sy * B.SE / rho, sx / rho, sy * B.CE / rho)
    phi, left, hits = math.atan2(-B.SE, e2[2]) % math.pi, 1.0, []
    while phi < (n - 1) * B.STEP and left > 0.02:
        i, fr = int(phi / B.STEP), phi / B.STEP % 1.0
        r = rs[i] * (1 - fr) + rs[i + 1] * fr
        if B.R_IN <= r <= B.R_OUT:
            c, sn = math.cos(phi), math.sin(phi)
            x, y = r * (c * B.CE + sn * e2[0]), r * sn * e2[1]
            nt = b * math.sqrt(1.0 - 2.0 / r) / r
            nr = math.sqrt(max(0.0, 1.0 - nt * nt)) * (-1 if rs[i + 1] < rs[i] else 1)
            nx = -(nr * x / r + nt * (-sn * B.CE + c * e2[0]))
            ny = -(nr * y / r + nt * c * e2[1])
            v = math.sqrt(1.0 / (r - 2.0))
            g = math.sqrt(1.0 - 2.0 / r) / B.SQ0 * math.sqrt(1.0 - v * v) / (1.0 - v * (y / r * nx - x / r * ny))
            e = (B.R_IN / r) ** FALL * smooth(B.R_IN, B.R_IN + 0.7, r) * (1.0 - smooth(0.6 * B.R_OUT, B.R_OUT, r))
            if e > 1e-4:
                hits.append((r, math.atan2(y, x), left * 0.88 * e * g ** BEAM))
            left *= 1.0 - 0.88 * (1.0 - smooth(0.35 * B.R_OUT, 0.8 * B.R_OUT, r)) if THIN else 0.12
        phi += math.pi
    light = [0.0, 0.0, 0.0]
    if esc and left > 0.02:
        c, sn = math.cos(phi_inf), math.sin(phi_inf)
        d = (c * B.CE + sn * e2[0], sn * e2[1], c * B.SE + sn * e2[2])
        for x, y, z, br, tint in STARS.get(tuple(math.floor(v / CELL) for v in d), ()):
            cd = d[0] * x + d[1] * y + d[2] * z
            if cd > 0.99:
                v = br * math.exp(-2.0 * (1.0 - cd) * B.INV2S2) * 255.0 * left
                light = [p + v * q for p, q in zip(light, tint)]
        if SKY:
            light = [p + q * left for p, q in zip(light, SKY(at_x, at_y) if at_x is not None else light)]
        haze = 0.0 if SKY else 2.5 + 5.0 * noise(d[0] * 5 + 9, d[1] * 5 + 9, d[2] * 5 + 9) ** 2
        light = [p + haze * q * left for p, q in zip(light, (0.85, 0.8, 1.2))]
    da = alpha - B.ALPHA_C                                    # the photon ring: light that went around the hole
    if da > -0.0004:
        side = 0.62 + 0.38 * sx / rho
        v = side * (RING[0] * math.exp(-(max(da, 0.0) / RING[1]) ** 2) + 0.10 * math.exp(-(max(da, 0.0) / 0.011) ** 2))
        light = [p + v * q for p, q in zip(light, (255.0, 226.0, 178.0))]
    return hits, light


def gas(r, az, t):
    """The density of the gas, about 1, at loop time t (0 to 1)."""
    total = 0.0
    for age in (t, t - 1.0):
        a = az - 2 * math.pi * TURN * (6.0 / r) ** 1.5 * age
        c, s = math.cos(a), math.sin(a)
        n = 0.46 * (noise(1.5 * c + 20, 1.5 * s + 20, r * 1.15) - 0.5) + 0.36 * (noise(3.6 * c + 40, 3.6 * s + 40, r * 2.6 + 50) - 0.5)
        n += 0.26 * (noise(8.0 * c + 70, 8.0 * s + 70, r * 5.2 + 90) - 0.5)
        total += n * (1.0 - t if age >= 0 else t)
    total /= math.sqrt(t * t + (1.0 - t) ** 2)                       # the mix of two patterns is flatter: bring it back
    return math.exp(ROUGH * total)


def row_frames(py):
    """One row of every frame (bytes, 3 * W each), before the glow."""
    samples, out = paths(py), []
    for f in range(FRAMES):
        row = bytearray()
        for px in range(W):
            acc = [0.0, 0.0, 0.0]
            for hits, light in samples[px * K * K:(px + 1) * K * K]:
                i = sum(e * gas(r, az, f / FRAMES) for r, az, e in hits)
                c = B.ramp(1.0 - math.exp(-EXPO * i)) if i else (0.0, 0.0, 0.0)
                acc = [a + min(255.0, p + q) for a, p, q in zip(acc, c, light)]
            row += bytes(min(255, round(v / (K * K))) for v in acc)
        out.append(bytes(row))
    return out


def start():
    global TAB, STARS, CELL
    TAB = B.build_table()
    STARS, CELL = B.build_stars()


def quiet(x, y):
    """1 where text stands (the left side, the clock, the low row), fading to 0 around it."""
    side = 1.0 - max(0.0, x - 110.0) / 30.0
    clock = 1.0 - math.hypot(max(0.0, x - 197.0) / 16.0, max(0.0, y - 66.0) / 22.0)
    low = 1.0 - max(0.0, 148.0 - y) / 22.0
    return max(0.0, min(1.0, max(side, clock, low)))


def finish(job):
    """A whole frame: the glow around bright gas, then darker where the text stands."""
    raw, shade, cap = job
    im = Image.frombytes("RGB", (W, H), raw)
    bright = im.point(lambda v: max(0, v - 90))
    for radius, part in GLOW:
        im = ImageChops.screen(im, bright.filter(ImageFilter.GaussianBlur(radius)).point(lambda v, part=part: round(v * part)))
    px = bytearray(im.tobytes())
    for i in range(W * H):
        if shade[i] < 1.0 or cap[i] < 255:
            c = [v * shade[i] for v in px[3 * i:3 * i + 3]]
            lum = B.lum(c)
            k = min(1.0, cap[i] / lum) if lum else 1.0
            px[3 * i:3 * i + 3] = bytes(round(v * k) for v in c)
    return bytes(px)


def render():
    """-> the FRAMES finished pictures (320 x 172 RGB bytes)."""
    zone = [quiet(x + 0.5, y + 0.5) for y in range(H) for x in range(W)]
    shade, cap = [1.0 - 0.45 * z * z for z in zone], [255.0 - z * (255.0 - 66.0) for z in zone]
    order = random.Random(1).sample(range(H), H)                       # mixed, so all cores have the same amount to do
    with multiprocessing.Pool(initializer=start) as pool:
        rows = [r for _, r in sorted(zip(order, pool.map(row_frames, order, 1)))]
        return pool.map(finish, [(b"".join(r[f] for r in rows), shade, cap) for f in range(FRAMES)], 2)


def tidy(mask):
    """Drops the loose specks of a mask (they would make the moving part far larger than it looks)."""
    thick = mask.filter(ImageFilter.BoxBlur(3)).point(lambda v: 255 if v >= 70 else 0)
    return ImageChops.darker(mask, thick)


def save(done, box, name, least=3):
    """The background and the sheet of what moves (changes by more than `least` of 255) inside the box x, y, w, h."""
    Image.frombytes("RGB", (W, H), done[0]).save(os.path.join(ASSETS, name + ".png"), optimize=True)
    x0, y0, w, h = box
    moving = set()
    for d in done[1:]:
        moving |= {i for i in range(W * H) if any(abs(a - b) > least for a, b in zip(d[3 * i:3 * i + 3], done[0][3 * i:3 * i + 3]))}
    out = [i for i in moving if not (x0 <= i % W < x0 + w and y0 <= i // W < y0 + h)]
    print("%s: moving pixels %d, x %d-%d, y %d-%d; %d outside the box" % (name, len(moving), min(i % W for i in moving), max(i % W for i in moving),
                                                                        min(moving) // W, max(moving) // W, len(out)))
    sheet = Image.new("RGBA", (w * ROW, h * (FRAMES // ROW)), (0, 0, 0, 0))
    mask = Image.frombytes("L", (W, H), bytes(255 if i in moving else 0 for i in range(W * H))).crop((x0, y0, x0 + w, y0 + h))
    mask = tidy(mask)
    for f, d in enumerate(done):
        part = Image.frombytes("RGB", (W, H), d).crop((x0, y0, x0 + w, y0 + h))
        sheet.paste(part, (f % ROW * w, f // ROW * h), mask)
    sheet.save(os.path.join(ASSETS, name + "_disk.png"), optimize=True)


if __name__ == "__main__":
    save(render(), BOX, "blackhole")
