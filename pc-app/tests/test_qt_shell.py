"""Quit confirmation of the GPU interface while the screen firmware is being written (openzoom_qt/shell.py, qml/ConfirmDialog.qml,
qml/bench/Bench.qml). Everything is faked: no keyboard, no screen, no network, and the settings folder is a temporary one."""
import os
import sys
import time

import pytest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")

from PySide6.QtCore import Qt, QUrl                                # noqa: E402
from PySide6.QtGui import QGuiApplication                          # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine                    # noqa: E402
from PySide6.QtQuickControls2 import QQuickStyle                   # noqa: E402
from PySide6.QtTest import QTest                                   # noqa: E402

from openzoom_app import settings                                  # noqa: E402
from conftest import end_window                                    # noqa: E402

QML = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "openzoom_qt", "qml")


@pytest.fixture(scope="module")
def app():
    QQuickStyle.setStyle("Basic")
    yield QGuiApplication.instance() or QGuiApplication(sys.argv)


class FakeApp:
    """Stands in for QGuiApplication in Shell, so quitting never ends the test process."""
    def __init__(self):
        self.quits = 0

    def quit(self):
        self.quits += 1


class _FakeMonitor:
    def sample(self):
        return {}


def pump(app, seconds=0.2, until=None):
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        app.processEvents()
        if until and until():
            return True
        time.sleep(0.005)
    return until() if until else True


