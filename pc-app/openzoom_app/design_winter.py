"""The Winter Cabin picture design (own artwork, drawn by the code here; see designs.py)."""
import math, random
from PIL import Image, ImageDraw, ImageFilter
from .designkit import CENTRE, HEIGHT, LEFT, RIGHT, SS, WIDTH, design, mix
from .designs import solid, blob, frost, band, grain, vignette, stars, line, wv, lift, hill, rimmed, SANS, CLOCKF, SHOOTER

SMOKE = ("..s..\n.sss.\nsstss\n.sss.\n..s..", ".s...\nssss.\n.stss\n.sss.\n..s..", "..ss.\n.sts.\nssss.\n.ss..\n.....")
DEER = ("..a....a...\n...a..a....\n..aaaa.....\n.aaaaaaaa..\n.aaaaaaaaaa\n.aaaaaaaaa.\n..a.a..a.a.\n..a.a..a.a.",
        "..a....a...\n...a..a....\n..aaaa.....\n.aaaaaaaa..\n.aaaaaaaaaa\n.aaaaaaaaa.\n..a.a..a.a.\n...a....a..")
DEER = ("a.a....\n.aa....\n.aaa...\n..aaaaaa..\n..aaaaaaaa\n..aaaaaaa.\n..a.a.a.a.\n..a.a.a.a.",
        "a.a....\n.aa....\n.aaa...\n..aaaaaa..\n..aaaaaaaa\n..aaaaaaa.\n..a..a.a..\n...a.a..a.")
DEER = tuple("\n".join(r.ljust(10, ".") for r in f.split("\n")) for f in DEER)
OWL = ("a.a.a.a\naaaaaaa\nawbawba\naabbbaa\n.aaaaa.\n.aabaa.\n..a.a..", "a.a.a.a\naaaaaaa\nabbabba\naabbbaa\n.aaaaa.\n.aabaa.\n..a.a..")
OWL = tuple("\n".join(r[:1] + r[1:] for r in f.split("\n")) for f in OWL)
FLAKE = ("w.w\n.w.\nw.w", ".w.\nwww\n.w.")

