#!/usr/bin/env python3
"""Offline Schwarzschild black hole renderer -> 320x172 paletted PNG (OpenZoom screen theme asset).

Method (all own code, PIL only, deterministic, no numpy, no network):
  * Units G = c = M = 1.  Camera at r0 = 40 M, elevated 13 deg above the disk plane
    (inclination 77 deg), looking at the hole.  A pixel gives a ray angle alpha from the
    hole direction; the impact parameter is b = r0 sin(alpha) / sqrt(1 - 2/r0).
  * Every null geodesic stays in one plane; in it u = 1/r obeys d2u/dphi2 = -u + 3u^2.
    That orbit depends only on alpha, so it is integrated once (RK4) for a table of 4000
    alphas and stored as r(phi).  Rays are then solved per pixel by table lookup:
    the orbit plane meets the disk plane along a line, so disk crossings happen at
    phi = phi0 + k*pi (k = 0 primary image, 1 lensed secondary, 2.. photon-ring images).
  * Capture (u > 1/2) = black shadow.  Escape = sky lookup of a procedural star field in
    the asymptotic direction, so stars are lensed (Einstein-ring-like).
  * Disk: thin, Keplerian (v = sqrt(1/(r-2))), emission ~ r^-2.2; observed intensity
    ~ g^3 with the full redshift/Doppler factor g (gravitational + transverse + beaming).
    The right-hand side approaches the camera and is therefore much brighter.
  * A thin photon ring is added analytically at the critical impact parameter 3*sqrt(3).
  * 2x2 supersampling.  Tone-mapped disk intensity is quantised into 8 brightness groups.

Palette layout (the firmware depends on it):
  index 0..55    static colours (0 = pure black shadow, 1-6 space, 7-22 stars,
                 23-38 photon ring, 39-55 dim outer disk haze)
  index 56..255  cycling disk: 56 + g*25 + p, g = 0..7 brightness, p = 0..24 periodic phase
                 p = round(25*(3*azimuth/(2*pi) + 0.35*radius_in_M)) mod 25
  Palette (g,p) = level-g colour * (1 + 0.18 sin(2 pi p/25)) with a hue shift toward
  red (dark phase) / white (bright phase); p=24 flows seamlessly into p=0.
"""
import math
import os
import random
import sys
import time
from array import array

from PIL import Image

W, H = 320, 172
CX, CY = 232.0, 94.0
R0 = 40.0
ELEV = math.radians(10.5)
SHADOW_PX = 24.0
R_IN, R_OUT = 4.0, 22.0
STEP = 0.01
NA = 4000
BC = 3.0 * math.sqrt(3.0)
SQ0 = math.sqrt(1.0 - 2.0 / R0)
ALPHA_C = math.asin(BC * SQ0 / R0)
FPX = SHADOW_PX / math.tan(ALPHA_C)          # focal length in pixels
ALPHA_MAX = math.atan(math.hypot(CX, max(CY, H - CY)) / FPX) * 1.02
ALPHA_IDX = (NA - 1) / ALPHA_MAX
SE, CE = math.sin(ELEV), math.cos(ELEV)
EXPO = float(os.environ.get("BH_EXPO", "5.5"))
GP = float(os.environ.get("BH_GP", "2.2"))
THR = 0.075                                  # tone below this -> static haze
NPH = 25
NG = 8                                       # brightness groups of the disk; BASE + NG * NPH <= 256
BASE = 56
CAP = 84.0                                   # brightest luminance inside the protected dark areas

# ---------------------------------------------------------------- colour ramps
_RAMP = [(0.0, (0, 0, 0)), (0.06, (50, 8, 3)), (0.25, (150, 40, 8)),
         (0.5, (235, 110, 25)), (0.75, (255, 180, 80)), (1.0, (255, 240, 215))]


def ramp(t):
    t = max(0.0, min(1.0, t))
    for i in range(len(_RAMP) - 1):
        t0, c0 = _RAMP[i]
        t1, c1 = _RAMP[i + 1]
        if t <= t1:
            f = (t - t0) / (t1 - t0)
            return tuple(c0[k] + (c1[k] - c0[k]) * f for k in range(3))
    return _RAMP[-1][1]


def group_t(g):
    return THR + (1.0 - THR) * ((g + 0.5) / NG) ** 0.9


