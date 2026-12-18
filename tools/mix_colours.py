#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Brings the moving pictures of the 3D themes down to the 254 colours a strip may have, so that they look as close as possible to the 65k colours of
the screen. Run it after a render tool has written its sheet (a few minutes, on up to 12 processor cores):

    python tools/mix_colours.py                 (all of them; strips that are done already are skipped)
    python tools/mix_colours.py cataclysm       (one: blackhole, cataclysm, shattered or shepherd)

For each strip: the 254 best colours for all of its pictures together (k-means), which brings most of the gain, then a light fixed 8 x 8 pattern of
neighbouring colours (after Yliluoma's ordered mixing; own code) that hides the steps in soft shadows. The pattern does not move, so still parts do
not flicker. The app would otherwise reduce the colours itself when it builds the theme: quicker, but further off."""
import multiprocessing
import os
import random
import sys

from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pc-app"))
from openzoom_app import design_blackhole as B, design_shepherd as P  # noqa: E402

COLOURS, STEPS, SAMPLE = 254, 16, 12000
REACH = 0.15                    # how much of the error so far the next colour of a mix makes up for: 1 = the exact average, but grainy, and a turning
                                # planet shimmers; 0 = no pattern, but a soft shadow gets an edge
PATTERN = [[sum(((x >> b ^ y >> b) & 1) << 5 - 2 * b | (y >> b & 1) << 4 - 2 * b for b in range(3)) * STEPS // 64 for x in range(8)] for y in range(8)]
SHEETS = {"blackhole": ("blackhole_disk.png", B.BOX, B.PARTS), "cataclysm": ("cataclysm_disk.png", B.CAT_BOX, B.CAT_PARTS),
          "shattered": ("shattered_disk.png", B.WORLD_BOX, B.WORLD_PARTS)}


def on_screen(c):
    """A colour as the screen shows it (RGB565)."""
    return tuple(round(v * top / 255) * 255 // top for v, top in zip(c, (31, 63, 31)))


def nearest(table, r, g, b):
    best, at = 1e30, 0
    for i, (x, y, z) in enumerate(table):
        d = (x - r) ** 2 + (y - g) ** 2 + (z - b) ** 2
        if d < best:
            best, at = d, i
    return at


def best_colours(count, most):
    """{colour: how often} -> the most colours that fit them best: grown by splitting the worst groups, then settled (k-means)."""
    rnd = random.Random(1)
    some = list(count) if len(count) <= SAMPLE else rnd.sample(list(count), SAMPLE)
    table, grow = [(128.0, 128.0, 128.0)], True
    settle = 0
    while settle < 6:
        groups = [[0.0, 0.0, 0.0, 0, 0.0] for _ in table]
        for c in some:
            i, n = nearest(table, *c), count[c]
            s, t = groups[i], table[i]
            for k in range(3):
                s[k] += c[k] * n
            s[3] += n
            s[4] += n * sum((a - b) ** 2 for a, b in zip(c, t))
        table = [(s[0] / s[3], s[1] / s[3], s[2] / s[3]) if s[3] else t for s, t in zip(groups, table)]
        if grow:
            worst = sorted(range(len(table)), key=lambda i: -groups[i][4])[:min(most - len(table), len(table) // 2 + 1)]
            for i in worst:
                if groups[i][4] > 0:
                    r, g, b = table[i]
                    table[i] = (r - 2, g - 2.5, b - 1.5)
                    table.append((r + 2, g + 2.5, b + 1.5))
            grow = len(table) < most and any(groups[i][4] > 0 for i in worst)
        else:
            settle += 1
    return sorted({on_screen(c) for c in table})


def mix(frames, at=(0, 0)):
    """The pictures (RGBA, one size) of a strip that stays at `at` on the screen -> the same with at most 254 colours. Unchanged when they have no more
    than that, or soft edges."""
    count = {}
    for im in frames:
        for n, c in im.getcolors(im.width * im.height):
            count[c] = count.get(c, 0) + n
    if any(0 < c[3] < 255 for c in count):
        return frames
    count = {c[:3]: n for c, n in count.items() if c[3]}
    if len(count) <= COLOURS:
        return frames
    table = best_colours(count, COLOURS)
    light = [0.30 * r + 0.59 * g + 0.11 * b for r, g, b in table]
    known = {}

    def recipe(c):
        """The 16 colours that stand for c, dark to light."""
        r, g, b = c
        er = eg = eb = 0
        out = []
        for _ in range(STEPS):
            i = nearest(table, r + er * REACH, g + eg * REACH, b + eb * REACH)
            out.append(i)
            x, y, z = table[i]
            er, eg, eb = er + r - x, eg + g - y, eb + b - z
        return [table[i] for i in sorted(out, key=light.__getitem__)]
    done = []
    for im in frames:
        raw, w = bytearray(im.tobytes()), im.width
        for i in range(0, len(raw), 4):
            if raw[i + 3]:
                c = raw[i], raw[i + 1], raw[i + 2]
                if c not in known:
                    known[c] = recipe(c)
                y, x = divmod(i // 4, w)
                raw[i:i + 3] = bytes(known[c][PATTERN[y + at[1] & 7][x + at[0] & 7]])
        done.append(Image.frombytes("RGBA", im.size, bytes(raw)))
    return done


def _job(job):
    key, size, raw, at = job
    return key, [im.tobytes() for im in mix([Image.frombytes("RGBA", size, r) for r in raw], at)]


def strips(name):
    """-> (file, [(strip on the screen: x, y, w, h), function frame -> its corner in the sheet)])"""
    if name == "shepherd":
        top, size = 0, dict(P.SHEET)["planet"]
        return P.SPRITES, [((194 + size // 2 * half, 37, size // 2, size), lambda f, half=half: (f * size + size // 2 * half, top)) for half in (0, 1)]
    file, (x, y, w, h), parts = SHEETS[name]
    out = []
    for (a, b, sw, sh), _ in B._moving(name, (x, y, w, h), parts):
        out.append(((a, b, sw, sh), lambda f, a=a, b=b: (f % B.ROW * w + a - x, f // B.ROW * h + b - y)))
    return os.path.join(B.ASSETS, file), out


def main(names):
    sheets, jobs = {}, []
    for name in names:
        path, parts = strips(name)
        sheets[name] = path, Image.open(path).convert("RGBA"), parts
        for i, ((x, y, w, h), corner) in enumerate(parts):
            cut = [sheets[name][1].crop((cx, cy, cx + w, cy + h)) for cx, cy in map(corner, range(B.FRAMES))]
            jobs.append(((name, i), (w, h), [im.tobytes() for im in cut], (x, y)))
    jobs.sort(key=lambda j: -len(j[2][0]))
    with multiprocessing.Pool(min(12, os.cpu_count() or 1)) as pool:
        for (name, i), raw in pool.imap_unordered(_job, jobs, 1):
            _, sheet, parts = sheets[name]
            (x, y, w, h), corner = parts[i]
            colours = set()
            for f, r in enumerate(raw):
                im = Image.frombytes("RGBA", (w, h), r)
                colours |= {c[:3] for _, c in im.getcolors(w * h) if c[3]}
                sheet.paste(im, corner(f))
            assert len(colours) <= COLOURS and all(on_screen(c) == c for c in colours)
            print("%s, strip %d: %d colours" % (name, i + 1, len(colours)), flush=True)
    for path, sheet, _ in sheets.values():
        sheet.save(path, optimize=True)


if __name__ == "__main__":
    main(sys.argv[1:] or [*SHEETS, "shepherd"])
