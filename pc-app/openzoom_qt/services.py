"""Background work of the app, for the GPU interface: what the classic window does with timers (clock sync, automatic connect, system
monitor, weather refresh, program profiles). Device calls run on the keyboard bridge's single worker thread."""
import time
import threading

from PySide6.QtCore import QObject, Property, QTimer, Signal, Slot

from openzoom_app import appprofiles as AP, screentime, settings, sysinfo, weather as W
from openzoom_app import via as V


class Services(QObject):
    monitorChanged = Signal()
    profilesChanged = Signal()
    statusChanged = Signal()
    weatherAutoChanged = Signal()

    def __init__(self, backend, kbd, parent=None, foreground=None, monitor=None, start=True):
        super().__init__(parent)
        self.backend, self.kbd = backend, kbd
        self._last_wall, self._next_time_sync = time.time(), 0.0
        self._mon_busy = False
        self._mon_text = "Off." if not settings.get("sysinfo_enabled") else "Waiting for the first reading..."
        self.monitor = monitor or sysinfo.Monitor()
        self.engine = AP.Engine(lambda: (kbd.via, kbd.keymap) if kbd.via is not None and kbd.keymap else (None, None),
                                **({"foreground": foreground} if foreground else {}), host=self._host())
        self.cfg = self.engine.cfg
        self._status = ""
        self._busy_tick = False
        self._weather_auto = False
        self._weather_timer = QTimer(self)
        self._weather_timer.timeout.connect(self._weather_tick)
        self._timers = []
        for ms, fn in ((10000, self._clock_tick), (3000, self._probe_tick), (500, self._profile_tick)):
            t = QTimer(self)
            t.timeout.connect(fn)
            self._timers.append(t)
            if start:
                t.start(ms)
        self._mon_timer = QTimer(self)
        self._mon_timer.setSingleShot(True)
        self._mon_timer.timeout.connect(self._mon_tick)
        if start:
            self._mon_timer.start(1500)
        kbd.connectionChanged.connect(self._connection)
        backend.timeResult.connect(self._time_done)

    @staticmethod
    def _host():
        try:
            from openzoom_app.hostremap import HostRemap
            return HostRemap()
        except Exception:
            return None

    # ---- connection events
    def _connection(self):
        self.engine.reset()
        if self.kbd.connected and settings.get("time_autosync"):
            QTimer.singleShot(1500, lambda: self.backend.syncTime())        # let the screen finish its own start-up

    def _probe_tick(self):
        """Connect by itself when the keyboard is plugged in (setting "Connect automatically")."""
        k = self.kbd
        if not settings.get("auto_connect") or k.connected or k.busy:
            return

        def probe():
            from openzoom_app import hid
            return bool(hid.find_raw_path())
        k._run(probe, lambda found: k.connect() if (found and not k.connected and not k.busy) else None, "Looking for the keyboard")

    # ---- clock
    def _clock_tick(self):
        now = time.time()
        woke = now - self._last_wall > 60                       # a jump in wall-clock time: the PC slept
        self._last_wall = now
        if settings.get("time_autosync") and self._next_time_sync and (woke or now >= self._next_time_sync):
            self.backend.syncTime()

    def _time_done(self, ok, text):
        self._next_time_sync = time.time() + settings.get("time_interval_min") * 60

    # ---- weather auto refresh
    @Property(bool, notify=weatherAutoChanged)
    def weatherAuto(self):
        return self._weather_auto

    @Slot(bool)
    def setWeatherAuto(self, on):
        self._weather_auto = bool(on)
        self._weather_timer.stop()
        if on:
            self._weather_tick()
            self._weather_timer.start(settings.get("weather_interval_min") * 60 * 1000)
        self.weatherAutoChanged.emit()

    def _weather_tick(self):
        city = self.backend.savedCity()
        if not city.strip():
            return
        def after(ok, text, icon):
            self.backend.weatherResult.disconnect(after)
            if ok:
                self.backend.sendWeather(0)
        self.backend.weatherResult.connect(after)
        self.backend.lookupWeather(city)

    # ---- system monitor
    @Property(str, notify=monitorChanged)
    def monitorText(self):
        return self._mon_text

    def _mon_tick(self):
        try:
            if settings.get("sysinfo_enabled") and not self._mon_busy:
                self._mon_busy = True
                threading.Thread(target=self._mon_work, daemon=True, name="oz-qt-monitor").start()
            elif not settings.get("sysinfo_enabled") and self._mon_text != "Off.":
                self._mon_text = "Off."
                self.monitorChanged.emit()
        finally:
            self._mon_timer.start(max(1, settings.get("sysinfo_interval_s")) * 1000)

    def _mon_work(self):
        try:
            s = self.monitor.sample()
            err = None
            try:
                W.send_report(sysinfo.report_from_sample(s))
            except Exception as e:
                err = e
            lines = sysinfo.describe(s)
            lines.append(("Not sent: %s" % err) if err is not None else "Sent to the keyboard.")
            self._mon_text = "\n".join(lines)
        except Exception as e:
            self._mon_text = "Reading failed: %r" % (e,)
        self._mon_busy = False
        self.monitorChanged.emit()

    # ---- program profiles
    @Property(str, notify=statusChanged)
    def profileStatus(self):
        return self._status

    def _profile_tick(self):
        if self._busy_tick:
            return
        self._busy_tick = True
        k = self.kbd
        k._run(self.engine.tick, lambda r: self._profile_done(), "Program profiles")
        QTimer.singleShot(2000, lambda: setattr(self, "_busy_tick", False))    # never stuck if a call fails

    def _profile_done(self):
        self._busy_tick = False
        e = self.engine
        via = self.kbd.via
        if not self.cfg["enabled"]:
            txt = "Off."
        elif via is None and not self.cfg.get("wireless", True):
            txt = "Waiting for the keyboard (USB)."
        else:
            p = AP.find_profile(self.cfg, e.current)
            txt = "In front: %s. %s" % (e.current or "unknown", ("Profile: %s." % p["name"]) if p else "No profile, normal keys.")
            if via is None:
                txt = "No USB connection: the app types the replacements on this PC. " + txt
                if e.host_errors:
                    txt += " Problem: " + "; ".join(e.host_errors)
            elif e.errors:
                txt += " Problem: " + "; ".join(e.errors)
        if txt != self._status:
            self._status = txt
            self.statusChanged.emit()

    @Slot(result="QVariant")
    def profiles(self):
        return {"enabled": self.cfg["enabled"], "wireless": self.cfg.get("wireless", True),
                "programs": [{"exe": p["exe"], "rules": [dict(r) for r in p["rules"]], "light": AP.clean_light(p.get("light", {}))} for p in self.cfg["profiles"]]}

    def _save(self):
        AP.save(self.cfg)
        self.engine.cfg = self.cfg
        self.engine.applied = None
        self.profilesChanged.emit()

    @Slot(bool, bool)
    def setProfileSwitches(self, enabled, wireless):
        self.cfg["enabled"], self.cfg["wireless"] = bool(enabled), bool(wireless)
        self._save()
        via = self.kbd.via
        if not enabled and via is not None:
            self.kbd._run(lambda: via.appmap_set([]), None, "Clearing the replacements")

    @Slot(str)
    def addProgram(self, exe):
        exe = exe.strip().lower()
        if exe and not AP.find_profile(self.cfg, exe):
            self.cfg["profiles"].append({"name": exe, "exe": exe, "rules": []})
        self._save()

    @Slot(int)
    def removeProgram(self, i):
        if 0 <= i < len(self.cfg["profiles"]):
            del self.cfg["profiles"][i]
            self._save()

    @Slot(int, str, str, result=str)
    def addRule(self, i, src, dst):
        """"" on success, else the reason."""
        if not 0 <= i < len(self.cfg["profiles"]):
            return "Add or select a program first."
        rule = {"src": src.strip(), "dst": dst.strip()}
        base = self.kbd.keymap
        try:
            if base:
                AP.rule_entries(rule, base[0])
            else:
                from openzoom_app import extras as X
                X.parse_basic(rule["src"]), X.parse_code(rule["dst"])
        except Exception as e:
            return str(e)
        self.cfg["profiles"][i]["rules"].append(rule)
        self._save()
        return ""

    @Slot(int, int)
    def removeRule(self, i, j):
        if 0 <= i < len(self.cfg["profiles"]) and 0 <= j < len(self.cfg["profiles"][i]["rules"]):
            del self.cfg["profiles"][i]["rules"][j]
            self._save()

    @Slot(int, "QVariant")
    def setProgramLight(self, i, d):
        if 0 <= i < len(self.cfg["profiles"]):
            self.cfg["profiles"][i]["light"] = AP.clean_light({"on": bool(d["on"]), "effect": int(d["effect"]), "hue": int(d["hue"]),
                                                               "sat": int(d["sat"]), "brightness": int(d["brightness"])})
            self._save()

    @Slot()
    def detectProgram(self):
        def later():
            exe = AP.foreground_exe()
            self.detected = exe or ""
            self.detectedChanged.emit(self.detected)
        QTimer.singleShot(3000, later)

    detectedChanged = Signal(str)

    @Slot()
    def stop(self):
        """The app quits: give the keyboard its normal keys and lighting back."""
        try:
            if self.engine.host:
                self.engine.host.set_rules({})
        except Exception:
            pass
        via = self.kbd.via
        if via is not None:
            try:
                if self.engine.applied is not None:
                    via.appmap_set([])
                self.engine.sync_light(via, None)
            except Exception:
                pass
