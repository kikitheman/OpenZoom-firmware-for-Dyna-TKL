"""The bridge between the QML interface and the app's existing, toolkit-independent modules (settings, hid, via).
Slow work (USB) runs on plain threads; results come back as signals, which Qt delivers on the interface thread."""
import threading

from PySide6.QtCore import QObject, Property, Signal, Slot

from openzoom_app import settings, theme


class Backend(QObject):
    accentChanged = Signal()
    animationsChanged = Signal()
    fontChanged = Signal()
    busyChanged = Signal()
    connectionChanged = Signal()
    progressChanged = Signal()
    connectFinished = Signal(bool, str)
    settingChanged = Signal(str)
    weatherResult = Signal(bool, str, int)       # ok, text, automatic icon number
    sendResult = Signal(bool, str)
    timeResult = Signal(bool, str)
    restartNeeded = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._busy, self._connected, self._info, self._progress = False, False, "Not connected", 0.0

    # ---- look
    @Property(str, notify=accentChanged)
    def accent(self):
        return theme.valid_accent(settings.get("accent"))

    @Slot(str)
    def setAccent(self, value):
        settings.update(accent=theme.valid_accent(value))
        self.accentChanged.emit()

    @Property(bool, notify=animationsChanged)
    def animations(self):
        return bool(settings.get("animations"))

    @Slot(bool)
    def setAnimations(self, on):
        settings.update(animations=bool(on))
        self.animationsChanged.emit()

    @Property(str, notify=fontChanged)
    def uiFont(self):
        return settings.get("ui_font") or "Segoe UI"

    @Property("QVariantList", constant=True)
    def accents(self):
        return [[n, c] for n, c in theme.ACCENTS]

    # ---- keyboard
    @Property(bool, notify=busyChanged)
    def busy(self):
        return self._busy

    @Property(bool, notify=connectionChanged)
    def connected(self):
        return self._connected

    @Property(str, notify=connectionChanged)
    def info(self):
        return self._info

    @Property(float, notify=progressChanged)
    def progress(self):
        return self._progress

    def attach_keyboard(self, kbd):
        self.kbd = kbd
        def sync():
            self._connected, self._info = kbd.connected, kbd.info
            self.connectionChanged.emit()
            self.connectFinished.emit(kbd.connected, kbd.info)
        kbd.connectionChanged.connect(sync)
        def busy():
            self._busy = kbd.busy
            self.busyChanged.emit()
        kbd.busyChanged.connect(busy)

    @Slot()
    def connect(self):
        """Look for the keyboard and read its version and layer count (reads only), on a worker thread."""
        kbd = getattr(self, "kbd", None)
        if kbd is not None:
            kbd.connect()
            return
        if self._busy:
            return
        self._busy = True
        self.busyChanged.emit()
        threading.Thread(target=self._connect_work, daemon=True, name="qt-connect").start()

    def _set_progress(self, f):
        self._progress = f
        self.progressChanged.emit()

    def _connect_work(self):
        from openzoom_app import hid, hid_guard, via as V
        ok, text = False, ""
        tr = None
        try:
            self._set_progress(0.1)
            path = hid.find_raw_path()
            if not path:
                text = "Keyboard not found. Plug it in with the USB cable."
            else:
                tr = hid_guard.open_transport(path)
                self._set_progress(0.4)
                v = V.Via(tr)
                fw = v.firmware_version()
                self._set_progress(0.7)
                layers = v.layer_count()
                self._set_progress(1.0)
                ok, text = True, "Firmware %s, %d layers" % (fw, layers)
        except Exception as e:          # shown to the user
            text = str(e) or e.__class__.__name__
        finally:
            if tr is not None:
                hid_guard.close_transport(tr)
        self._connected, self._info = ok, text
        self._busy = False
        self.connectionChanged.emit()
        self.busyChanged.emit()
        self.connectFinished.emit(ok, text)

    # ---- screen: weather and clock (the classic app's code, run on a worker thread)
    @Property("QStringList", constant=True)
    def iconNames(self):
        from openzoom_app import weather as W
        return ["Auto"] + ["%d - %s" % (i, n) for i, n in W.ICON_NAMES.items()]

    @Slot(result=str)
    def savedCity(self):
        return settings.load().get("weather_city", "")

    @Slot(str)
    def lookupWeather(self, city):
        city = city.strip()
        settings.update(weather_city=city)
        self._weather = None
        def work():
            from openzoom_app import weather as W
            try:
                d = W.lookup(city)
                self._weather = d
                u = settings.get("weather_units")
                text = "%s, %s: %s (min %s / max %s), %s\nScreen icon %d (%s)" % (
                    d["name"], d["country"], settings.fmt_temp(d["temp"], u), settings.fmt_temp(d["tmin"], u),
                    settings.fmt_temp(d["tmax"], u), d["text"], d["icon"], W.ICON_NAMES[d["icon"]])
                self.weatherResult.emit(True, text, int(d["icon"]))
            except W.WeatherError as e:
                self.weatherResult.emit(False, str(e), 0)
            except Exception as e:
                self.weatherResult.emit(False, "Unexpected error: %r" % (e,), 0)
        threading.Thread(target=work, daemon=True, name="oz-qt-weather").start()

    @Slot(int)
    def sendWeather(self, icon):
        d = getattr(self, "_weather", None)
        def work():
            from openzoom_app import weather as W
            if not d:
                self.sendResult.emit(False, "Look up a city first.")
                return
            try:
                W.send_report(W.weather_report(icon or d["icon"], d["temp"], d["tmax"], d["tmin"]))
                self.sendResult.emit(True, "Weather sent to the keyboard.")
            except Exception as e:
                self.sendResult.emit(False, "Not sent: %s" % e)
        threading.Thread(target=work, daemon=True, name="oz-qt-send").start()

    @Slot()
    def syncTime(self):
        import datetime
        def work():
            from openzoom_app import screentime, weather as W
            now = datetime.datetime.now()
            try:
                try:
                    W.send_report(screentime.time_report(now))
                    how = ""
                except Exception as usb_err:
                    if not settings.get("time_via_bluetooth"):
                        raise
                    from openzoom_app import ble
                    try:
                        ble.sync_time(now)
                    except ble.UploadError as e:
                        raise RuntimeError("no cable (%s); Bluetooth: %s" % (usb_err, e))
                    how = ", over Bluetooth"
                self.timeResult.emit(True, "Last sync: %s%s" % (now.strftime("%Y-%m-%d %H:%M:%S"), how))
            except Exception as e:
                self.timeResult.emit(False, "Sync failed (%s): %s" % (now.strftime("%H:%M:%S"), e))
        threading.Thread(target=work, daemon=True, name="oz-qt-time").start()

    # ---- generic app settings (the same file and validation as the tkinter app)
    @Slot(str, result="QVariant")
    def get(self, key):
        return settings.get(key)

    @Slot(str, "QVariant")
    def set(self, key, value):
        val = settings.sanitize(key, value)
        if settings.load().get(key) == val:
            return
        settings.update(**{key: val})
        if key == "start_with_windows":
            try:
                from openzoom_app import tray
                tray.set_startup(bool(val))
            except Exception:
                pass
        if key in ("ui_scale", "theme"):
            self.restartNeeded.emit()
        self.settingChanged.emit(key)
        if key == "accent":
            self.accentChanged.emit()
        elif key == "animations":
            self.animationsChanged.emit()
        elif key == "ui_font":
            self.fontChanged.emit()

    @Slot()
    def resetSettings(self):
        settings.reset_prefs()
        for k in settings.DEFAULTS:
            self.settingChanged.emit(k)
        self.accentChanged.emit()
        self.animationsChanged.emit()
        self.fontChanged.emit()
        self.restartNeeded.emit()

    @Property("QStringList", constant=True)
    def fontFamilies(self):
        from PySide6.QtGui import QFontDatabase
        return ["(system default)"] + list(QFontDatabase.families())

    @Property(str, constant=True)
    def version(self):
        import openzoom_app
        return openzoom_app.__version__

    @Property(bool, constant=True)
    def isWindows(self):
        import sys
        return sys.platform == "win32"
