# SPDX-License-Identifier: GPL-3.0-or-later
"""The six places. Read by worlds.py. Units are metres; the viewer looks along +y, z is up."""
SLOTS = job["slots"]                               # name of the outline, x of its left edge; heights in the outline's own units


def scene_monoliths():
    """The time stands in a plain like stones set up long ago; the sun is behind them, somebody with a lantern has come to look."""
    stone = Mat("#4a4540", rough=.75, bump=.16, scale=1.0, speck=.5, detail=13)
    if CAPS: stone.veins("#ff7a1e", 14, .55, .035)
    for n, x in SLOTS:
        o = shape(n, stone, 2.6, .16, True, (x, 0, -.5)); o.rotation_euler[2] = math.radians(rnd.uniform(-2.5, 2.5))
    g = waves(3, 6, .02); d = waves(8, 4, .25)
    land(-120, 120, -26, 214, 420, lambda X, Y: g(X, Y) * .8 + d(X, Y) * .09 - .1, Mat("#6b5a44", rough=.95, bump=.06, scale=3, speck=.4))
    r = waves(21, 6, .006, True)
    land(-420, 420, 150, 560, 360, lambda X, Y: np.clip((r(X, Y) + .15) * 85, -4, 200) * np.clip((Y - 150) / 120, 0, 1), Mat("#3a3a40", rough=.95))
    dark, lampm = Mat("#0d0b0a", rough=.9), Mat("#ffd08a", glow="#ffb35a", power=90)
    px, py = 5.6, -7.5                             # the wanderer, 1.75 m
    rod((px, py, 0), (px, py, 1.25), .34, dark, 12, .16); ball(px, py, 1.5, .17, dark, 16); rod((px + .1, py, 1.1), (px + .55, py, .95), .05, dark, 8); ball(px + .58, py, .72, .10, lampm, 16)
    lamp("POINT", (px + .6, py - .2, .75), 260, "#ffb35a", .1)
    for _ in range(26):
        x, y = rnd.uniform(-24, 24), rnd.uniform(-12, 20); s = rnd.uniform(.1, .5)
        o = ball(x, y, 0, s, stone, 8); o.scale = (1.4, 1, .7)
    sky("#e07a34", "#14304e", .62, "#3b3440", .52, 1.6)
    lamp("SUN", (5, 60, 11), 6.5, "#ff9c50", .02, (0, 0, 2)); fog(.0062, "#ffd9b8", (260, 260, 13), (0, 70, 5.4), .74)
    lamp("AREA", (-30, -30, 22), 15000, "#7fb0ea", 16, (0, 0, 5))
    camera((0, -33, 2.3), (0, 0, 6.7), 32)


def scene_foundry():
    """Black moulds, one for each figure. The newest one still glows and cools until the next minute."""
    w, h = job["plate"]
    rect = [(-3, -3), (w + 3, -3), (w + 3, h + 3), (-3, h + 3)]
    holes = [ring for n, x in SLOTS for ring in [[(a + x, b) for a, b in q] for q in G[n]]]
    iron = Mat("#1d1f21", 1, .46, bump=.035, scale=2.2, speck=.35, detail=12)
    shape([rect] + holes, iron, 1.4, .07, at=(-w / 2, -h / 2, 0))
    hot = [1.0 if CAPS else k for k in job["heat"]]
    for (n, x), k in zip(SLOTS, hot):
        m = Mat("#2a2422", .6, .38, bump=.05, scale=1.6, detail=10)
        no = m.noise(.9, 9); lo, hi = ("#c81e00", "#ffb42e") if k > .5 else ("#200400", "#8c1c04")
        r = m.ramp([(.32, rgb(lo)), (.62, rgb(hi))]); m.t.links.new(no.outputs[0], r.inputs[0]); m.t.links.new(r.outputs[0], m.b.inputs["Emission Color"]); m.b.inputs["Emission Strength"].default_value = 7.5 * k if k > .5 else 1.5 * k / .3
        shape(n, m, .5, at=(x - w / 2, -h / 2, -.45 + .3 * (k > .5)))
        if k > .5: lamp("AREA", (x - w / 2 + 2, 0, 2.2), 260 * k, "#ff6a1c", 3, (x - w / 2 + 2, 0, -1), 6)
    cube(-60, -60, -3, 60, 60, -.72, Mat("#141414", .8, .6, bump=.05, scale=.8))
    for sx in ():                                  # clamps and bolts: out of the picture at this distance
        for sy in (-1, 1):
            cx, cy2 = sx * (w / 2 + 1.7), sy * (h / 2 + 1.7)
            bolt = Mat("#6b6f72", 1, .32, bump=.01, scale=6)
            rod((cx, cy2, .5), (cx, cy2, .95), .8, bolt, 40); rod((cx, cy2, .9), (cx, cy2, 1.6), .5, bolt, 6)
    e = Mat("#ff9a3a", glow="#ff8a2a", power=60)
    hx = SLOTS[-1][1] - w / 2 + 2
    for _ in range(46):                            # sparks over the newest figure
        a, z = rnd.uniform(0, 6.3), rnd.uniform(.9, 5); q = rnd.uniform(.4, 1.1) * z
        x, y = hx + math.cos(a) * q, math.sin(a) * q + 1
        rod((x, y, z), (x + math.cos(a) * .16, y + math.sin(a) * .16, z + rnd.uniform(-.05, .25)), rnd.uniform(.012, .035), e, 6)
    sky("#0b0d10", "#0b0d10", .6)
    lamp("AREA", (-14, 12, 9), 2600, "#bcd2ea", 3, (0, 0, 0), 16); lamp("AREA", (13, 14, 7), 900, "#ffd9b0", 3, (0, 0, 0), 9)
    fog(.012, "#ffc9a0", (80, 80, 16), (0, 0, 8), .3)
    camera((0, -14.5, 23.5), (0, -.9, 0), 39, (0, 0, 0), .5)


