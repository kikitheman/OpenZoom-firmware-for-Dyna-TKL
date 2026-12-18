"""The Rain Street picture design (own artwork, drawn by the code here; see designs.py)."""
import math, random
from PIL import Image, ImageDraw, ImageFilter
from .designkit import CENTRE, HEIGHT, LEFT, RIGHT, SS, WIDTH, design, mix
from .designs import solid, blob, frost, band, grain, vignette, stars, line, wv, lift, hill, rimmed, SANS, CLOCKF


def _flip(rows):
    return [r[::-1] for r in rows]


def _pad(rows, w=19):
    w = max(w, max(len(r) for r in rows))
    return [r.ljust(w, ".") for r in rows]


# a small car seen from the side facing right: body b/B, glass g, wheels k/w, headlight h, beam l, tail light r
_CAR_A = _pad([
    ".....bbbbbbb......",
    "....bgggbgggb.....",
    "...bgggbbgggbb....",
    ".bbbBBBBBBBBBBBh..",
    "rbbbbbbbbbbbbbbhhl",
    "bbbbbbbbbbbbbbbbll",
    ".bbkkkbbbbbkkkbb..",
    "..kkwkk....kkwkk..",
    "...kkk......kkk...",
])
_CAR_B = _pad([
    ".....bbbbbbb......",
    "....bgggbgggb.....",
    "...bgggbbgggbb....",
    ".bbbBBBBBBBBBBBh..",
    "rbbbbbbbbbbbbbbhhl",
    "bbbbbbbbbbbbbbbblll",
    ".bbkkkbbbbbkkkbb..",
    "..kwkkk....kwkkk..",
    "...kkk......kkk...",
])
_CAR_A, _CAR_B = _pad(_CAR_A), _pad(_CAR_B)
_CAR_L = ("\n".join(_flip(_CAR_A)), "\n".join(_flip(_CAR_B)))
_CAR_R = ("\n".join(_CAR_A), "\n".join(_CAR_B))

# a person under a round umbrella, two steps of a walk (u umbrella, U rib light, k handle, s skin, c coat, t trousers, o shoes)
_WALK = (
    _pad(["...uuUuu...", ".uuuuuuuuu.", "uuuuuuuuuuu", "....k......", "....sss....", "....sss....",
          "...ccccc...", "...ccccc...", "...ccccc...", "...ccccc...", "....ttt....", "...tt.tt...", "...t...t...", "..oo...oo.."]),
    _pad(["...uuUuu...", ".uuuuuuuuu.", "uuuuuuuuuuu", "....k......", "....sss....", "....sss....",
          "...ccccc...", "...ccccc...", "...ccccc...", "...ccccc...", "....ttt....", "....ttt....", "....tt.....", "....oo.oo..".replace("....oo.oo..", "...ooo.....")]),
)
_WALK = ["\n".join(_pad(w, 11)) for w in _WALK]

# a cat on a rooftop: sits, eyes (y) open then closed, tail (k) curling
_CAT = (
    "k..k.....\nkkkk.....\nkkkk.....\nkykyk....\nkkkkk....\nkkkkkk...\nkkkkkkk.k\nkkkkkkkkk",
    "k..k.....\nkkkk.....\nkkkk.....\nkkkkk....\nkkkkk....\nkkkkkk..k\nkkkkkkk.k\nkkkkkkkkk",
)
_CAT = tuple("\n".join(_pad(c.split("\n"), 9)) for c in _CAT)

# a puff of steam
_PUFF = ("..ss..\n.ssss.\nssssss\n.ssss.\n..ss..", ".sss..\nssssss\n.ssss.\n.sss..\n......")
# a vent-top neon sign that hums on and off
_SIGN = ("mmmmmm\nmWWWWm\nmWmmWm\nmWWWWm\nmmmmmm", "mmmmmm\nmMMMMm\nmMmmMm\nmMMMMm\nmmmmmm")