def disk_colour(g, p):
    m = math.sin(2.0 * math.pi * p / NPH)
    r, gg, b = ramp(group_t(g))
    k = 1.0 + 0.18 * m
    r *= k
    gg *= k * (1.0 + 0.10 * m)
    b *= k * (1.0 + 0.22 * m)
    return tuple(max(0, min(255, int(round(v)))) for v in (r, gg, b))


def lum(c):
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def build_palette():
    pal = [(0, 0, 0)] * 256
    for i, v in enumerate((2, 4, 6, 9, 12, 16)):                  # 1..6 space
        pal[1 + i] = (int(v * 0.8), int(v * 0.9), int(v * 1.15))
    for i in range(8):                                            # 7..14 white stars
        v = 18.0 * (250.0 / 18.0) ** (i / 7.0)
        pal[7 + i] = (int(v * 0.96), int(v * 0.98), int(v))
    for i, v in enumerate((60, 110, 170, 230)):                   # 15..18 warm
        pal[15 + i] = (v, int(v * 0.88), int(v * 0.70))
    for i, v in enumerate((60, 110, 170, 230)):                   # 19..22 cool
        pal[19 + i] = (int(v * 0.75), int(v * 0.87), v)
    for i in range(16):                                           # 23..38 photon ring
        s = (i + 1) / 16.0
        pal[23 + i] = (int(255 * s ** 0.9), int(225 * s ** 1.05), int(175 * s ** 1.25))
    for i in range(17):                                           # 39..55 haze
        t = THR * (i + 1) / 17.0
        pal[39 + i] = tuple(int(v) for v in ramp(t))
    for g in range(NG):
        for p in range(NPH):
            pal[BASE + g * NPH + p] = disk_colour(g, p)
    return pal


# ---------------------------------------------------------------- geodesic table
def build_table():
    tab = []
    for ia in range(NA):
        alpha = max(1e-6, ia / ALPHA_IDX)
        b = R0 * math.sin(alpha) / SQ0
        u = 1.0 / R0
        w = math.sqrt(max(0.0, 1.0 / (b * b) - u * u + 2.0 * u ** 3))
        rs = array('f', [R0])
        esc = False
        h = STEP
        for _ in range(1500):
            k1u = w
            k1w = -u + 3.0 * u * u
            u2 = u + 0.5 * h * k1u
            w2 = w + 0.5 * h * k1w
            k2u = w2
            k2w = -u2 + 3.0 * u2 * u2
            u3 = u + 0.5 * h * k2u
            w3 = w + 0.5 * h * k2w
            k3u = w3
            k3w = -u3 + 3.0 * u3 * u3
            u4 = u + h * k3u
            w4 = w + h * k3w
            k4u = w4
            k4w = -u4 + 3.0 * u4 * u4
            u += h * (k1u + 2 * k2u + 2 * k3u + k4u) / 6.0
            w += h * (k1w + 2 * k2w + 2 * k3w + k4w) / 6.0
            if u >= 0.5:
                break
            rs.append(1.0 / u)
            if u < 1.0 / 90.0 and w < 0:
                esc = True
                break
        n = len(rs)
        phi_end = (n - 1) * h
        phi_inf = phi_end + math.asin(min(1.0, b * u)) if esc else 0.0
        tab.append((rs, n, esc, phi_inf, b))
    return tab


# ---------------------------------------------------------------- star field
def build_stars():
    rnd = random.Random(20260117)
    cell = 0.0135
    grid = {}
    for _ in range(2000):
        z = rnd.uniform(-1, 1)
        a = rnd.uniform(0, 2 * math.pi)
        s = math.sqrt(1 - z * z)
        x, y = s * math.cos(a), s * math.sin(a)
        br = 0.10 + 0.90 * rnd.random() ** 5
        kind = rnd.random()
        tint = (1.0, 1.0, 1.0) if kind < 0.6 else ((1.0, 0.86, 0.66) if kind < 0.8 else (0.72, 0.86, 1.0))
        star = (x, y, z, br, tint)
        cx, cy, cz = int(math.floor(x / cell)), int(math.floor(y / cell)), int(math.floor(z / cell))
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    grid.setdefault((cx + dx, cy + dy, cz + dz), []).append(star)
    return grid, cell


SIG = 0.0042
INV2S2 = 1.0 / (2 * SIG * SIG)

BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]


