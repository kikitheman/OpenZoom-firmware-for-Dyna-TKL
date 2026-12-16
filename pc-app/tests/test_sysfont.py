"""The letters of the whole screen: the Ubuntu set the firmware carries, a set from the user's font, and the pixel letters."""
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))

from openzoom_app import screentheme as T, sysfont  # noqa: E402
from test_screentheme import SPECTRUM_PAGE, c_picture, c_renderer  # noqa: E402,F401

STATE = T.State(values={T.SLOTS["wx_temp"]: 21, T.SLOTS["wx_hi"]: 24, T.SLOTS["wx_lo"]: 13, T.SLOTS["wx_hum"]: 55, T.SLOTS["wx_wind"]: 12,
                        T.SLOTS["notif_count"]: 3}, strings=["Amsterdam", "", "WhatsApp: Anna", "2 WhatsApp  1 Slack"], battery=87)
BOLD = os.path.join(sysfont.FONTS, "Ubuntu-B.ttf")


def test_the_checked_in_set_is_what_the_fonts_make():
    """The set in the firmware (sysfont.h, made from the file in assets) is made from the Ubuntu Regular font."""
    assert sysfont.default().data == sysfont.from_file(os.path.join(sysfont.FONTS, "Ubuntu-R.ttf")).data
    here = os.path.join(sysfont.FONTS, "LICENCE.txt")
    assert "UBUNTU FONT LICENCE Version 1.0" in open(here, encoding="utf-8").read()
    assert open(here, "rb").read() == open(os.path.join(HERE, "..", "..", "licenses", "Ubuntu-Font-Licence-1.0.txt"), "rb").read()


def test_a_missing_letter_falls_back_by_size():
    s = sysfont.default()
    assert s.face(0, 2, "ABC abc")[1] == 1 and s.face(0, 7, "13:07")[0] is not None     # a clock at size 7 borrows the digits of size 6
    assert s.face(0, 6, "Hello")[1] == 2                                                # letters that size lacks: smaller ones, enlarged
    assert sysfont.PIXELS.face(0, 3, "x") == (None, 3) and sysfont.PIXELS.width("abc", 0, 2) == 36


def _theme(system):
    th = T.theme_from_options(T.options("Classic"))
    th.widgets += [T.Widget(T.T_PAGE, fg=0)]
    th.widgets += [T.Widget(T.T_TEXT, 8, 8, sysfont.BODY, 1, T.LEFT, fg=T.WHITE, text="Humid 55% (Bold) Wind"),
                   T.Widget(T.T_TEXT, 8, 40, 0, 3, T.LEFT, fg=T.WHITE, text="High 24"), T.Widget(T.T_TEXT, 8, 80, 0, 5, T.LEFT, fg=T.WHITE, text="Hi"),
                   T.Widget(T.T_PARA, 8, 100, sysfont.BODY, 1, T.LEFT, h=22, fg=T.WHITE, text="Rows of text\nsplit by\nnewlines")]
    th.system = system
    return th


@pytest.mark.parametrize("system", [None, sysfont.PIXEL, "bold"])
def test_every_set_draws_the_same_on_the_pc_and_in_the_firmware(c_renderer, tmp_path, system):
    th = _theme(sysfont.from_file(BOLD) if system == "bold" else system)
    img = th.build()
    assert T.system_of(img).data == ({"bold": sysfont.from_file(BOLD).data}.get(system, sysfont.default().data if system is None else b"")) or system == sysfont.PIXEL
    for page in (0, 1):
        assert c_picture(c_renderer, tmp_path, img, STATE, page) == list(T.render(img, STATE, page))
    pages = T.page_count(img)
    for page in range(2, pages):                                  # the built-in pages use the theme's letters too
        assert c_picture(c_renderer, tmp_path, img, STATE, page, mask=0x7F) == list(T.render(img, STATE, page, mask=0x7F))
    assert len(img) < T.MAX_IMAGE


def test_a_broken_set_makes_the_firmware_use_its_default(c_renderer, tmp_path):
    img = bytearray(_theme(sysfont.from_file(BOLD)).build())
    at = int.from_bytes(img[36:40], "little")
    assert at > 64
    img[at + 4:at + 8] = (len(img)).to_bytes(4, "little")         # the second font starts outside the image
    assert c_picture(c_renderer, tmp_path, bytes(img), STATE, 0) == list(T.render(T.theme_from_options(T.options()).build(), STATE, 0))


def test_options_choose_the_letters():
    assert T.theme_from_options(T.options("Classic")).system is None
    assert T.theme_from_options(T.options("Classic", screen_font="pixel")).system == sysfont.PIXEL
    assert T.theme_from_options(T.options("Classic", screen_font=BOLD)).system.data == sysfont.from_file(BOLD).data
    assert T.look_font({"screen_font": "own"}, "bahnschrift.ttf,arial.ttf") == T.find_font("bahnschrift.ttf,arial.ttf")
    assert T.look_font({}, "segoeuib.ttf").endswith("Ubuntu-M.ttf") and T.look_font({"screen_font": "pixel"}, "x.ttf") == ""
    a = T.theme_from_options(T.options("Dusk hills", screen_font="pixel")).build()
    b = T.theme_from_options(T.options("Dusk hills")).build()
    assert a != b and len(b) < 200 * 1024


@pytest.mark.parametrize("state", [T.State(conn=1, layer=1), T.State(conn=3, layer=3, month=1, day=31, weekday=0),
                                   T.State(conn=4, layer=4, month=12, day=5, weekday=6), T.State(conn=5, layer=2), T.State(conn=0, layer=0, year=0)])
def test_calendar_layer_and_link_pages_draw_the_same_on_the_pc_and_in_the_firmware(c_renderer, tmp_path, state):
    """Pages 7 to 9: the date parts, and the indicators that light the active layer or link."""
    img = _theme(None).build()
    pages = T.page_count(img, mask=0x3FF)
    assert pages == T.page_count(img, mask=0x7F) + 3
    for page in range(pages - 3, pages):
        assert c_picture(c_renderer, tmp_path, img, state, page, mask=0x380 | 0x7F) == list(T.render(img, state, page, mask=0x380 | 0x7F))


def test_the_active_link_and_layer_are_lit():
    th = T.builtin_themes()
    lit = lambda k, st: [(w.dec, T._content_raw(w, st, w.text)[2] == w.alt) for w in th[k].widgets if w.type in (T.T_CONN, T.T_LAYER)]
    assert lit(9, T.State(conn=2)) == [(1, False), (2, True), (3, False), (4, False), (5, False)]
    assert lit(9, T.State(conn=5)) == [(1, False), (2, False), (3, False), (4, False), (5, True)]
    assert lit(8, T.State(layer=3)) == [(1, False), (2, False), (3, True), (4, False)]
