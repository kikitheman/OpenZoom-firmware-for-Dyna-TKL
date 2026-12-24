"""The progress window of the screen update: steps, percent, and the result stays in the window (screenflash_dialog.py)."""
import os
import sys
import time
import tkinter as tk

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from openzoom_app import screenflash as F, screenflash_dialog as D  # noqa: E402


def _root():
    try:
        r = tk.Tk()
    except tk.TclError:
        pytest.skip("no display")
    r.withdraw()
    return r


class Tab(tk.Frame):
    def __init__(self, root):
        super().__init__(root, width=600, height=400)
        self.feeder, self._busy, self.status = None, False, []

    def set_status(self, a, b):
        self.status.append((a, b))


def _texts(top):
    out = []

    def walk(w):
        for c in w.winfo_children():
            try:
                out.append(str(c.cget("text")))
            except tk.TclError:
                pass
            walk(c)
    walk(top)
    return out


def _run(monkeypatch, fake_flash, tmp_path=None, closed=None):
    from openzoom_app import settings
    monkeypatch.setattr(settings, "path", lambda: str(tmp_path / "settings.json"))       # never the user's real settings
    root = _root()
    tab = Tab(root)
    tab.pack()
    img = tmp = None
    import tempfile
    path = os.path.join(tempfile.mkdtemp(), "x.bin")
    open(path, "wb").write(b"\0" * 16)
    from openzoom_app import hid
    monkeypatch.setattr(hid, "find_raw_path", lambda: "x")
    monkeypatch.setattr(hid, "Transport", lambda p: type("T", (), {"close": lambda self: closed.append(1) if closed is not None else None})())
    monkeypatch.setattr(F, "flash", fake_flash)
    D.ScreenUpdate(tab)._run("v9", path, "d" * 64)
    tops = [w for w in tab.winfo_children() if isinstance(w, tk.Toplevel)]
    assert len(tops) == 1
    return root, tab, tops[0]


def _pump(root, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        root.update()
        time.sleep(0.02)


def test_the_steps_follow_the_progress():
    assert [D.ScreenUpdate.step_of(f) for f in (0, 0.02, 0.24, 0.25, 0.9, 0.98, 1.0)] == [0, 1, 1, 2, 2, 3, 3]


def test_the_window_shows_steps_and_keeps_the_result(monkeypatch, tmp_path):
    def fake(t, image, progress, cancel, backup):
        progress(0.0, "Waiting for the module")
        time.sleep(0.5)
        progress(0.5, "Writing the screen firmware (19 of 38)")
        time.sleep(0.5)
        return "Written and read back identical: 38 of 38 blocks."
    root, tab, top = _run(monkeypatch, fake, tmp_path)
    try:
        _pump(root, 0.45)
        t = _texts(top)
        assert any("take the top half off" in x for x in t) and "\u25B6" in t           # the first step is current
        _pump(root, 0.5)
        t = _texts(top)
        assert "50%" in t and t.count("\u2713") == 2                                     # two steps done, the third is running
        _pump(root, 1.2)
        assert top.winfo_exists()                                                        # the window stays, with the result
        t = " ".join(_texts(top))
        assert "38 of 38 blocks" in t and "100%" in t and "Close" in t and not tab._busy
        assert tab.status[-1][0] == "Done"
        from openzoom_app import settings
        assert settings.load()["screen_fw_sha"] == "d" * 64 and settings.load()["screen_fw_tag"] == "v9"     # remembered for the update notice
    finally:
        root.destroy()


def test_an_error_stays_in_the_window(monkeypatch, tmp_path):
    def fake(t, image, progress, cancel, backup):
        raise F.FlashError("The module did not answer.")
    root, tab, top = _run(monkeypatch, fake, tmp_path)
    try:
        _pump(root, 1.0)
        t = " ".join(_texts(top))
        from openzoom_app import settings
        assert "screen_fw_sha" not in settings.load()                                     # a failed update records nothing
        assert "did not answer" in t and "Failed" in t and "Close" in t and tab.status[-1][0] == "Error" and not tab._busy
    finally:
        root.destroy()


def test_the_transport_is_closed_after_an_error_and_the_window_close_asks(monkeypatch, tmp_path):
    from tkinter import messagebox
    closed, asked = [], []
    stop = {}

    def fake(t, image, progress, cancel, backup):
        stop["cancel"] = cancel
        progress(0.5, "Writing")
        cancel.wait(5)
        raise F.FlashError("stopped")
    root, tab, top = _run(monkeypatch, fake, tmp_path, closed)
    monkeypatch.setattr(messagebox, "askyesno", lambda *a, **k: asked.append(a[1]) or False)
    try:
        _pump(root, 0.3)
        top.tk.call(top.protocol("WM_DELETE_WINDOW"))                      # the user closes the window mid-write: asked, answered no
        assert "stopping now leaves the screen unfinished" in asked[0] and not stop["cancel"].is_set() and top.winfo_viewable() is not None
        monkeypatch.setattr(messagebox, "askyesno", lambda *a, **k: True)
        top.tk.call(top.protocol("WM_DELETE_WINDOW"))                      # yes: the write is asked to stop, the window goes away
        assert stop["cancel"].is_set()
        _pump(root, 1.0)
        assert not top.winfo_exists() and not tab._busy and closed == [1]  # transport closed in the thread's finally
    finally:
        root.destroy()
