"""The font lists of the Theme page show every name in its own font."""
import os

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")

from PySide6.QtCore import QSize                                   # noqa: E402

from openzoom_app import sysfont                                   # noqa: E402
from openzoom_qt import fontnames as N                             # noqa: E402

LIGHT, MEDIUM = (os.path.join(sysfont.FONTS, "Ubuntu-%s.ttf" % w) for w in "LM")


class Bridge:
    def __init__(self, **paths):
        self.paths = paths

    def fontPath(self, name):
        return self.paths.get(name, "")


def test_two_fonts_look_different_and_fit():
    a, b = N.name_mask("Sample", LIGHT, 200, 38), N.name_mask("Sample", MEDIUM, 200, 38)
    assert a.getbbox() and b.getbbox() and a.tobytes() != b.tobytes()
    long = N.name_mask("A very long font name that would never fit", LIGHT, 120, 38)
    assert long.getbbox()[2] <= 119                        # smaller, not cut off


def test_broken_symbol_and_missing_fonts_stay_readable(tmp_path):
    bad = tmp_path / "bad.ttf"
    bad.write_bytes(b"\0\1\0\0 not a font")
    plain = N.name_mask("Name", "", 200, 38).tobytes()
    assert any(plain)
    assert N.name_mask("Name", str(bad), 200, 38).tobytes() == plain
    assert N.name_mask("Name", str(tmp_path / "wingding.ttf"), 200, 38).tobytes() == plain


def test_a_font_without_the_letters_is_noticed():
    from PIL import ImageFont
    f = ImageFont.truetype(LIGHT, 20)
    assert N.has_letters(f, "Sample 12")
    assert not N.has_letters(f, "Sample \uffff\u4e2d")


def test_provider_colour_size_and_odd_names():
    p = N.FontNameProvider(Bridge(**{"A b": LIGHT, "50% off": LIGHT}))
    im = p.requestImage("ff8a3d/A%20b", QSize(), QSize(300, 57))
    assert (im.width(), im.height()) == (300, 57)
    same = p.requestImage("ff8a3d/A b", QSize(), QSize(300, 57))
    assert im == same
    assert {im.pixelColor(x, y).name() for x in range(0, 300, 3) for y in range(57) if im.pixelColor(x, y).alpha() == 255} == {"#ff8a3d"}
    assert p.requestImage("zz/50% off", QSize(), QSize()).width() == 220
    for pixel in N.PIXEL:
        assert N.name_mask(pixel, "", 200, 38).getbbox()
