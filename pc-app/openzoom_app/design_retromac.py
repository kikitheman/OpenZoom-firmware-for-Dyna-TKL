"""The Retro Desk picture design (own artwork, drawn by the code here; see designs.py)."""
import math, random
from PIL import Image, ImageDraw, ImageFilter
from .designkit import CENTRE, HEIGHT, LEFT, RIGHT, SS, WIDTH, design, mix
from .designs import solid, blob, frost, band, grain, vignette, stars, line, wv, lift, hill, rimmed, SANS, CLOCKF


def _cup(wing):
    """A takeaway coffee cup with a pair of little wings (wing = 0 up, 1 level, 2 down), 25 x 13."""
    W, H = 25, 13
    g = [["."] * W for _ in range(H)]
    rows = {4: (7, "kkkkkkkkkkk"), 5: (8, "kdddddddk"), 6: (8, "kbbbbbbbk"), 7: (8, "kbbbbbbbk"), 8: (8, "kbbbbbbbk"),
            9: (8, "kcccccccK".replace("K", "k")), 10: (9, "kcccccK".replace("K", "k")), 11: (10, "kkkkk")}
    for y, (x0, r) in rows.items():
        for i, ch in enumerate(r):
            g[y][x0 + i] = ch
    L = [
        ["ww......", "wgw.....", "wwgw....", ".wwgww..", "..wwgww.", "...wwwww", "....wwww", ".....www", "......ww"],
        ["........", "........", "........", "........", "........", "ggwwwwww", "wwwwwwww", ".gwwwwww", "..ggwwww", "....gggg"],
        ["........", "........", "........", "........", "........", "........", "....wwww", "...wwwww", "..wwwwww", ".wwwggww", "wgwg....", "ww.g....", "w......."],
    ][wing]
    for y, r in enumerate(L):
        for x, ch in enumerate(r):
            if ch != ".":
                g[y][x] = ch
                g[y][W - 1 - x] = ch
    return "\n".join("".join(r) for r in g)


CUP = [_cup(0), _cup(1), _cup(2), _cup(1)]
CUP_LEG = {"k": "#14302f", "d": "#6a5236", "b": "#c9a36a", "c": "#f4ecd8", "w": "#f2f6f0", "g": "#9ab8b4"}

FLOPPY = """
kkkkkkkkkkkk...
kssssssssssbk..
kssskksssssbbk.
kssskksssssbbk.
kssssssssssbbk.
kbbbbbbbbbbbbk.
kbwwwwwwwwwwbk.
kbwwwwwwwwwwbk.
kbwkkkkkkkwwbk.
kbwwwwwwwwwwbk.
kbwkkkkkkkwwbk.
kbwwwwwwwwwwbk.
kbbbbbbbbbbbbk.
kkkkkkkkkkkkkk.
""".replace("kkkkkkkkkkkk...", "kkkkkkkkkkkkkk.").strip("\n")
FLOPPY_LEG = {"k": "#14302f", "s": "#aeb8b6", "b": "#2a5f9a", "w": "#f2ecd8"}

ARROW = """
k.........
kk........
kwk.......
kwwk......
kwwwk.....
kwwwwk....
kwwwwwk...
kwwwwwwk..
kwwwwwwwk.
kwwwwwkkkk
kwwkwwk...
kwk.kwwk..
kk..kwwk..
k....kwwk.
.....kkk..
"""
ARROW_LEG = {"k": "#14302f", "w": "#fbf7ea"}

HOURGLASS = ("kkkkkkkkk\n.ksssssk.\n.ksssssk.\n..ksssk..\n...ksk...\n....s....\n...kgk...\n..kgggk..\n.kgsssgk.\nkkkkkkkkk",
             "kkkkkkkkk\n.kgggggk.\n.kgsssgk.\n..kgggk..\n...kgk...\n....s....\n...ksk...\n..ksssk..\n.ksssssk.\nkkkkkkkkk")
HOUR_LEG = {"k": "#14302f", "s": "#f0c466", "g": "#cfe8e4"}

PLANE = """
..............ww....
........wwwwwwwww...
....wwwwwwwwwwwwgg..
wwwwwwwwwwwggggggggg
...ggggggggggggggg..
........ggggggg.....
""".strip("\n")
PLANE_LEG = {"w": "#fbf7ea", "g": "#a9c7c2"}

