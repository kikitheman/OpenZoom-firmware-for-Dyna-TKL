# SPDX-License-Identifier: GPL-3.0-or-later
"""Relief, material and light of each theme; read by light.py."""
T, CAPS = job["theme"], job["caps"]


def pocket(n, depth, wall=.8, floor=None):
    """Cut a shape into the surface: how deep, and how far the wall leans."""
    global z
    s = sdf(n, 12, 4)
    z = np.minimum(z, -depth * step(-wall * .5, wall * .5, s))
    return s


def put(a, c=None, m=None, r=None):
    global col, metal, rough
    if c is not None: col = over(col, paint(c) if isinstance(c, str) else c, a)
    if m is not None: metal = over(metal, full(m), a)
    if r is not None: rough = over(rough, full(r), a)


def shine(a, c, power):
    global glow, glowc
    glow = np.maximum(glow, a * power); glowc = over(glowc, paint(c), np.clip(a * 4, 0, 1))


if T == "milled":                                   # bead-blasted case metal, the figures cut in with one cutter
    silver = job.get("silver", False)
    z = noise(.45 * K, 1) * .030 + noise(30 * K, 2) * .05
    put(full(1), "#b9bdbd" if silver else "#3a3f42", 1, .42)
    s = pocket("time", 7, 1.6)
    inn = step(-.4, .6, s)
    ring = np.sin(sdf("time", 12, 4) * 2 * math.pi / 2.2) * .035
    z += np.where(s > 1.2, ring, 0)                  # the marks the cutter leaves on the floor
    put(inn, "#15181a" if silver else "#f6f8f7", .3 if silver else .9, .5 if silver else .34)
    s = pocket("small", 1.6, .8)
    put(step(-.35, .35, s), "#17191a" if silver else "#dfe4e3", .2 if silver else .55, .5)
    s = sdf("coin", 30, 4)                           # an enamelled coin, pressed in
    z = np.where(s > -1.2, -1.6 * step(-1.2, -.3, s) + 2.6 * step(-.1, 1.6, s), z)
    put(step(-.3, .3, s), "#0f6b55" if silver else "#8fcfba", 0, .22)
    n = sdf("coin_no", 6, 4); put(step(-.35, .35, n), "#f4f8f6" if silver else "#0b1f19", 0, .5)
    s = sdf("seam", 12, 6)
    if CAPS:
        z = np.minimum(z, -5 * step(-.6, .6, s)); put(step(-.3, .3, s), "#000000", 0, .4); shine(step(-.2, .8, s), "#58e6b0", 1.25)
    else:
        z -= .35 * np.exp(-(s / .45) ** 2)           # closed: only a joint in the metal
    lights = [((-420, 420, 520), (300, 300), 5.2, "#fff6ea"), ((520, 160, 420), (160, 500), 1.6, "#dcebff"), ((0, 700, 260), (900, 60), 1.8, "#ffffff")]
    world = (.55 if silver else .42, "#cfd6da")

if T == "edge":                                      # black on black; the lamp stands low behind the upper left corner
    s = sdf("time", 16, 4)
    r = 4.5
    z = np.where(s > 0, 9 + np.sqrt(np.clip(r * r - (r - np.clip(s, 0, r)) ** 2, 0, None)), 0).astype(np.float32)
    put(full(1), "#000000", 0, 1); put(step(-.3, .3, s), "#0c0d0e", 1, .3); put(step(-.3, .3, s), "#a8a49c", 1, .27)
    put(step(r, r + .5, s), "#08090a", 0, .9)        # the tops swallow the light, the round edges give it back
    if CAPS:
        shine(step(.2, 1.2, s), "#f3eee2", .92)
    lights = [((-700, 520, 120), (260, 700), 30, "#fff0da"), ((500, -420, 60), (120, 500), 2.2, "#bcd6ff")]
    world = (.0, "#ffffff")

if T == "lower":                                     # cotton paper, the type pressed in
    z = noise(.8 * K, 1) * .05 + noise(3 * K, 2) * .07
    put(full(1), "#e8eae4", 0, .9)
    s = sdf("time", 12, 5)
    z = np.where(s > -2.2, z * .4 - 1.9 * step(-2.2, .4, s), z)
    put(step(-.3, .3, s), job["ink"], 0, .55)
    s2 = sdf("small", 6, 4)
    z -= .5 * step(-.8, .3, s2); put(step(-.35, .35, s2), "#23282a", 0, .7)
    s3 = sdf("note", 6, 4)
    z -= .5 * step(-.8, .3, s3); put(step(-.35, .35, s3), "#c8321e", 0, .7)
    lights = [((-600, 420, 420), (300, 300), 6.6, "#fff9ef")]
    world = (.55, "#f3f7ff")

