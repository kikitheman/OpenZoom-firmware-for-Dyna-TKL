"""The picture designs of the main page (designs.py): legible and complete, and drawn alike by the app and the firmware."""
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))

import design_preview as preview  # noqa: E402
from openzoom_app import designkit, screentheme as T  # noqa: E402
from test_screentheme import c_picture, c_renderer  # noqa: E402,F401

windows_fonts = pytest.mark.skipif(sys.platform != "win32", reason="laid out with the fonts of Windows")


@windows_fonts
@pytest.mark.parametrize("name", list(designkit.DESIGNS))
def test_design_is_complete_and_legible(name):
    for case in preview.CASES:
        assert preview.check(name, case) == []


@windows_fonts
@pytest.mark.parametrize("name", list(designkit.DESIGNS))
def test_design_with_the_system_page_matches_the_firmware(name, c_renderer, tmp_path):  # noqa: F811
    img = T.theme_from_options(T.options(name, page_system=True, **preview.CASES[0])).build()
    assert len(img) < preview.budget(name)
    pages = [T.render(img, preview.state(), page) for page in (0, 1)]
    assert pages[0] != pages[1]
    for page, picture in enumerate(pages):
        assert picture == c_picture(c_renderer, tmp_path, img, preview.state(), page)


def test_motion_can_be_switched_off_and_other_presets_have_no_design():
    def moving(**o):
        return [w for w in T.theme_from_options(T.options("Northern", **o)).widgets if w.type == T.T_MOTION]
    assert moving() and not moving(motion=False)
    assert T.options("Classic")["design"] == ""
    unknown = T.options("Classic", design="from a newer version")
    assert T.theme_from_options(unknown).build() == T.theme_from_options(T.options("Classic")).build()


@pytest.mark.parametrize("name", list(designkit.DESIGNS))
def test_design_moving_things_match_the_firmware_over_the_live_text(c_renderer, tmp_path, name):
    """The whole status page of every design, with its dots and pictures behind the see-through text: fresh at a time and moved there step by step."""
    img = T.theme_from_options(T.options(name, seconds=True)).build()
    st = T.State(battery=87, conn=5, layer=1, sod=10 * 3600 + 24 * 60 + 36, month=12, day=15, weekday=2, ms=3000)
    assert list(T.render(img, st)) == c_picture(c_renderer, tmp_path, img, st)
    late = T.State(battery=87, conn=5, layer=1, sod=10 * 3600 + 24 * 60 + 36, month=12, day=15, weekday=2, ms=6150)
    assert list(T.render(img, late)) == c_picture(c_renderer, tmp_path, img, st, extra_env={"TH_MOTION_TO": "6150"})


@pytest.mark.parametrize("name", ["Event Horizon", "Planetfall"])
def test_depth_designs_cycle_every_step_and_hold_still_without_motion(name):
    def theme(**o):
        return T.theme_from_options(T.options(name, **o))
    img = theme().build()
    cycle = [w for w in T.parse(img)[2] if w.type == T.T_CYCLE]
    assert len(cycle) == 1 and cycle[0].aperiod == 32                  # one place a step: 20 updates a second
    moving = theme().widgets
    assert sum(w.dec for w in moving if w.type == T.T_MOTION) <= 10 and sum(w.dec for w in moving if w.type == T.T_SPRITE) <= 10  # per repaint
    assert T.render(img, T.State(ms=1000)) != T.render(img, T.State(ms=1050))
    assert not [w for w in theme(motion=False).widgets if w.type in (T.T_CYCLE, T.T_MOTION)]


@pytest.mark.parametrize("kind", ["float", "patrol"])
def test_a_large_moving_picture_matches_the_firmware(c_renderer, tmp_path, kind):
    from PIL import Image
    from openzoom_app import designkit as K
    k = K.Kit(dict(T.DEFAULT_OPTIONS))
    k.pic = bytes(T.PICTURE_BYTES)                     # a black background
    pic = Image.new("RGBA", (96, 48), (0, 0, 0, 0))
    pic.paste((200, 60, 30, 255), (10, 6, 90, 40))
    k.sprite([pic], None, kind, 1, speed=40, box=(0, 50, 320, 70))
    img = k.theme().build()
    st = T.State(ms=2350)
    assert list(T.render(img, st)) == c_picture(c_renderer, tmp_path, img, st)
