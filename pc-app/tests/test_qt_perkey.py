"""Per-key colour editor (rectangle selection, exact colour, save automatically) and keymap write feedback of the Qt interface.
Fakes only: FakeVia / FakePerKey, offscreen, never a real device."""
import os
import sys

import pytest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

pytest.importorskip("PySide6")
from PySide6.QtCore import QPoint, Qt                              # noqa: E402
from PySide6.QtQuick import QQuickItem                             # noqa: E402
from PySide6.QtTest import QTest                                   # noqa: E402

from test_qt_preview import app, window, pump, _wait, _connected   # noqa: E402,F401


def _open_perkey(app, win, backend, monkeypatch):
    from fakevia import FakePerKey
    from openzoom_app import perkey as PK
    monkeypatch.setattr(PK, "PerKeyClient", FakePerKey)
    k, fv = _connected(app, backend)
    assert _wait(app, lambda: k.perkeyAvailable)
    k.wantTab = "Per Key RGB"
    win.setProperty("page", 1)
    pump(app, .5)
    return k, fv


def _walk(item):
    yield item
    for c in item.childItems():
        yield from _walk(c)


def _board(win):
    ma = next((o for o in _walk(win.contentItem()) if o.objectName() == "boardMouse"), None)
    assert ma is not None
    return ma


def _scene(ma, x, y):
    p = ma.mapToScene(__import__("PySide6.QtCore", fromlist=["QPointF"]).QPointF(x, y))
    return QPoint(int(p.x()), int(p.y()))


def _sel(panel):
    v = panel.property("sel")
    return list(v.toVariant() if hasattr(v, "toVariant") else v)


def _panel(ma):
    p = ma
    while p is not None and p.property("sel") is None:
        p = p.parentItem()
    return p


def test_rectangle_selection_and_shift_adds(app, window, monkeypatch):
    win, backend, warnings = window
    k, fv = _open_perkey(app, win, backend, monkeypatch)
    ma = _board(win)
    panel = _panel(ma)
    keys = k.perkeyKeys()
    bd = next(o for o in _walk(win.contentItem()) if o.objectName() == "boardItem")
    bo = bd.mapToItem(ma, __import__("PySide6.QtCore", fromlist=["QPointF"]).QPointF(0, 0))      # the mouse area is the whole card
    u = bd.width() / k.layoutSize[0]
    a, b = keys[0], keys[1]

    def centre(key):
        return bo.x() + (key["x"] + key["w"] / 2) * u, bo.y() + (key["y"] + key["h"] / 2) * u
    ax, ay = centre(a)
    # a single click selects that key only
    QTest.mouseClick(win, Qt.LeftButton, Qt.NoModifier, _scene(ma, ax, ay))
    pump(app, .05)
    assert sorted(_sel(panel)) == sorted(a["leds"])
    # a drag box over the whole board selects every key
    p0, p1 = _scene(ma, bo.x() + 1, bo.y() + 1), _scene(ma, bo.x() + bd.width() - 2, bo.y() + bd.height() - 2)
    QTest.mousePress(win, Qt.LeftButton, Qt.NoModifier, p0)
    QTest.mouseMove(win, _scene(ma, bo.x() + bd.width() / 2, bo.y() + bd.height() / 2))
    QTest.mouseMove(win, p1)
    pump(app, .05)
    QTest.mouseRelease(win, Qt.LeftButton, Qt.NoModifier, p1)
    pump(app, .05)
    every = {l for kk in keys for l in kk["leds"]} | {g["led"] for g in k.perkeyUnderglow()}       # the underglow chips are on the board now
    assert set(_sel(panel)) == every
    # a plain click replaces, a shift-click adds
    QTest.mouseClick(win, Qt.LeftButton, Qt.NoModifier, _scene(ma, ax, ay))
    bx, by = centre(b)
    QTest.mouseClick(win, Qt.LeftButton, Qt.ShiftModifier, _scene(ma, bx, by))
    pump(app, .05)
    assert set(_sel(panel)) == set(a["leds"]) | set(b["leds"])
    # a small box around key a with shift keeps the previous selection and adds
    QTest.mousePress(win, Qt.LeftButton, Qt.ControlModifier, _scene(ma, ax - 3, ay - 3))
    QTest.mouseMove(win, _scene(ma, ax + 8, ay + 8))
    QTest.mouseRelease(win, Qt.LeftButton, Qt.ControlModifier, _scene(ma, ax + 8, ay + 8))
    pump(app, .05)
    assert set(a["leds"]) | set(b["leds"]) <= set(_sel(panel))
    assert [w for w in warnings if "null" not in w] == []


