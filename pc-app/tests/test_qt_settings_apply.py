"""Apply and save on the Keyboard settings panel: the values come from QML as a JavaScript object."""
import pytest

pytest.importorskip("PySide6")
from PySide6.QtCore import QUrl                                  # noqa: E402
from PySide6.QtGui import QGuiApplication                        # noqa: E402
from PySide6.QtQml import QQmlComponent, QQmlEngine              # noqa: E402

from openzoom_app import via as V                                # noqa: E402
from openzoom_qt.kbdbridge import KeyboardBridge                 # noqa: E402


def test_values_from_qml_are_accepted():
    app = QGuiApplication.instance() or QGuiApplication([])
    ran, said = [], []
    b = KeyboardBridge()
    b.via = object() if not isinstance(getattr(KeyboardBridge, "via", None), property) else None
    if b.via is None:
        pytest.skip("via is read-only")
    b.message.connect(lambda t, ok: said.append(t))
    b._run = lambda work, done, what, **k: ran.append(what)
    b.tool = {"usb_rate": V.USB_RATES[0][0], "debounce_ms": 5, "debounce_mode": V.DEBOUNCE_MODES[0][0],
              "deep_sleep_min": 10, "lights_s": 60, "screen_min": 0, "dim_s": 20}
    e = QQmlEngine()
    e.rootContext().setContextProperty("kbd", b)
    c = QQmlComponent(e)
    js = 'kbd.toolApply({rate: "%s", mode: "%s", ms: 5, deep: 11, lights: 600, screen: 10, dim: 20})' % (V.USB_RATES[0][1], V.DEBOUNCE_MODES[0][1])
    c.setData(("import QtQml\nQtObject { Component.onCompleted: %s }" % js).encode(), QUrl())
    o = c.create()
    assert ran and "Choose valid values first." not in said and app is not None and o is not None
