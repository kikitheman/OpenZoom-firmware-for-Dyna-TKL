# SPDX-License-Identifier: GPL-3.0-or-later
"""The window as a whole: every page by name, what works over which link, one Save and one Undo, changes and putting them back.
OZ_SHOTS=<folder> saves a picture of every page; OZ_LOOKS=light,dark,narrow,off,ble,glass,glassdark picks which ones."""
import os

import pytest

pytest.importorskip("PySide6")
from PySide6.QtCore import QObject, QPointF                                 # noqa: E402
from test_qt_preview import app, window, pump                      # noqa: E402,F401
from test_qt_games import history, shot, wait                      # noqa: E402
from test_qt_smart import keyboard                                 # noqa: E402
from openzoom_app import macros as M, settings, via as V           # noqa: E402
from openzoom_qt import uxbridge as U                              # noqa: E402


def connected(app, backend, via=None):                             # noqa: F811
    via = via or keyboard()
    via.batlog = history()
    k = backend.kbdb
    k.open_fn = lambda: (via.t, via)
    k.connect()
    wait(app, lambda: k.connected and k.socd_ok and k.macro_ok and k.pk_ok and k.extras_kept is not None and backend.services.smart.supported)
    return k, via


def item(win, name):
    def walk(o):
        yield o
        for c in o.childItems():
            yield from walk(c)
    return next((o for o in walk(win.contentItem()) if o.objectName() == name), None)


LOOKS = os.environ.get("OZ_LOOKS", "light,glass").split(",")


@pytest.mark.parametrize("look", LOOKS)
def test_every_page_opens_without_errors(app, window, look):        # noqa: F811
    win, backend, warnings = window
    sv = backend.services
    backend.set("theme", "dark" if look in ("dark", "ble", "glassdark") else "light")
    backend.set("style", "glass" if look.startswith("glass") else "flat")
    win.resize(*((900, 600) if look == "narrow" else (1240, 900)))
    if look != "off":
        k, via = connected(app, backend)
        sv.smart.refresh()
        sv.battery.refresh()
        wait(app, lambda: sv.smart.raw and sv.battery.info)
        if look == "ble":
            type(k).overRadio, was = property(lambda s: True), type(k).overRadio
            k.connectionChanged.emit()
        k.assign(0, 48, via.km[0][3][1])
        k.setRgb("effect", 1)
        sv.smart.warningSeen()
    try:
        for name in U.PAGES + ["lights:keys", "lights:layers", "games:pairs"]:
            backend.nav.go(name)
            pump(app, .15)
            page = item(win, "page_" + name.split(":")[0]).property("item")
            if page is None:
                warnings.append("NO PAGE " + name)
                continue
            shot(win, app, "%s_%s" % (look, name.replace(":", "_")))
            h = page.property("contentHeight") - page.property("height")
            if os.environ.get("OZ_SHOTS") and h > 40:
                page.setProperty("contentY", min(h, page.property("height") - 60))
                shot(win, app, "%s_%s_2" % (look, name.replace(":", "_")))
    finally:
        if look == "ble":
            type(k).overRadio = was
    assert not warnings, "\n".join(sorted(set(warnings))[:40])


def test_menu_names_and_old_places(app, window):                    # noqa: F811
    """Pages have names; what the app stored or linked before version 1.1 still leads to the right one."""
    win, backend, warnings = window
    nav = backend.nav
    for name, page, part in (("Per Key RGB", "lights", "keys"), ("SOCD", "games", "pairs"), ("Smart keys", "lock", ""), ("Battery", "battery", ""), ("Macros", "macros", ""), ("nonsense", "macros", "")):
        nav.go(name)
        assert (nav.page, nav.part) == (page, part)
    settings.update(start_last_tab=True, qt_last_page=3)
    assert U.Nav().page == "theme"
    settings.update(qt_last_page="speed")
    assert U.Nav().page == "speed"
    settings.update(qt_last_page=99)
    assert U.Nav().page == "keymap"
    # a click on an area opens it, a click on a page shows it
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    nav.go("macros")
    pump(app, .4)
    row = item(win, "nav_lock")
    p = row.mapToScene(row.boundingRect().center())
    QTest.mouseClick(win, Qt.LeftButton, Qt.NoModifier, QPoint(int(p.x()), int(p.y())))
    pump(app, .2)
    assert nav.page == "lock"


def test_what_works_over_which_link(app, window, monkeypatch):      # noqa: F811
    win, backend, warnings = window
    r = backend.reach
    assert r.link == "none" and r.why["keymap"] and r.why["macros"]
    k, via = connected(app, backend)
    assert r.link == "usb" and not any(r.why.values())
    monkeypatch.setattr(type(k), "overRadio", property(lambda s: True))
    k.connectionChanged.emit()
    assert r.link == "ble"
    needs = {n for n, why in r.why.items() if why}
    assert needs == {"macros", "health", "lock", "gif", "steering", "updates", "flash"}
    assert all("cable" in r.why[n] for n in needs)


