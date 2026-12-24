# SPDX-License-Identifier: GPL-3.0-or-later
"""The pictures of the looks Glass, Calm and Classic: for the choice in the app (pc-app/openzoom_qt/qml/bench/looks/) and all ten pages for the documents (docs/images/ux/screen-looks/).
Drawn by the app's own code (screentheme.render, the same pixels as on the screen) over the built-in theme Northern.

    python docs/ux/screen/make_look_choice.py"""
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")
sys.path.insert(0, os.path.join(ROOT, "pc-app"))
from PIL import Image  # noqa: E402
from openzoom_app import designs, looks, screentheme as T  # noqa: E402,F401
from openzoom_qt.themebridge import BANDS, EXAMPLE, SAMPLE  # noqa: E402

THEME = T.theme_from_options(T.options("Northern")).build()
STATE = T.State(values={T.SLOTS[k]: v for k, v in SAMPLE.items()}, strings=["", "Berlin", "", "", "Open Road", "Night Owl"], bands=BANDS, tsecs=765, tmode=3, ttotal=1500, layer=2,
                year=2026, month=12, day=24, weekday=4)


def page(look, k):
    o = T.options(bp_look=look, np_left=True)
    more = {3: dict(media=T.now_playing_page(o, "Open Road", "Night Owl")), 2: dict(notif=T.notifications_page(o, EXAMPLE))}.get(k, {})
    cv = T.render(THEME, STATE, 1 + k, 0x3FF, look=look, canvas=True, **more)
    if k == 3:                                                  # an album cover: two soft colours
        x0 = looks.COVER_X if look else T.COVER_X
        px = lambda i: T.rgb565(222 - i // 154 * 100 // 154, 120 - i // 154 * 60 // 154 + i % 154 // 6, 96 + i % 154 * 90 // 154)
        if look:
            looks.round_cover(cv, px, x0, T.COVER_Y, T.COVER)
        else:
            for i in range(T.COVER ** 2):
                cv.px[(T.COVER_Y + i // T.COVER) * 320 + x0 + i % T.COVER] = px(i)
    return T.to_image(cv.px).convert("RGB")


pics, docs = os.path.join(ROOT, "pc-app", "openzoom_qt", "qml", "bench", "looks"), os.path.join(ROOT, "docs", "images", "ux", "screen-looks")
os.makedirs(pics, exist_ok=True)
os.makedirs(docs, exist_ok=True)
for look, name in enumerate(looks.NAMES):
    page(look, 0).save(os.path.join(pics, name.lower() + ".png"), optimize=True)
    sheet = Image.new("RGB", (4 * 334 + 14, 3 * 186 + 14), "#e4e6e8")
    for k in range(10):
        sheet.paste(page(look, k), (14 + 334 * (k % 4), 14 + 186 * (k // 4)))
    sheet.save(os.path.join(docs, name.lower() + ".png"), optimize=True)
