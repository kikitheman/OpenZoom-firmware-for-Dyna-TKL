"""The Black Hole picture design: a ray-traced black hole (tools/render_blackhole.py, own code) whose accretion disk swirls by colour
cycling (the screen rotates palette entries, see docs/screen-themes.md) with ships falling in on a spiral."""
import os
from PIL import Image
from . import screentheme as T
from .designkit import CENTRE, design
from .designs import SANS, CLOCKF

ASSET = os.path.join(os.path.dirname(__file__), "assets", "blackhole.png")
SHIP = ("..hh....\n.hhhhg..\nhhhhhhhh\n.hhhhg..\n..hh....")      # a small ship, nose to the right, drawn smaller and redder as it falls


def _ship_frames():
    base = SHIP.split("\n")
    out = []
    for f, w in enumerate((8, 7, 6, 5, 4, 3)):
        h = max(1, round(5 * w / 8))
        rows = []
        for y in range(5):
            rows.append("".join(base[y][min(7, x * 8 // w)] for x in range(w)) if y * h // 5 != (y - 1) * h // 5 or y == 0 else None)
        rows = [r for r in rows if r is not None][:h]
        rows = [r.replace("h", "abcdef"[f]).replace("g", "abcdef"[f]) for r in rows]
        rows = [r.ljust(8, ".") for r in rows + ["........"] * (5 - len(rows))]
        out.append("\n".join("".join(c * 2 for c in r) for r in rows for _ in (0, 1)))
    return out


def _picture():
    im = Image.open(ASSET)
    pal = im.getpalette()
    out = bytearray()
    for i in range(256):
        c = T.rgb565(pal[3 * i], pal[3 * i + 1], pal[3 * i + 2])
        out += bytes((c >> 8, c & 255))
    return bytes(out) + im.tobytes()


@design("Black Hole", text="#f0e4d4", dim="#b09a82", back=("#000000", "#1a0c06"), accent="#ffb060", caps="#ffb060")
def black_hole(k):
    k.pic = _picture()
    k.widgets.append(T.Widget(T.T_CYCLE, 90, 40, 0, 1, w=230, h=100, fg=56, bg=25, alt=8, aperiod=12))
    k.motion("twinkle", "#ffffff", 14, 1, box=(0, 0, 320, 150), second="#ffd8b0")
    k.sprite(_ship_frames(), dict(zip("abcdef", ("#e8e8ee", "#e8d8cc", "#f0b890", "#e88a58", "#d05a38", "#a03020"))), "infall", 2, 30,
             box=(150, 40, 164, 108))
    k.rows(SANS, 14, 110, 157, 12, 308, conn="#ffb060", date="#e6d8c8", value="#ffffff", battery="#f0e4d4", label="#b09a82", caps=("#000000", "#ffb060"))
    k.clock(104, 34, 190, 62, CLOCKF, CENTRE, "#ffffff", big=(34, 78))
