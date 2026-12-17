"""The Deep Sea picture design (own artwork, drawn by the code here; see designs.py)."""
import math, random
from PIL import Image, ImageDraw, ImageFilter
from .designkit import CENTRE, HEIGHT, LEFT, RIGHT, SS, WIDTH, design, mix
from .designs import solid, blob, frost, band, grain, vignette, stars, line, wv, lift, hill, rimmed, SANS, CLOCKF

SUB = ("......ddd.........\n"
       "......dgd.........\n"
       "...ddddgddddd.....\n"
       "..dyyyyyyyyyyd..d.\n"
       "ddyyYYYyyyyWWyd.dd\n"
       ".dyyyyyyyyyyWWyddd\n"
       "..dyyyyyyyyyyyd.dd\n"
       "...dddddddddddd..d")
SUB = SUB.replace("g", "d")
JELLY = ("..jjjj..\n.jjJJjj.\njjJJJJjj\njjjjjjjj\n.j.j.j.j.\n.j.j.j.j.\n..j..j...".replace(".j.j.j.j.", ".j.j.j.j"),
         "..jjjj..\n.jjJJjj.\njjJJJJjj\njjjjjjjj\n..j.j.j.\n.j.j.j.j\n.j..j.j.",
         ".jjjjjj.\njjJJJJjj\njjjjjjjj\n.j.j.j.j\n..j.j.j.\n...j.j..\n.j...j..")
JELLY = tuple("\n".join(r.ljust(8, ".")[:8] for r in f.split("\n")) for f in JELLY)
FISHR = ("..ff\nfffff\n.ff.f", "...f\n.ffff\nffff.")
FISHR = ("..ff.\nfffff\n.fff.", "...f.\nfffff\n.fff.")
FISHL = tuple("\n".join(r[::-1] for r in f.split("\n")) for f in FISHR)

@design("Deep Sea", text="#e8fbff", dim="#8fc4d4", back=("#04141f", "#0a3042"), accent="#6fe8e0", caps="#6fe8e0")
def deep_sea(k):
    im = k.gradient([(0, "#0d4a5c"), (0.3, "#0a3a4e"), (0.65, "#06243a"), (1, "#020c1a")], 90)
    # light shafts from above
    m = Image.new("L", im.size, 0)
    md = ImageDraw.Draw(m)
    for x0, w, a in ((40, 26, 70), (120, 34, 90), (200, 22, 60), (270, 30, 75)):
        md.polygon([((x0 - w * 0.3) * SS, 0), ((x0 + w * 0.7) * SS, 0), ((x0 + w * 1.6 + 30) * SS, 150 * SS), ((x0 - w * 0.4 + 30) * SS, 150 * SS)], fill=a)
    m = m.filter(ImageFilter.GaussianBlur(10 * SS))
    im = Image.composite(solid(im, "#5ad0d0"), im, m.point(lambda v: v * 6 // 10))
    im = blob(im, 160, -10, 160, 40, "#7ae8e0", 0.25, 20)
    # seabed silhouettes
    r = random.Random(4)
    im = band(k, im, wv(160, (3, 30, 0.3), (2, 11, 1)), lambda x: 180, [(0, "#06222e"), (1, "#020c14")], 90, 1.0, 0.6)
    d = ImageDraw.Draw(im)
    for x in range(8, 320, 19):                                   # kelp / sea grass
        h = r.uniform(8, 18)
        d.line([(x * SS, 168 * SS), ((x + 2) * SS, (168 - h * 0.6) * SS), ((x - 1) * SS, (168 - h) * SS)], fill="#0a3a40", width=2 * SS, joint="curve")
    im = frost(im, 0, 0, 320, 30, 0, "#03141e", 0.35, 6, edge=0)
    im = line(im, 0, 30, 320, 30, "#9ae8f0", 0.14)
    im = vignette(im, 0.25)
    k.paint(im)
    k.motion("rise", "#bff4ff", 14, 1, 8, box=(0, 34, 320, 136), second="#7ad8e8")          # rising bubbles
    k.motion("drift", "#8fe8d8", 12, 1, 4, box=(0, 34, 320, 110))                              # plankton
    k.sprite(JELLY, {"j": "#b890ff", "J": "#f0d8ff"}, "bob", 4, 3, box=(0, 100, 320, 40))
    k.sprite(FISHR, {"f": "#ffb070"}, "right", 4, 26, box=(0, 104, 320, 36))
    k.sprite(FISHL, {"f": "#78d0ff"}, "left", 4, 20, box=(0, 110, 320, 30))
    k.sprite([SUB], {"d": "#2a3a44", "y": "#f0c040", "Y": "#ffe488", "W": "#bff4ff"}, "right", 1, 9, box=(0, 98, 320, 8), trail=30,
             trail_colour="#bff4ff", trail_row=4)
    k.rows(SANS, 15, 112, 157, 12, 308, conn="#6fe8e0", date="#e8fbff", value="#ffffff", battery="#e8fbff", label="#a8d4e0", caps=("#04141f", "#6fe8e0"))
    k.clock(160, 34, 296, 62, CLOCKF, CENTRE, "#f4feff", big=(28, 56))
