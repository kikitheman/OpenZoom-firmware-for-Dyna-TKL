"""The Hover City picture design (own artwork, drawn by the code here; see designs.py)."""
import math, random
from PIL import Image, ImageDraw, ImageFilter
from .designkit import CENTRE, HEIGHT, LEFT, RIGHT, SS, WIDTH, design, mix
from .designs import solid, blob, frost, band, grain, vignette, stars, line, wv, lift, hill, rimmed, SANS, CLOCKF, SHOOTER, _skyline

# hover car facing right: body (b), dark underside (d), canopy glass (g), headlight (w), under-glow (u)
CAR_R = ("..bbbbb.....\n.bbgggbbbb.\nbbbbbbbbbbw\n.dddddddddd\n..u..u.u...")
CAR_L = ("\n".join(r[::-1] for r in CAR_R.split("\n")))
CAR_S = ("..bbbb...\n.bgggbbb.\nbbbbbbbbw\n.dddddddd\n..u..u...")
CAR_SL = ("\n".join(r[::-1] for r in CAR_S.split("\n")))
# patrol drone: blinking light (r) on alternate frames
DRONE = ("..d...d..\n.ddddddd.\ndbbbwbbbd\n.ddddddd.\n...rrr...".replace("rrr", "ddd"),
         "..d...d..\n.ddddddd.\ndbbbwbbbd\n.ddddddd.\n...rrr...",
         "..d...d..\n.ddddddd.\ndbbbwbbbd\n.ddddddd.\n....r....")
# blimp, nose to the right
BLIMP = ("..........hhhhhhhhhh..........\n"
         "......hhhhhhhhhhhhhhhhhh......\n"
         "....hhhhhhhhhhhhhhhhhhhhhh....\n"
         "...tthhhhhhhhhhhhhhhhhhhhhh...\n"
         "..tttsssssssssssssssssssssss..\n"
         "...ttsssssssssssssssssssssss..\n"
         "....ssssssssssssssssssssss....\n"
         "......ssssssssssssssssss......\n"
         "..........sssssssss...........\n"
         "...............gg.............\n"
         "..............gggg............")
BLIMP = tuple([BLIMP])
BLIMP = ("\n".join(r.ljust(30, ".")[:30] for r in BLIMP[0].split("\n")),)


@design("Hover City", text="#f6f0ff", dim="#b8a8e0", back=("#0a1030", "#4a2468"), accent="#ff9ac8", caps="#ff9ac8")
def hover_city(k):
    im = k.gradient([(0, "#070c2c"), (0.35, "#1a1c5a"), (0.62, "#5a2a78"), (0.8, "#b0508a"), (1, "#e88a98")], 90)
    im = k.glow(im, 230, 120, 120, "#ff7aa8", 0.35)
    d = ImageDraw.Draw(im)
    stars(d, 11, 36, 4, 316, 30, 80, "#c8c4ff")
    # far hazy towers
    _skyline(d, 4, "#6a3a82", 108, 128, (10, 18))
    im = Image.blend(im, k.gradient([(0, "#1a1c5a"), (1, "#d8709a")], 90), 0.22)
    d = ImageDraw.Draw(im)
    # mid towers with a few needles
    _skyline(d, 9, "#3e2468", 118, 140, (12, 22), "#ffa8c8")
    for x, top in ((40, 98), (118, 104), (214, 96), (282, 106)):
        d.rectangle([x * SS, top * SS, (x + 2) * SS, 128 * SS], fill="#3e2468")
        d.rectangle([(x + 0.7) * SS, (top - 8) * SS, (x + 1.3) * SS, top * SS], fill="#3e2468")
    # billboard glows on two towers
    im = k.glow(im, 76, 126, 12, "#ff6aa8", 0.3)
    im = k.glow(im, 246, 122, 12, "#6ad8ff", 0.25)
    d = ImageDraw.Draw(im)
    d.rectangle([68 * SS, 122 * SS, 84 * SS, 130 * SS], fill="#d070a8")
    d.rectangle([239 * SS, 118 * SS, 253 * SS, 125 * SS], fill="#70b8d8")
    _skyline(d, 15, "#170f38", 142, 154, (16, 30))
    im = im.filter(ImageFilter.GaussianBlur(0.4 * SS))
    k.paint(im)
    k.motion("twinkle", "#ffffff", 14, 1, box=(0, 0, 320, 70), second="#d0ccff")
    k.motion("rise", "#d8c8f0", 5, 1, 5, box=(150, 110, 60, 40))                      # steam from the vents
    k.motion("drift", "#ffb0d0", 6, 1, 6, box=(0, 100, 320, 50))                      # city lights drifting
    car = lambda b: {"b": b, "d": "#2a1850", "g": "#bfe8ff", "w": "#ffffff", "u": "#6ad8ff"}
    k.sprite([SHOOTER], {"w": "#ffffff"}, "streak", 1, 26, box=(0, 0, 320, 70))
    k.sprite([BLIMP[0]], {"h": "#ffd0e0", "s": "#b080b8", "t": "#8a5a98", "g": "#ffe8b0"}, "float", 1, 7, box=(0, 84, 320, 23))
    k.sprite(list(DRONE), {"d": "#2a2050", "b": "#9a88d0", "w": "#8ae4ff", "r": "#ff5a6a"}, "bob", 1, 4, box=(176, 107, 16, 9))
    k.sprite([CAR_S], car("#c8a0e8"), "right", 2, 22, box=(0, 114, 320, 5), trail=22, trail_colour="#ff7aa8", trail_row=2)
    k.sprite([CAR_SL], car("#a0c8f0"), "left", 2, 30, box=(0, 132, 320, 5), trail=22, trail_colour="#6ad8ff", trail_row=2)
    k.sprite([CAR_R], car("#ffb8d8"), "right", 1, 40, box=(0, 144, 320, 5), trail=34, trail_colour="#ff9ac8", trail_row=2)
    k.rows("seguisb.ttf,segoeui.ttf,arial.ttf", 17, 98, 156, 14, 306, conn="#ffb0d4", date="#fff0f8", value="#ffffff", battery="#f6f0ff", label="#d0c4f0",
           caps=("#0a1030", "#ff9ac8"))
    k.clock(160, 28, 292, 60, "segoeuisl.ttf,segoeui.ttf,arial.ttf", CENTRE, "#ffffff", big=(28, 56))