def scene_ice():
    """A frozen lake; the time glows under the ice, mountains and northern light behind."""
    ice = bpy.data.materials.new("ice"); ice.use_nodes = True; M0 = Mat("#0f3a4c", rough=.10, bump=.012, scale=1.3, detail=10); ice = M0
    t = M0.t; tr = t.nodes.new("ShaderNodeBsdfTransparent"); tr.inputs[0].default_value = rgb("#9fd8e6"); mx = t.nodes.new("ShaderNodeMixShader"); out = next(x for x in t.nodes if x.type == "OUTPUT_MATERIAL")
    v = t.nodes.new("ShaderNodeTexVoronoi"); v.feature = "DISTANCE_TO_EDGE"; v.inputs["Scale"].default_value = .33; co = t.nodes.new("ShaderNodeTexCoord"); wob = M0.noise(.8); mm = t.nodes.new("ShaderNodeMixRGB"); mm.inputs[0].default_value = .5
    t.links.new(co.outputs["Object"], mm.inputs[1]); t.links.new(wob.outputs["Color"], mm.inputs[2]); t.links.new(mm.outputs[0], v.inputs["Vector"])
    cr = M0.ramp([(0, (.75, .95, 1, 1)), (.012, rgb("#0f3a4c"))]); t.links.new(v.outputs[0], cr.inputs[0]); t.links.new(cr.outputs[0], M0.b.inputs["Base Color"])
    op = M0.ramp([(0, (.75, .75, .75, 1)), (.02, (.20, .20, .20, 1))]); t.links.new(v.outputs[0], op.inputs[0])
    t.links.new(op.outputs[0], mx.inputs[0]); t.links.new(tr.outputs[0], mx.inputs[1]); t.links.new(M0.b.outputs[0], mx.inputs[2]); t.links.new(mx.outputs[0], out.inputs["Surface"])
    cube(-200, -30, -.02, 200, 90, 0, ice)
    light = "#ff5a2e" if CAPS else "#4fe4ff"
    gl = Mat("#0a2a33", glow=light, power=2.1)
    for n, x in SLOTS:
        o = shape(n, gl, .3, .05, at=(x, job["y"], -.75)); o.scale[1] = job["long"]             # drawn long, as on a road, to look right from here
        for q in range(1, 8):                      # its light in the ice, weaker further out
            o = shape(n, Mat("#02141c", rough=1, glow=light, power=.62 * .60 ** q), .02, at=(x, job["y"], -.95 - q * .06)); o.data.offset = q * .20; o.scale[1] = job["long"]
    cube(-200, -30, -6, 200, 90, -5, Mat("#02141c", rough=1))
    r = waves(31, 6, .010, True)
    land(-190, 190, 62, 190, 420, lambda X, Y: np.clip((r(X, Y) + .10) * 46, -1, 90) * np.clip((Y - 62) / 34, 0, 1), Mat("#c3d7e4", rough=.85, bump=.5, scale=.12, speck=.35))
    s = waves(5, 5, .06)
    land(-90, 90, 24, 66, 260, lambda X, Y: s(X, Y) * .35 - .12 + np.clip((Y - 44) / 30, 0, 1) * .9, Mat("#dfeaf0", rough=.9))
    for _ in range(46):                            # shards pushed up along the shore, and a few near
        x, y, q = rnd.uniform(-26, 26), rnd.uniform(19, 27), rnd.uniform(.5, 2.6)
        rod((x, y, -.4), (x + rnd.uniform(-.5, .5) * q, y + rnd.uniform(-.3, .3), q), .34 * q ** .7, Mat("#8fdcf0", rough=.08, glass=.85, ior=1.31), 5, .03)
    sky("#1b5568", "#03101c", 1.0, "#1d8f78", .42, 1.1)
    lamp("SUN", (-40, 60, 26), 1.6, "#a9d8ff", .02, (0, 10, 0)); lamp("AREA", (0, 40, 40), 16000, "#46e0b8", 50, (0, 20, 0))
    fog(.0022, "#a8e6f0", (400, 160, 9), (0, 90, 4.4), .5)
    camera((0, -25.5, 8.6), (0, 6, 3.1), 29)


