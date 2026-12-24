"""The page menu (menu.h), compiled for the PC: opening, choosing, going back, random keys. Times in it are a model, not measured.

    python -m pytest firmware/screen/app/test/test_menu.py      (needs a gcc for the PC)"""
import os
import re
import struct
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_speed import build  # noqa: E402

FRAME = 8 + 2 * 320 * 172


@pytest.fixture(scope="module")
def sim(tmp_path_factory):
    return build("menu_host", tmp_path_factory.mktemp("menu"))


def run(sim, *args, **env):
    r = subprocess.run([sim, "-"] + [str(a) for a in args], capture_output=True, text=True, env=dict(os.environ, **env))
    assert r.returncode == 0 and "FAIL" not in r.stdout, r.stdout
    return r.stdout


def ends(text):
    return text.strip().split("page ")[1]


@pytest.mark.parametrize("layout", ["0", "1"])
@pytest.mark.parametrize("keys, page, state", [
    ("1:3", 0, 2),                                                  # select opens it and it stays
    ("1:3 700:4", 0, 0),                                            # back: the page it came from
    ("1:3 700:2 900:2 1100:2 1500:3", 3, 0),                        # down three times and select
    ("1:3 700:2 900:2 1500:4", 0, 0),                               # chosen, but then back
    ("1:3 700:2 1300:3", 1, 0),                                     # the picture page
    ("1:3 700:1 900:1 1500:3", 0, 0),                               # it stops at the upper end
    ("1:3 60:4", 0, 0),                                             # back while it opens
    ("1:3 700:2 900:2 1500:3 1540:3", 0, 2),                        # select again while it closes: open again
    ("1:2", 0, 2), ("1:1", 0, 2),                                   # the knob opens it too, on the page it is on
    ("1:2 60:2 120:2 900:3", 2, 0),                                 # and goes on while it opens: the first notch opens, two choose
    ("1:2 700:2 1300:4", 0, 0),
    ("1:4", 0, 0)])                                                 # back does not open it
def test_keys(sim, layout, keys, page, state, tmp_path):
    assert ends(run(sim, "film", tmp_path / "o.raw", keys, MN_LAYOUT=layout)) == "%d, state %d" % (page, state)


@pytest.mark.parametrize("layout", ["0", "1"])
def test_the_movement_is_steady(sim, layout, tmp_path):
    """Pictures from the first key on: none is the same as the one before while the list rolls, and the first and the last are the pages themselves."""
    run(sim, "film", tmp_path / "o.raw", "1:3 700:2 1400:4", MN_LAYOUT=layout)
    d = (tmp_path / "o.raw").read_bytes()
    f = [(struct.unpack_from("<II", d, i)[0], d[i + 8:i + FRAME]) for i in range(0, len(d), FRAME)]
    rolling = [p for t, p in f if 710 < t < 850]
    assert len(rolling) > 4 and all(a != b for a, b in zip(rolling, rolling[1:]))


@pytest.mark.parametrize("layout", ["0", "1"])
@pytest.mark.parametrize("page", [0, 1, 2, 5])
def test_random_keys(sim, page, layout):
    assert "all right" in run(sim, "check", 7 + page, 700, MN_PAGE=str(page), MN_LAYOUT=layout)


@pytest.mark.parametrize("look", ["1", "2"])
@pytest.mark.parametrize("page", [0, 2, 6])
def test_random_keys_over_the_pages_in_a_look(sim, page, look):
    """Glass takes its ground from the status page the first time it is needed: also in the middle of the menu's movement."""
    assert "all right" in run(sim, "check", 11 + page, 500, MN_PAGE=str(page), MN_LOOK=look)


def test_without_the_panels_signal(sim):
    assert "all right" in run(sim, "check", 3, 400, MN_NOTE="1")


def test_reader():
    import menu_read
    lines = menu_read.report(lambda n: 16700 if n == 0xF0 else [167, 101, 0, 240, 36, 2, 90, 40, 20, 25][n & 15] if n < 16 else 0)
    assert "59.9 a second" in lines[0] and "16.7" in lines[2] and "rest 0.5" in lines[3] and lines[4].endswith("not tried")


@pytest.mark.parametrize("own, first, nth", [(False, "Status page", None), (True, "Status page", 1)])
def test_the_menu_and_the_app_call_the_pages_the_same(sim, tmp_path, own, first, nth):
    """A theme's page with live PC values is the system page: in the app and in the menu, not "Theme page 2"."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "pc-app"))
    from openzoom_app import designs, screentheme as T  # noqa: F401
    img = T.theme_from_options(T.options("Northern", page_system=own, bp_system=not own)).build()
    (tmp_path / "t.ozt").write_bytes(img)
    r = subprocess.run([sim, str(tmp_path / "t.ozt"), "names"], capture_output=True, text=True)
    said = [int(v) for v in r.stdout.split()]
    names, count = T.page_names(T.parse(img)[2], T.BUILTIN_ALL)
    assert count == 1 + own and names[0] == first and names.count("System information") == 1 and names[1] == "System information"
    assert said[1] == 1 and ["Status page" if v == 0 else T.BUILTIN_NAMES[v - 2] if v < 12 else "Theme page %d" % (v - 10) for v in said if v != 1] == names


def test_a_theme_with_more_pages_of_its_own(sim, tmp_path):
    """Only the first one with live values is the system page; the others keep their number."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "pc-app"))
    from openzoom_app import screentheme as T
    page = lambda *w: [T.Widget(T.T_PAGE)] + list(w)
    text, live = T.Widget(T.T_TEXT, 10, 10, 0, 1, text="Hello"), T.Widget(T.T_VALUE, 10, 40, 0, 1, text="0", flags=0)
    img = T.Theme(0, 0, [text] + page(text) + page(text, live) + page(live)).build()
    (tmp_path / "t.ozt").write_bytes(img)
    r = subprocess.run([sim, str(tmp_path / "t.ozt"), "names"], capture_output=True, text=True)
    assert [int(v) for v in r.stdout.split()][:5] == [0, 1, 12, 2, 14]
    assert T.page_names(T.parse(img)[2])[0][:4] == ["Status page", "Theme page 2", "System information", "Theme page 4"]


def test_an_open_menu_has_the_keys_before_the_notifications():
    """Else a press over the notifications page starts reading them behind the menu, and every click after it is theirs: the menu stands still."""
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "screen.c"), encoding="utf-8").read()
    asked = re.findall(r"cmd == 0x39 && n >= 2 && (.+?)\) \{", src)
    assert asked[:3] == ["mn_shown() && mn_key_in(p[1])", "nt_nav(p[1])", "mn_key_in(p[1])"]
