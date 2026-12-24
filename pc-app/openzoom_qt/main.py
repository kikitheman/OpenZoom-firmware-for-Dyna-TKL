"""Starts the GPU-drawn interface: python -m openzoom_qt. Set OZ_QT_SHOT=<file.png> to save a picture of the window and quit
(used by the tests and for reviewing the look without a screen)."""
import os
import sys
import time

T0 = time.perf_counter()


def register_bench(app, engine, kbd):
    """What the new window needs besides the rest: its typeface, the keyboard in the middle, the system's wish for no movement."""
    from PySide6.QtGui import QFontDatabase
    from .boardbridge import Board, KeyLightProvider
    fonts = os.path.join(os.path.dirname(os.path.abspath(__file__)), "qml", "bench", "fonts")
    for f in sorted(os.listdir(fonts)):
        if f.endswith(".ttf"):
            QFontDatabase.addApplicationFont(os.path.join(fonts, f))
    board = Board(kbd, engine, system_calm())
    engine.rootContext().setContextProperty("board", board)
    engine.addImageProvider("keylight", KeyLightProvider(board))
    from .titlebar import TitleBar
    engine.titlebar = TitleBar()                        # held here: the context keeps no reference
    engine.rootContext().setContextProperty("titlebar", engine.titlebar)
    return board


def system_calm():
    """True when Windows is set to show no animations."""
    if os.name != "nt":
        return False
    import ctypes
    on = ctypes.c_int(1)
    ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(on), 0)      # SPI_GETCLIENTAREAANIMATION
    return not on.value


def old_window(argv):
    """The window before the keyboard moved into the middle (qml/Main.qml and its pages). Deprecated: it gets no new functions and will be removed."""
    return "--old" in argv or bool(os.environ.get("OZ_OLD"))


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
    new = not old_window(argv)
    pretend = None
    if os.environ.get("OZ_PRETEND"):                    # development only: a stand-in keyboard (tests/pretend.py), own settings, no real device
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tests"))
        import pretend
        pretend.isolate()
    if not os.environ.get("OZ_QT_SHOT") and not pretend:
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
    from .backdrop import BackdropProvider
    engine.addImageProvider("backdrop", BackdropProvider())
    from .kbdbridge import KeyboardBridge
    kbdb = KeyboardBridge()
    backend.attach_keyboard(kbdb)
    themeb.kbd = kbdb
    kbdb.themeFrames = themeb.lightFrames
    engine.rootContext().setContextProperty("kbd", kbdb)
    from .uxbridge import register as register_ux
    nav = register_ux(engine, backend, kbdb)[0]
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
    if new:
        register_bench(app, engine, kbdb)
    if pretend:
        pretend.attach(engine, kbdb)
    app.aboutToQuit.connect(nav.keep)
    engine.load(QUrl.fromLocalFile(os.path.join(here, "qml", *(("bench", "Bench.qml") if new else ("Main.qml",)))))
    if not engine.rootObjects():
        return 1
    win = engine.rootObjects()[0]
    if not new:
        win.setTitle("OpenZoomTKL Toolbox (old window, no longer developed)")
        print("--old: this window is deprecated and will be removed. Start the app without --old for the present one.", flush=True)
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
        pages = os.environ.get("OZ_QT_PAGES", "keymap").split(",")        # names from uxbridge.AREAS, such as lights:keys

        def take(i=[0]):
            if os.environ.get("OZ_QT_SIZE") and not i[0]:
                w, h = [int(x) for x in os.environ["OZ_QT_SIZE"].split("x")]      # a window size for the picture, e.g. 1700x900
                win.resize(w, h)
            nav.go(pages[i[0]])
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
            win.grabWindow().save(shot.replace(".png", "_%s.png" % pages[i[0]].replace(":", "_")))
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
    engine.warnings.disconnect()                    # what the pages say while they are taken apart is no news
    engine.deleteLater()
    app.processEvents()
    return code


if __name__ == "__main__":
    sys.exit(main())