def test_exact_colour_hex_applies_to_selection(app, window, monkeypatch):
    win, backend, warnings = window
    k, fv = _open_perkey(app, win, backend, monkeypatch)
    panel = _panel(_board(win))
    panel.setProperty("sel", [3, 4])  # the panel property is a var list
    from PySide6.QtCore import QMetaObject, Q_ARG
    QMetaObject.invokeMethod(panel, "applyHex", Qt.DirectConnection, Q_ARG("QVariant", "#12ab3c"))
    assert _wait(app, lambda: k.pk_client.writes)
    assert k.perkeyColour(3) == "#12ab3c" and k.perkeyColour(4) == "#12ab3c"
    # a malformed value changes nothing
    k.pk_client.writes.clear()
    QMetaObject.invokeMethod(panel, "applyHex", Qt.DirectConnection, Q_ARG("QVariant", "nonsense"))
    pump(app, .3)
    assert k.pk_client.writes == []


def test_save_automatically_toggle(app, window, monkeypatch):
    win, backend, warnings = window
    k, fv = _open_perkey(app, win, backend, monkeypatch)
    assert k.perkeyAutosave is True
    k.perkeySetAutosave(False)
    assert k.perkeyAutosave is False
    k.perkeyAssign([0], 1, 2, 3)
    assert _wait(app, lambda: k.pk_client.writes)
    pump(app, 1.9)                                   # longer than the 1.5 s auto-save delay
    assert k.pk_client.saved is False
    k.perkeySave()
    assert _wait(app, lambda: k.pk_client.saved)
    # on again: the next change is saved by itself
    k.pk_client.saved = False
    k.perkeySetAutosave(True)
    k.perkeyAssign([1], 9, 8, 7)
    assert _wait(app, lambda: k.pk_client.saved, 120)


def test_keymap_write_feedback_and_flash(app, window):
    win, backend, warnings = window
    k, fv = _connected(app, backend)
    win.setProperty("page", 1)
    pump(app, .5)
    seen, msgs, failed = [], [], []
    k.keyWritten.connect(seen.append)
    k.keyWriteFailed.connect(lambda i, t: failed.append((i, t)))
    k.message.connect(lambda t, ok: msgs.append((t, ok)))
    k.assign(0, 5, 0x0029)
    assert _wait(app, lambda: seen == [5])
    assert msgs[-1][1] is True and msgs[-1][0].startswith("Applied to keyboard")
    # the page shows the flash on the written cell for a moment
    from PySide6.QtCore import QObject
    panel = None
    for o in _walk(win.contentItem()):
        if o.property("flashIdx") is not None:
            panel = o
            break
    assert panel is not None
    assert panel.property("flashIdx") == 5
    pump(app, .9)
    assert panel.property("flashIdx") == -1

    def boom(*a, **kw):
        raise RuntimeError("no answer")
    fv.set_keycode = boom
    k.assign(0, 6, 0x0004)
    assert _wait(app, lambda: failed)
    assert failed[0][0] == 6 and msgs[-1] == ("Not applied: no answer", False)
    assert [w for w in warnings if "null" not in w] == []


def test_perkey_tab_renders(app, window, monkeypatch, tmp_path):
    win, backend, warnings = window
    k, fv = _open_perkey(app, win, backend, monkeypatch)
    pump(app, .3)
    img = win.grabWindow()
    assert not img.isNull() and img.width() > 100
    img.save(str(tmp_path / "perkey.png"))
    assert (tmp_path / "perkey.png").stat().st_size > 1000
    assert [w for w in warnings if "null" not in w] == []