def scene_street():
    """A corner house in the rain. Its lit windows are the time."""
    lit = job["lit"]; brick = Mat("#6a3226", rough=.85, speck=.3, scale=5)
    b = brick.t.nodes.new("ShaderNodeTexBrick"); b.inputs["Scale"].default_value = 1.0; b.inputs["Color1"].default_value, b.inputs["Color2"].default_value, b.inputs["Mortar"].default_value = rgb("#7a3a2b"), rgb("#552619"), rgb("#2a1813")
    b.inputs["Brick Width"].default_value, b.inputs["Row Height"].default_value, b.inputs["Mortar Size"].default_value = .34, .12, .012
    co, mp = brick.t.nodes.new("ShaderNodeTexCoord"), brick.t.nodes.new("ShaderNodeMapping"); mp.inputs["Rotation"].default_value = (math.pi / 2, 0, 0); brick.t.links.new(co.outputs["Object"], mp.inputs[0]); brick.t.links.new(mp.outputs[0], b.inputs["Vector"]); brick.t.links.new(b.outputs[0], brick.b.inputs["Base Color"])
    trim, dark, slate = Mat("#8d7f70", rough=.8, bump=.02, scale=6), Mat("#12100f", rough=.6), Mat("#1f2529", rough=.45, bump=.02, scale=3)
    pw, ph, z0 = 1.42, 1.62, 3.55
    W0 = -8.5 * pw; W1 = -W0; top = z0 + 5 * ph + .2
    cube(W0 - .7, 0, 0, W1 + .7, 9, top, brick)
    cube(W0 - 1.0, -.38, top, W1 + 1.0, 9.3, top + .32, trim, .05); cube(W0 - .85, -.2, top - .35, W1 + .85, .1, top, trim, .04); cube(W0 - .9, -.3, 3.1, W1 + .9, .1, 3.38, trim, .04)
    for i in range(int((W1 - W0) / .6)): cube(W0 + i * .6, -.24, top - .3, W0 + i * .6 + .2, 0, top - .05, trim)
    glass_dark = Mat("#0b1016", rough=.08, coat=1)
    for (c, r), on in [((c, r), lit.get("%d,%d" % (c, r))) for c in range(17) for r in range(5)]:
        if c in (3, 7, 9, 13): continue
        x, z = W0 + (c + .5) * pw, z0 + (4 - r + .5) * ph
        if c == 8:
            if r in (1, 3):
                rod((x, -.12, z), (x, .02, z), .52, trim, 40); rod((x, -.16, z), (x, 0, z), .42, Mat("#ffc060", glow="#ffb040", power=4.5), 40)
            continue
        w2, h2 = .44, .60
        cube(x - w2 - .09, -.10, z - h2 - .09, x + w2 + .09, .02, z + h2 + .09, trim)
        if on:
            c1 = rnd.choice(("#ffb04a", "#ffbe60", "#ffa53c", "#ffc878")); cube(x - w2, -.13, z - h2, x + w2, -.04, z + h2, Mat(c1, glow=c1, power=rnd.uniform(2.6, 3.8)))
            k = rnd.randrange(5)
            if k == 0: cube(x - w2, -.15, z + .1, x + w2, -.12, z + h2, Mat("#e8d2a4", glow="#ffcf80", power=2.5))
            if k == 1: ball(x + .16, -.17, z - .33, .15, Mat("#1c3a20", rough=.9), 12); cube(x + .06, -.2, z - h2, x + .27, -.12, z - .42, dark)
        else:
            cube(x - w2, -.13, z - h2, x + w2, -.04, z + h2, glass_dark)
        cube(x - .025, -.17, z - h2, x + .025, -.12, z + h2, dark); cube(x - w2, -.17, z + .08, x + w2, -.12, z + .13, dark)
        if (c, r) == (12, 0):                      # the cat, always in the same window
            for q in ((0, -.30, .24), (.02, .02, .15)): o = ball(x + q[0], -.2, z + q[1], q[2], dark, 16); o.scale[1] = .4
            for q in (-.09, .13): rod((x + q, -.2, z + .10), (x + q, -.2, z + .28), .06, dark, 6, .0)
        cube(x - w2 - .16, -.30, z - h2 - .2, x + w2 + .16, .02, z - h2 - .08, trim, .02)
    # the shops
    cube(W0 - .5, -.12, .35, W1 + .5, .05, 3.0, slate); cube(W0 + .2, -.30, 2.35, W1 - 6.2, 0, 3.02, dark, .03)
    for i in range(5): cube(W0 + .5 + i * 3.35, -.16, .55, W0 + 3.4 + i * 3.35, -.1, 2.2, Mat("#ffb060", glow="#ff9a3c", power=.7)); cube(W0 + 1.9 + i * 3.35, -.2, .5, W0 + 1.98 + i * 3.35, -.15, 2.2, dark)
    cube(W1 - 4.2, -.2, 0, W1 - 2.4, -.1, 2.5, Mat("#ffc060", glow="#ffb040", power=3.4))
    for x in (-9.6, -6.4, 9.2):
        cube(x, 3, top, x + 1, 4, top + 2.1, brick); cube(x - .12, 2.9, top + 2.1, x + 1.12, 4.1, top + 2.3, trim)
    if CAPS:
        shape("CAPS", Mat("#ff5a36", glow="#ff3a1a", power=20), .2, at=(-4.7, .2, top + .75), stand=True); lamp("AREA", (0, -1.5, top + 1.9), 900, "#ff3a1a", 6, (0, -4, 0), 2)
    for x in (-4.4, -1.5, 1.5, 4.4): rod((x, .5, top), (x, .5, top + 2.6), .05, dark, 8)
    for z in (.7, 2.5): rod((-4.8, .5, top + z), (4.8, .5, top + z), .04, dark, 8)
    # neighbours
    far = Mat("#2b333b", rough=.9)
    for x0, x1, z, y in ((-34, W0 - 2.4, 8.5, 4), (W1 + 5.2, 36, 10, 7), (W1 + 2, 22, 15, 26), (-40, -15, 14, 28)):
        cube(x0, y, 0, x1, y + 8, z, far)
        for i in range(int((x1 - x0) / 1.5)):
            for j in range(int(z / 1.8) - 1):
                x = x0 + .5 + i * 1.5
                cube(x, y - .06, 1.6 + j * 1.8, x + .6, y, 2.5 + j * 1.8, Mat("#ffc878", glow="#ffb050", power=3.2) if rnd.random() < .24 else glass_dark)
    # wet street, lamp, tree
    wet = Mat("#15181b", rough=.10, bump=.02, scale=1.4, detail=10); n = wet.noise(.35, 5); r = wet.ramp([(.42, (.03, .03, .03, 1)), (.62, (.38, .38, .38, 1))]); wet.t.links.new(n.outputs[0], r.inputs[0]); wet.t.links.new(r.outputs[0], wet.b.inputs["Roughness"])
    cube(-60, -40, -.3, 60, -2.6, 0, wet); cube(-60, -2.6, -.3, 60, 30, .14, Mat("#33373a", rough=.35, bump=.02, scale=2))
    lx = W1 + 3.1
    rod((lx, -3.2, 0), (lx, -3.2, 5.6), .10, dark, 12, .06); rod((lx, -3.2, 5.5), (lx - 1.1, -3.2, 5.9), .05, dark, 8); ball(lx - 1.2, -3.2, 5.75, .28, Mat("#ffe2b0", glow="#ffcf8a", power=60), 20); lamp("POINT", (lx - 1.2, -3.4, 5.5), 900, "#ffcf8a", .3)
    rain = Mat("#cfe0ea", rough=.2, glow="#b8d0e0", power=.55)
    if job.get("weather", "rain") == "rain":
        for _ in range(520):
            x, y, z = rnd.uniform(-17, 17), rnd.uniform(-13, -1), rnd.uniform(0, 17); q = rnd.uniform(.3, .8)
            rod((x, y, z), (x - .16 * q, y, z - q), .011, rain, 4)
    sky("#41525f", "#1a2530", 1.0, "#5d6e79", .5, 2.0); fog(.0055, "#c4d6e2", (160, 90, 30), (0, 20, 14), .3)
    lamp("AREA", (-22, -30, 24), 11000, "#8fb8ea", 14, (0, 0, 7)); lamp("AREA", (10, -14, .4), 700, "#ff9a40", 14, (0, 0, 6), 2)
    camera((2.4, -28.5, 5.2), (1.6, 0, 5.75), 27.5)


