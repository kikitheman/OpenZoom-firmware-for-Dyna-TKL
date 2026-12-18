"""Font names drawn in their own font, for the font lists of the Theme page: image://fontname/<rrggbb>/<name>.
Only the rows in view are asked for, one font file is opened per row, and a file that cannot be read shows its name in the interface font."""
import os
from urllib.parse import unquote

from PIL import Image, ImageColor, ImageDraw, ImageFont
from PySide6.QtCore import QSize
from PySide6.QtGui import QImage
from PySide6.QtQuick import QQuickImageProvider

from openzoom_app import screentheme as T, sysfont

PIXEL = ("Built-in pixel font", "Old pixel letters")
SIGNS = ("webdings", "wingding", "symbol", "marlett", "segmdl2", "segoeicons", "holomdl2", "bssym7", "mtextra", "refspcl", "outlook")      # pictures instead of letters


def has_letters(font, name) -> bool:
    """Whether the font has every letter of the name (a missing one is drawn as the font's empty box)."""
    def look(ch):
        m = font.getmask(ch)
        return m.size, bytes(m)
    box = look("\uffff")
    return all(look(ch) != box and font.getmask(ch).getbbox() for ch in set(name) if ch.isalnum())


def pixel_mask(text, scale):
    """The screen's own 5 x 7 letters."""
    m = Image.new("L", (max(1, 6 * scale * len(text)), 7 * scale))
    d = ImageDraw.Draw(m)
    for i, ch in enumerate(text.upper()):
        for row, bits in enumerate(T._GLYPHS.get(ch, T._GLYPHS[" "])[:7]):
            for col in range(5):
                if bits & (0x10 >> col):
                    x, y = (6 * i + col) * scale, row * scale
                    d.rectangle([x, y, x + scale - 1, y + scale - 1], fill=255)
    return m


def name_mask(name, path, w, h):
    """The name as a mask w x h: left, in the middle of the height, smaller where it would not fit."""
    out = Image.new("L", (w, h))
    if name in PIXEL:
        scale = max(1, min(h // 14, w // max(1, 6 * len(name))))
        m = pixel_mask(name, scale)
        out.paste(m, (0, (h - m.height) // 2))
        return out
    signs = os.path.basename(path).lower().startswith(SIGNS)
    for file in ([] if signs or not path else [path]) + [sysfont.bundled()]:
        try:
            px = max(6, round(h * 0.56))
            font = ImageFont.truetype(file, px)
            if file == path and not has_letters(font, name):
                continue
            x0, y0, x1, y1 = font.getbbox(name)
            k = min(1.0, w / max(1, x1 - x0), h / max(1, y1 - y0))
            if k < 1.0:
                font = ImageFont.truetype(file, max(5, int(px * k)))
                x0, y0, x1, y1 = font.getbbox(name)
            ImageDraw.Draw(out).text((-x0, (h - (y1 - y0)) // 2 - y0), name, font=font, fill=255)
            return out
        except Exception:                                  # a damaged or odd font file: the next one
            continue
    return out


class FontNameProvider(QQuickImageProvider):
    def __init__(self, bridge):
        super().__init__(QQuickImageProvider.ImageType.Image)
        self._b = bridge

    def requestImage(self, id, size, requested):
        colour, _, name = id.partition("/")
        path = self._b.fontPath(name)
        if not path and "%" in name:
            name = unquote(name)
            path = self._b.fontPath(name)
        w = min(2000, requested.width()) if requested.width() > 0 else 220
        h = min(200, requested.height()) if requested.height() > 0 else 32
        try:
            rgb = ImageColor.getrgb("#" + colour)[:3]
        except ValueError:
            rgb = (236, 238, 242)
        im = Image.new("RGBA", (w, h), rgb + (0,))
        im.putalpha(name_mask(name, path, w, h))
        if size is not None:
            size.setWidth(w), size.setHeight(h)
        return QImage(im.tobytes(), w, h, 4 * w, QImage.Format.Format_RGBA8888).copy()