BLOCK = ("wwwwww\n" * 10).strip("\n")
BLANK = ("......\n" * 10).strip("\n")
BLOCK_LEG = {"w": "#f2ecd8"}


@design("Retro Desk", text="#f6f0dc", dim="#a9d0c8", back=("#1d7a78", "#145e60"), accent="#ffd88a", caps="#ffd88a")
def retro_desk(k):
    im = k.gradient([(0, "#238482"), (0.5, "#1a6e6e"), (1, "#124f54")], 90)
    im = k.glow(im, 160, 86, 130, "#3ea3a0", 0.35)
    # a quiet dotted lattice on the desktop, the way old desktops were patterned
    d = ImageDraw.Draw(im)
    for y in range(30, 172, 4):
        for x in range((y // 4 % 2) * 2, 320, 4):
            d.rectangle([x * SS, y * SS, (x + 1) * SS - 1, (y + 1) * SS - 1], fill="#2a8e8a")
    # ghost window behind the clock
    win = (14, 34, 292, 114)
    im = k.panel(im, win[0] + 1, win[1] + 3, win[2], win[3], 5, "#082a2c", alpha=0.35)
    im = k.panel(im, *win, 5, "#0d3c3f", alpha=0.52, line="#e6dcc2", line_alpha=0.55)
    # striped title bar with square buttons
    tb = Image.new("L", im.size, 0)
    td = ImageDraw.Draw(tb)
    td.rounded_rectangle([14 * SS, 34 * SS, 306 * SS - 1, 48 * SS], 5 * SS, fill=255)
    td.rectangle([14 * SS, 42 * SS, 306 * SS - 1, 49 * SS], fill=0)
    td.rectangle([14 * SS, 42 * SS, 306 * SS - 1, 46 * SS], fill=255)
    im = Image.composite(k.gradient([(0, "#e8dfc6"), (1, "#cfc4a6")], 90), im, tb)
    d = ImageDraw.Draw(im)
    for y in (37, 39, 41, 43):
        d.line([(34 * SS, y * SS), (294 * SS, y * SS)], fill="#a89e82", width=SS // 2)
    for bx in (19, 297):
        d.rectangle([bx * SS, 37 * SS, (bx + 6) * SS, 43 * SS], fill="#e8dfc6", outline="#7a7058", width=SS // 2)
    d.line([(14 * SS, 46 * SS), (306 * SS, 46 * SS)], fill="#7a7058", width=SS // 2)
    # menu bar
    bar = k.gradient([(0, "#0f3f42"), (1, "#0a2c2f")], 90)
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rectangle([0, 0, 320 * SS, 28 * SS - 1], fill=255)
    im = Image.composite(bar, im, m)
    d = ImageDraw.Draw(im)
    d.line([(0, 28 * SS), (320 * SS, 28 * SS)], fill="#e6dcc2", width=SS // 2)
    
    im = vignette(im, 0.16)
    im = grain(im, 3, 1)
    k.paint(im)
    k.motion("drift", "#f4e8c0", 8, 1, 5, box=(0, 34, 320, 126), second="#9fe0d6")          # dust in the screen glow
    k.motion("twinkle", "#cff3ea", 10, 1, box=(0, 34, 320, 120))
    k.sprite(CUP, CUP_LEG, "float", 2, 9, box=(0, 106, 320, 28))                          # winged coffee cups flapping across
    k.sprite([PLANE], PLANE_LEG, "left", 1, 14, box=(0, 137, 320, 8), trail=40, trail_colour="#cfe6e0", trail_row=3)
    k.sprite([FLOPPY], FLOPPY_LEG, "float", 1, 6, box=(0, 52, 320, 8))                # a floppy disk drifting by
    k.sprite([ARROW], ARROW_LEG, "streak", 1, 24, box=(0, 30, 320, 110))                 # a runaway mouse cursor
    k.sprite(HOURGLASS, HOUR_LEG, "bob", 1, 2, box=(284, 106, 9, 12))                    # waiting, waiting
    k.sprite([BLOCK, BLANK], BLOCK_LEG, "bob", 1, 1, box=(30, 112, 8, 10))                 # the blinking cursor
    k.rows(SANS, 15, 118, 157, 18, 302, conn="#ffd88a", date="#fff6dc", value="#ffffff", battery="#fff6dc", label="#d6efe8",
           caps=("#12302f", "#ffd88a"))
    k.clock(160, 52, 270, 52, CLOCKF, CENTRE, "#fff6e0")