def zone(x, y):
    """0..1: 1 inside protected dark areas (clock, left third, bottom)."""
    z = 0.0
    # left third
    d = max(0.0, x - 109.5)
    z = max(z, 1.0 - d / 30.0)
    # top-centre band
    dx = max(0.0, 90.0 - x, x - 229.5)
    dy = max(0.0, y - 69.5)
    z = max(z, 1.0 - math.hypot(dx, dy) / 30.0)
    # bottom rows
    d = max(0.0, 148.5 - y)
    z = max(z, 1.0 - d / 24.0)
    return max(0.0, min(1.0, z))


def phase(az, r):
    """The place (0 .. NPH-1) in the colour ramp of a disk point: what makes the colour cycling look like rotation."""
    return int(round(NPH * (3.0 * az / (2 * math.pi) + 0.35 * r))) % NPH


def main():
    t_start = time.time()
    here = os.path.dirname(os.path.abspath(__file__))
    out = os.environ.get("BH_OUT") or os.path.join(here, "..", "pc-app", "openzoom_app", "assets", "blackhole.png")
    pal = build_palette()
    tab = build_table()
    print("table built %.1fs" % (time.time() - t_start))
    grid, cell = build_stars()
    gmax_lum = []
    for g in range(NG):
        gmax_lum.append(max(lum(pal[BASE + g * NPH + p]) for p in range(NPH)))
    static = [(i, pal[i]) for i in range(56)]

    offs = (-0.25, 0.25)
    pixels = [0] * (W * H)
    ring_amp = 0.9
    for py in range(H):
        for px in range(W):
            I_sum = 0.0
            best_w = 0.0
            best_az = 0.0
            best_r = 0.0
            sr = sg = sb = 0.0
            for oy in offs:
                for ox in offs:
                    sx = (px + 0.5 + ox - CX) / FPX
                    sy = (CY - (py + 0.5 + oy)) / FPX
                    rho = math.hypot(sx, sy)
                    alpha = math.atan(rho)
                    ia = int(alpha * ALPHA_IDX + 0.5)
                    if ia >= NA:
                        ia = NA - 1
                    rs, n, esc, phi_inf, b = tab[ia]
                    inv_rho = 1.0 / rho
                    e2z = sy * CE * inv_rho
                    phi0 = math.atan2(-SE, e2z) % math.pi
                    T = 1.0
                    phi = phi0
                    phi_last = (n - 1) * STEP
                    while phi < phi_last and T > 0.04:
                        fi = phi / STEP
                        i0 = int(fi)
                        fr = fi - i0
                        r = rs[i0] * (1 - fr) + rs[i0 + 1] * fr
                        if R_IN <= r <= R_OUT:
                            cph, sph = math.cos(phi), math.sin(phi)
                            px3 = r * (cph * CE - sph * sy * SE * inv_rho)
                            py3 = r * sph * sx * inv_rho
                            az = math.atan2(py3, px3)
                            # photon direction (physical = -traced)
                            nt = b * math.sqrt(1.0 - 2.0 / r) / r
                            nr = math.sqrt(max(0.0, 1.0 - nt * nt))
                            if rs[i0 + 1] < rs[i0]:
                                nr = -nr
                            # unit vectors
                            rx, ry = px3 / r, py3 / r
                            e1x, e1z = CE, SE
                            e2x, e2y = -sy * SE * inv_rho, sx * inv_rho
                            tx = -sph * e1x + cph * e2x
                            ty = cph * e2y
                            nx = -(nr * rx + nt * tx)
                            ny = -(nr * ry + nt * ty)
                            vk = math.sqrt(1.0 / (r - 2.0))
                            vn = vk * (ry * nx - rx * ny)
                            gam = 1.0 / math.sqrt(1.0 - vk * vk)
                            gf = math.sqrt(1.0 - 2.0 / r) / SQ0 / (gam * (1.0 - vn))
                            emis = (R_IN / r) ** 3.0
                            x_in = (r - R_IN) / 0.6
                            if x_in < 1.0:
                                emis *= x_in * x_in * (3 - 2 * x_in)
                            x_out = (r - 0.7 * R_OUT) / (0.3 * R_OUT)
                            if x_out > 0.0:
                                emis *= 1.0 - x_out * x_out * (3 - 2 * x_out)
                            alp = 0.9
                            c = T * alp * emis * gf ** GP
                            I_sum += c
                            if c > best_w:
                                best_w = c
                                best_az = az
                                best_r = r
                            T *= 1.0 - alp
                        phi += math.pi
                    # sky
                    if esc and T > 0.04:
                        pf = phi_inf
                        cph, sph = math.cos(pf), math.sin(pf)
                        e2x, e2y, e2zz = -sy * SE * inv_rho, sx * inv_rho, sy * CE * inv_rho
                        dx_ = cph * CE + sph * e2x
                        dy_ = sph * e2y
                        dz_ = cph * SE + sph * e2zz
                        key = (int(math.floor(dx_ / cell)), int(math.floor(dy_ / cell)), int(math.floor(dz_ / cell)))
                        lst = grid.get(key)
                        s_r = s_g = s_b = 0.0
                        if lst:
                            for (x, y, z, br, tint) in lst:
                                cd = dx_ * x + dy_ * y + dz_ * z
                                if cd > 0.99:
                                    th2 = 2.0 * (1.0 - cd)
                                    v = br * math.exp(-th2 * INV2S2) * 255.0
                                    s_r += v * tint[0]
                                    s_g += v * tint[1]
                                    s_b += v * tint[2]
                        bg = 2.0 + 2.0 * (0.5 - sy * 3)
                        s_r += bg * 0.8
                        s_g += bg * 0.9
                        s_b += bg * 1.15
                        sr += s_r * T
                        sg += s_g * T
                        sb += s_b * T
                    # photon ring (static glow just outside the critical alpha)
                    da = alpha - ALPHA_C
                    ringv = 0.0
                    if da > -0.0004:
                        side = 0.62 + 0.38 * sx * inv_rho
                        ringv = ring_amp * side * math.exp(-(max(da, 0.0) / 0.0013) ** 2)
                        ringv += 0.10 * side * math.exp(-(max(da, 0.0) / 0.010) ** 2)
                        if da < 0:
                            ringv *= math.exp(-(da / 0.0004) ** 2)
                    sr += ringv * 255.0
                    sg += ringv * 228.0
                    sb += ringv * 178.0
            z = zone(px + 0.5, py + 0.5)
            I_mean = I_sum * 0.25 * (1.0 - 0.85 * z * z)
            t = 1.0 - math.exp(-EXPO * I_mean)
            cap_lum = 255.0 - z * (255.0 - CAP)
            bay = BAYER[py & 3][px & 3] / 16.0 - 0.47
            if t >= THR:
                gf_ = NG * ((t - THR) / (1.0 - THR)) ** (1.0 / 0.9) - 0.5
                g = int(math.floor(gf_ + 0.5 + bay * 0.8))
                g = max(0, min(NG - 1, g))
                while g >= 0 and gmax_lum[g] > cap_lum:
                    g -= 1
                if g >= 0:
                    ph = phase(best_az, best_r)
                    pixels[py * W + px] = BASE + g * NPH + ph
                    continue
                t = THR * 0.9
            # static
            r_, g_, b_ = sr * 0.25, sg * 0.25, sb * 0.25
            hz = ramp(t)
            r_ += hz[0]
            g_ += hz[1]
            b_ += hz[2]
            L = lum((r_, g_, b_))
            if L < 24.0:
                d = bay * 3.0
                r_ += d
                g_ += d
                b_ += d
            if L > cap_lum:
                k = cap_lum / L
                r_ *= k
                g_ *= k
                b_ *= k
            best_i = 0
            best_d = 1e18
            for i, c in static:
                dd = (c[0] - r_) ** 2 + (c[1] - g_) ** 2 + (c[2] - b_) ** 2
                if dd < best_d:
                    best_d = dd
                    best_i = i
            if lum(pal[best_i]) > cap_lum + 1:
                # pick darkest acceptable neighbour: fall back to black
                best_i = 0
            pixels[py * W + px] = best_i
        if py % 20 == 0:
            print("row %d  %.0fs" % (py, time.time() - t_start))
            sys.stdout.flush()

    img = Image.new('P', (W, H))
    flat = []
    for c in pal:
        flat.extend(c)
    img.putpalette(flat)
    img.putdata(pixels)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    img.save(out, optimize=False)
    st = sum(1 for v in pixels if v < BASE)
    print("static pixels %d, disk pixels %d, max index %d" % (st, len(pixels) - st, max(pixels)))
    print("saved", os.path.abspath(out), "%.1fs" % (time.time() - t_start))


if __name__ == "__main__":
    main()
