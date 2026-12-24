# SPDX-License-Identifier: GPL-3.0-or-later
"""The sheets for docs/ux-clock-themes.md out of the pictures of faces.py:  python sheets.py FOLDER OUTPUT"""
import os
import sys
from PIL import Image, ImageDraw, ImageFont

IN, OUT = sys.argv[1:3]
F = os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 4, "pc-app", "openzoom_qt", "qml", "bench", "fonts")
big, small = (ImageFont.truetype(os.path.join(F, n), s) for n, s in (("Barlow-SemiBold.ttf", 34), ("Barlow-Regular.ttf", 25)))
BG, INK, DIM, GREEN = "#17191b", "#eceeed", "#a5adaf", "#8fcfba"
SIX = [("milled", "1", "Milled", "Cut into the case metal with one cutter"), ("dial", "2", "Frame dial", "The screen is the dial: the minute hand reaches its frame"),
       ("house", "3", "The house", "The neighbours' windows tell the time, the sky is the weather"), ("lower", "4", "Lower case", "The clock types in small figures, until Caps Lock"),
       ("sand", "5", "Raked sand", "Stones in a garden; the rake goes round them"), ("overprint", "6", "Overprint", "Four inks; where they meet, a new colour is born")]


def pic(n, k):
    im = Image.open(os.path.join(IN, n + ".png")).convert("RGB").resize((320 * k, 172 * k), Image.Resampling.NEAREST)
    m = Image.new("L", im.size, 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, im.width - 1, im.height - 1), 9 * k, fill=255)      # the slightly round corners
    o = Image.new("RGB", im.size, "#000000"); o.paste(im, mask=m)
    return o


def sheet(cells, k, cols, name, real=None):
    """cells: (picture, number, title, line)"""
    w, h, gap, head = 320 * k, 172 * k, 36, 92
    rows = -(-len(cells) // cols)
    top = 150 if real else 0
    im = Image.new("RGB", (cols * (w + gap) + gap, top + rows * (h + head + 14) + 26), BG); d = ImageDraw.Draw(im)
    if real:
        d.text((gap, 22), "About real size (35 mm wide on a normal monitor)", font=small, fill=DIM)
        for i, n in enumerate(real):
            im.paste(Image.open(os.path.join(IN, n + ".png")).convert("RGB").resize((132, 71), Image.Resampling.LANCZOS), (gap + i * 160, 62))
    for i, (p, no, title, line) in enumerate(cells):
        x, y = gap + i % cols * (w + gap), top + 14 + i // cols * (h + head + 14)
        d.text((x, y), no, font=big, fill=GREEN); d.text((x + (30 if no else 0), y), title, font=big, fill=INK); d.text((x, y + 42), line, font=small, fill=DIM)
        im.paste(pic(p, k), (x, y + head - 12))
    im.save(os.path.join(OUT, name), optimize=True); print(name, im.size)


sheet([(n, no, t, l) for n, no, t, l in SIX], 2, 2, "six.png", [n for n, *_ in SIX])
CAPS = {"milled": "A slot opens and the keyboard's green light comes out", "dial": "The frame lights up all the way round", "house": "The sign on the roof goes on",
        "lower": "The figures become capitals too, and red", "sand": "The stones turn to red lacquer, a red A appears", "overprint": "The strip at the foot is printed black"}
sheet([(n + "_caps", no, t, CAPS[n]) for n, no, t, _ in SIX], 2, 2, "six-caps.png", [n + "_caps" for n, *_ in SIX])
sheet([("house_sky_sun".replace("_sky", ""), "", "Sun", "By day"), ("house_rain", "", "Rain", "It falls past the windows"), ("house_snow", "", "Snow", "It stays on the roofs"), ("house_night", "", "Clear night", "Stars and the moon")], 2, 2, "house-weather.png")
sheet([("milled", "", "Gunmetal", "Bright cuts in dark metal"), ("milled_silver", "", "Silver", "Dark cuts in bright metal")], 2, 2, "milled-metals.png")
