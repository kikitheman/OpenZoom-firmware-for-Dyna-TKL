"""The "Shepherd Moon" outer space design: a ringed gas giant that turns, its cratered moon swinging across the rings, and tumbling 3D
rocks at three depths over twinkling stars. The largest of the designs: 64 pictures of every object, about 1.8 MB.

All artwork is ray-cast by tools/render_shepherd.py (own code): assets/shepherd.png (the background) and
assets/shepherd_sprites.png (everything that turns)."""
import functools
import os

from PIL import Image

from . import screentheme as T
from .designkit import LEFT, design
from .designs import SANS, CLOCKF

ASSET = os.path.join(os.path.dirname(__file__), "assets", "shepherd.png")
SPRITES = os.path.join(os.path.dirname(__file__), "assets", "shepherd_sprites.png")
SHEET = (("planet", 108), ("near", 96), ("moon", 64), ("mid", 44), ("far", 24))      # name, size: the sheet's rows (tools/render_shepherd.py)
FRAMES = 64


@functools.lru_cache(8)
def _frames(name, half=None):
    with Image.open(SPRITES) as sheet:
        y = 0
        for n, size in SHEET:
            if n == name:
                x, w = (0, size) if half is None else (half * size // 2, size // 2)
                return [sheet.crop((i * size + x, y, i * size + x + w, y + size)) for i in range(FRAMES)]
            y += size


@functools.lru_cache(1)
def _picture():
    with Image.open(ASSET) as im:
        return T.picture(im.convert("RGB"))


def _box(name, top):
    """The band (x, y, w, h) for one rock drifting across with its top near `top`. The screen picks the height inside the band
    from a fixed number of the copy (screentheme._sprite_at) and sways it 6 pixels either way: take a band where neither cuts it."""
    size = dict(SHEET)[name]
    r = 2654435761
    a = (r ^ r >> 15) & 0xFFFF
    spare = next(n for n in range(12, 173 - size) if 6 <= a % (n + 1) <= n - 6)
    return 0, max(0, min(172 - size - spare, top - a % (spare + 1))), 320, size + spare


@design("Shepherd Moon", text="#f4efe6", dim="#a8aec8", back=("#05060f", "#12142a"), accent="#e8b478", caps="#e8b478")
def shepherd_moon(k):
    k.pic = _picture()
    k.motion("twinkle", "#e8eeff", 9, 1, 10, box=(0, 0, 190, 150), second="#ffd8b0")
    k.motion("drift", "#8a80a8", 3, 1, 8, box=(8, 104, 150, 44))
    for half in (0, 1):                                # the planet turns 20 times a second, once around in 19 s; each half has colours of its own
        k.sprite(_frames("planet", half), {}, "spin", box=(194 + 54 * half, 37, 54, 108), pace=1)
    k.sprite(_frames("far"), {}, "float", 1, 3, box=_box("far", 12), pace=1)           # far: small, dim and slow, above the planet
    k.sprite(_frames("moon"), {}, "patrol", 1, 2, box=(150, 71, 166, 78), pace=2)               # the moon swings across in front of the rings
    k.sprite(_frames("mid"), {}, "float", 1, 5, box=_box("mid", 84), pace=1)
    k.sprite(_frames("near"), {}, "float", 1, 8, box=_box("near", 60), pace=1)         # near: large and quick
    k.rows(SANS, 14, 94, 157, 12, 308, conn="#e8b478", date="#e4e2ec", value="#ffffff", battery="#f4efe6", label="#a8aec8",
           caps=("#120a04", "#e8b478"), mid_at=LEFT)
    k.clock(12, 24, 174, 58, CLOCKF, LEFT, "#f8f4ec")
