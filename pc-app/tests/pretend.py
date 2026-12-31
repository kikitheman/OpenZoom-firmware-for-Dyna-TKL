# SPDX-License-Identifier: GPL-3.0-or-later
"""Development only: a keyboard that is not there. OZ_PRETEND=1 python -m openzoom_qt starts the app with it, with settings of its
own and without touching a real device; a small second window plugs it in and out, makes it slow or makes it refuse."""
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fakevia import FakeVia                                        # noqa: E402
from PySide6.QtCore import QObject, Property, QUrl, Signal, Slot   # noqa: E402

KEYS = """ESC F1 F2 F3 F4 F5 F6 F7 F8 F9 F10 F11 F12 F13 PSCR SCRL
GRV 1 2 3 4 5 6 7 8 9 0 MINS EQL BSPC INS HOME
TAB Q W E R T Y U I O P LBRC RBRC BSLS DEL END
CAPS A S D F G H J K L SCLN QUOT BSPC ENT PAUS PGUP
LSFT LSFT Z X C V B N M COMM DOT SLSH RSFT RSFT UP PGDN
LCTL LGUI LALT SPC NO NO SPC SPC NO RALT MUTE - RCTL LEFT DOWN RGHT""".split()


class Pretend(FakeVia):
    def __init__(self, state):
        from openzoom_app import via as V
        super().__init__()
        self.V, self.state = V, state
        code = {n: c for v in V.categories().values() for n, c in v}
        basic = lambda n: V.K.BASIC.get("KC_" + n, 0)
        self.km[0] = [[code["MO(1)"] if KEYS[r * 16 + c] == "-" else basic(KEYS[r * 16 + c]) for c in range(16)] for r in range(6)]
        for l in (1, 2, 3):
            self.km[l] = [[1] * 16 for _ in range(6)]
        for (r, c), n in {(0, 1): "BRID", (0, 2): "BRIU", (0, 5): "MPRV", (0, 6): "MPLY", (0, 7): "MNXT", (0, 8): "MUTE", (0, 9): "VOLD", (0, 10): "VOLU", (4, 3): "Bluetooth 1", (4, 4): "Bluetooth 2",
                          (4, 5): "2.4 GHz mode", (5, 3): "USB mode", (4, 14): "RM_VALU", (5, 14): "RM_VALD", (5, 13): "RM_HUED", (5, 15): "RM_HUEU", (2, 14): "RM_TOGG"}.items():
            if n in code:
                self.km[1][r][c] = code[n]
        self.enc = {(l, cw): 0xAA - cw for l in range(4) for cw in (0, 1)}
        self.rgb = {"brightness": 220, "effect": 4, "speed": 60, "hue": 14, "sat": 210}

    def _wire(self):
        if self.state.delay:
            time.sleep(self.state.delay / 1000)
        if not self.state.plugged:
            raise self.V.TransportError("Write to the keyboard failed (was it unplugged?).")
        if self.state.refuse:
            raise self.V.TransportError("No answer from the keyboard.")

    def firmware_version(self):
        self._wire()
        return super().firmware_version()

    def read_keymap(self, n):
        self._wire()
        return super().read_keymap(n)

    def set_keycode(self, *a):
        self._wire()
        super().set_keycode(*a)

    def set_encoder(self, *a):
        self._wire()
        super().set_encoder(*a)

    def rgb_set(self, *a):
        self._wire()
        super().rgb_set(*a)


class State(QObject):
    changed = Signal()

    def __init__(self, kbd=None):
        super().__init__()
        self._d = {"plugged": os.environ.get("OZ_PRETEND") != "off", "delay": 0, "refuse": False}
        self.kbd, self.via = kbd, None

    def __getattr__(self, name):
        if name in ("plugged", "delay", "refuse"):
            return self._d[name]
        raise AttributeError(name)

    @Property("QVariantMap", notify=changed)
    def now(self):
        return dict(self._d)

    @Slot(str, "QVariant")
    def set(self, key, value):
        self._d[key] = type(self._d[key])(value)
        self.changed.emit()
        if key == "plugged":
            if self.plugged:
                self.kbd.connect()
            elif self.kbd.connected:
                self.kbd._close()
                self.kbd._set_state(False, "Keyboard unplugged. It reconnects by itself when plugged in again.")

    def open(self):
        if not self.plugged:
            return None, None
        self.via = self.via or Pretend(self)
        self.via.t.closed = False
        return self.via.t, self.via


state = None


def isolate():
    os.environ["APPDATA"] = os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp(prefix="oz-pretend-")       # Windows, Linux (settings.path)
    from openzoom_app import ble_feed, hid, settings
    global state
    state = State()
    hid.find_raw_path = lambda *a, **k: "pretend" if state.plugged else None
    ble_feed.fallback = lambda *a, **k: False

    class NoDevice:
        def __init__(self, *a, **k):
            raise OSError("There is no real keyboard in this mode.")
    hid.Transport = NoDevice
    settings.update(theme=os.environ.get("OZ_THEME", "light"), style=os.environ.get("OZ_STYLE", "flat"), animations=os.environ.get("OZ_MOVES", "1") == "1", time_autosync=False, sysinfo_enabled=False, screen_update_check=False)


def attach(engine, kbd):
    state.kbd = kbd
    kbd.open_fn = state.open
    engine.rootContext().setContextProperty("pretend", state)
    if state.plugged:
        kbd.connect()
    if os.environ.get("OZ_PRETEND") != "quiet":
        engine.load(QUrl.fromLocalFile(os.path.join(os.path.dirname(os.path.abspath(__file__)), "pretend.qml")))
