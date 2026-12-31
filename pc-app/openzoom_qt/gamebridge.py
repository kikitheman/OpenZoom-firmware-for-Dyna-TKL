# SPDX-License-Identifier: GPL-3.0-or-later
"""The Games and Battery tabs of the Keyboard page: game mode by the program in front, smooth steering, and the battery log.
Both are children of Services (services.games, services.battery); device calls run on the keyboard bridge's worker thread."""

import time

from PySide6.QtCore import QObject, Property, QTimer, Signal, Slot

from openzoom_app import batlog as B, games as G, telemetry as T
from openzoom_app import via as V


class Games(QObject):
    changed = Signal()              # the list and the switches
    statusChanged = Signal()
    keyboardChanged = Signal()      # game mode options and steering settings read from the keyboard
    liveChanged = Signal()

    def __init__(self, kbd, parent=None, foreground=None):
        super().__init__(parent)
        self.kbd = kbd
        self.engine = G.Engine(lambda: kbd.via, **({"foreground": foreground} if foreground else {}))
        self.recent = []                                  # found by itself since the app started, newest first
        self.game, self.steer, self._written = None, None, None
        self.target = ""                                  # whose steering settings the page shows: "" = the keyboard's own, else a game
        self._status, self._live, self._reading = "", self.STILL, False
        self.speed, self._speed_text, self._limit = T.Speed(), "", (0.0, 0)
        self._speed_timer = QTimer(self)
        self._speed_timer.setInterval(100)
        self._speed_timer.timeout.connect(self._speed_tick)
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.timeout.connect(self._write_steer)
        self._live_timer = QTimer(self)
        self._live_timer.setInterval(60)
        self._live_timer.timeout.connect(self._read_live)

    STILL = {"wheel": 0, "gas": 0, "brake": 0, "buttons": []}

    # ---- called by Services
    def connection(self):
        self.engine.reset()
        self.setTesting(False)
        self._save_timer.stop()
        self.game = self.steer = None
        self.keyboardChanged.emit()
        via = self.kbd.via
        if self.kbd.connected and via is not None:
            self._read()

    def _read(self):
        via = self.kbd.via
        if via is not None:
            self.kbd.read_again(lambda: (via.game_get(), via.steer_get()), self._loaded, "Reading game mode")

    def _loaded(self, r):
        self.game, self.steer = r
        self._written = self.steer
        self.keyboardChanged.emit()

    def ticked(self):
        """After each poll of the program in front, on the UI thread."""
        e = self.engine
        if e.found and e.current and e.current not in self.recent:
            self.recent = [e.current] + self.recent[:5]
            self.changed.emit()
        if self.kbd.via is None:
            t = "The app does not reach the keyboard now. Fn+G switches game mode by hand."
        elif e.supported is False:
            t = "This keyboard firmware has no game mode yet. Update it on the Updates page."
        elif not e.cfg["auto"]:
            t = "By hand only: Fn+G switches game mode on and off."
        elif e.applied is None:
            t = "Starting..."
        else:
            game, socd, steer = e.applied
            t = "In front: %s. Game mode %s" % (e.current or "unknown", "on" if game else "off")
            if e.applied_set is not None and not e.testing:
                steer = "its own"
            t += {0: "", 1: ", SOCD on", 2: ", SOCD off"}[socd] + ({False: "", True: ", steering on", "its own": ", steering on with its own settings"}[steer]) + "."
        if t != self._status:
            self._status = t
            self.statusChanged.emit()
        if (e.speed() is not None) != self._speed_timer.isActive():
            if self._speed_timer.isActive():
                self._speed_timer.stop()
                self.speed.stop()
                self._say_speed("")
            else:
                self.speed.start()
                self._speed_timer.start()

    def _say_speed(self, t):
        if t != self._speed_text:
            self._speed_text = t
            self.statusChanged.emit()

    def _speed_tick(self):
        """Ten times a second in a game with less steering at high speed: the keyboard gets the largest angle for the present speed."""
        fast, via = self.engine.speed(), self.kbd.via
        if fast is None or via is None:
            return
        kmh = self.speed.read()
        if kmh is None:
            self._say_speed(self.speed.problem or "The game does not tell its speed yet.")
            return
        self._say_speed("Speed now: %d km/h." % round(kmh, -1))
        p, now = T.limit(kmh, fast), time.monotonic()
        if self._reading or (now - self._limit[0] < 0.4 and abs(p - self._limit[1]) < 2):
            return                                        # the keyboard forgets it after a second: repeat it before that
        self._limit, self._reading = (now, p), True

        def work():
            try:
                via.steer_limit(p)
            except (V.TransportError, V.ViaError):
                pass
        self.kbd._run(work, lambda _: setattr(self, "_reading", False), "Steering at speed", quiet=True)

    def quit(self, via):
        """The app quits (worker thread): the keyboard goes back to its own settings."""
        if self.engine.applied not in (None, G.OFF):
            via.game_set(*G.OFF)
        if self.engine.applied_set is not None:
            via.steer_own()

    # ---- game list
    @Property(str, notify=statusChanged)
    def status(self):
        return self._status

    @Property(str, notify=statusChanged)
    def speedText(self):
        return self._speed_text

    @Property("QStringList", constant=True)
    def socdNames(self):
        return [G.SOCD_NAMES[k] for k in G.SOCD]

    @Slot(result="QVariant")
    def state(self):
        c = self.engine.cfg
        known = {g["exe"] for g in c["list"]}
        return {"auto": c["auto"], "find": c["find"], "list": [dict(g, socdName=G.SOCD_NAMES[g["socd"]]) for g in c["list"]],
                "recent": [x for x in self.recent if x not in known]}

    def _save(self):
        G.save(self.engine.cfg)
        self.changed.emit()

    @Slot(bool, bool)
    def setSwitches(self, auto, find):
        self.engine.cfg["auto"], self.engine.cfg["find"] = auto, find
        self._save()

    @Slot(str)
    def add(self, exe):
        g = G.new_entry(exe)
        if g["exe"] and all(x["exe"] != g["exe"] for x in self.engine.cfg["list"]):
            self.engine.cfg["list"] = self.engine.cfg["list"] + [g]      # a new list: the worker may be reading the old one
            self._save()

    @Slot(int)
    def remove(self, i):
        if 0 <= i < len(self.engine.cfg["list"]) and self.engine.cfg["list"][i]["exe"] == self.target:
            self.setTarget("")
        self.engine.cfg["list"] = [g for k, g in enumerate(self.engine.cfg["list"]) if k != i]
        self._save()

    @Slot(int, str, "QVariant")
    def setEntry(self, i, key, value):
        if not 0 <= i < len(self.engine.cfg["list"]):
            return
        if key == "socd":
            value = next((k for k, n in G.SOCD_NAMES.items() if n == value), "own")
        self.engine.cfg["list"] = [G.clean({**g, key: value}) if k == i else g for k, g in enumerate(self.engine.cfg["list"])]
        self._save()

    # ---- what game mode does (saved on the keyboard)
    @Slot(result="QVariant")
    def options(self):
        o = self.game["options"] if self.game else 0
        return {"ok": self.game is not None, **{k: bool(o & b) for k, b in V.GAME_OPTIONS.items()}}

    @Slot(str, bool)
    def setOption(self, key, on):
        via = self.kbd.via
        if via is None or not self.game:
            return
        b = V.GAME_OPTIONS[key]
        mask = self.game["options"] | b if on else self.game["options"] & ~b
        self.game = {**self.game, "options": mask}
        self.keyboardChanged.emit()

        def work():
            via.game_options(mask)
            via.tool_save()
        self.kbd._run(work, None, "Saving game mode", failed=self._read)       # not taken: show what the keyboard has

    # ---- steering
    ALL = "All games"

    def _game(self, exe=None):
        return next((g for g in self.engine.cfg["list"] if g["exe"] == (self.target if exe is None else exe)), None)

    def _setup(self):
        """(the settings on the page, True when they are the keyboard's own)"""
        g = self._game()
        if g and g["set"]:
            return g["set"], False
        c = self.engine.cfg
        return {**G.STEER_DEFAULT, **(self.steer or {}), "speed": c["speed"], "fast": c["fast"]}, True

    @Slot(result="QVariant")
    def steering(self):
        s, own = self._setup()
        names = {v: n for v, n in self.kbd.SOCD_KEYS}
        d = {k: names.get(s[k], "(none)") for k in G.KEY_FIELDS}
        d.update({k: s[k] * 10 for k in ("turn", "back", "catch", "pedal")}, **{k: s[k] for k in ("max", "precise_max", "curve", "skip", "skip_pedal", "speed", "fast")})
        d.update(pad=bool(self.steer and self.steer["pad"]), ok=self.steer is not None, cable=not self.kbd.overRadio, own=own, target=self.target or self.ALL,
                 targets=[self.ALL] + [g["exe"] for g in self.engine.cfg["list"]],
                 buttons=[[n, names.get(v, "(none)")] for (n, _), v in zip(V.STEER_BUTTONS, s["buttons"])])
        return d

    @Slot(str)
    def setTarget(self, name):
        self.target = "" if name == self.ALL or not self._game(name) else name
        self._test_with()
        self.keyboardChanged.emit()

    @Slot(bool)
    def setOwnSettings(self, on):
        """The game on the page gets its own steering settings (a copy to start with), or goes back to the common ones."""
        if self._game():
            self._store(G.clean_steer(self._setup()[0]) if on else None)

    def _store(self, setup):
        c = self.engine.cfg
        c["list"] = [{**g, "set": setup} if g["exe"] == self.target else g for g in c["list"]]
        self._test_with()
        self.keyboardChanged.emit()
        self._save_timer.start(700)

    def _test_with(self):
        s, own = self._setup()
        self.engine.test_set = None if own else s

    @Slot(str, "QVariant", result=str)
    def setSteer(self, key, value):
        """"" when taken (in use at once, saved after a moment), else the reason. key: a setting, or "button:<number>"."""
        if self.steer is None:
            return "Connect the keyboard first."
        if key == "pad":
            self.steer = {**self.steer, "pad": int(bool(value))}
            self.keyboardChanged.emit()
            self._save_timer.start(300)
            return ""
        s, own = self._setup()
        s = {**s, "buttons": list(s["buttons"])}
        button = int(key[7:]) if key.startswith("button:") else None
        if button is not None or key in G.KEY_FIELDS:
            v = {n: v for v, n in self.kbd.SOCD_KEYS}.get(value, 0)
            if not v and key in ("left", "right"):
                return "Left and right each need a key."
            if v and any(s[k] == v for k in ("left", "right") if k != key):
                return "%s already steers. Give that job another key first." % value
            if v:                                        # one key, one job: it leaves its old one
                s.update({k: 0 for k in G.KEY_FIELDS if s[k] == v})
                s["buttons"] = [0 if b == v else b for b in s["buttons"]]
            if button is None:
                s[key] = v
            else:
                s["buttons"][button] = v
        elif key == "speed":
            s[key] = bool(value)
        elif key in ("turn", "back", "catch", "pedal"):
            s[key] = G.clean_number(key, round(float(value) / 10))
        else:
            s[key] = G.clean_number(key, value)
        if not own:
            self._store(s)
            return ""
        self.steer = {k: s[k] for k in (*V.STEER_FIELDS, "buttons")}
        self.engine.cfg["speed"], self.engine.cfg["fast"] = s["speed"], s["fast"]
        self.keyboardChanged.emit()
        self._save_timer.start(700)
        return ""

    def _write_steer(self):
        G.save(self.engine.cfg)
        via, s = self.kbd.via, self.steer
        if via is None or s is None or s == self._written:
            return
        self._written = s

        def work():
            via.steer_set(s)
            via.tool_save()
        self.kbd._run(work, None, "Saving the steering settings", failed=lambda: self._read() if self.steer is s else None)      # not while a newer change waits

    @Property(bool, notify=liveChanged)
    def testing(self):
        return self.engine.testing

    @Property("QVariant", notify=liveChanged)
    def live(self):
        """wheel -1..1, gas and brake 0..1, buttons [names]"""
        return self._live

    @Slot(bool)
    def setTesting(self, on):
        on = bool(on and self.steer and self.steer["pad"] and not self.kbd.overRadio)
        if on == self.engine.testing:
            return
        self._test_with()
        self.engine.testing, self._live, self._reading = on, self.STILL, False
        self._live_timer.start() if on else self._live_timer.stop()
        self.liveChanged.emit()

    livePresent = Signal(bool)          # False: the controller is not on USB yet (the cable has to be plugged in again)

    def _read_live(self):
        via = self.kbd.via
        if via is None:
            return self.setTesting(False)
        if self._reading:
            return
        self._reading = True

        def work():
            try:
                return via.steer_live()
            except (V.TransportError, V.ViaError):
                return None

        def done(r):
            self._reading = False
            if r is None or not self.engine.testing:
                return
            self._live = r
            self.liveChanged.emit()
            self.livePresent.emit(r["present"])
        self.kbd._run(work, done, "Reading the wheel", quiet=True)