def wheel(x, y, z, r, teeth, m, thick=.28, spokes=5, hub=None, turn=0.):
    """A clock wheel: teeth, rim, spokes."""
    out, d = [], r * .055
    for i in range(teeth):
        for k, q in ((0, -d), (.30, -d), (.42, d), (.62, d), (.74, -d)):
            a = 2 * math.pi * (i + k) / teeth + turn; out.append(((r + q) * math.cos(a), (r + q) * math.sin(a)))
    ri, rh, holes = r * .80, r * .26, []
    for i in range(spokes):
        a0, a1 = 2 * math.pi * i / spokes + turn, 2 * math.pi * (i + 1) / spokes + turn; g0 = .075 * r
        ring = [(ri * math.cos(a), ri * math.sin(a)) for a in np.linspace(a0 + g0 / ri, a1 - g0 / ri, 18)] + [(rh * math.cos(a), rh * math.sin(a)) for a in np.linspace(a1 - g0 / rh, a0 + g0 / rh, 10)]
        holes.append(ring)
    shape([out] + holes, m, thick, .035, at=(x, y, z)); steel = Mat("#d9dde0", 1, .16)
    rod((x, y, z - .5), (x, y, z + thick * .5 + .22), r * .09, steel, 24)
    if hub: ball(x, y, z + thick * .5 + .18, r * .12, hub, 24).scale[2] = .5


