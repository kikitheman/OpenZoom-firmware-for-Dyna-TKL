"""The Black Hole picture design: a ray-traced black hole (tools/render_black_hole_disk.py, own code) whose glowing gas orbits in 64 full
pictures, with a ship falling in on a spiral. About 1.3 MB."""
import functools
import os

from PIL import Image

from . import screentheme as T
from .designkit import CENTRE, LEFT, design
from .designs import SANS, CLOCKF

ASSETS = os.path.join(os.path.dirname(__file__), "assets")
FRAMES, ROW = 64, 8                                    # the sheet, as tools/render_black_hole_disk.py writes it (colours: tools/mix_colours.py)
BOX = (106, 38, 214, 100)
WORLD_BOX, WORLD_PARTS = (12, 38, 308, 114), 7      # the same for tools/render_shattered_world.py
CAT_BOX, CAT_PARTS = (40, 23, 280, 128), 12          # the same for tools/render_cataclysm.py
PARTS = 4                                              # the disk is cut into upright strips, each with 254 colours of its own
SHIP, SHIP_BOX = 52, (136, 24, 184, 132)               # the ship's picture and where it spirals in (around the hole at 228, 90)


@functools.lru_cache(1)
def _ship_frames():
    """A white ship seen from above with a long blue engine flame. Its way in is always the same (screentheme._sprite_at), so every frame is
    turned the way it flies; farther in it gets smaller and a little redder. A dark seam around it keeps it clear of the bright disk."""
    import math
    from PIL import ImageDraw, ImageFilter
    w = T.Widget(T.T_SPRITE, w=SHIP_BOX[2], h=SHIP_BOX[3], fg=SHIP, bg=SHIP, flags=T.S_INFALL | T.S_FINE, dec=1, warn=FRAMES, aperiod=1)
    way = {}                                                                    # the frame -> a place on the way (speed 1: 2400 steps a fall)
    for t in range(0, 4800, 4):
        x, y, f = T._sprite_at(w, 0, t)
        if x != -10000:
            way.setdefault(f, []).append((t, x, y))
    k, out, heading = 10, [], 0.0
    for f in range(FRAMES):
        if f in way and f + 1 in way:
            _, x0, y0 = min(way[f])
            _, x1, y1 = min(way[f + 1])
            heading = math.atan2(y1 - y0, x1 - x0)
        t = f / (FRAMES - 1)
        size, red = 1.0 - 0.72 * t ** 1.3, 0.55 * t
        ca, sa = math.cos(heading), math.sin(heading)
        im = Image.new("RGBA", (SHIP * k, SHIP * k), (0, 0, 0, 0))

        def part(points, colour, blur=0.0, alpha=1.0):
            m = Image.new("L", im.size, 0)
            ImageDraw.Draw(m).polygon([((SHIP / 2 + (x * ca - y * sa) * size) * k, (SHIP / 2 + (x * sa + y * ca) * size) * k) for x, y in points], fill=round(255 * alpha))
            if blur:
                m = m.filter(ImageFilter.GaussianBlur(blur * size * k))
            to = (colour[0], colour[1] * 0.55, colour[2] * 0.40)               # its light arrives redder
            layer = Image.new("RGBA", im.size, tuple(round(a + (b - a) * red) for a, b in zip(colour, to)) + (0,))
            layer.putalpha(m)
            im.alpha_composite(layer)
        hull = [(15, 0), (11, -2.2), (3, -3.2), (-2, -4), (-8, -11), (-11, -11), (-9, -3.6), (-10, 0), (-9, 3.6), (-11, 11), (-8, 11), (-2, 4), (3, 3.2), (11, 2.2)]
        part([(x * 1.16 + (1 if x > 0 else -1), y * 1.16) for x, y in hull], (4, 6, 14), 0.9, 0.95)
        part([(-9, -2.6), (-24, 0), (-9, 2.6)], (50, 130, 255), 1.6, 1.0)        # the flame, blue around white
        part([(-9, -2.0), (-18, 0), (-9, 2.0)], (150, 215, 255), 0.7)
        part([(-9, -1.2), (-13.5, 0), (-9, 1.2)], (255, 255, 255), 0.3)
        lit = 0.5 - 0.5 * math.cos(heading)                                     # which side faces the light (above)
        one, two = [tuple(round(c * v) for c in (246, 249, 255)) for v in (1.0 - 0.34 * lit, 0.66 + 0.34 * lit)]
        for sign, colour in ((1, one), (-1, two)):
            side = 1 if sign > 0 else -1
            part([(x, -y * side) for x, y in ((-2, 3.4), (-8, 11), (-11, 11), (-9, 3), (-9, 0))], tuple(round(c * 0.86) for c in colour))                # wing
            part([(x, -y * side) for x, y in ((-8, 11), (-11, 11), (-10.4, 8.4), (-6, 8.4))], (255, 96, 40))                                        # its tip
            part([(x, -y * side) for x, y in ((15, 0), (11, 2.2), (3, 3.2), (-2, 4), (-9, 3.6), (-10, 0))], colour)                               # hull
        part([(10, 0), (7.5, -1.3), (4, -1.5), (3, 0), (4, 1.5), (7.5, 1.3)], (24, 70, 140))                                                     # canopy
        part([(9, -0.3), (7.3, -1.0), (4.6, -1.0), (4.4, -0.3)], (170, 220, 255))
        part([(1, -0.5), (-8, -0.5), (-8, 0.5), (1, 0.5)], (150, 160, 182))
        out.append(im.convert("RGBa").resize((SHIP, SHIP), Image.BOX).convert("RGBA"))          # averaged with the edges in mind
    return out


