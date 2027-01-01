import tkinter as tk

import pytest

from openzoom_app import extras_tab, via as V


class _Via:
    def __init__(self):
        self.sets, self.saved = [], 0

    def extras_get(self, table, index):
        return bytes(8 if table == 0 else 4)

    def extras_set(self, table, index, data):
        self.sets.append((table, index, bytes(data)))

    def tool_save(self):
        self.saved += 1


class _Kbd:
    def __init__(self):
        self.via, self.listeners, self.status = _Via(), [], []

    def set_status(self, a, b):
        self.status.append((a, b))


@pytest.fixture
def panel(monkeypatch):
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no display")
    kbd = _Kbd()
    p = extras_tab.ExtrasPanel(root, kbd)
    p.set_connected(True)
    root.update()
    yield root, p, kbd
    root.destroy()


def _wait(root, ms):
    root.after(ms, root.quit)
    root.mainloop()


def test_auto_save_on_writes_after_an_edit(panel, monkeypatch):
    root, p, kbd = panel
    monkeypatch.setattr(extras_tab.settings, "get", lambda k: True)
    p.fields[1][0][0].set("J")
    p.fields[1][0][1].set("K")
    p.fields[1][0][2].set("ESC")
    assert kbd.via.saved == 0           # waits for the typing to pause
    _wait(root, 1500)
    assert kbd.via.saved == 1
    assert (1, 0, bytes((13, 14, 0x29, 0))) in kbd.via.sets


def test_auto_save_off_writes_nothing(panel, monkeypatch):
    root, p, kbd = panel
    monkeypatch.setattr(extras_tab.settings, "get", lambda k: False)
    p.fields[1][0][0].set("J")
    _wait(root, 1500)
    assert kbd.via.saved == 0


def test_auto_save_with_a_half_typed_row_saves_nothing(panel, monkeypatch):
    root, p, kbd = panel
    monkeypatch.setattr(extras_tab.settings, "get", lambda k: True)
    p.fields[1][0][0].set("J")          # combo needs two keys and a result
    _wait(root, 1500)
    assert kbd.via.saved == 0
    assert "Not saved" in p.msg.cget("text")


def test_nothing_is_saved_before_the_rows_were_read(panel, monkeypatch):
    """A failed read leaves the fields blank; one edit then used to write all 24 rows and erase what the keyboard had."""
    root, p, kbd = panel
    monkeypatch.setattr(extras_tab.settings, "get", lambda k: True)

    def fail(table, index):
        raise V.ViaError("no answer")
    monkeypatch.setattr(kbd.via, "extras_get", fail)
    p.set_connected(True)
    _wait(root, 200)
    for field, text in zip(p.fields[1][0], ("J", "K", "ESC")):
        field.set(text)
    _wait(root, 1500)
    p.save()
    assert kbd.via.sets == [] and kbd.via.saved == 0
