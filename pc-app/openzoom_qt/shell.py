"""Window shell for the GPU interface: single instance, tray icon, close to tray, remembered window size, restart."""
import os
import subprocess
import sys

from PySide6.QtCore import QObject, Property, Signal, Slot

from openzoom_app import batlog, settings, tray


def restart_command():
    """argv that starts a fresh copy of this app (exe, python -m, or script)."""
    if getattr(sys, "frozen", False):
        return [sys.executable]
    main = sys.modules.get("__main__")
    spec = getattr(main, "__spec__", None)
    if spec and spec.name:
        return [sys.executable, "-m", spec.name.split(".")[0]]
    return [sys.executable] + sys.argv


def tray_tip(info):
    """The tray icon's text: with the battery level the keyboard itself shows, while the app reaches it."""
    if not info or not 0 <= info["percent"] <= 100:
        return tray.APP_TITLE
    return "%s - battery %d %%%s" % (tray.APP_TITLE, info["percent"], ", charging" if info["flags"] & batlog.CHARGING else "")


class Shell(QObject):
    showRequested = Signal()
    quitRequested = Signal()
    quitConfirmRequested = Signal()        # a screen write is running: QML asks "keep writing / stop and close"

    def __init__(self, app, services, argv=()):
        super().__init__()
        self.app, self.services, self.argv, self.win = app, services, argv, None
        self.tray = None
        self.updater = None                # set by main; its .writing says whether quitting needs confirming
        self.showRequested.connect(self.show_window)
        self.quitRequested.connect(self.quit_app)

    def attach(self, win):
        """Called once the window exists: tray icon, close to tray, remembered size."""
        self.win, argv = win, self.argv
        if os.name == "nt":
            t = tray.Tray("OpenZoomTKL Toolbox", self.showRequested.emit, self.quitRequested.emit)      # called on the tray thread
            if t.start():
                self.tray = t
                battery = self.services.battery
                battery.changed.connect(lambda: t.set_tip(tray_tip(battery.info)))
                if "--minimized" in argv:
                    win.hide()
        self._restore_geometry()

    def _restore_geometry(self):
        g = settings.load().get("qt_geometry")
        if settings.get("remember_window") and isinstance(g, list) and len(g) == 4:
            x, y, w, h = [int(v) for v in g]
            scr = self.win.screen().availableGeometry() if self.win.screen() else None
            if scr and w >= self.win.minimumWidth() and h >= self.win.minimumHeight() and scr.contains(x + 40, y + 20):
                self.win.setGeometry(x, y, min(w, scr.width()), min(h, scr.height()))

    def _save_geometry(self):
        if self.win is None:
            return
        if settings.get("remember_window") and self.win.visibility() == self.win.Visibility.Windowed:
            settings.update(qt_geometry=[self.win.x(), self.win.y(), self.win.width(), self.win.height()])

    @Slot(result=bool)
    def closeToTray(self):
        """The window's X button: hide to the tray when there is one (QML then refuses the close), otherwise quit."""
        return self.tray is not None and bool(settings.get("close_to_tray"))

    @Slot()
    def hideToTray(self):
        self._save_geometry()
        self.win.hide()

    @Slot()
    def show_window(self):
        self.win.show()
        self.win.requestActivate()
        self.win.raise_()

    def _writing(self):
        return self.updater is not None and bool(self.updater.writing)

    @Slot()
    def quit_app(self):
        """Quit (tray menu, restart). While a screen write runs this asks first (the window shows the question)."""
        if self._writing():
            if self.win is not None:
                self.show_window()
            self.quitConfirmRequested.emit()
            return
        self.confirmedQuit()

    @Slot()
    def stopWritingAndQuit(self):
        """"Stop and close": tell the running screen write to stop (it can only until the module is written), then quit."""
        if self.updater is not None:
            self.updater.shutdown()
        self.confirmedQuit()

    _quitting = False

    @Property(bool)
    def quitting(self):
        """True once the app is really quitting: the window's close handler then lets the close through."""
        return self._quitting

    @quitting.setter
    def quitting(self, v):
        self._quitting = bool(v)

    @Slot()
    def confirmedQuit(self):
        self._quitting = True
        self._save_geometry()
        self.services.stop()
        if self.tray is not None:
            self.tray.stop()
        self.app.quit()

    @Slot()
    def restart(self):
        if self._writing():
            self.quit_app()                # asks; a restart is not retried after the answer
            return
        tray.release_single_instance()
        self.quit_app()
        try:
            subprocess.Popen(restart_command(), env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1"), close_fds=True)
        except OSError:
            pass
