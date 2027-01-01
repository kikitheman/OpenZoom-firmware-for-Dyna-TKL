"""The bridge between the QML interface and the app's existing, toolkit-independent modules (settings, hid, via).
Slow work (USB) runs on plain threads; results come back as signals, which Qt delivers on the interface thread."""
import threading

from PySide6.QtCore import QObject, Property, Signal, Slot

from openzoom_app import settings, theme

# quiet accents, each with a lighter one for the dark look; the first is the app's own
QUIET = (("Slate", "#43636d"), ("Moss", "#5d6b4e"), ("Clay", "#7a5c50"), ("Indigo", "#5c5f7a"))
DARK_ACCENTS = {"#43636d": "#93b4bc", "#5d6b4e": "#a9b894", "#7a5c50": "#cfab9c", "#5c5f7a": "#a9add0"}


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
    sensorsChanged = Signal()
    lightChanged = Signal()
    noticed = Signal(str, bool)
    sendResult = Signal(bool, str)
    timeResult = Signal(bool, str)
    restartNeeded = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._busy, self._connected, self._info, self._progress = False, False, "Not connected", 0.0
        self._sens_busy, self._sens_msg = False, ""
        try:
            from PySide6.QtGui import QGuiApplication
            QGuiApplication.styleHints().colorSchemeChanged.connect(lambda *_: (self.lightChanged.emit(), self.accentChanged.emit()))
        except Exception:
            pass

    # ---- look
    @Property(str, notify=accentChanged)
    def accent(self):
        c = settings.get("accent")
        dark = DARK_ACCENTS.get(c or QUIET[0][1])
        return dark if dark and not self.light else c or QUIET[0][1]

    @Slot(str)
    def setAccent(self, value):
        settings.update(accent=settings.sanitize("accent", value))
        self.accentChanged.emit()

    @Property(bool, notify=lightChanged)
    def light(self):
        mode = settings.get("theme")
        if mode == "system":
            from PySide6.QtGui import QGuiApplication
            from PySide6.QtCore import Qt
            h = QGuiApplication.styleHints()
            return h.colorScheme() == Qt.ColorScheme.Light
        return mode == "light"

    @Property(bool, notify=lightChanged)
    def glass(self):
        return settings.get("style") == "glass"

    # full hardware sensors (LibreHardwareMonitor helper; one Windows administrator prompt)
    @Property(str, notify=sensorsChanged)
    def sensorText(self):
        import sys
        from openzoom_app import hwsensors
        if self._sens_busy:
            return "Waiting for the Windows administrator prompt..."
        extra = (self._sens_msg + "\n\n") if self._sens_msg else ""
        if sys.platform != "win32":
            return extra + "CPU temperature and fans come from the kernel sensors (psutil)."
        if hwsensors.is_outdated():
            return extra + "The sensor helper on this PC is an older version and is not used. Click Update (one Windows prompt) to replace it."
        if hwsensors.is_installed():
            return extra + "Full sensors are set up: CPU temperature and fan speeds come from LibreHardwareMonitor (a small helper that runs with administrator rights while the app asks for data)."
        return extra + "Without setup the screen gets GPU temperature, GPU fan and network speed only. Set up full sensors for CPU temperature and fan speeds: needs administrator rights once (one Windows prompt)."

    @Property(str, notify=sensorsChanged)
    def sensorButton(self):
        from openzoom_app import hwsensors
        return "Update" if hwsensors.is_outdated() else "Set up again" if hwsensors.is_installed() else "Set up full sensors"

    @Property(bool, notify=sensorsChanged)
    def sensorCanSetup(self):
        import sys
        return sys.platform == "win32" and not self._sens_busy

    @Property(bool, notify=sensorsChanged)
    def sensorCanRemove(self):
        from openzoom_app import hwsensors
        return not self._sens_busy and (hwsensors.is_installed() or hwsensors.is_outdated())

    def _sens_run(self, fn):
        if self._sens_busy:
            return
        self._sens_busy, self._sens_msg = True, ""
        self.sensorsChanged.emit()

        def work():
            try:
                ok, msg = fn()
            except Exception as e:
                ok, msg = False, "Unexpected error: %s" % e
            self._sens_busy, self._sens_msg = False, "" if ok else msg
            self.sensorsChanged.emit()
        threading.Thread(target=work, daemon=True, name="oz-qt-sensors").start()

    @Slot()
    def sensorsSetup(self):
        from openzoom_app import hwsensors
        self._sens_run(hwsensors.install)

    @Slot()
    def sensorsRemove(self):
        from openzoom_app import hwsensors
        self._sens_run(hwsensors.uninstall)

    @Property(bool, notify=animationsChanged)
    def animations(self):
        return bool(settings.get("animations"))

    @Property(float, notify=fontChanged)
    def fontScale(self):
        return max(9, min(24, int(settings.get("font_size") or 13))) / 13.0

    @Slot(bool)
    def setAnimations(self, on):
        settings.update(animations=bool(on))
        self.animationsChanged.emit()

    @Property(str, notify=fontChanged)
    def uiFont(self):
        return settings.get("ui_font") or "Segoe UI"

    @Property("QVariantList", notify=lightChanged)
    def accents(self):
        """[name, stored value, colour shown]; the first is the app's own ("")."""
        quiet = [[n, c if i else "", c if self.light else DARK_ACCENTS[c]] for i, (n, c) in enumerate(QUIET)]
        return quiet + [[n, c, c] for n, c in theme.ACCENTS]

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
        self._weather_want = city
        def work():
            from openzoom_app import weather as W
            try:
                d = W.lookup(city)
                if city != self._weather_want:       # another city was typed meanwhile: its answer counts, in whatever order they arrive
                    return
                self._weather = d
                self._weather_at = __import__("time").monotonic()
                self._weather_city = city
                u = settings.get("weather_units")
                self.weatherResult.emit(True, self._summary(d), int(d["icon"]))
            except W.WeatherError as e:
                if city == self._weather_want:
                    self.weatherResult.emit(False, str(e), 0)
            except Exception as e:
                if city == self._weather_want:
                    self.weatherResult.emit(False, "Unexpected error: %r" % (e,), 0)
        threading.Thread(target=work, daemon=True, name="oz-qt-weather").start()

    @staticmethod
    def _summary(d):
        from openzoom_app import weather as W
        u = settings.get("weather_units")
        return "%s, %s: %s (min %s / max %s), %s\nScreen icon %d (%s)\nThe keyboard screen always gets Celsius. Only the city name goes to the lookup service." % (
            d["name"], d["country"], settings.fmt_temp(d["temp"], u), settings.fmt_temp(d["tmin"], u),
            settings.fmt_temp(d["tmax"], u), d["text"], d["icon"], W.ICON_NAMES[d["icon"]])

    @Slot(int)
    def sendWeather(self, icon):
        d = getattr(self, "_weather", None)
        def work():
            import time
            from openzoom_app import weather as W
            if not d:
                self.sendResult.emit(False, "Look up a city first.")
                return
            nonlocal_d = d
            try:
                city = (settings.load().get("weather_city") or "").strip()
                if time.monotonic() - getattr(self, "_weather_at", 0) > 300 or city != getattr(self, "_weather_city", city):
                    nonlocal_d = W.lookup(city)                    # the shown values are old: look again, then send
                    self._weather, self._weather_at, self._weather_city = nonlocal_d, time.monotonic(), city
                from openzoom_app import ble_feed
                if ble_feed.fallback():
                    ble_feed.radio.send_weather(city)
                    self.sendResult.emit(True, "Weather sent to the screen over Bluetooth.")
                    return
                W.send_report(W.weather_report(icon or nonlocal_d["icon"], nonlocal_d["temp"], nonlocal_d["tmax"], nonlocal_d["tmin"]))
                self.sendResult.emit(True, "Weather sent to the keyboard.")
            except Exception as e:
                self.sendResult.emit(False, "Not sent: %s" % e)
        threading.Thread(target=work, daemon=True, name="oz-qt-send").start()

    @Slot()
    def syncTime(self):
        import datetime
        if getattr(self, "_time_busy", False):
            return
        self._time_busy = True
        def work():
            from openzoom_app import ble_feed, screentime, weather as W
            now = datetime.datetime.now()
            try:
                if ble_feed.fallback():        # no cable, paired with our screen firmware
                    ble_feed.radio.sync_time(now)
                    self.timeResult.emit(True, "Last sync: %s, over Bluetooth" % now.strftime("%Y-%m-%d %H:%M:%S"))
                    return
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
            finally:
                self._time_busy = False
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
            ok = False
            try:
                from openzoom_app import tray
                ok = bool(tray.set_startup(bool(val)) is not False)
            except Exception:
                ok = False
            if not ok:
                settings.update(start_with_windows=not bool(val))
                self.noticed.emit("Windows did not allow changing the startup entry.", False)
                self.settingChanged.emit(key)
                return
        if key == "weather_units" and getattr(self, "_weather", None):
            self.weatherResult.emit(True, self._summary(self._weather), int(self._weather["icon"]))
        if key == "ui_scale":
            self.restartNeeded.emit()
        if key in ("theme", "style"):
            self.lightChanged.emit()
            self.accentChanged.emit()
        self.settingChanged.emit(key)
        if key == "accent":
            self.accentChanged.emit()
        elif key == "animations":
            self.animationsChanged.emit()
        elif key in ("ui_font", "font_size"):
            self.fontChanged.emit()

    @Slot(bool)
    def openLog(self, folder):
        """The log file in the PC's own text program, or its folder."""
        import os
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        from openzoom_app import applog
        QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(applog.path()) if folder else applog.path()))

    @Slot()
    def resetSettings(self):
        settings.reset_prefs()
        for k in settings.DEFAULTS:
            self.settingChanged.emit(k)
        self.accentChanged.emit()
        self.animationsChanged.emit()
        self.fontChanged.emit()
        self.lightChanged.emit()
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
