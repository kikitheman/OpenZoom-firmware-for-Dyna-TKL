"""The Orbit picture design (own artwork, drawn by the code here; see designs.py)."""
import math, random
from PIL import Image, ImageDraw, ImageFilter
from .designkit import CENTRE, HEIGHT, LEFT, RIGHT, SS, WIDTH, design, mix
from .designs import solid, blob, frost, band, grain, vignette, stars, line, wv, lift, hill, rimmed, SANS, CLOCKF

ROCKET = ("..rr...........\n.rrwwwwwwwg....\nyowwwwbbwwwgrr.\n.rrwwwwwwwg....\n..rr...........",
          "..rr...........\n.rrwwwwwwwg....\n.yowwwbbwwwgrr.\n.rrwwwwwwwg....\n..rr...........")
SAT = ("....r......\nppp.ddd.ppp\npqpddwddpqp\nppp.ddd.ppp\n....d......",
       "...........\nppp.ddd.ppp\npqpddwddpqp\nppp.ddd.ppp\n....d......")
ASTRO = ("..wwww...\n.wwbbbw..\n.wbbbbw..\n.wwbbww..\n..wwww...\ngwwwwwwg.\n.wwgggw..\n.wwwwww..\n..ww.ww..\n..ww.ww..",
         "..wwww...\n.wwbbbw..\n.wbbbbw..\n.wwbbww..\n..wwww...\n.wwwwwwg.\ngwwgggw..\n.wwwwww..\n.ww...ww.\n.ww...ww.")
COMET = ".........d\n.......dcc\n.....dccc.\n...dcccw..\n.dccwww...\nwwww......"


@design("Orbit", text="#f2f4fb", dim="#a4b2d4", back=("#070a1c", "#1a2248"), accent="#ffc890", caps="#ffc890")
def orbit(k):
    im = k.gradient([(0, "#04061a"), (0.55, "#0b1234"), (1, "#1a1c48")], 90)
    im = blob(im, 70, 40, 110, 40, "#3a2a78", 0.30, 22)
    im = blob(im, 290, 150, 100, 40, "#c0607a", 0.22, 22)
    d = ImageDraw.Draw(im)
    stars(d, 5, 60, 4, 316, 30, 108, "#b4c0e8")
    stars(d, 8, 16, 4, 316, 30, 100, "#ffffff")
    # planet lower right with ring
    px, py, pr = 262, 134, 38
    im = k.glow(im, px, py, 64, "#f0a080", 0.22)
    ring = Image.new("L", im.size, 0)
    ImageDraw.Draw(ring).ellipse([(px - 64) * SS, (py - 12) * SS, (px + 64) * SS, (py + 12) * SS], outline=150, width=3 * SS)
    ring = ring.rotate(-14, center=(px * SS, py * SS))
    back = Image.new("L", im.size, 0)
    ImageDraw.Draw(back).rectangle([0, 0, 320 * SS, py * SS], fill=255)
    im = Image.composite(solid(im, "#7a6a9a"), im, Image.composite(ring, Image.new("L", im.size, 0), back.rotate(-14, center=(px * SS, py * SS))))
    pm = Image.new("L", im.size, 0)
    ImageDraw.Draw(pm).ellipse([(px - pr) * SS, (py - pr) * SS, (px + pr) * SS, (py + pr) * SS], fill=255)
    pg = k.gradient([(0, "#f4c0a0"), (0.5, "#b86a88"), (1, "#3a2260")], 35)
    im = Image.composite(pg, im, pm)
    for cy, a in ((120, 0.10), (132, 0.08), (146, 0.10)):
        bm = Image.new("L", im.size, 0)
        ImageDraw.Draw(bm).rectangle([0, (cy - 3) * SS, 320 * SS, (cy + 3) * SS], fill=round(255 * a))
        im = Image.composite(solid(im, "#fff0e0"), im, Image.composite(bm.filter(ImageFilter.GaussianBlur(2 * SS)), Image.new("L", im.size, 0), pm))
    front = Image.composite(ring, Image.new("L", im.size, 0), Image.eval(back.rotate(-14, center=(px * SS, py * SS)), lambda v: 255 - v))
    im = Image.composite(solid(im, "#9a88b8"), im, front)
    # crescent moon
    mx, my = 34, 128
    im = k.glow(im, mx, my, 22, "#d8dcff", 0.22)
    cm = Image.new("L", im.size, 0)
    ImageDraw.Draw(cm).ellipse([(mx - 8) * SS, (my - 8) * SS, (mx + 8) * SS, (my + 8) * SS], fill=255)
    ImageDraw.Draw(cm).ellipse([(mx - 3) * SS, (my - 10) * SS, (mx + 12) * SS, (my + 5) * SS], fill=0)
    im = Image.composite(solid(im, "#eef0ff"), im, cm.filter(ImageFilter.GaussianBlur(0.5 * SS)))
    im = frost(im, 0, 0, 320, 28, 0, "#04061a", 0.4, blur=4, edge=0)
    im = line(im, 0, 28, 320, 28, "#ffffff", 0.12, 0.7)
    im = k.panel(im, 0, 106, 320, 66, 0, "#070a1c", alpha=0.35)
    k.paint(im)
    k.motion("twinkle", "#ffffff", 20, 1, box=(0, 0, 320, 110), second="#c0ccff")
    k.motion("drift", "#8a96c8", 7, 1, 4, box=(0, 30, 320, 130))
    k.sprite([COMET], {"w": "#ffffff", "c": "#b8d0ff", "d": "#5a6aa8"}, "streak", 1, 24, box=(0, 0, 320, 90))
    k.sprite(list(ROCKET), {"w": "#eef2fa", "g": "#9aa6c0", "r": "#e0584a", "b": "#5ac0ff", "o": "#ff9a3a", "y": "#ffe27a"}, "right", 1, 22,
             box=(0, 104, 320, 5), trail=34, trail_colour="#ffa860", trail_row=2)
    k.sprite(list(SAT), {"p": "#4a78d0", "q": "#8ab4f0", "d": "#c0c8d8", "w": "#ffffff", "r": "#ff5a5a"}, "float", 1, 8, box=(0, 116, 320, 10))
    k.sprite(list(ASTRO), {"w": "#eef2fa", "g": "#8e9ab8", "b": "#3a5a98"}, "float", 1, 5, box=(0, 118, 320, 32))
    k.rows(SANS, 14, 110, 157, 12, 308, conn="#ffc890", date="#e6ecfa", value="#ffffff", battery="#f2f4fb", label="#a4b2d4", caps=("#070a1c", "#ffc890"))
    k.clock(160, 34, 296, 62, CLOCKF, CENTRE, "#ffffff", big=(34, 78))
