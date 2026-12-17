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
    assert len(img) < 200 * 1024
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
