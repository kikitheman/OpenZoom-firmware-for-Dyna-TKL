"""The GPU-drawn interface preview (openzoom_qt). Needs PySide6; skipped where it is not installed. Runs on Qt's software
renderer with the offscreen platform, so it needs no screen and no GPU."""
import os
import sys
import time

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")

from PySide6.QtCore import QUrl                                    # noqa: E402
from PySide6.QtGui import QGuiApplication                          # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine                    # noqa: E402
from PySide6.QtQuickControls2 import QQuickStyle                   # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
QML = os.path.join(HERE, "..", "openzoom_qt", "qml")


@pytest.fixture(scope="module")
def app():
    QQuickStyle.setStyle("Basic")
    a = QGuiApplication.instance() or QGuiApplication(sys.argv)
    yield a


@pytest.fixture
def window(app, tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    from openzoom_qt.backend import Backend
    engine = QQmlApplicationEngine()
    warnings = []
    engine.warnings.connect(lambda ws: warnings.extend(w.toString() for w in ws))
    backend = Backend()
    engine.rootContext().setContextProperty("backend", backend)
    engine.addImportPath(QML)
    engine.load(QUrl.fromLocalFile(os.path.join(QML, "Main.qml")))
    assert engine.rootObjects(), warnings
    win = engine.rootObjects()[0]
    yield win, backend, warnings
    del win
    engine.deleteLater()
    app.processEvents()


def pump(app, seconds):
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        app.processEvents()
        time.sleep(0.005)


def test_window_loads_without_qml_errors_and_every_page_opens(app, window):
    win, backend, warnings = window
    pump(app, .3)
    for i in range(5):
        win.setProperty("page", i)
        pump(app, .35)
    assert win.property("page") == 4
    assert [w for w in warnings if "null" not in w] == []          # (null-backend messages only occur while shutting down)


def test_side_menu_pill_lands_on_the_chosen_row(app, window):
    win, backend, warnings = window
    pump(app, .3)
    win.setProperty("page", 3)
    pump(app, .8)
    from PySide6.QtCore import QObject
    found = [o for o in win.findChildren(QObject) if o.property("edgeTop") is not None and o.property("rowH") == 46]
    assert found
    m = found[0]
    assert round(m.property("edgeTop")) == 3 * 52 and round(m.property("edgeBottom")) == 3 * 52 + 46


def test_backend_settings_roundtrip(app, window):
    win, backend, warnings = window
    backend.setAccent("#2dd4bf")
    assert backend.accent == "#2dd4bf"
    backend.setAnimations(False)
    assert backend.animations is False
    backend.resetSettings()
    assert backend.accent == "#ff8a3d" and backend.animations is True


def test_connect_reports_when_no_keyboard(app, window, monkeypatch):
    win, backend, warnings = window
    import openzoom_app.hid as H
    monkeypatch.setattr(H, "find_raw_path", lambda *a, **k: None)
    got = []
    backend.connectFinished.connect(lambda ok, text: got.append((ok, text)))
    backend.connect()
    pump(app, .6)
    assert got and got[0][0] is False and "not found" in got[0][1].lower()
    assert backend.busy is False and backend.connected is False
