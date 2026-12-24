# SPDX-License-Identifier: GPL-3.0-or-later
"""The clock themes that are small worlds:  python worldfaces.py FOLDER [name[:caps] ...]     BLENDER=<blender.exe>, SAMPLES=n"""
from faces import *                                # noqa: F401,F403
from faces import PIXELS, dial, panel, temp, turned, reach      # noqa: F401
import faces


def rings(p, h=0., k=1., cx=0., cy=0.):
    """An outline as lists of points; y upwards from the line h."""
    out = []
    for q in QTransform.fromScale(8, 8).map(p).toSubpathPolygons():
        a = [((c.x() / 8 - cx) * k, (h - c.y() / 8 - cy) * k) for c in q]
        if len(a) > 3:
            out.append(a[:-1] if a[0] == a[-1] else a)
    return out


def row(fig, w, h, t, gap, colon, dots):
    """The four figures and the colon, centred: -> outlines, places"""
    g, slots, x = {}, [], -(4 * w + 2 * gap + colon) / 2
    for i, d in enumerate("1009"):
        g["d%d" % i] = rings(fig(d, w * 40, h * 40, t * 40), h * 40, 1 / 40); slots.append(("d%d" % i, x)); x += w + (colon if i == 1 else gap)
    g["colon"] = rings(moved(dots, 0, 0, 40), h * 40, 1 / 40); slots.insert(2, ("colon", -colon / 2))
    return g, slots


def world(scene, name, caps, glyphs, slots=(), **more):
    out = os.path.join(os.path.abspath(OUT), name + "_big.png").replace("\\", "/")
    job = dict(scene=scene, caps=caps, glyphs=glyphs, slots=slots, out=out, scenes=os.path.join(HERE, "places.py").replace("\\", "/"), samples=int(os.environ.get("SAMPLES", "200")), **more)
    j = os.path.join(OUT, name + ".json"); json.dump(job, open(j, "w"))
    r = subprocess.run([os.environ["BLENDER"], "-b", "--python-exit-code", "3", "--python", os.path.join(HERE, "worlds.py"), "--", j], capture_output=True, text=True)
    if r.returncode:
        print(r.stdout[-1500:], r.stderr[-2500:]); raise SystemExit(1)
    im = Image.open(out).convert("RGB").resize((W, H), Image.Resampling.BOX)
    s = Screen(); s.p.drawImage(QRectF(0, 0, W, H), QImage(im.tobytes(), W, H, W * 3, QImage.Format.Format_RGB888))
    return s


def tell(s, path, c, dark="#000000", a=.55):
    """Words over a picture: a soft dark edge keeps them readable."""
    s.soft(path, dark, a, 2.2); s.soft(path, dark, a * .8, .8); s.draw(path, c)


def monoliths(caps=False):
    w, h, t = 5.5, 10.6, 2.0
    g, slots = row(block, w, h, t, .75, 2.7, join(rounded(.55, h - 3.2, 1.6, 1.9, .1), rounded(.55, h - 7.4, 1.6, 1.9, .1)))
    s = world("monoliths", "monoliths" + ("_caps" if caps else ""), caps, g, slots)
    c = "#ffe9cf"
    tell(s, words("Thu 24 Dec", "narrow", CAP, 14, 34), c); tell(s, join(temp(4, "narrow", 188, 34), moved(cloud_sign(), 219, 13)), c); tell(s, moved(bluetooth(2.8), 284, 10), c)
    tell(s, words("3", "bold", CAP, 306, 162, "right"), "#ffc070", a=.9)
    return s.done()


def foundry(caps=False):
    w, h, t = 4.3, 7.6, 1.15
    g, slots = row(lambda d, *a: cutter(d, *a), w, h, t, .75, 2.2, join(diamond(1.1, 2.6, .62), diamond(1.1, 5.0, .62)))
    x0 = slots[0][1]; slots = [(n, x - x0) for n, x in slots]
    s = world("foundry", "foundry" + ("_caps" if caps else ""), caps, g, slots, plate=(4 * w + 1.5 + 2.2, h), heat=[.34, .34, .34, .44, 1.0])
    c = "#e6dccf"
    tell(s, words("THU 24 DEC", "narrow", CAP, 16, 159), c); tell(s, join(temp(4, "narrow", 182, 159), moved(cloud_sign(), 212, 138)), c); tell(s, moved(bluetooth(2.8), 254, 135), c)
    tell(s, words("3", "bold", CAP, 304, 159, "right"), "#ff9a4a")
    return s.done()


