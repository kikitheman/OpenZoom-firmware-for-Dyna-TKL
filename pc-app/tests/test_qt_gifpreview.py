"""The GIF preview shows every frame at the clip's own speed, and animated WebP loads like a GIF."""
import importlib.util
import pytest

pytest.importorskip("PySide6")
from PIL import Image


def _bridge(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    from PySide6.QtGui import QGuiApplication
    QGuiApplication.instance() or QGuiApplication([])
    from openzoom_qt.gifbridge import GifBridge
    return GifBridge()


def _anim(path, n, ms, fmt):
    fr = [Image.new("RGB", (64, 40), (i * 7 % 256, 10, 10)) for i in range(n)]
    fr[0].save(path, save_all=True, append_images=fr[1:], duration=ms, loop=0, format=fmt)


@pytest.mark.parametrize("ext,fmt", [("gif", "GIF"), ("webp", "WEBP")])
def test_preview_shows_all_frames_at_real_speed(tmp_path, monkeypatch, ext, fmt):
    g = _bridge(tmp_path, monkeypatch)
    p = tmp_path / ("a." + ext)
    _anim(p, 31, 100, fmt)                        # more than the stock screen's 9 frames
    assert g.load(str(p))
    assert g.frameCount == 31
    assert sum(g.delayAt(i) for i in range(g.frameCount)) == pytest.approx(3100, abs=60)


def test_very_long_clip_is_thinned_but_keeps_its_length(tmp_path, monkeypatch):
    g = _bridge(tmp_path, monkeypatch)
    p = tmp_path / "long.gif"
    _anim(p, 900, 40, "GIF")
    assert g.load(str(p))
    assert g.frameCount <= 400
    assert sum(g.delayAt(i) for i in range(g.frameCount)) == pytest.approx(36000, rel=0.03)
