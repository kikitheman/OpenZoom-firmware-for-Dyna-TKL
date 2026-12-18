"""Starts the GPU-drawn interface: python -m openzoom_qt. Set OZ_QT_SHOT=<file.png> to save a picture of the window and quit
(used by the tests and for reviewing the look without a screen)."""
import os
import sys
import time

T0 = time.perf_counter()


def main(argv=None):
    argv = list(sys.argv if argv is None else argv)
    from PySide6.QtCore import QUrl, QTimer
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import QQmlApplicationEngine
    from PySide6.QtQuickControls2 import QQuickStyle
    QQuickStyle.setStyle("Basic")
    from openzoom_app import settings as _st
    sc = int(_st.get("ui_scale") or 100)
    if sc != 100 and "QT_SCALE_FACTOR" not in os.environ:
        os.environ["QT_SCALE_FACTOR"] = str(sc / 100)           # the "UI scale" setting
    app = QGuiApplication(argv)
    try:                                            # the window, title bar and taskbar icon
        from PySide6.QtGui import QIcon
        from openzoom_app import tray as _t
        app.setWindowIcon(QIcon(_t.asset("openzoom.png")))
        if os.name == "nt":                         # own taskbar identity, so Windows shows our icon and not Python's
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("OpenZoom.TKLToolbox")
    except Exception:
        pass
    if not os.environ.get("OZ_QT_SHOT"):
        from openzoom_app import tray as _tray
        if not _tray.acquire_single_instance():      # another copy runs: it was asked to show its window
            return 0
    from .backend import Backend
    here = os.path.dirname(os.path.abspath(__file__))
    engine = QQmlApplicationEngine()
    engine.warnings.connect(lambda ws: [print("QML:", w.toString(), flush=True) for w in ws])
    engine.addImportPath(os.path.join(here, "qml"))
    backend = Backend()
    engine.rootContext().setContextProperty("backend", backend)
    from .themebridge import ThemeBridge, PreviewProvider
    themeb = ThemeBridge()
    engine.rootContext().setContextProperty("themeModel", themeb)
    engine.addImageProvider("themepreview", PreviewProvider(themeb))
    from .fontnames import FontNameProvider
    engine.addImageProvider("fontname", FontNameProvider(themeb))
    from .kbdbridge import KeyboardBridge
    kbdb = KeyboardBridge()
    backend.attach_keyboard(kbdb)
    themeb.kbd = kbdb
    kbdb.themeFrames = themeb.lightFrames
    engine.rootContext().setContextProperty("kbd", kbdb)
    from .updatebridge import register as register_updater
    updater = register_updater(engine, backend, kbdb)
    app.aboutToQuit.connect(updater.shutdown)
    from .services import Services
    services = Services(backend, kbdb)
    services.updater = updater
    engine.rootContext().setContextProperty("services", services)
    from .shell import Shell
    shell = Shell(app, services, argv)
    shell.updater = updater
    engine.rootContext().setContextProperty("shell", shell)
    from .gifbridge import GifBridge, GifProvider
    gifb = GifBridge()
    engine.rootContext().setContextProperty("gifModel", gifb)
    engine.addImageProvider("gifframe", GifProvider(gifb))
    engine.load(QUrl.fromLocalFile(os.path.join(here, "qml", "Main.qml")))
    if not engine.rootObjects():
        return 1
    win = engine.rootObjects()[0]
    shell.attach(win)
    app.setQuitOnLastWindowClosed(shell.tray is None)
    first = {}

    def frame():
        if "t" not in first:
            first["t"] = time.perf_counter() - T0
            api = win.rendererInterface().graphicsApi()
            print("first frame after %.0f ms; graphics API: %s" % (first["t"] * 1000, api.name if hasattr(api, "name") else api), flush=True)
    win.frameSwapped.connect(frame)
    shot = os.environ.get("OZ_QT_SHOT")
    if shot:
        pages = [int(x) for x in os.environ.get("OZ_QT_PAGES", "1").split(",")]

        def take(i=[0]):
            if os.environ.get("OZ_QT_SIZE") and not i[0]:
                w, h = [int(x) for x in os.environ["OZ_QT_SIZE"].split("x")]      # a window size for the picture, e.g. 1700x900
                win.resize(w, h)
            if os.environ.get("OZ_QT_TAB"):
                kbdb.wantTab = os.environ["OZ_QT_TAB"]          # open a Keyboard tab by name for the picture
            win.setProperty("page", pages[i[0]])
            QTimer.singleShot(int(os.environ.get("OZ_QT_WAIT", "900")), lambda: save(i))

        def scroll_visible_page():
            y = int(os.environ.get("OZ_QT_SCROLL", "0"))             # scroll the visible page by y pixels before the picture
            if not y:
                return
            stack = [win.contentItem()]
            while stack:
                it = stack.pop()
                if it.isVisible() and it.property("contentHeight") is not None and it.property("contentY") is not None and it.height() > 300:
                    it.setProperty("contentY", y)
                    return
                stack.extend(it.childItems())

        def save(i):
            scroll_visible_page()
            QTimer.singleShot(300, lambda: save2(i))

        def save2(i):
            win.grabWindow().save(shot.replace(".png", "_%d.png" % pages[i[0]]))
            i[0] += 1
            if i[0] < len(pages):
                take(i)
            else:
                shell.quitting = True
                app.quit()
        QTimer.singleShot(1200, take)
    app.aboutToQuit.connect(services.stop)
    app.aboutToQuit.connect(themeb.shutdown)
    app.aboutToQuit.connect(kbdb.shutdown)
    code = app.exec()
    from openzoom_app import tray as _tray2
    _tray2.release_single_instance()
    del win
    engine.deleteLater()
    app.processEvents()
    return code


if __name__ == "__main__":
    sys.exit(main())
