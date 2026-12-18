#!/usr/bin/env python3
"""Draws the main screen designs (pc-app/openzoom_app/designs.py) as the screen shows them, and checks them.

    python tools/design_preview.py OUTDIR [NAME ...]

Writes OUTDIR/<name>.png (twice the screen's size; example values) and OUTDIR/sheet.png, and prints for each design its size
and every problem: live parts that overlap, leave the screen or are hard to read, places for values that are missing."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pc-app"))
from openzoom_app import designkit as K, designs, screentheme as T   # noqa: E402,F401

S = T.SLOTS
SPOTS = {"spot_top": "CPU temperature", "spot_mid": "Weather temperature", "spot_low": "Notifications"}
# The options each design must look right with: the user's own first, then the shortest and the longest clock.
CASES = (dict(hour12=True, ampm=True, seconds=True, show_date=True, show_weekday=True, date_format=3, **SPOTS),
         dict(hour12=False, ampm=False, seconds=False, show_date=True, show_weekday=True, date_format=3, spot_mid="Weather temperature"),
         dict(hour12=False, ampm=False, seconds=True, show_date=True, show_weekday=True, date_format=0, **SPOTS))
CASES += tuple(dict(c, text_size=s) for c in CASES for s in (0, 2))


def state(worst=False):
    v = {S["wx_temp"]: -12 if worst else 21, S["cpu_temp"]: 100 if worst else 54, S["notif_count"]: 99 if worst else 3}
    return T.State(values=v, battery=100 if worst else 87, conn=4 if worst else 5, leds=2 if worst else 0, layer=1,
                   sod=12 * 3600 + 48 * 60 + 58 if worst else 10 * 3600 + 24 * 60 + 36, day=28 if worst else 15, weekday=3 if worst else 2)


def options(name, case):
    return T.options(**{**K.DESIGNS[name][1], **case})


def lum(v):
    def f(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f((v >> 11) / 31) + 0.7152 * f((v >> 5 & 63) / 63) + 0.0722 * f((v & 31) / 31)


def budget(name):
    """The most bytes a design may take: the screen keeps 2 MB, but a small theme is sent in a fraction of the time."""
    return 1960 * 1024 if name in ("Shepherd Moon", "Black Hole", "Shattered World", "Lone Black Hole", "Cataclysm") else 235 * 1024


def check(name, case):
    """-> a list of problems."""
    out = []
    o = options(name, case)
    try:
        th, missing = K.build(o)
        img = th.build()
    except T.ThemeError as e:
        return [str(e)]
    out += ["no room or no place for %s" % m for m in missing]
    used = {w.slot for w in th.widgets if w.type == T.T_VALUE}
    out += ["k.spot(%r, ...) is never called" % k for k in SPOTS if o.get(k) and k not in missing and S[T.SPOTS[o[k]][0]] not in used]
    need = {T.T_TIME, T.T_WEEKDAY, T.T_DATE, T.T_CONN, T.T_BATTERY, T.T_LAYER, T.T_OS, T.T_CAPS}
    out += ["no %s" % T.T_NAMES[t] for t in sorted(need - {w.type for w in th.widgets})]
    back = th.widgets[0]
    st = state(True)
    boxes = []
    plain = T.render(T.Theme(0, 0, [back]), st)
    for w in th.widgets[1:]:
        if w.type in (T.T_MOTION, T.T_SPRITE, T.T_CYCLE):                  # passes behind the live parts by itself
            continue
        label = T.SPOTS and (T.T_NAMES[w.type] + (" slot %d" % w.slot if w.type == T.T_VALUE else ""))
        got = T.render(T.Theme(0, 0, [back, w], th.fonts), st)
        ink = [i for i, (a, b) in enumerate(zip(got, plain)) if a != b]
        if not ink:
            out.append("%s draws nothing (does it leave the screen?)" % label)
            continue
        xs, ys = [i % 320 for i in ink], [i // 320 for i in ink]
        boxes.append((label, min(xs), min(ys), max(xs), max(ys)))
        if min(xs) < 3 or max(xs) > 316 or min(ys) < 2 or max(ys) > 169:
            out.append("%s is closer than 3 pixels to the edge: x %d-%d, y %d-%d" % (label, min(xs), max(xs), min(ys), max(ys)))
        if w.type != T.T_CAPS and w.type != T.T_BATTERY_ICON:
            fg = lum(w.fg)
            near = sorted((max(fg, lum(plain[i])) + 0.05) / (min(fg, lum(plain[i])) + 0.05) for i in ink)
            ratio = near[len(near) // 20]                        # the contrast that 95 % of the letters' pixels have at least
            if ratio < (3.0 if w.type == T.T_TIME else 3.5):
                out.append("%s is hard to read: contrast %.1f on the picture behind it" % (label, ratio))
    for i, a in enumerate(boxes):
        for b in boxes[i + 1:]:
            if a[1] <= b[3] + 2 and b[1] <= a[3] + 2 and a[2] <= b[4] and b[2] <= a[4]:
                out.append("%s overlaps or touches %s (x %d-%d y %d-%d, x %d-%d y %d-%d)" % (a[0], b[0], a[1], a[3], a[2], a[4], b[1], b[3], b[2], b[4]))
    if len(img) > budget(name):
        out.append("%d KB: keep it under %d KB" % (len(img) // 1024, budget(name) // 1024))
    return out


def main():
    from PIL import Image
    outdir, names = sys.argv[1], sys.argv[2:] or list(K.DESIGNS)
    os.makedirs(outdir, exist_ok=True)
    shots = []
    for n in names:
        row = [T.to_image(T.render(K.build(options(n, c))[0], state())) for c in (CASES[0], CASES[4])]
        big = Image.new("RGB", (640, 344 * 2 + 8), "#808080")
        for i, im in enumerate(row):
            big.paste(im.resize((640, 344), Image.LANCZOS), (0, 352 * i))
        big.save(os.path.join(outdir, n.lower().replace(" ", "_") + ".png"))
        shots.append(row[0])
        print("%s: %d KB" % (n, len(K.build(options(n, CASES[0]))[0].build()) // 1024))
        for i, c in enumerate(CASES):
            for p in check(n, c):
                print("   case %d: %s" % (i + 1, p))
    sheet = Image.new("RGB", (3 * 328 + 8, (len(shots) + 2) // 3 * 180 + 8), "#808080")
    for i, im in enumerate(shots):
        sheet.paste(im, (8 + i % 3 * 328, 8 + i // 3 * 180))
    sheet.save(os.path.join(outdir, "sheet.png"))


if __name__ == "__main__":
    main()