if T == "dial":                                      # lacquer; the minute hand always reaches the frame
    rr = np.sqrt(((X - W / 2) / 200) ** 2 + ((Y - 78) / 130) ** 2)
    base = rgb("#1c6153") * (1 - np.clip(rr, 0, 1.2) ** 1.6 * .62)[..., None]
    col = base.astype(np.float32); put(full(1), None, .25, .34)
    z = noise(26 * K, 4) * .10
    s = sdf("print", 6, 4); put(step(-.35, .35, s), "#eef2ea", 0, .5)
    f = sdf("frame", 12, 6)
    if CAPS:
        z = np.where(f > -.5, 2.2 * step(-.5, 1.2, f), z); put(step(-.3, .3, f), "#f4f1e4", 0, .5); shine(step(-.3, .5, f) * (1 - step(-.6, .2, sdf("ticks", 6, 4))), "#f4f1e4", .28)
    s = sdf("ticks", 6, 4)
    put(step(-.35, .35, s), "#12352d" if CAPS else "#eef2ea", 0, .5)
    s = sdf("marks", 12, 5)
    z = np.where(s > 0, np.maximum(z, 2.5 + np.minimum(s, 6) * .9), z); put(step(-.2, .4, s), "#eef0ee", 1, .16)
    s = sdf("hour", 14, 5)
    hs = blur(s, 3); z = np.where(s > 0, 8 + hs * .75, z); put(step(-.2, .4, s), "#f2f3f1", 1, .18)
    s = sdf("minute", 14, 5)
    hs = blur(s, 3); z = np.where(s > 0, 14 + hs * .75, z); put(step(-.2, .4, s), "#f2f3f1", 1, .18)
    s = sdf("hub", 40, 5)
    z = np.where(s > 0, 22 + np.minimum(s, 1.6) * .9, z); put(step(-.2, .4, s), "#f2f3f1", 1, .22)
    put(step(2.2, 2.8, s), "#f4f1e4", 0, .5)
    s = sdf("hub_no", 6, 4); put(step(-.35, .35, s), "#10231f", 0, .5)
    lights = [((-380, 460, 520), (240, 240), 6.0, "#fff7ea"), ((560, -60, 380), (120, 600), 1.8, "#d9ecff"), ((-100, 760, 300), (700, 70), 1.6, "#ffffff")]
    world = (.45, "#c9d6d6")

if T == "sand":                                      # stones in raked sand
    s = sdf("time", 16, 210)
    c = sdf("pebble", 30, 210)
    d = np.maximum(s, c)
    pitch = 6.2
    near = np.exp(np.minimum(0, d) / 60)             # the furrows round the stones; further out the rake went straight
    ph = -d / pitch
    straight = (Y + 5 * np.sin(X / 50)) / pitch
    k = 1 - step(24.6, 25.4, -d)                     # four rounds, then straight lines
    f = np.where(k > .5, ph, straight)
    ridge = np.abs(np.sin(math.pi * f)) ** .8
    z = ridge * 1.9 * step(0, 1.5, -d) + noise(.35 * K, 1) * .10 + noise(1.1 * K, 5) * .06
    flat = step(-1.5, 1.5, sdf("plain", 12, 12))
    z = over(z, noise(.35 * K, 1) * .09 + noise(1.1 * K, 5) * .05 + .5, flat)
    put(full(1), "#d8d2c2", 0, .95)
    col = col * (1 + noise(.35 * K, 9) * .055)[..., None]
    t = sdf("small", 6, 4); z -= 1.4 * step(-.9, .9, t); put(step(-.5, .5, t), "#4a463d", 0, .9)
    for n, hi, stone in (("time", 6.5, "#33393b"), ("pebble", 8, "#e6e4dc")):
        q = s if n == "time" else c
        R = 8. if n == "time" else 17.
        dome = hi * np.clip(1 - (1 - np.clip(q / R, 0, 1)) ** 2.6, 0, 1) ** .62
        z = np.where(q > 0, dome + noise(5 * K, 6) * .25 + noise(.6 * K, 3) * .035, z)
        if CAPS and n == "time":
            put(step(-.3, .3, q), "#c4301c", 0, .16)
        else:
            put(step(-.3, .3, q), rgb(stone) * (1 + noise(.5 * K, 12) * .13 + noise(4 * K, 13) * .10)[..., None], 0, .58)
    t = sdf("pebble_no", 6, 4); put(step(-.35, .35, t), "#22282a", 0, .6)
    t = sdf("lock", 6, 4); z = np.where(t > 0, 1 + np.minimum(t, 1.5), z); put(step(-.35, .35, t), "#c4301c", 0, .2)      # only there with Caps Lock: a red letter A
    lights = [((-620, 420, 300), (200, 200), 7.8, "#ffedd2")]
    world = (.42, "#dce8ff")