def ice(caps=False):
    w, h, t = 4.3, 8.4, 1.15
    g, slots = row(lambda d, *a: cutter(d, *a), w, h, t, .8, 2.3, join(circle(1.15, 2.8, .66), circle(1.15, 5.8, .66)))
    s = world("ice", "ice" + ("_caps" if caps else ""), caps, g, slots, y=-9.3, long=1.95)
    c = "#e4fbff"
    tell(s, words("Thu 24 Dec", "narrow", CAP, 14, 34), c, "#02141c"); tell(s, join(temp(-2, "narrow", 186, 34), moved(cloud_sign(), 229, 13)), c, "#02141c"); tell(s, moved(bluetooth(2.8), 284, 10), c, "#02141c")
    tell(s, words("3", "bold", CAP, 306, 104, "right"), "#9ff6ff", "#02141c")
    return s.done()


def street(caps=False):
    lit = {"8,1": True, "8,3": True}
    for d, c in zip("1009", (0, 4, 10, 14)):
        for i, v in enumerate(PIXELS[d]):
            lit["%d,%d" % (c + i % 3, i // 3)] = v == "1"
    s = world("street", "street" + ("_caps" if caps else ""), caps, {"CAPS": rings(words("CAPS", "bold", 84, 0, 84), 84, 1 / 40)}, lit=lit)
    c = "#ffe2ae"
    tell(s, words("THU 24 DEC", "narrow", CAP, 14, 164), c, a=.75); tell(s, temp(4, "narrow", 186, 164), c, a=.75); tell(s, moved(bluetooth(2.8), 240, 140), c, a=.75); tell(s, words("3", "bold", CAP, 304, 164, "right"), "#ffc050", a=.75)
    return s.done()


def movement(caps=False, hour=10, minute=9):
    k = 1 / 8

    def r(p): return rings(p, 0, k, W / 2, -H / 2)
    outer, inner = rounded(4, 4, W - 8, H - 8, 11), rounded(17, 17, W - 34, H - 34, 4)
    ticks = QPainterPath()
    for i in range(60):
        L = reach(math.radians(i * 6), 0); wide = 3.4 if i % 5 == 0 else 1.5
        ticks = ticks.united(turned(rounded(-wide / 2, -L - 9, wide, 40, 0), i * 6).intersected(rounded(7, 7, W - 14, H - 14, 8).subtracted(rounded(15, 15, W - 30, H - 30, 4))))
    a, b = minute * 6, (hour % 12) * 30 + minute / 2
    L, l2 = reach(math.radians(a), 13), 78

    def blade(n, half): return poly((0, -n), (-half, -n * .62), (-half * .55, 0), (half * .55, 0), (half, -n * .62))
    g = dict(frame=r(outer.subtracted(inner)), ticks=r(ticks), minute=r(turned(blade(L, 5.5), a)), minute_in=r(turned(poly((0, -L * .90), (-2.6, -L * .62), (0, -L * .32), (2.6, -L * .62)), a)),
             hour=r(turned(blade(l2, 8.5), b)), hour_in=r(turned(poly((0, -l2 * .86), (-4.6, -l2 * .62), (0, -l2 * .38), (4.6, -l2 * .62)), b)), three=r(words("3", "barlow", CAP, W / 2, H / 2 + 12, "centre")), plate=r(join(rounded(84, 112, 152, 37, 9), rounded(27, 67, 74, 38, 9), circle(272, 86, 21))))
    s = world("movement", "movement" + ("_caps" if caps else ""), caps, g, frame=1)
    c = "#ffffff"
    tell(s, words("THU 24 DEC", "narrow", CAP, W / 2, 143, "centre"), c, "#04100f", .8); tell(s, join(temp(4, "narrow", 34, 98), moved(cloud_sign(), 64, 77)), c, "#04100f", .8); tell(s, moved(bluetooth(2.8), 260.5, 74), c, "#04100f", .8)
    return s.done()


def glass(caps=False):
    w, h, t = 5.3, 9.2, 1.75
    g, slots = row(block, w, h, t, .55, 2.5, join(circle(1.25, 3.0, .8), circle(1.25, 6.6, .8)))
    slots = [slots[0], slots[1], slots[3], slots[4], slots[2]]
    s = world("glass", "glass" + ("_caps" if caps else ""), caps, g, slots)
    c = "#20242a"
    p = join(words("THU 24 DEC", "narrow", CAP, 14, 162), temp(4, "narrow", 180, 162), moved(cloud_sign(), 210, 141), moved(bluetooth(2.8), 250, 138))
    s.soft(p, "#ffffff", .8, 2.5); s.draw(p, c)
    s.draw(circle(294, 150, 17), "#20242a"); s.text("3", "bold", CAP, 294, 162, "#ffffff", "centre")
    return s.done()


WORLDS = dict(monoliths=monoliths, foundry=foundry, ice=ice, street=street, movement=movement, glass=glass)

if __name__ == "__main__":
    for n in sys.argv[2:] or WORLDS:
        n, _, o = n.partition(":")
        WORLDS[n](caps=o == "caps").save(os.path.join(OUT, n + ("_caps" if o else "") + ".png")); print("done", n, o, flush=True)
