# SPDX-License-Identifier: GPL-3.0-or-later
"""The clock themes for the keyboard's main screen, as pictures of 320 x 172 pixels in the panel's 16-bit colours.
    python faces.py FOLDER [theme ...]      BLENDER=<blender.exe> for the themes with real relief"""
import json
import subprocess

from glyphs import *                               # noqa: F401,F403
from glyphs import K as _K                         # noqa: F401
import make_options as M
from PIL import Image, ImageChops, ImageDraw, ImageFilter
from make_options import QBrush, QColor, QImage, QPainter, Screen, W, H, colour, down, flat, lerp, random

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else "."
KK = 4
CAP = 24                                           # capitals of all words: 24 px = 2.8 mm
MM = .112


def mask(path):
    q = QImage(W * KK, H * KK, QImage.Format.Format_Grayscale8); q.fill(0)
    p = QPainter(q); p.setRenderHint(QPainter.RenderHint.Antialiasing); p.scale(KK, KK); p.fillPath(path or QPainterPath(), QColor("white")); p.end()
    return Image.frombytes("L", (W * KK, H * KK), bytes(q.constBits()), "raw", "L", q.bytesPerLine()).tobytes()


def panel(im):
    """To the panel: its size, its 16 bits with a fixed pattern."""
    im = im.convert("RGB")
    if im.size != (W, H):
        im = im.resize((W, H), Image.Resampling.BOX)
    px = im.load()
    for y in range(H):
        for x in range(W):
            t = (M.BAYER[(y & 3) * 4 + (x & 3)] - 7.5) / 16.5
            px[x, y] = tuple(round(min(m, max(0, round(v * m / 255 + t))) * 255 / m) for v, m in zip(px[x, y], (31, 63, 31)))
    return im


def relief(theme, name, caps, layers, **more):
    files = {}
    for n, p in layers.items():
        files[n] = os.path.join(OUT, "%s_%s.raw" % (name, n)).replace("\\", "/")
        open(files[n], "wb").write(mask(p))
    out = os.path.join(os.path.abspath(OUT), name + "_big.png").replace("\\", "/")
    job = dict(k=KK, theme=theme, caps=caps, layers=files, out=out, scene=os.path.join(HERE, "scenes.py").replace("\\", "/"), **more)
    j = os.path.join(OUT, name + ".json"); json.dump(job, open(j, "w"))
    r = subprocess.run([os.environ["BLENDER"], "-b", "--python-exit-code", "3", "--python", os.path.join(HERE, "light.py"), "--", j], capture_output=True, text=True)
    if r.returncode:
        print(r.stdout[-1800:], r.stderr[-1800:]); raise SystemExit(1)
    for f in files.values(): os.remove(f)
    return panel(Image.open(out))


def degree(cap, x, base):
    r = cap * .13
    return circle(x + r * 1.6, base - cap + r * 1.4, r * 1.45).subtracted(circle(x + r * 1.6, base - cap + r * 1.4, r * .75))


def temp(n, kind, x, base):
    t = words(str(n).replace("-", "\u2212"), kind, CAP, x, base)
    return join(t, degree(CAP, t.boundingRect().right() + 2, base))


# ---------------------------------------------------------------- 1  Milled
def milled(caps=False, silver=False):
    y, w, h, t = 17, 47, 86, 12
    xs = (14, 71, 145, 202)
    time = join(*(moved(cutter(d, w, h, t), x, y) for d, x in zip("1009", xs)), diamond(131.5, y + h * .32, 7.5), diamond(131.5, y + h * .68, 7.5))
    base = 154
    small = join(words("THU 24 DEC", "narrow", CAP, 18, base), temp(4, "narrow", 241, base), moved(cloud_sign(), 273, base - 21), moved(bluetooth(3), 272, y + h - 24))
    return relief("milled", "milled" + ("_silver" if silver else "") + ("_caps" if caps else ""), caps, dict(time=time, small=small, coin=circle(283, 38, 21), coin_no=words("3", "barlow", CAP, 283, 50, "centre"), seam=rounded(16, 112, 288, 9, 4.5)), silver=silver)


