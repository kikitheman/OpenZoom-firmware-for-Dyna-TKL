"""Every switch knob must follow its state: right when on, left when off, however it got there."""
import pytest

pytest.importorskip("PySide6")


def test_toggle_knob_follows_state(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setenv("QT_QUICK_BACKEND", "software")
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import QQmlComponent, QQmlEngine
    app = QGuiApplication.instance() or QGuiApplication([])
    eng = QQmlEngine()
    eng.addImportPath("D:/OpenZoom-public/pc-app/openzoom_qt/qml")
    src = b'import QtQuick\nimport "file:///D:/OpenZoom-public/pc-app/openzoom_qt/qml"\nToggle { width: 50; height: 28; checked: true }'
    comp = QQmlComponent(eng)
    comp.setData(src, QUrl("file:///t.qml"))
    t = comp.create()
    assert t is not None, comp.errors()

    def settle():
        import time
        end = time.time() + 1.0
        while time.time() < end:
            app.processEvents()
            time.sleep(0.01)
    settle()
    assert t.property("a") == pytest.approx(50 - 3 - 22) and t.property("b") == pytest.approx(47)   # on at start: knob right
    t.setProperty("checked", False)
    settle()
    assert t.property("a") == pytest.approx(3) and t.property("b") == pytest.approx(25)            # off: knob left, round
    t.setProperty("checked", True)
    settle()
    assert t.property("a") == pytest.approx(25) and t.property("b") == pytest.approx(47)           # on again: knob right, round