@design("Winter Cabin", text="#f6f9ff", dim="#a8bce0", back=("#0a1030", "#1c2a58"), accent="#ffc872", caps="#ffc872")
def winter(k):
    im = k.gradient([(0, "#070b2a"), (0.45, "#18235a"), (0.8, "#34427c"), (1, "#5a6a9c")], 90)
    im = blob(im, 90, 56, 110, 18, "#3fe0b0", 0.5, 16)
    im = blob(im, 210, 46, 100, 16, "#6a8cff", 0.45, 16)
    im = blob(im, 160, 66, 150, 10, "#9a7aff", 0.2, 12)
    d = ImageDraw.Draw(im)
    stars(d, 11, 36, 4, 316, 4, 90, "#dfe8ff")
    P = lambda pts, c: d.polygon([(x * SS, y * SS) for x, y in pts], fill=c)
    # far ridge
    r = lambda x: 112 + 9 * math.sin(x / 31 + 1) + 5 * math.sin(x / 13)
    P([(x, r(x)) for x in range(0, 321, 2)] + [(320, 172), (0, 172)], "#3a4a84")
    r2 = lambda x: 126 + 8 * math.sin(x / 40 + 3) + 3 * math.sin(x / 17)
    P([(x, r2(x)) for x in range(0, 321, 2)] + [(320, 172), (0, 172)], "#222d62")
    # snow field
    r3 = lambda x: 146 + 4 * math.sin(x / 50 + 1)
    P([(x, r3(x)) for x in range(0, 321, 2)] + [(320, 172), (0, 172)], "#161d48")
    # pines
    def pine(x, base, h, c):
        for i in range(4):
            t = base - h + i * h * 0.22; w = h * (0.16 + 0.1 * i)
            P([(x, t), (x + w, t + h * 0.3), (x - w, t + h * 0.3)], c)
        d.rectangle([(x - 1) * SS, (base - 2) * SS, (x + 1) * SS, (base + 2) * SS], fill=c)
    rnd = random.Random(4)
    for x in (8, 22, 36, 14, 300, 312, 288, 30):
        pine(x, 150 + rnd.uniform(-3, 8), rnd.uniform(26, 38), "#0c1236")
    for x in (60, 120, 190, 270, 340 - 70):
        pine(x, 140 + rnd.uniform(0, 6), rnd.uniform(14, 20), "#1a2458")
    # cabin
    cx, cy = 200, 140
    d.rectangle([(cx - 19) * SS, cy * SS, (cx + 19) * SS, (cy + 17) * SS], fill="#2a1c34")
    d.rectangle([(cx - 19) * SS, (cy + 12) * SS, (cx + 19) * SS, (cy + 17) * SS], fill="#20162c")
    P([(cx - 24, cy + 2), (cx, cy - 16), (cx + 24, cy + 2)], "#0d1030")
    P([(cx - 24, cy + 2), (cx, cy - 16), (cx + 1, cy - 13), (cx - 19, cy + 2)], "#dbe4fa")
    P([(cx + 24, cy + 2), (cx, cy - 16), (cx - 1, cy - 13), (cx + 19, cy + 2)], "#b4c2e8")
    d.rectangle([(cx + 9) * SS, (cy - 19) * SS, (cx + 14) * SS, (cy - 7) * SS], fill="#1a1630")
    d.rectangle([(cx + 8) * SS, (cy - 20) * SS, (cx + 15) * SS, (cy - 18) * SS], fill="#dbe4fa")
    d.rectangle([(cx + 7) * SS, (cy + 6) * SS, (cx + 13) * SS, (cy + 17) * SS], fill="#120e22")
    im = k.glow(im, cx - 8, cy + 10, 30, "#ff9a30", 0.38)
    im = blob(im, cx - 8, cy + 20, 18, 5, "#ffb850", 0.55, 4)
    d = ImageDraw.Draw(im)
    d.rectangle([(cx - 15) * SS, (cy + 4) * SS, (cx - 2) * SS, (cy + 14) * SS], fill="#ffc040")
    d.rectangle([(cx - 14) * SS, (cy + 5) * SS, (cx - 3) * SS, (cy + 13) * SS], fill="#ffc040")
    d.rectangle([(cx - 14) * SS, (cy + 5) * SS, (cx - 3) * SS, (cy + 6.2) * SS], fill="#ffb454")
    for xx, w in ((-8.9, 0.9),):
        d.rectangle([(cx + xx) * SS, (cy + 5) * SS, (cx + xx + w) * SS, (cy + 13) * SS], fill="#7a4a20")
    d.rectangle([(cx - 14) * SS, (cy + 8.6) * SS, (cx - 3) * SS, (cy + 9.4) * SS], fill="#7a4a20")
    d.rectangle([(cx - 15.5) * SS, (cy + 13) * SS, (cx - 1.5) * SS, (cy + 14.2) * SS], fill="#dbe4fa")
    im = vignette(im, 0.25)
    k.paint(im)
    k.motion("fall", "#cfdcff", 16, 1, 14, box=(0, 0, 320, 172))
    k.motion("fall", "#ffffff", 8, 2, 22, box=(0, 0, 320, 172))
    k.motion("twinkle", "#ffffff", 10, 1, box=(0, 0, 320, 80))
    cx_s = 200 + 6
    k.sprite(SMOKE, {"s": "#a4aed4", "t": "#d0d8f0"}, "rise", 2, 8, box=(cx_s, 108, 12, 26))
    k.sprite(DEER, {"a": "#0c1032"}, "right", 1, 9, box=(0, 105, 320, 8))
    k.sprite(OWL, {"a": "#6a6aa8", "b": "#c8c0d8", "w": "#ffd050"}, "bob", 1, 6, box=(24, 121, 8, 9))
    k.sprite([SHOOTER], {"w": "#ffffff"}, "streak", 1, 26, box=(0, 0, 320, 70))
    k.rows(SANS, 14, 118, 157, 12, 308, conn="#ffc872", date="#e0e8ff", value="#ffffff", battery="#f6f9ff", label="#a8bce0", caps=("#0a1030", "#ffc872"))
    k.clock(160, 34, 296, 66, CLOCKF, CENTRE, "#ffffff", big=(30, 90))
