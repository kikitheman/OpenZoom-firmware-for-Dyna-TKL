"""The Pixel Arcade picture design (own artwork, drawn by the code here; see designs.py)."""
import math, random
from PIL import Image, ImageDraw, ImageFilter
from .designkit import CENTRE, HEIGHT, LEFT, RIGHT, SS, WIDTH, design, mix
from .designs import solid, blob, frost, band, grain, vignette, stars, line, wv, lift, hill, rimmed, SANS, CLOCKF

BALL = ("..cc..\n.cwwc.\ncwwwwc\ncwwwwc\n.cwwc.\n..cc..",)
PADDLE = ("ww\nwa\nwa\nwa\nwa\nwa\nwa\nwa\nwa\nwa\nwa\nww",)
SHIPS = ("....a....\n....a....\n...aba...\n..abbba..\n.aabwbaa.\naabbbbbaa\na.a...a.a\n....o....",
         "....a....\n....a....\n...aba...\n..abbba..\n.aabwbaa.\naabbbbbaa\na.a...a.a\n...ooo...")
COIN = ("..yy..\n.yhhy.\nyhhdyy\nyhdyyy\n.yyyy.\n..yy..",
        "..yy..\n.yhhy.\n.yhdy.\n.yhdy.\n.yyyy.\n..yy..",
        "..yy..\n..yh..\n..yd..\n..yd..\n..yy..\n..yy..")
BLOB = ("..gggggg..\n.gggggggg.\ngggggggggg\ngwwggwwggg\ngwbggwbggg\ngggggggggg\ngggggggggg\ngg.gg.gg.g",
        "..gggggg..\n.gggggggg.\ngggggggggg\nggwwggwwgg\nggwbggwbgg\ngggggggggg\ngggggggggg\ng.gg.gg.gg")
STAR = ("..w..\n..w..\nwwwww\n..w..\n..w..", ".....\n..w..\n.www.\n..w..\n.....")


@design("Pixel Arcade", text="#eaf2ff", dim="#8fa6cf", back=("#04061a", "#0e1838"), accent="#7fe8ff", caps="#ffd27a")
def arcade(k):
    im = k.gradient([(0, "#040618"), (0.55, "#0b1432"), (1, "#101c40")], 90)
    im = k.glow(im, 160, 86, 130, "#2a4a9a", 0.30)
    d = ImageDraw.Draw(im)
    # faint playfield: dashed centre line and floor line
    for y in range(8, 168, 10):
        d.rectangle([159 * SS, y * SS, 161 * SS - 1, (y + 5) * SS - 1], fill="#16264e")
    d.rectangle([0, 166 * SS, 320 * SS, 167 * SS - 1], fill="#16264e")
    d.rectangle([0, 3 * SS, 320 * SS, 4 * SS - 1], fill="#16264e")
    # CRT scanlines
    sc = Image.new("L", im.size, 0)
    sd = ImageDraw.Draw(sc)
    for y in range(0, HEIGHT, 2):
        sd.rectangle([0, y * SS + SS, WIDTH * SS, (y + 1) * SS + SS - 1], fill=34)
    im = Image.composite(solid(im, "#000008"), im, sc)
    im = vignette(im, 0.42)
    k.paint(im)
    k.motion("twinkle", "#9fb8ff", 14, 1, box=(0, 0, 320, 172))
    k.motion("drift", "#2a6aff", 6, 2, 5, box=(0, 40, 320, 100))
    k.sprite(BALL, {"c": "#2a6a9a", "w": "#eaf8ff"}, "right", 1, 46, box=(0, 52, 320, 6), trail=34, trail_colour="#4aa8ff", trail_row=3)
    k.sprite(BALL, {"c": "#9a6a2a", "w": "#fff2d8"}, "left", 1, 36, box=(0, 114, 320, 6), trail=34, trail_colour="#ffa84a", trail_row=3)
    k.sprite(PADDLE, {"w": "#cfe0ff", "a": "#7f9ae0"}, "bob", 1, 22, box=(5, 40, 2, 100))
    k.sprite(PADDLE, {"w": "#cfe0ff", "a": "#7f9ae0"}, "bob", 1, 17, box=(313, 30, 2, 100))
    k.sprite(SHIPS, {"a": "#5a78c8", "b": "#9ab8ff", "w": "#ffffff", "o": "#ff9a4a"}, "float", 1, 14, box=(30, 66, 260, 18))
    k.sprite(COIN, {"y": "#d8a830", "h": "#ffe68a", "d": "#a07818"}, "bob", 4, 40, box=(20, 18, 280, 4))
    k.sprite(BLOB, {"g": "#5ad8a0", "w": "#ffffff", "b": "#1a2a5a"}, "right", 1, 18, box=(0, 100, 320, 8))
    k.sprite(STAR, {"w": "#bfe8ff"}, "bob", 3, 30, box=(30, 148, 260, 4))
    k.rows("seguisb.ttf,segoeui.ttf,arial.ttf", 15, 128, 154, 12, 308, conn="#7fe8ff", date="#cfe0ff", value="#ffffff", battery="#eaf2ff", label="#8fa6cf",
           caps=("#04061a", "#ffd27a"))
    k.clock(160, 27, 300, 38, "consola.ttf,consolas.ttf,arial.ttf", CENTRE, "#eaf2ff")