@design("Rain Street", text="#eaf1fb", dim="#9bb0cf", back=("#08101e", "#16243a"), accent="#ffb86b", caps="#ffb86b")
def rain_street(k):
    HZ = 124      # kerb
    im = k.gradient([(0, "#060b19"), (0.45, "#10203a"), (0.72, "#263a58"), (1, "#3a4a66")], 90)
    im = k.glow(im, 160, 118, 150, "#5a7aa8", 0.28)
    im = k.glow(im, 56, 112, 80, "#c8708a", 0.22)
    im = k.glow(im, 270, 114, 70, "#4aa8b8", 0.2)
    d = ImageDraw.Draw(im)

    def rect(x0, y0, x1, y1, c):
        d.rectangle([x0 * SS, y0 * SS, x1 * SS - 1, y1 * SS - 1], fill=c)

    def skyline(seed, colour, lo, hi, widths, windows=None, wp=0.22, x0=-6):
        r = random.Random(seed)
        x = x0
        boxes = []
        while x < WIDTH + 6:
            w = r.uniform(*widths)
            top = r.uniform(lo, hi)
            rect(x, top, x + w, HZ + 2, colour)
            boxes.append((x, top, w))
            if windows:
                for wy in range(int(top) + 4, HZ - 3, 5):
                    for wx in range(int(x) + 3, int(x + w) - 3, 4):
                        if r.random() < wp:
                            rect(wx, wy, wx + 2, wy + 2, mix(colour, windows, r.uniform(0.3, 0.75)))
            x += w + r.uniform(0, 1.5)
        return boxes

    # far towers in haze
    skyline(4, "#1a2a44", 62, 96, (14, 24))
    im = Image.blend(im, k.gradient([(0, "#0b1426"), (1, "#41587a")], 90), 0.28)
    d = ImageDraw.Draw(im)
    # mid row, a few lit windows
    skyline(9, "#101c30", 78, 104, (16, 28), "#ffcf8a", 0.16)
    # near buildings at the sides: tall left and right, kept clear behind the clock
    d = ImageDraw.Draw(im)
    rect(-2, 44, 34, HZ + 2, "#09111f")
    rect(34, 88, 78, HZ + 2, "#0b1424")
    rect(262, 48, 322, HZ + 2, "#09111f")
    rect(226, 92, 262, HZ + 2, "#0b1424")
    # cat's roof edge and the flat roof lip
    rect(-2, 43, 34, 45, "#16233a")
    rect(262, 47, 322, 49, "#16233a")
    r = random.Random(11)
    for bx0, bx1, by0 in ((-2, 34, 52), (34, 78, 96), (262, 322, 56), (226, 262, 100)):   # windows
        for wy in range(by0, HZ - 6, 7):
            for wx in range(bx0 + 4, bx1 - 5, 6):
                if r.random() < 0.34:
                    rect(wx, wy, wx + 3, wy + 3, mix("#09111f", r.choice(("#ffcf8a", "#ffb070", "#a8d8ff")), r.uniform(0.4, 0.8)))
    # shop signs: glowing boards on the building fronts
    signs = ((40, 100, 16, 6, "#ff6a9a"), (60, 114, 12, 5, "#5ad8e8"), (232, 106, 14, 6, "#ffb86b"), (246, 96, 10, 5, "#9a8aff"),
             (6, 84, 12, 5, "#5ad8e8"), (298, 78, 14, 6, "#ff6a9a"))
    glows = []
    for sx, sy, sw, sh_, c in signs:
        glows.append((sx + sw / 2, sy + sh_ / 2, sw, sh_, c))
    for gx, gy, sw, sh_, c in glows:
        im = blob(im, gx, gy, sw * 0.9, sh_ * 1.2, c, 0.35, 5)
    d = ImageDraw.Draw(im)
    for sx, sy, sw, sh_, c in signs:
        rect(sx, sy, sx + sw, sy + sh_, mix("#09111f", c, 0.85))
        rect(sx + 1, sy + 1, sx + sw - 1, sy + sh_ - 1, mix(c, "#ffffff", 0.3))
    # lamp post with a warm lamp
    rect(170, 96, 171, HZ, "#070c18")
    rect(168, 94, 173, 96, "#070c18")
    # background bokeh
    rb = random.Random(5)
    for _ in range(14):
        bx, by = rb.uniform(70, 260), rb.uniform(88, 120)
        c = rb.choice(("#ffcf8a", "#ff8aa8", "#6ad8e8", "#ffe0b0"))
        im = blob(im, bx, by, rb.uniform(2.5, 4.5), rb.uniform(2.5, 4.5), c, rb.uniform(0.16, 0.3), 1.2)
    im = blob(im, 171, 95, 7, 7, "#ffcf8a", 0.55, 3)
    # the street: sidewalk and wet road
    d = ImageDraw.Draw(im)
    street = k.gradient([(0, "#1c2a40"), (0.12, "#121c2e"), (0.5, "#0c1424"), (1, "#080d1a")], 90)
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rectangle([0, HZ * SS, WIDTH * SS, HEIGHT * SS], fill=255)
    im = Image.composite(street, im, m)
    d = ImageDraw.Draw(im)
    rect(0, HZ, WIDTH, HZ + 2, "#34476a")          # kerb light
    rect(0, HZ + 2, WIDTH, HZ + 3, "#0a111f")
    rect(0, 131, WIDTH, 132, "#1a2740")            # kerb line, road below
    # reflections of lights in the wet road: soft tall streaks
    for gx, gy, sw, sh_, c in glows:
        im = blob(im, gx, HZ + 16 + (gy - 90) * 0.2, max(2.5, sw * 0.32), 14, c, 0.28, 3)
    im = blob(im, 171, HZ + 18, 6, 22, "#ffcf8a", 0.4, 4)
    im = blob(im, 171, 134, 24, 6, "#ffcf8a", 0.16, 4)
    for bx, c in ((100, "#ff8aa8"), (140, "#6ad8e8"), (205, "#ffcf8a"), (290, "#ffb86b"), (14, "#6ad8e8")):
        im = blob(im, bx, 148, 3.5, 12, c, 0.16, 3)
    # ripples / puddle highlights
    rp = random.Random(3)
    for _ in range(26):
        px, py = rp.uniform(0, 320), rp.uniform(136, 168)
        im = line(im, px, py, px + rp.uniform(5, 14), py, "#8fb0d8", 0.12, 0.7)
    rect(238, 90, 246, 92, "#050a14")
    im = blob(im, 160, 99, 120, 11, "#070d1a", 0.8, 5)   # calm dark band for the middle row of text
    im = blob(im, 30, 99, 26, 10, "#070d1a", 0.6, 4)      # and over the neon behind its left end
    im = vignette(im, 0.28)
    im = grain(im, 4, 1)
    k.paint(im)

    k.motion("rain", "#b8d0ee", 24, 1, 34, box=(0, 0, 320, 160), second="#cfe0f5")           # steady fine rain
    k.motion("rain", "#7f9cc4", 10, 1, 20, box=(0, 40, 320, 110))                              # slower rain farther off
    k.motion("drift", "#ffd9a0", 5, 2, 3, box=(60, 90, 200, 36), second="#ff9ab8")              # soft bokeh in the air
    k.sprite(list(_PUFF), {"s": "#aec0da"}, "rise", 3, 5, box=(238, 58, 8, 32))                # steam from a rooftop vent
    k.sprite(list(_CAT), {"k": "#26385a", "y": "#ffd27a"}, "bob", 1, 2, box=(10, 35, 9, 10))   # a cat on the roof, tail twitching
    k.sprite(list(_WALK), {"u": "#d0506a", "U": "#f08a9a", "k": "#1a1a26", "s": "#e0b090", "c": "#3a5a7a", "t": "#1c2438", "o": "#0a0e18"},
             "right", 1, 8, box=(0, 117, 320, 14))                                               # a walker with an umbrella
    k.sprite(list(_CAR_R), {"b": "#3a4a6a", "B": "#6a82a8", "g": "#9ac8e8", "k": "#0a0e18", "w": "#4a5a78", "h": "#fff0b0", "l": "#c8b878", "r": "#ff4a4a"},
             "right", 1, 26, box=(0, 136, 320, 9), trail=44, trail_colour="#a02830", trail_row=4)           # a car, red light trail
    k.sprite(list(_CAR_L), {"b": "#5a3a5a", "B": "#9a6a8a", "g": "#9ac8e8", "k": "#0a0e18", "w": "#5a4a68", "h": "#fff0b0", "l": "#c8b878", "r": "#ff4a4a"},
             "left", 1, 20, box=(0, 146, 320, 9), trail=40, trail_colour="#a02830", trail_row=4)

    k.rows(SANS, 17, 98, 157, 12, 308, conn="#ffb86b", date="#eaf1fb", value="#ffffff", battery="#eaf1fb", label="#b6cae4", caps=("#08101e", "#ffb86b"))
    k.clock(160, 26, 290, 62, CLOCKF, CENTRE, "#f4f8ff", big=(28, 76))