# ---------------------------------------------------------------- 2  Edge light
def edge(caps=False):
    f = words("10", "bold", 104, 12, 118), words("09", "bold", 104, 308, 118, "right")
    im = relief("edge", "edge" + ("_caps" if caps else ""), caps, dict(time=join(*f)))
    s = Screen(); s.p.drawImage(QRectF(0, 0, W, H), QImage(im.tobytes(), W, H, W * 3, QImage.Format.Format_RGB888))
    c = "#8d877c"
    s.text("Thu 24 Dec", "narrow", CAP, 16, 157, c)
    s.draw(temp(4, "narrow", 180, 157), c); s.draw(moved(cloud_sign(), 211, 136), c)
    s.draw(moved(bluetooth(2.6), 254, 133), c)
    s.text("3", "bold", CAP, 306, 157, "#ffe9c9", "right")
    return s.done()


# ---------------------------------------------------------------- 3  Lower case
def lower(caps=False):
    x, base, X = 16, 98, 58
    out = []
    for d in "10:09":
        slot = {":": 23, "1": 45}.get(d, 65)
        g, w = nib(d, X, caps, 16 if not caps else 18, 3.4)
        out.append(moved(g, x + (slot - w) / 2, base)); x += slot
    t = "THU 24 DEC" if caps else "thu 24 dec"
    small = join(words(t, "narrow", CAP, 18, 156), temp(4, "narrow", 191, 156), moved(cloud_sign(), 222, 135), moved(bluetooth(2.6), 284, 132))
    return relief("lower", "lower" + ("_caps" if caps else ""), caps, dict(time=join(*out), small=small, note=words("3", "barlow", CAP, 296, base - X + 24, "centre")), ink="#c8321e" if caps else "#16191b")


# ---------------------------------------------------------------- 4  The frame is the dial
def reach(a, inset, r=None):
    """How far it is from the middle to the frame in direction a (0 = up)."""
    dx, dy = math.sin(a), -math.cos(a)
    return min((W / 2 - inset) / abs(dx) if abs(dx) > 1e-9 else 1e9, (H / 2 - inset) / abs(dy) if abs(dy) > 1e-9 else 1e9)


def turned(p, deg):
    t = QTransform(); t.translate(W / 2, H / 2); t.rotate(deg)
    return t.map(p)


def dial(caps=False, hour=10, minute=9):
    outer, inner = rounded(5, 5, W - 10, H - 10, 11), rounded(16, 16, W - 32, H - 32, 4)
    band = outer.subtracted(inner)
    ticks, marks = QPainterPath(), QPainterPath()
    for i in range(60):
        L = reach(math.radians(i * 6), 0)
        p = turned(rounded(-.8, -L - 9, 1.6, 40, 0), i * 6)
        ticks = ticks.united(p.intersected(rounded(8, 8, W - 16, H - 16, 8).subtracted(rounded(15, 15, W - 30, H - 30, 4))))
        if i % 5 == 0 and i:
            L = reach(math.radians(i * 6), 19)
            marks = marks.united(turned(rounded(-2.8, -L, 5.6, 13, 1), i * 6))
    marks = marks.united(diamond(W / 2, 30, 8, 10))
    a = minute * 6
    L = reach(math.radians(a), 13)
    m = turned(poly((0, -L), (-5, -L * .25), (-3.5, 0), (3.5, 0), (5, -L * .25)), a)
    b = (hour % 12) * 30 + minute / 2
    hh = turned(poly((0, -min(80, reach(math.radians(b), 34))), (-8, -26), (-5, 0), (5, 0), (8, -26)), b)
    pr = join(words("THU 24 DEC", "narrow", CAP, W / 2, 135, "centre"), temp(4, "narrow", 50, 98), moved(cloud_sign(), 81, 77), moved(bluetooth(2.6), 231, 74))
    return relief("dial", "dial" + ("_caps" if caps else ""), caps, dict(frame=band, ticks=ticks, marks=marks, minute=m, hour=hh, hub=circle(W / 2, H / 2, 21), hub_no=words("3", "barlow", CAP, W / 2, H / 2 + 12, "centre"), print=pr))


