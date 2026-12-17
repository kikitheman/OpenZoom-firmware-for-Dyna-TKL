"""The letters of everything on the keyboard screen that has no font of its own (built-in pages, menu, banners, the pages the
PC makes): one set of bitmap fonts, one for each text scale. The firmware brings a set made from the Ubuntu font
("Ubuntu derivative OpenZoom", assets/fonts/LICENCE.txt); a theme can carry another one, or ask for the old pixel letters.

A set, as theme.h reads it: 9 offsets (u32, from the start of the set, 0 = none): scale 1 to 8, then the body text (20 pixels);
at each a font as in a theme, its glyph offsets from the start of the set as well. A glyph of width 0 is not in that size."""
import functools
import os
import struct

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "assets", "fonts")
DEFAULT_SET = os.path.join(FONTS, "ubuntu-derivative-openzoom.ozf")
BODY = 5                                 # the font number of the body text in a widget (1 to 4: the theme's own fonts)
_K = 8                                   # its place in the table
TEXT_SCALES = (2, 3, 4)                  # these have every letter
BIG = {6: "0123456789:.-% \x7fCFAMP", 8: "0123456789:.-% \x7fC"}      # these only what clocks and values need; 7 uses those of 6
INSTEAD = {5: (_K, 2), 6: (2, 2), 7: (2, 2), 8: (3, 2)}             # a text with other letters: (place, enlarged)
PIXEL = 1                                # in a theme: the old 5 x 7 letters


class SystemFont:
    def __init__(self, fonts, data=b""):
        self.fonts, self.data = fonts, data          # 9 Fonts or None; all None: the pixel letters

    def face(self, fid, scale, text):
        """-> (Font or None = pixel letters, enlargement) for a text in font 0 at this scale, or BODY (theme.h th_sys_face)."""
        k = _K if fid == BODY else scale - 1
        for j in (k, 5) if k == 6 else (k,):
            f = self.fonts[j]
            if f and all(_width(f, c) for c in text):
                return f, 1
        if fid != BODY and scale in INSTEAD:
            k, up = INSTEAD[scale]
            if self.fonts[k]:
                return self.fonts[k], up
        return None, 2 if fid == BODY else scale

    def width(self, text, fid=BODY, scale=1):
        f, up = self.face(fid, scale, text)
        return sum(_width(f, c) if f else 6 for c in text) * up

    def height(self, fid=BODY, scale=1, text=""):
        f, up = self.face(fid, scale, text)
        return (f.height if f else 8) * up


def _width(f, ch):
    i = ord(ch) - f.first
    if not 0 <= i < len(f.glyphs):
        i = 32 - f.first
    w = f.glyphs[i][0]
    return w + f.spacing if w else 0


PIXELS = SystemFont([None] * 9)