class Battery(QObject):
    changed = Signal()

    def __init__(self, kbd, parent=None, store=None):
        super().__init__(parent)
        self.kbd = kbd
        self.store = store or B.Store()
        self.info, self.supported, self._busy = None, None, False
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.refresh)

    def connection(self):
        self._timer.stop()
        self.info, self.supported = None, None
        self._busy = False
        self.changed.emit()
        if self.kbd.connected:
            self._timer.start(2500)              # after the pages' own loading and the clock

    hold = staticmethod(lambda: False)           # set by Services: True while an upload owns the keyboard

    @Slot()
    def refresh(self):
        via = self.kbd.via
        if via is None or self._busy or self.supported is False:
            return
        if self.hold():
            self._timer.start(30000)
            return
        self._busy = True
        self._timer.start(600000)
        limit = B.RADIO_MAX if self.kbd.overRadio else None

        def work():
            try:
                return self.store.fetch(via, limit), None
            except (V.TransportError, V.ViaError, OSError) as e:
                return None, e

        def done(r):
            self._busy = False
            if self.kbd.via is not via or r[1] is not None:
                return
            self.info, self.supported = r[0], r[0] is not None
            if self.info and self.store.next < self.info["next"]:
                self._timer.start(20000)         # over Bluetooth: the rest in parts
            self.changed.emit()
        self.kbd._run(work, done, "Reading the battery log", quiet=True)

    @Slot(result="QVariant")
    def summary(self):
        s = B.summary(list(self.store.records), self.info)
        if self.supported is False:
            s["note"] = "This keyboard firmware has no battery log yet. Update it on the Updates page."
        elif not self.kbd.connected:
            s["note"] = "The app does not reach the keyboard now. This is what it read last."
        elif self.info and not self.info["now"]:
            s["note"] = "The keyboard's clock is not set yet, so nothing is recorded. The app sets it by itself in a moment."
        else:
            s["note"] = ""
        fl = self.info["flags"] if self.info else None           # how the keyboard sends its keys now; "" = not known
        s["typing"] = "" if fl is None else "USB cable" if not fl & B.WIRELESS else "2.4 GHz receiver" if fl & B.G24 else "Bluetooth"
        return s

    @Slot(int, result="QVariantList")
    def points(self, days):
        return B.points(list(self.store.records), days)