# ---------------------------------------------------------------- 5  Raked sand
def sand(caps=False):
    w, h, t = 46, 66, 16
    rows = (("1", 16, 14), ("0", 68, 14), ("0", 16, 92), ("9", 68, 92))
    time = join(*(moved(cutter(d, w, h, t), x, y) for d, x, y in rows))
    small = join(words("Thu 24 Dec", "narrow", CAP, 158, 122), temp(4, "narrow", 158, 156), moved(cloud_sign(), 189, 135), moved(bluetooth(3), 282, 132))
    return relief("sand", "sand" + ("_caps" if caps else ""), caps, dict(time=time, pebble=moved(oval(0, 0, 52, 42, .6), 226, 22), pebble_no=words("3", "barlow", CAP, 252, 55, "centre"), small=small, plain=rounded(146, 89, 400, 200, 10), lock=join(words("A", "bold", CAP, 251, 154, "centre"), rounded(241, 158, 20, 3, 1)) if caps else None))


# ---------------------------------------------------------------- 6  Overprint
def overprint(caps=False):
    w, h, t, y = 100, 124, 33, -4
    inks = ("#ffc91a", "#ff5f6e", "#2cc3bd", "#6aa8ff")
    xs = (-14, 51, 137, 223)
    sheet = Image.new("RGB", (W * 4, H * 4), "#f6f6f2")
    for i, (d, x, c) in enumerate(zip("1009", xs, inks)):
        m = Image.frombytes("L", (W * KK, H * KK), mask(moved(block(d, w, h, t), x, y)))
        rnd = random.Random(i)
        grain = Image.frombytes("L", (W, H), bytes(rnd.choice((255, 255, 255, 255, 236, 226)) for _ in range(W * H))).resize(m.size, Image.Resampling.NEAREST)
        sheet = ImageChops.multiply(sheet, Image.composite(Image.new("RGB", m.size, c), Image.new("RGB", m.size, "white"), ImageChops.multiply(m, grain)))
    im = sheet.resize((W, H), Image.Resampling.BOX)
    s = Screen(); s.p.drawImage(QRectF(0, 0, W, H), QImage(im.tobytes(), W, H, W * 3, QImage.Format.Format_RGB888))
    k = "#17181c"
    if caps:
        s.fill(k, 0, 126, W, 46)
    c = "#f6f6f2" if caps else k
    s.text("THU 24 DEC", "narrow", CAP, 14, 160, c)
    s.draw(temp(4, "narrow", 186, 160), c); s.draw(moved(cloud_sign(), 217, 139), c)
    s.draw(moved(bluetooth(3), 284, 136), c)
    s.draw(circle(250, 100, 19), k); s.text("3", "bold", CAP, 250, 112, "#f6f6f2", "centre")
    return s.done()


# ---------------------------------------------------------------- 7  The house
PIXELS = {"0": "111101101101111", "1": "010110010010111", "9": "111101111001111"}
SKY = {"cloud": ("#7e96a3", "#c9d3d3"), "rain": ("#4d606c", "#8b9a9f"), "snow": ("#8796a3", "#d5dadd"), "sun": ("#6fb0d2", "#d3e6e4"), "night": ("#0b1826", "#2a4656")}


def clouds(s, tone, seed, n, y0, y1, a):
    r = random.Random(seed)
    for i in range(n):
        k = r.uniform(1.4, 2.6)
        s.soft(moved(cloud_sign(), r.uniform(-30, 300), r.uniform(y0, y1), k), tone, a, 2.2)