def test_one_save_and_one_undo_for_everything(app, window):         # noqa: F811
    win, backend, warnings = window
    k, via = connected(app, backend)
    sync = backend.sync
    none = ["(none)", "(none)"]
    was_rgb, was_tool = dict(via.rgb), dict(via.tool_get())

    def change():
        k.setRgb("hue", 77)
        k.setMacroText(0, "type Hello")
        k.setExtraField(0, 0, 0, "A") if hasattr(k, "setExtraField") else None
        k.socdEdit(True, k.socdModes[0], [["A", "D"], none, none, none])
        k.toolEdit("ms", 9)
        k.perkeyAssign([0], 1, 2, 3)
        pump(app, .4)
    change()
    assert len(sync.waiting) >= 5, sync.waiting
    assert not [x for x in via.log if x[0] in ("socd", "tool", "macro")]           # only written with Save
    save = item(win, "saveAll")
    assert save.isVisible() and "Not saved" in item(win, "saveText").property("text")
    sync.undo()
    wait(app, lambda: not sync.waiting)
    wait(app, lambda: via.rgb["hue"] == was_rgb["hue"])
    assert k.toolState()["ms"] == was_tool["debounce_ms"] and not k.socdState()["enabled"] and k.macroText(0) != "type Hello"
    assert k.perkeyColour(0) == "#ffffff"
    change()
    sync.save()
    wait(app, lambda: not sync.waiting)
    wait(app, lambda: "rgb" in via.saved and [x for x in via.log if x[0] == "socd"] and [x for x in via.log if x[0] == "tool" and x[2] == 9] and [x for x in via.log if x[0] == "macro"])
    assert M.unpack(via.macro, 16)[0] == "type Hello" and k.pk_client is not None and via.t.pk_saved
    assert k.socdState()["enabled"] and k.toolState()["ms"] == 9
    # by itself, once that is switched on
    backend.set("auto_save", True)
    k.setRgb("hue", 99)
    wait(app, lambda: not sync.waiting and via.rgb["hue"] == 99)
    assert not warnings


def test_changed_keys_and_putting_them_back(app, window):           # noqa: F811
    win, backend, warnings = window
    k, via = connected(app, backend)
    backend.nav.go("keymap")
    keys = k.keys(0)
    a, b = (next(x["i"] for x in keys if x["label"] == n) for n in ("Q", "W"))
    first = via.km[0][2][1]
    k.assign(0, a, 0x04)
    k.assign(0, b, 0x05)
    wait(app, lambda: len(k.changes()) == 2)
    assert {(c["key"], c["was"], c["now"]) for c in k.changes()} == {("Q", "Q", "A"), ("W", "W", "B")}
    assert [x["i"] for x in k.keys(0) if x["changed"]] == sorted((a, b)) and k.describe(0, a)["was"] == "Q"
    k.assign(0, a, k.describe(0, a)["wasCode"])
    wait(app, lambda: len(k.changes()) == 1)
    k.putAllBack()
    wait(app, lambda: not k.changes())
    assert via.km[0][2][1] == first
    # a key with a second job
    k.assign(0, a, backend.services.smart.twoJobs("Q", "Ctrl"))
    wait(app, lambda: k.describe(0, a)["hold"] == "Ctrl")
    assert k.describe(0, a)["tap"] == "Q" and k.describe(0, a)["plain"] == V.K.BASIC["KC_Q"]


def test_arrow_keys_walk_over_the_drawing(app, window):             # noqa: F811
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    win, backend, warnings = window
    k, via = connected(app, backend)
    backend.nav.go("keymap")
    pump(app, .2)
    page, view = item(win, "keymapPage"), item(win, "keymapView")
    keys = k.keys(0)
    page.setProperty("sel", next(x["i"] for x in keys if x["label"] == "S"))
    view.forceActiveFocus()
    label = lambda: k.keys(0)[page.property("sel")]["label"]
    for key, want in ((Qt.Key_Right, "D"), (Qt.Key_Up, "E"), (Qt.Key_Left, "W"), (Qt.Key_Down, "S")):
        QTest.keyClick(win, key)
        assert label() == want
    QTest.keyClick(win, Qt.Key_Escape)
    assert page.property("sel") == -1


def test_the_menu_mark_and_the_page_arrive(app, window):            # noqa: F811
    """The mark glides to the chosen page's row and only that page stays visible, also when clicked faster than it moves."""
    win, backend, warnings = window

    def at(name):
        return item(win, name).mapToScene(QPointF(0, 0)).y()

    def visible():
        return [n for n in U.PAGES if item(win, "page_" + n).property("visible")]

    for fast in (("health",), ("keymap", "look", "lights"), ("recovery", "keymap")):
        for name in fast:
            backend.nav.go(name)
            pump(app, .02)
        wait(app, lambda: abs(at("navMark") - at("nav_" + name)) < .5 and visible() == [name])
        assert abs(at("navMark") - at("nav_" + name)) < .5 and visible() == [name]
        page = item(win, "page_" + name)
        wait(app, lambda: page.y() == 0 and page.opacity() == 1)
        assert page.y() == 0 and page.opacity() == 1
    backend.set("animations", False)
    backend.nav.go("speed")
    pump(app, .05)
    assert visible() == ["speed"] and item(win, "page_speed").y() == 0 and not warnings
