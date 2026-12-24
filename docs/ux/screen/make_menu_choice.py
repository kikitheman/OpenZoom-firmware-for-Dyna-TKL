# SPDX-License-Identifier: GPL-3.0-or-later
"""The pictures of the page menu in the app, list and knob with each kind of sign (pc-app/openzoom_qt/qml/bench/menu/): drawn by the firmware's code, over the built-in theme Northern.

    python docs/ux/screen/make_menu_choice.py MENU_HOST.exe      (firmware/screen/app/test/menu_host.c, compiled)"""
import os
import struct
import subprocess
import sys
import tempfile

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")
sys.path.insert(0, os.path.join(ROOT, "pc-app"))
from openzoom_app import designs, screentheme as T  # noqa: E402,F401
from PIL import Image  # noqa: E402

FRAME = 8 + 2 * 320 * 172
out = os.path.join(ROOT, "pc-app", "openzoom_qt", "qml", "bench", "menu")
os.makedirs(out, exist_ok=True)
with tempfile.TemporaryDirectory() as d:
    theme = os.path.join(d, "t.ozt")
    with open(theme, "wb") as f:
        f.write(T.theme_from_options(T.options("Northern")).build())
    for n, name in enumerate(["list%d" % (i // 2) if i % 2 == 0 else "knob%d" % (i // 2) for i in range(10)]):    # bit 0: the knob, then the signs
        raw = os.path.join(d, name)
        subprocess.run([sys.argv[1], theme, "film", raw, "1:3 700:2 900:2 1100:2"], check=True, env=dict(os.environ, MN_LAYOUT=str(n)), stdout=subprocess.DEVNULL)
        with open(raw, "rb") as f:
            px = struct.unpack("<%dH" % (320 * 172), f.read()[-FRAME + 8:])
        im = Image.new("RGB", (320, 172))
        im.putdata([((c >> 11) * 255 // 31, (c >> 5 & 63) * 255 // 63, (c & 31) * 255 // 31) for c in px])
        im.save(os.path.join(out, name + ".png"), optimize=True)