def house(caps=False, sky="cloud", time="1009", count="3", temperature=4):
    s = Screen(); r = random.Random(11)
    night = sky == "night"
    top, low = SKY[sky]
    s.fill(down((0, top), (1, low), y0=0, y1=130), 0, 0, W, H)
    if sky == "sun":
        s.soft(circle(284, 26, 15), "#fff3c9", .8, 9); s.draw(circle(284, 26, 13), "#fff6d8")
    if night:
        for _ in range(26):
            s.draw(circle(r.uniform(4, 316), r.uniform(2, 90), r.choice((.5, .6, .9))), "#e8f0f2", r.uniform(.4, .95))
        s.soft(circle(287, 27, 13), "#dfe8e2", .35, 7); s.draw(circle(287, 27, 12).subtracted(circle(281, 23, 11)), "#f3efdc")
    if sky in ("cloud", "rain", "snow"):
        clouds(s, "#f2f4f2" if sky != "rain" else "#a9b4b8", 5, 5, -12, 34, .75); clouds(s, "#5d707c", 9, 3, -16, 4, .35)
    # the neighbours, further away
    far = lerp(low, "#22343d", .55 if not night else .75)
    for x, y, w in ((-4, 74, 30), (252, 92, 34), (284, 70, 44)):
        s.draw(rounded(x, y, w, 110, .5), far)
        s.draw(rounded(x + w * .62, y - 9, 5, 12, .3), far)
        if sky == "snow":
            s.draw(rounded(x - .5, y - 1.5, w + 1, 3.4, 1.5), "#eef2f3")
        for i in range(int((w - 6) // 9)):
            for j in range(9):
                if y + 7 + j * 12 < 150:
                    s.draw(rounded(x + 5 + i * 9, y + 7 + j * 12, 4.4, 6, .3), "#ffd98c" if r.random() < .22 else lerp(far, "#10181c", .45), .8)
    # the house
    x0, y0, px, py = 14, 44, 14, 15
    wall, dark = ("#4a2f2c", "#37221f") if not night else ("#33211f", "#241614")
    x1 = x0 + 17 * px + 4
    s.draw(rounded(x0, y0 - 3, x1 - x0, 126, .5), down((0, wall), (1, dark), y0=40, y1=160))
    s.draw(rounded(x0 - 4, y0 - 8, x1 - x0 + 8, 5, 1), lerp(wall, "#ffffff", .22)); s.draw(rounded(x0 - 2, y0 - 3, x1 - x0 + 4, 2, 0), "#000000", .35)
    for x in (30, 64, 226):                        # chimneys
        s.draw(rounded(x, y0 - 21, 9, 14, .5), dark); s.draw(rounded(x - 1.5, y0 - 23, 12, 3.4, .5), lerp(wall, "#ffffff", .15))
    lit = {}
    cols = (0, 4, 10, 14)
    for d, c in zip(time, cols):
        for i, v in enumerate(PIXELS[d]):
            lit[c + i % 3, i // 3] = v == "1"
    for c in range(17):
        for w in range(5):
            x, y = x0 + 2 + c * px + 2, y0 + w * py + 2.2
            if c in (3, 7, 9, 13) :
                continue                           # bare wall between the figures
            if c == 8:                             # the staircase: two round windows are the colon
                if w in (1, 3):
                    s.soft(circle(x + 5, y + 5.5, 6), "#ffcf75", .5, 3); s.draw(circle(x + 5, y + 5.5, 5), "#ffe2a0")
                continue
            box = rounded(x, y, 10, 11.6, .6)
            if not lit.get((c, w)):
                s.draw(box, "#1c1d24" if not night else "#12131a"); s.draw(poly((x, y), (x + 6, y), (x, y + 7)), "#8fa9b8", .16 if not night else .06)
                s.draw(rounded(x - .6, y + 11.6, 11.2, 1.3, 0), "#000000", .3)
                continue
            warm = r.choice(("#ffdd92", "#ffe3a6", "#ffd686", "#ffeab8", "#ffdf98"))
            s.soft(box, warm, .42, 2.6)
            s.draw(box, down((0, warm), (1, lerp(warm, "#f0953f", .20)), y0=y, y1=y + 12))
            k = r.randrange(7)
            if k == 0:                             # curtains
                s.draw(poly((x, y), (x + 3.4, y), (x, y + 11.6)), "#d98a5e", .7); s.draw(poly((x + 10, y), (x + 6.6, y), (x + 10, y + 11.6)), "#d98a5e", .7)
            elif k == 1:                           # a plant on the sill
                s.draw(rounded(x + 5.4, y + 8.8, 3, 2.8, .3), "#8b4a35"); s.draw(circle(x + 6.9, y + 7.2, 2.3), "#4d7a50")
            elif k == 2:                           # a lamp
                s.draw(poly((x + 3.4, y), (x + 3.8, y), (x + 3.8, y + 2.5), (x + 6, y + 5), (x + 1.2, y + 5), (x + 3.4, y + 2.5)), "#a34b32")
            elif k == 3:                           # a blind, half down
                s.draw(rounded(x, y, 10, 4.4, 0), "#fff6e2", .85)
            s.line(line((x + 5, y), (x + 5, y + 11.6)), "#6a3d2a", .7, .55, Qt.PenCapStyle.FlatCap)
            s.draw(rounded(x - .8, y + 11.6, 11.6, 1.5, 0), lerp(wall, "#ffffff", .30))
    cx, cy = x0 + 4 + 12 * px, y0 + 2.2            # the cat, always in the same window: top right of the third figure
    cat = join(oval(cx + 2.6, cy + 5.6, cx + 7.6, cy + 11.7, .6), circle(cx + 5.1, cy + 4.6, 2.1), poly((cx + 3.1, cy + 4.2), (cx + 3.3, cy + 1.6), (cx + 5, cy + 3)), poly((cx + 7.1, cy + 4.2), (cx + 6.9, cy + 1.6), (cx + 5.2, cy + 3)))
    s.draw(cat, "#1a1210")
    # the shop: its sign is the date
    s.draw(rounded(x0, 122, x1 - x0, 44, 0), "#1b2a2c"); s.draw(rounded(x0, 121, x1 - x0, 2, 0), lerp(wall, "#ffffff", .25))
    s.draw(rounded(x0 + 4, 126, 170, 34, 2), "#0f1b1d")
    s.text("THU 24 DEC", "narrow", CAP, x0 + 12, 155, "#d9cfae")
    # the door: its number is how many wait
    if count:
        s.soft(rounded(202, 128, 40, 38, 2), "#ffcf75", .5, 5)
        s.draw(rounded(202, 126, 40, 40, 3), "#ffd98c"); s.text(count, "bold", CAP, 222, 157, "#3a1f16", "centre")
    else:
        s.draw(rounded(202, 126, 40, 40, 3), "#241614")
    for x, y, k in ((262, 158, 9), (272, 154, 11), (300, 156, 11), (312, 152, 12)):      # hedge at the foot of the post
        s.draw(circle(x, y, k), "#223b35" if not night else "#10201d")
    # the street, and a post with the temperature and the link
    s.fill(down((0, "#26343a" if not night else "#141f26"), (1, "#18242a" if not night else "#0c141a"), y0=164, y1=172), 0, 164, W, 8)
    s.draw(rounded(284.5, 76, 4, 90, 0), "#121b1f")
    t = temp(temperature, "narrow", 0, 129); b = t.boundingRect(); half = max(22.5, b.width() / 2 + 6)      # the board is as wide as the number needs
    s.draw(rounded(286.5 - half, 100, half * 2, 34, 3), "#f3f1e6"); s.draw(t.translated(286.5 - b.center().x(), 0), "#1b2a2c")
    s.draw(circle(286.5, 80, 17), "#f3f1e6"); s.draw(circle(286.5, 80, 15), "#1f5fa8"); s.draw(moved(bluetooth(2.8), 274.7, 68), "#ffffff")
    # the sign on the roof
    if caps:
        t = words("CAPS", "bold", CAP, 138, 32.5, "centre")
        s.soft(rounded(94, 4, 88, 32, 3), "#ff5a36", .75, 7); s.draw(rounded(92, 4, 92, 33, 3), "#ff4a26"); s.draw(moved(t, 0, 0), "#fff6ea")
    else:
        for x in (100, 126, 152, 178):
            s.line(line((x, 36), (x, 26)), "#26353c", .8, .55)
        s.line(line((96, 26), (182, 26)), "#26353c", .8, .55)
    if sky == "rain":
        for _ in range(150):
            x, y = r.uniform(-5, 325), r.uniform(-5, 165); n = r.uniform(5, 10)
            s.line(line((x, y), (x - n * .22, y + n)), "#dfe9ec", .55, .42)
    if sky == "snow":
        s.draw(rounded(x0 - 4, y0 - 11, x1 - x0 + 8, 4, 2), "#f6f8f8")
        for _ in range(110):
            s.draw(circle(r.uniform(0, 320), r.uniform(0, 166), r.choice((.7, .9, 1.3))), "#ffffff", .85)
        s.fill("#e9eeef", 0, 166, W, 6)
    return s.done()


ALL = dict(house=house, milled=milled, edge=edge, lower=lower, dial=dial, sand=sand, overprint=overprint)

if __name__ == "__main__":
    for n in sys.argv[2:] or ALL:
        n, _, o = n.partition(":")
        kw = dict((k.split("=") if "=" in k else (k, True)) for k in o.split(",") if k)
        if kw.get("sky") == "snow":
            kw["temperature"] = "-2"
        ALL[n](**kw).save(os.path.join(OUT, n + "".join("_" + str(v if v is not True else k) for k, v in kw.items() if k not in ("caps", "temperature")) + ("_caps" if "caps" in kw else "") + ".png"))
        print("done", n, o, flush=True)