def unpack(data) -> SystemFont:
    """The set a theme or the asset file holds (checked before by the caller or made by us)."""
    from .screentheme import Font
    fonts = []
    for off in struct.unpack_from("<9I", data):
        if not off:
            fonts.append(None)
            continue
        height, bpp, first, n, spacing = struct.unpack_from("<BBBBB", data, off)
        glyphs = []
        for g in range(n):
            w, at = data[off + 8 + 8 * g], struct.unpack_from("<I", data, off + 12 + 8 * g)[0]
            glyphs.append((w, bytes(data[at:at + (w * bpp + 7) // 8 * height])))
        fonts.append(Font(height, bpp, first, glyphs, spacing))
    return SystemFont(fonts, bytes(data))


def pack(fonts) -> bytes:
    out = bytearray(36)
    for k, f in enumerate(fonts):
        if not f:
            continue
        out += bytes(-len(out) % 4)
        struct.pack_into("<I", out, 4 * k, len(out))
        out += struct.pack("<BBBBBBBB", f.height, f.bpp, f.first, len(f.glyphs), f.spacing, 0, 0, 0)
        ent = len(out)
        out += bytes(8 * len(f.glyphs))
        for i, (w, bits) in enumerate(f.glyphs):
            struct.pack_into("<BBBBI", out, ent + 8 * i, w, 0, 0, 0, len(out))
            out += bits
    return bytes(out)


def _make(path, height, cell, chars, cap):
    """-> Font of this height. cap: figures as high as fit (cap pixels); else every letter with its descenders. Never wider than the
    pixel letters on average (cell pixels), so the layouts hold."""
    from PIL import Image, ImageDraw, ImageFont
    from .screentheme import FONT_MAX, Font
    SS = 4
    real = lambda c: "°" if c == "\x7f" else c
    for em in range(int(height * 1.7 * SS), 8, -1):
        f = ImageFont.truetype(path, em)
        caps = [f.getlength(chr(c)) for c in range(65, 91)]
        digits = max(f.getlength(c) for c in "0123456789")
        box = f.getbbox("0123456789" if cap else "ABCXYZbdfghjklpqy0123456789", anchor="ls")
        if box[3] - box[1] <= (cap or height) * SS and max(digits, 0 if cap else sum(caps) / 26) <= cell * SS:
            break
    base = -box[1] if not cap else cap * SS                # the baseline, from the top
    if not cap:
        base += (height * SS - (box[3] - box[1])) // 2
    base = round(base / SS) * SS
    glyphs = []
    for code in range(32, 128):
        c = chr(code)
        if c not in chars:
            glyphs.append((0, b""))
            continue
        bx = f.getbbox(real(c), anchor="ls")
        shift = max(0, -bx[0])
        w = min(FONT_MAX, max(1, round(f.getlength(real(c)) / SS), -(-(bx[2] + shift) // SS) if bx[2] > bx[0] else 1))
        big = Image.new("L", (w * SS, height * SS), 0)
        # in the big sizes the degree sign reaches higher than the figures: move it down so its top is not cut off
        drop = -(-max(0, SS - base - bx[1]) // SS) * SS if cap and c == "\x7f" else 0
        ImageDraw.Draw(big).text((shift, base + drop), real(c), font=f, fill=255, anchor="ls")
        pix = big.resize((w, height), Image.BOX).tobytes()
        bits = bytearray()
        for y in range(height):
            row = [(v * 3 + 127) // 255 for v in pix[y * w:(y + 1) * w]] + [0] * (-w % 4)
            bits += bytes(row[i] << 6 | row[i + 1] << 4 | row[i + 2] << 2 | row[i + 3] for i in range(0, len(row), 4))
        glyphs.append((w, bytes(bits)))
    return Font(height, 2, 32, glyphs, 0, os.path.basename(path))


@functools.lru_cache(4)
def from_file(path: str) -> SystemFont:
    """A set made from a TrueType / OpenType font."""
    from .screentheme import ThemeError
    every = {chr(c) for c in range(32, 128)}
    fonts = [None] * 9
    try:
        for sc in TEXT_SCALES:
            fonts[sc - 1] = _make(path, 8 * sc, 6 * sc, every, 0)
        for sc, chars in BIG.items():
            fonts[sc - 1] = _make(path, 7 * sc + 1, 6 * sc, chars, 7 * sc)
        fonts[_K] = _make(path, 20, 13, every, 0)
    except (OSError, ValueError) as e:
        raise ThemeError("Cannot use that font: %s" % e)
    return SystemFont(fonts, pack(fonts))


@functools.lru_cache(1)
def default() -> SystemFont:
    with open(DEFAULT_SET, "rb") as f:
        return unpack(f.read())


def bundled(names="") -> str:
    """The Ubuntu font file closest in weight to the fonts a look would like (file names, comma separated)."""
    first = str(names).split(",")[0].strip().lower()
    heavy = ("segoeuib.ttf", "arialbd.ttf", "bahnschrift.ttf", "impact.ttf", "ariblk.ttf", "seguisb.ttf", "gadugib.ttf", "consolab.ttf", "comicbd.ttf")
    light = ("segoeuil.ttf", "segoeuisl.ttf", "ubuntu-l.ttf", "candaral.ttf", "calibril.ttf")
    w = "M" if first in heavy or first == "ubuntu-m.ttf" else "L" if first in light else "R"
    return os.path.join(FONTS, "Ubuntu-%s.ttf" % w)