def test_firmware_update_button_opens_its_tab(tmp_path, monkeypatch):
    """The Keyboard settings card has Update firmware and How to flash again, and wantTab notifies so the tab can switch."""
    import re
    q = open("D:/OpenZoom-public/pc-app/openzoom_qt/qml/KeyboardSettingsPanel.qml", encoding="utf-8").read()
    assert 'text: "Update firmware..."' in q and 'text: "How to flash..."' in q and 'kbd.wantTab = "Firmware update"' in q
    k = open("D:/OpenZoom-public/pc-app/openzoom_qt/qml/PageKeyboard.qml", encoding="utf-8").read()
    assert re.search(r"onWantTabChanged", k)


def test_dragging_on_the_page_never_scrolls_it(app, window, monkeypatch):
    """A drag on the keyboard drawing selects keys; it must not scroll the page. The wheel does scroll it."""
    win, backend, warnings = window
    k, fv = _open_perkey(app, win, backend, monkeypatch)
    ma = _board(win)
    fl = ma
    while fl is not None and fl.property("contentY") is None:
        fl = fl.parentItem()
    assert fl is not None and fl.property("contentHeight") > fl.property("height")        # the page is taller than the window
    y0 = fl.property("contentY")
    for sx, sy in ((30, 30), (-8, 20), (ma.width() + 12, 40)):        # on the drawing, and on the card margins beside it
        QTest.mousePress(win, Qt.LeftButton, Qt.NoModifier, _scene(ma, sx, sy))
        for step in range(1, 12):
            QTest.mouseMove(win, _scene(ma, sx + step * 3, sy + step * 25))
            pump(app, .02)
        QTest.mouseRelease(win, Qt.LeftButton, Qt.NoModifier, _scene(ma, sx + 36, sy + 300))
        pump(app, .3)
        assert fl.property("contentY") == y0, (sx, sy)


def test_a_drag_from_the_margins_and_the_text_selects_too(app, window, monkeypatch):
    """The whole card is the drag area: start outside the drawing (above it, beside it) and sweep over keys; the underglow chips count too."""
    from PySide6.QtCore import QPointF
    win, backend, warnings = window
    k, fv = _open_perkey(app, win, backend, monkeypatch)
    ma = _board(win)
    panel = _panel(ma)
    bd = next(o for o in _walk(win.contentItem()) if o.objectName() == "boardItem")
    bo = bd.mapToItem(ma, QPointF(0, 0))
    u = bd.width() / k.layoutSize[0]
    keys = k.perkeyKeys()
    first = keys[0]
    # from the card's top-left corner area (the title text) down over the first key
    QTest.mousePress(win, Qt.LeftButton, Qt.NoModifier, _scene(ma, 4, 4))
    QTest.mouseMove(win, _scene(ma, bo.x() + (first["x"] + first["w"] / 2) * u, bo.y() + (first["y"] + first["h"] / 2) * u))
    QTest.mouseMove(win, _scene(ma, bo.x() + (first["x"] + first["w"] / 2) * u + 2, bo.y() + (first["y"] + first["h"] / 2) * u + 2))
    pump(app, .05)
    QTest.mouseRelease(win, Qt.LeftButton, Qt.NoModifier, _scene(ma, bo.x() + (first["x"] + first["w"] / 2) * u + 2, bo.y() + (first["y"] + first["h"] / 2) * u + 2))
    pump(app, .1)
    assert set(first["leds"]) <= set(_sel(panel))
    # a drag across the whole area also picks the underglow chips
    QTest.mousePress(win, Qt.LeftButton, Qt.NoModifier, _scene(ma, 2, 2))
    QTest.mouseMove(win, _scene(ma, ma.width() / 2, ma.height() / 2))
    QTest.mouseMove(win, _scene(ma, ma.width() - 2, ma.height() - 2))
    pump(app, .05)
    QTest.mouseRelease(win, Qt.LeftButton, Qt.NoModifier, _scene(ma, ma.width() - 2, ma.height() - 2))
    pump(app, .1)
    glow = {g["led"] for g in k.perkeyUnderglow()}
    assert glow <= set(_sel(panel))