@pytest.fixture
def env(app, tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setattr(settings, "update", lambda **kv: None)
    from openzoom_qt.backend import Backend
    from openzoom_qt.themebridge import ThemeBridge, PreviewProvider
    from openzoom_qt.gifbridge import GifBridge, GifProvider
    from openzoom_qt.kbdbridge import KeyboardBridge
    from openzoom_qt.updatebridge import register
    from openzoom_qt.services import Services
    from openzoom_qt.shell import Shell
    monkeypatch.setattr(ThemeBridge, "_autostart", lambda self: None)   # never the live feed: it would talk to a real keyboard
    engine = QQmlApplicationEngine()
    warnings = []
    engine.warnings.connect(lambda ws: warnings.extend(w.toString() for w in ws))
    backend = Backend()
    ctx = engine.rootContext()
    ctx.setContextProperty("backend", backend)
    themeb = ThemeBridge()
    ctx.setContextProperty("themeModel", themeb)
    engine.addImageProvider("themepreview", PreviewProvider(themeb))
    from openzoom_qt.fontnames import FontNameProvider
    engine.addImageProvider("fontname", FontNameProvider(themeb))
    gifb = GifBridge()
    ctx.setContextProperty("gifModel", gifb)
    engine.addImageProvider("gifframe", GifProvider(gifb))
    kbdb = KeyboardBridge()
    backend.attach_keyboard(kbdb)
    ctx.setContextProperty("kbd", kbdb)
    updater = register(engine, backend, kbdb)
    from openzoom_qt import uxbridge
    uxbridge.register(engine, backend, kbdb)
    services = Services(backend, kbdb, foreground=lambda: "code.exe", monitor=_FakeMonitor(), start=False)
    ctx.setContextProperty("services", services)
    fake = FakeApp()
    shell = Shell(fake, services)
    shell.updater = updater
    ctx.setContextProperty("shell", shell)
    engine.addImportPath(QML)
    from openzoom_qt.main import register_bench
    register_bench(app, engine, kbdb)
    from openzoom_qt.backdrop import BackdropProvider
    engine.addImageProvider("backdrop", BackdropProvider())
    engine.load(QUrl.fromLocalFile(os.path.join(QML, "bench", "Bench.qml")))
    assert engine.rootObjects(), warnings
    win = engine.rootObjects()[0]
    shell.win = win
    pump(app, 0.3)
    yield win, shell, updater, fake, warnings
    updater._sc["stage"] = "idle"
    for t in list(services._timers) + [services._mon_timer, services._weather_timer]:
        t.stop()                                       # nothing of this window keeps running into later tests
    themeb.shutdown()
    kbdb.shutdown()
    del win
    end_window(engine)



def QObject_type():
    from PySide6.QtCore import QObject
    return QObject


def find_dialog(win):
    return next(o for o in win.findChildren(QObject_type()) if o.property("title") == "Quit while writing?")


def answer(win, name):
    def walk(o):
        yield o
        for c in o.childItems():
            yield from walk(c)
    return next(o for o in walk(find_dialog(win).property("contentItem")) if o.objectName() == name)


def test_closing_the_window_while_idle_quits_straight_away(app, env):
    win, shell, updater, fake, warnings = env
    win.close()
    pump(app, 0.2)
    assert fake.quits == 1


def test_closing_while_writing_asks_and_keep_writing_is_the_default(app, env):
    win, shell, updater, fake, warnings = env
    updater._sc["stage"] = "writing"
    win.close()
    pump(app, 0.2)
    dlg = find_dialog(win)
    assert dlg.property("visible") is True
    assert dlg.property("text") == updater.closeWarning
    assert fake.quits == 0
    safe = answer(win, "askNo")
    assert safe.property("activeFocus") is True               # the safe answer has the focus
    QTest.keyClick(win, Qt.Key_Return)                        # Enter = keep writing
    assert pump(app, 2, lambda: dlg.property("visible") is False)       # it fades out in 130 ms (Ui.quickOut)
    assert fake.quits == 0


def test_escape_keeps_writing(app, env):
    win, shell, updater, fake, warnings = env
    updater._sc["stage"] = "writing"
    shell.quit_app()
    pump(app, 0.1)
    dlg = find_dialog(win)
    assert dlg.property("visible") is True
    QTest.keyClick(win, Qt.Key_Escape)
    assert pump(app, 2, lambda: dlg.property("visible") is False)       # it fades out in 130 ms (Ui.quickOut)
    assert fake.quits == 0


def test_stop_and_close_shuts_the_updater_down_and_quits(app, env):
    win, shell, updater, fake, warnings = env
    updater._sc["stage"] = "writing"
    win.close()
    pump(app, 0.1)
    QTest.keyClick(win, Qt.Key_Tab)                           # move focus to "Stop and close"
    pump(app, 0.05)
    assert answer(win, "askYes").property("activeFocus") is True
    QTest.keyClick(win, Qt.Key_Return)
    pump(app, 0.2)
    assert updater._sc_cancel.is_set()                        # updater.shutdown() ran: the write was told to stop
    assert fake.quits == 1


def test_tray_quit_while_writing_shows_a_hidden_window_and_asks(app, env, monkeypatch):
    win, shell, updater, fake, warnings = env
    updater._sc["stage"] = "writing"
    win.hide()
    asked = []
    shell.quitConfirmRequested.connect(lambda: asked.append(1))
    shell.quitRequested.emit()                                # what the tray's Quit item does
    pump(app, 0.3)
    assert asked == [1]
    assert win.isVisible()
    assert find_dialog(win).property("visible") is True
    assert fake.quits == 0


def test_tray_quit_when_idle_quits_without_asking(app, env):
    win, shell, updater, fake, warnings = env
    shell.quitRequested.emit()
    pump(app, 0.1)
    assert fake.quits == 1


def test_no_qml_warnings(app, env):
    win, shell, updater, fake, warnings = env
    updater._sc["stage"] = "writing"
    win.close()
    pump(app, 0.3)
    assert [w for w in warnings if "null" not in w] == []


def test_confirmed_quit_lets_the_window_close():
    """app.quit() closes the window; the close handler must not veto it as a close-to-tray."""
    from openzoom_qt.shell import Shell
    class App:
        def quit(self): self.quit_called = True
    class Sv:
        def stop(self): pass
    sh = Shell(App(), Sv())
    assert sh.quitting is False
    sh.confirmedQuit()
    assert sh.quitting is True and sh.app.quit_called


def test_tray_tip():
    from openzoom_app import batlog, tray
    from openzoom_qt.shell import tray_tip
    assert tray_tip(None) == tray_tip({"percent": 255, "flags": 0}) == tray.APP_TITLE
    assert tray_tip({"percent": 64, "flags": 0}).endswith("battery 64 %")
    assert tray_tip({"percent": 64, "flags": batlog.CHARGING}).endswith("battery 64 %, charging")