def scene_movement():
    """An open clock: hands above, the wheels that drive them below."""
    brass, rose, steel = Mat("#d9a441", 1, .22, bump=.004, scale=30), Mat("#c98562", 1, .24, bump=.004, scale=30), Mat("#aeb6bc", 1, .24, bump=.004, scale=30)
    ruby = Mat("#d0102c", rough=.04, glass=.6, ior=1.76, glow="#ff1030", power=.35)
    base = Mat("#15383a", .85, .36, bump=.02, scale=.5); cube(-40, -30, -3, 40, 30, -2.2, base)
    w = base.t.nodes.new("ShaderNodeTexWave"); w.wave_type = "RINGS"; w.rings_direction = "Z"; w.inputs["Scale"].default_value = 1.4; co = base.t.nodes.new("ShaderNodeTexCoord"); bp = base.t.nodes.new("ShaderNodeBump"); bp.inputs["Distance"].default_value = .03
    base.t.links.new(co.outputs["Object"], w.inputs["Vector"]); base.t.links.new(w.outputs[0], bp.inputs["Height"]); base.t.links.new(bp.outputs[0], base.b.inputs["Normal"])
    for x, y, z, r, n, m, s, h in ((-9.6, 3.0, -1.5, 5.0, 60, brass, 5, ruby), (-3.4, -2.2, -1.0, 3.4, 40, rose, 5, ruby), (3.6, 2.6, -1.5, 4.4, 54, brass, 6, ruby), (9.8, -1.9, -1.0, 4.6, 56, steel, 5, ruby), (13.6, 5.2, -1.6, 3.2, 38, rose, 5, ruby),
                                   (-14.6, -4.2, -1.1, 3.6, 44, steel, 5, ruby), (3.2, -6.2, -1.7, 2.8, 34, brass, 4, ruby), (-4.6, 7.6, -1.8, 2.6, 30, steel, 4, ruby), (-9.0, -6.6, -1.7, 2.6, 30, brass, 4, ruby)):
        wheel(x, y, z, r, n, m, .3, s, h, rnd.random())
    silver, white = Mat("#f1f3f3", 1, .13), Mat("#fbf6e6", rough=.4, glow="#fbf6e6", power=1.4 if CAPS else .18)
    fr = job["frame"]
    shape("frame", Mat("#f4f1e6", rough=.4, glow="#fff3d6", power=2.6) if CAPS else Mat("#101518", .3, .35, coat=.4), .25, .04, at=(0, 0, .9))
    shape("ticks", Mat("#141a1c", rough=.5) if CAPS else white, .06, at=(0, 0, 1.06))
    shape("plate", Mat("#0b1a20", 1, .30, coat=.6), .22, .07, at=(0, 0, 1.15))
    for n, z in (("hour", 2.0), ("minute", 2.6)):
        shape(n, silver, .16, .07, at=(0, 0, z)); shape(n + "_in", Mat("#0f2422", rough=.4, glow="#9ff0d0", power=1.5), .05, at=(0, 0, z + .10))
    rod((0, 0, .2), (0, 0, 3.0), 1.95, silver, 72); rod((0, 0, 2.9), (0, 0, 3.06), 1.72, white, 72); shape("three", Mat("#10231f", rough=.5), .06, at=(0, 0, 3.08))
    sky("#8a9aa0", "#e2ecf0", .95)
    lamp("AREA", (-16, 16, 20), 5200, "#fff0dc", 5, (0, 0, 0), 5); lamp("AREA", (20, 4, 16), 2200, "#cfe4ff", 3, (0, 0, 0), 14); lamp("AREA", (0, 26, 8), 1800, "#ffffff", 26, (0, 0, 0), 2)
    camera((0, -3.4, 41), (0, -.05, 0), 36.8, (0, 0, 2), .5)


