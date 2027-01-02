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


def test_cancel_before_the_bluetooth_upload_has_begun(tmp_path, monkeypatch):
    """Cancel while the cable was tried or the frames were made: the upload over Bluetooth began all the same."""
    from PIL import Image
    from openzoom_qt import gifbridge as G
    b, ended = _bridge(tmp_path, monkeypatch), []
    b.src = type("S", (), {"frames_for": lambda s, m: [Image.new("RGB", (320, 172))]})()
    monkeypatch.setattr(b, "_usb_upload", lambda *a: b.cancel() or False)

    async def scan(*a, **k):
        raise AssertionError("it looked for the screen")
    monkeypatch.setattr("openzoom_app.ble.find_device", scan)
    monkeypatch.setitem(__import__("sys").modules, "bleak", __import__("types").SimpleNamespace(BleakClient=None))
    b.finished.connect(lambda ok, m: ended.append((ok, m)))
    b._cancel.clear()
    b._run(b.src, G.MODES[0], 20, True)
    assert ended == [(False, "Cancelled")]


def test_picture_chosen_while_one_is_packed(tmp_path, monkeypatch):
    """The upload keeps the picture it was started with."""
    from openzoom_qt import gifbridge as G
    b, got = _bridge(tmp_path, monkeypatch), []
    first, second = object(), object()
    monkeypatch.setattr(G.threading, "Thread", lambda args, **kw: type("T", (), {"start": lambda s: got.extend(args)})())
    b.src = first
    b.upload()
    b.src = second
    assert got[0] is first
