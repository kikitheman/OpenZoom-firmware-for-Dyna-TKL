"""tools/make_theme.py: from pictures to a theme file the app and the screen accept."""
import os
import sys

import pytest

PIL = pytest.importorskip("PIL.Image")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools"))

import make_theme as M                                              # noqa: E402
from openzoom_app import private_themes, screentheme as T           # noqa: E402


@pytest.fixture(autouse=True)
def no_leftovers():
    from openzoom_app import designkit as K
    designs, presets = dict(K.DESIGNS), dict(T.PRESETS)
    yield
    for d, was in ((K.DESIGNS, designs), (T.PRESETS, presets)):
        for k in set(d) - set(was):
            del d[k]


def test_a_folder_of_pictures_becomes_a_theme_that_moves(tmp_path):
    frames = tmp_path / "renders"
    frames.mkdir()
    for i in range(4):
        im = PIL.new("RGBA", (200, 300), (0, 0, 0, 0))
        im.paste((250, 40 * i, 10, 255), (20 + 30 * i, 20, 80 + 30 * i, 280))
        im.save(frames / ("%03d.png" % i))
    PIL.new("RGB", (1000, 400), (10, 30, 60)).save(tmp_path / "back.png")
    assert M.main(["--name", "T1", "--frames", str(frames), "--background", str(tmp_path / "back.png"), "--width", "100", "--at", "200,10",
                   "--stars", "0", "--out", str(tmp_path)]) == 0
    blob = private_themes.read(tmp_path / "T1.ozt")
    a, b = (T.render(blob, T.State(ms=ms), 0) for ms in (0, 50))
    moved = [i for i, (p, q) in enumerate(zip(a, b)) if p != q]
    assert moved and all(200 <= i % 320 < 300 and 10 <= i // 320 < 160 for i in moved)
    assert (tmp_path / "T1 preview.gif").stat().st_size > 1000


def test_the_demo_loops_and_fits(tmp_path):
    frames = M.demo_frames(40, 8)
    blob = M.build("T2", M.demo_sky(), frames, (200, 30), stars=0)
    shot = [T.render(blob, T.State(ms=ms), 0) for ms in (0, 200, 400)]
    assert shot[0] == shot[2] != shot[1]
    assert len(blob) < T.MAX_IMAGE


def test_more_pictures_than_the_screen_takes_are_thinned_out(tmp_path):
    for i in range(130):
        PIL.new("RGBA", (4, 4), (i, 0, 0, 255)).save(tmp_path / ("%03d.png" % i))
    got = M.load_frames(str(tmp_path), None)
    assert len(got) == 64 and got[0].getpixel((0, 0))[0] == 0 and got[-1].getpixel((0, 0))[0] == 127


def test_what_does_not_fit_is_said(tmp_path):
    with pytest.raises(SystemExit, match="does not fit"):
        M.tiles([PIL.new("RGBA", (100, 100), (1, 1, 1, 255))], 250, 0, 40)