def scene_glass():
    """Figures of coloured glass in the low sun; their colours lie on the table, and mix where they cross."""
    table = Mat("#f0ece2", rough=.55, bump=.006, scale=5); cube(-80, -40, -1, 80, 120, 0, table)
    for (n, x), c in zip(SLOTS, ("#ffb300", "#ff2e4c", "#00b8a9", "#2b6cff", "#2b2b30")):
        m = bpy.data.materials.new("g"); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); o = t.nodes.new("ShaderNodeOutputMaterial")
        gl, tr, mx, lp = t.nodes.new("ShaderNodeBsdfGlass"), t.nodes.new("ShaderNodeBsdfTransparent"), t.nodes.new("ShaderNodeMixShader"), t.nodes.new("ShaderNodeLightPath")
        gl.inputs["Color"].default_value = rgb(c); gl.inputs["Roughness"].default_value = .0; gl.inputs["IOR"].default_value = 1.32; tr.inputs[0].default_value = tuple(.06 + .94 * v for v in rgb(c)[:3]) + (1,)
        em, ad = t.nodes.new("ShaderNodeEmission"), t.nodes.new("ShaderNodeAddShader"); em.inputs[0].default_value = rgb(c); em.inputs[1].default_value = 1.6 if CAPS else .28
        t.links.new(gl.outputs[0], ad.inputs[0]); t.links.new(em.outputs[0], ad.inputs[1])
        t.links.new(lp.outputs["Is Shadow Ray"], mx.inputs[0]); t.links.new(ad.outputs[0], mx.inputs[1]); t.links.new(tr.outputs[0], mx.inputs[2]); t.links.new(mx.outputs[0], o.inputs[0])
        shape(n, m, 2.4, .22, True, (x, 0, 0))
    sky("#ffe9cf", "#a9c4dc", .55); lamp("SUN", (31, 40, 25), 6.5, "#ffe6c4", .008, (0, 0, 0)); lamp("AREA", (-10, -30, 24), 1500, "#ffffff", 20, (0, 0, 4))
    camera((0, -30, 15), (0, -2.6, 3.1), 36.5)