@functools.lru_cache(2)
def _picture(name):
    with Image.open(os.path.join(ASSETS, name + ".png")) as im:
        return T.picture(im.convert("RGB"))


@functools.lru_cache(2)
def _moving(name, box, parts):
    """-> [(box, frames)]: the strips of the moving part, each cut to the pixels that move."""
    with Image.open(os.path.join(ASSETS, name + "_disk.png")) as sheet:
        x, y, w, h = box
        whole = [sheet.crop((f % ROW * w, f // ROW * h, f % ROW * w + w, f // ROW * h + h)) for f in range(FRAMES)]
    left, _, right, _ = whole[0].getchannel("A").getbbox()
    out = []
    for p in range(parts):
        a, b = left + (right - left) * p // parts, left + (right - left) * (p + 1) // parts
        _, top, _, low = whole[0].crop((a, 0, b, h)).getchannel("A").getbbox()
        out.append(((x + a, y + top, b - a, low - top), [im.crop((a, top, b, low)) for im in whole]))
    return out


@design("Black Hole", text="#f0e4d4", dim="#b09a82", back=("#000000", "#1a0c06"), accent="#ffb060", caps="#ffb060")
def black_hole(k):
    k.pic = _picture("blackhole")
    k.motion("twinkle", "#ffffff", 14, 1, box=(0, 0, 320, 150), second="#ffd8b0")
    for box, frames in _moving("blackhole", BOX, PARTS):
        k.sprite(frames, {}, "spin", box=box, pace=1)
    k.sprite(_ship_frames(), {}, "infall", 1, 9, box=SHIP_BOX)              # 13 seconds from the rim to the hole
    k.rows(SANS, 14, 110, 157, 12, 308, conn="#ffb060", date="#e6d8c8", value="#ffffff", battery="#f0e4d4", label="#b09a82", caps=("#000000", "#ffb060"))
    k.clock(104, 34, 190, 62, CLOCKF, CENTRE, "#ffffff", big=(34, 78))


@design("Shattered World", text="#f0e4d4", dim="#b09a82", back=("#000000", "#1a0c06"), accent="#ffb060", caps="#ffb060")
def shattered_world(k):
    """The hole tears a planet apart: its crust cracks open and the pieces fall in (all drawn by tools/render_shattered_world.py)."""
    k.pic = _picture("shattered")
    k.motion("twinkle", "#ffffff", 12, 1, box=(0, 0, 320, 84), second="#ffd8b0")
    for box, frames in _moving("shattered", WORLD_BOX, WORLD_PARTS):
        k.sprite(frames, {}, "spin", box=box, pace=1)
    k.rows(SANS, 14, 134, 157, 12, 308, conn="#ffb060", date="#e6d8c8", value="#ffffff", battery="#f0e4d4", label="#b09a82", caps=("#000000", "#ffb060"))
    k.clock(104, 34, 190, 62, CLOCKF, CENTRE, "#ffffff", big=(34, 78))


@design("Lone Black Hole", text="#f0e4d4", dim="#b09a82", back=("#000000", "#1a0c06"), accent="#ffb060", caps="#ffb060")
def lone_black_hole(k):
    """Only the hole and its orbiting gas, with distant stars that twinkle around it, none in front of the disk."""
    k.pic = _picture("blackhole")
    for box, count in (((0, 0, 118, 172), 16), ((118, 0, 202, 42), 14), ((118, 134, 202, 38), 10)):
        k.motion("twinkle", "#dfe8ff", count, 1, 8, box=box, second="#ffe0b8")
    k.motion("twinkle", "#ffffff", 5, 2, 5, box=(0, 0, 118, 172), second="#b8d0ff")          # a few nearer ones
    k.motion("twinkle", "#ffffff", 3, 2, 5, box=(118, 0, 202, 40), second="#b8d0ff")
    for box, frames in _moving("blackhole", BOX, PARTS):
        k.sprite(frames, {}, "spin", box=box, pace=1)
    k.rows(SANS, 14, 110, 157, 12, 308, conn="#ffb060", date="#e6d8c8", value="#ffffff", battery="#f0e4d4", label="#b09a82", caps=("#000000", "#ffb060"))
    k.clock(104, 34, 190, 62, CLOCKF, CENTRE, "#ffffff", big=(34, 78))


@design("Cataclysm", text="#f4ece2", dim="#c09a7c", back=("#05060c", "#1a100c"), accent="#ff9a4a", caps="#ff9a4a")
def cataclysm(k):
    """A tilted hole in its ring of light, a molten asteroid breaking up towards it and a ship getting away (tools/render_cataclysm.py)."""
    k.pic = _picture("cataclysm")
    k.motion("twinkle", "#e8f0ff", 12, 1, 8, box=(0, 0, 150, 92), second="#ffe0c0")
    k.motion("twinkle", "#e8f0ff", 7, 1, 8, box=(110, 144, 210, 28), second="#ffe0c0")
    for box, frames in _moving("cataclysm", CAT_BOX, CAT_PARTS):
        k.sprite(frames, {}, "spin", box=box, pace=1)
    k.rows(SANS, 14, 84, 157, 12, 308, conn="#ff9a4a", date="#f4f0ea", value="#ece6e2", battery="#f4f0ea", label="#c8a488", caps=("#120a04", "#ff9a4a"), mid_at=LEFT)
    k.clock(12, 22, 174, 55, CLOCKF, LEFT, "#ffffff")
