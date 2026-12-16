"""Keyboard pages backend for the GPU interface: one persistent VIA connection (the classic app's via.py, unchanged), every device call on
one worker thread, results back as signals. Lighting, lighting per layer, keymap and the keyboard's own settings live here."""
import threading
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QObject, Property, QTimer, Signal, Slot

from openzoom_app import settings, via as V
from openzoom_app import kbd_layout

OPTION_BITS = {"split_space": 0, "split_lshift": 1, "iso_enter": 2, "split_rshift": 3, "split_bspace": 4}
OPTION_MASK = sum(1 << b for b in OPTION_BITS.values())


def pack_options(o):
    return sum(1 << b for k, b in OPTION_BITS.items() if o.get(k))


def unpack_options(v):
    return {k: bool(v >> b & 1) for k, b in OPTION_BITS.items()}


class KeyboardBridge(QObject):
    connectionChanged = Signal()
    dataChanged = Signal()
    busyChanged = Signal()
    message = Signal(str, bool)            # text, ok
    _back = Signal(object)                 # run a callable on the UI thread

    def __init__(self, parent=None):
        super().__init__(parent)
        self._ex = ThreadPoolExecutor(max_workers=1, thread_name_prefix="oz-qt-kbd")
        self._back.connect(lambda fn: fn())
        self.via = None
        self.transport = None
        self.layers = 0
        self.keymap = []
        self.enc = {}
        self.rgb = {"brightness": 0, "effect": 0, "speed": 0, "hue": 0, "sat": 0}
        self.ll = [dict(on=False, effect=1, hue=0, sat=255, brightness=255) for _ in range(3)]
        self.ll_ok = True
        self.fw = ""
        self.opts = dict(settings.load().get("layout_opts", {}))
        self._connected = False
        self._busy = False
        self._info = "Use the USB cable, then press Connect."
        self._pending = {}
        self._timers = {}
        self.open_fn = None                # tests inject (transport, via)

    # ---- plumbing
    def _run(self, work, done=None, what="Keyboard"):
        """work() on the worker thread; done(result) on the UI thread. Errors become a message."""
        def go():
            try:
                r = work()
            except (V.TransportError, V.ViaError) as e:
                self._back.emit(lambda: self.message.emit("%s failed: %s" % (what, e), False))
                return
            except Exception as e:
                self._back.emit(lambda: self.message.emit("%s failed: %r" % (what, e), False))
                return
            if done:
                self._back.emit(lambda: done(r))
        self._ex.submit(go)

    @Property(bool, notify=connectionChanged)
    def connected(self):
        return self._connected

    @Property(str, notify=connectionChanged)
    def info(self):
        return self._info

    @Property(bool, notify=busyChanged)
    def busy(self):
        return self._busy

    @Property(int, notify=dataChanged)
    def layerCount(self):
        return self.layers

    # ---- connect
    def _open(self):
        if self.open_fn:
            return self.open_fn()
        from openzoom_app import hid, hid_guard
        path = hid.find_raw_path()
        if not path:
            return None, None
        tr = hid_guard.open_transport(path)
        return tr, V.Via(tr)

    @Slot()
    def connect(self):
        if self._busy:
            return
        self._busy = True
        self.busyChanged.emit()
        self._close()

        def work():
            tr, via = self._open()
            if tr is None:
                return None
            try:
                r = {"tr": tr, "via": via, "fw": via.firmware_version()}
                n = max(1, min(8, via.layer_count()))
                r["layers"] = n
                r["keymap"] = via.read_keymap(n)
                enc = {}
                try:
                    for l in range(n):
                        for cw in (0, 1):
                            enc[(l, cw)] = via.get_encoder(l, 0, cw)
                except V.ViaError:
                    enc = {}
                r["enc"] = enc
                r["lopts"] = via.layout_options()
                r["rgb"] = via.rgb_get()
                r["ll"] = via.layerlight_get()
                return r
            except Exception:
                try:
                    tr.close()
                except Exception:
                    pass
                raise

        def done(r):
            self._busy = False
            self.busyChanged.emit()
            if r is None:
                self._set_state(False, "Keyboard not found. Plug it in with the USB cable.")
                return
            self.transport, self.via, self.fw, self.layers = r["tr"], r["via"], r["fw"], r["layers"]
            self.keymap, self.enc, self.rgb = r["keymap"], r["enc"], r["rgb"]
            self.opts.update(unpack_options(r["lopts"]))
            settings.update(layout_opts=dict(self.opts))
            self.ll_ok = r["ll"] is not None
            if r["ll"]:
                self.ll = r["ll"]
            self._set_state(True, "Firmware %s, %d layers" % (self.fw, self.layers))
            self.dataChanged.emit()
            self.afterConnect()

        def fail(e):
            self._busy = False
            self.busyChanged.emit()
            self._set_state(False, "Connect failed: %s" % e)

        def go():
            try:
                r = work()
            except Exception as e:
                self._back.emit(lambda: fail(e))
                return
            self._back.emit(lambda: done(r))
        self._ex.submit(go)

    def afterConnect(self):
        """Hook for the other keyboard pages (macros, SOCD, ...), which load their data when the keyboard connects."""

    def _set_state(self, ok, text):
        self._connected, self._info = ok, text
        self.connectionChanged.emit()

    def _close(self):
        tr, self.transport, self.via = self.transport, None, None
        if tr is not None:
            try:
                tr.close()
            except Exception:
                pass
        if self._connected:
            self._connected = False
            self.connectionChanged.emit()

    @Slot()
    def disconnect(self):
        self._close()
        self._set_state(False, "Disconnected.")

    # ---- lighting
    @Slot(str, result=int)
    def rgbValue(self, key):
        return int(self.rgb.get(key, 0))

    @Property("QVariantList", constant=True)
    def effects(self):
        return [[i, n] for i, n in V.EFFECTS]

    @Slot(str, int)
    def setRgb(self, key, value):
        """Live change; the write is sent 120 ms after the last change (so a drag sends one value)."""
        value = max(0, min(255, int(value)))
        self.rgb[key] = value
        self.dataChanged.emit()
        if not self.via:
            return
        t = self._timers.get("rgb")
        if t is None:
            t = self._timers["rgb"] = QTimer(self)
            t.setSingleShot(True)
            t.setInterval(120)
            t.timeout.connect(self._flush_rgb)
        self._pending[key] = True
        t.start()

    def _flush_rgb(self):
        keys, self._pending = list(self._pending), {}
        g = dict(self.rgb)
        via = self.via

        def work():
            if "effect" in keys:
                via.rgb_set("effect", g["effect"])
            if "brightness" in keys:
                via.rgb_set("brightness", g["brightness"])
            if "speed" in keys:
                via.rgb_set("speed", g["speed"])
            if "hue" in keys or "sat" in keys:
                via.rgb_set("color", g["hue"], g["sat"])
        self._run(work, what="Setting the lighting")

    @Slot()
    def saveLighting(self):
        via = self.via
        if not via:
            return
        self._run(lambda: via.rgb_save(), lambda _: self.message.emit("Lighting saved on the keyboard.", True), "Saving the lighting")

    # ---- lighting per layer
    @Property(bool, notify=dataChanged)
    def layerLightAvailable(self):
        return self.ll_ok

    @Slot(int, result="QVariant")
    def layerLight(self, n):
        return dict(self.ll[n - 1])

    @Slot(int, str, "QVariant")
    def setLayerLight(self, n, key, value):
        d = self.ll[n - 1]
        d[key] = bool(value) if key == "on" else max(0, min(255, int(value)))
        self.dataChanged.emit()
        if not self.via:
            return
        snap, via = dict(d), self.via
        self._run(lambda: via.layerlight_set(n, snap), what="Setting layer %d lighting" % n)

    @Slot()
    def readLayerLight(self):
        via = self.via
        if not via:
            return

        def done(v):
            if v is None:
                self.ll_ok = False
                self.message.emit("This keyboard firmware has no lighting per layer. Update the firmware first.", False)
            else:
                self.ll = v
                self.message.emit("Read from the keyboard.", True)
            self.dataChanged.emit()
        self._run(lambda: via.layerlight_get(), done, "Reading layer lighting")

    @Slot()
    def saveSettings(self):
        via = self.via
        if not via:
            return
        self._run(lambda: via.tool_save(), lambda _: self.message.emit("Saved on the keyboard.", True), "Saving")

    # ---- keymap
    @Slot(str, result=bool)
    def option(self, key):
        return bool(self.opts.get(key))

    @Property("QVariantList", constant=True)
    def optionNames(self):
        return [[k, n] for k, n in kbd_layout.OPTION_NAMES]

    @Slot(str, bool)
    def setOption(self, key, on):
        self.opts[key] = bool(on)
        settings.update(layout_opts=dict(self.opts))
        self.dataChanged.emit()
        via = self.via
        if via:
            def work():
                cur = via.layout_options()
                via.set_layout_options((cur & ~OPTION_MASK) | pack_options(self.opts))
            self._run(work, what="Writing the layout option")

    def code(self, layer, r, c):
        if r == "enc":
            return self.enc.get((layer, c), 0)
        try:
            return self.keymap[layer][r][c]
        except IndexError:
            return 0

    @Slot(int, result="QVariantList")
    def keys(self, layer):
        out = []
        for i, k in enumerate(kbd_layout.build(options=self.opts, encoders=bool(self.enc))):
            r, c = k.cells[0]
            code = self.code(layer, r, c) if self.keymap or self.enc else 0
            out.append({"i": i, "x": k.x, "y": k.y, "w": k.w, "h": k.h, "kind": k.kind, "code": code,
                        "label": V.keycode_name(code) if self.keymap or self.enc else "", "extra": len(k.cells) - 1})
        return out

    @Property("QVariantList", constant=True)
    def layoutSize(self):
        return list(kbd_layout.total_size())

    def _cells(self, i):
        return kbd_layout.build(options=self.opts, encoders=bool(self.enc))[i].cells

    @Slot(int, int, int, result=str)
    def describe(self, layer, i, _unused=0):
        cells = self._cells(i)
        r, c = cells[0]
        code = self.code(layer, r, c)
        if r == "enc":
            return "Layer %d, knob %s: %s  0x%04X" % (layer, "up/right (clockwise)" if c else "down/left (counter-clockwise)", V.keycode_name(code), code)
        extra = "  (+%d more switch positions)" % (len(cells) - 1) if len(cells) > 1 else ""
        return "Layer %d, key (%d,%d): %s  0x%04X%s" % (layer, r, c, V.keycode_name(code), code, extra)

    @Slot(int, int, int)
    def assign(self, layer, i, code):
        via = self.via
        if not via:
            return
        cells = self._cells(i)

        def work():
            res = []
            for (r, c) in cells:
                if r == "enc":
                    via.set_encoder(layer, 0, bool(c), code)
                    res.append((r, c, via.get_encoder(layer, 0, bool(c))))
                else:
                    via.set_keycode(layer, r, c, code)
                    res.append((r, c, via.get_keycode(layer, r, c)))
            return res

        def done(res):
            for r, c, v in res:
                if r == "enc":
                    self.enc[(layer, c)] = v
                else:
                    self.keymap[layer][r][c] = v
            self.dataChanged.emit()
            self.message.emit("Key written.", True)
        self._run(work, done, "Writing the key")

    @Slot(str, result=int)
    def parseCode(self, text):
        v = V.parse_custom_keycode(text)
        return -1 if v is None else v

    @Slot(int, result=bool)
    def isRisky(self, code):
        return bool(V.is_risky_keycode(code))

    @Property("QStringList", constant=True)
    def categoryNames(self):
        return ["All"] + list(V.categories())

    @Slot(str, str, result="QVariantList")
    def codes(self, category, query):
        cats = V.categories()
        items = [e for v in cats.values() for e in v] if category == "All" else cats.get(category, [])
        q = query.lower()
        return [{"label": n, "code": c} for n, c in items if q in n.lower()]

    @Slot()
    def resetKeymap(self):
        via = self.via
        if not via:
            return

        def work():
            via.reset_keymap()
            n = self.layers
            km = via.read_keymap(n)
            enc = {}
            try:
                for l in range(n):
                    for cw in (0, 1):
                        enc[(l, cw)] = via.get_encoder(l, 0, cw)
            except V.ViaError:
                enc = {}
            return km, enc

        def done(r):
            self.keymap, self.enc = r
            self.dataChanged.emit()
            self.message.emit("Reset to firmware defaults.", True)
        self._run(work, done, "Resetting the keymap")

    @Slot(int, result=str)
    def hexColour(self, hue):
        from PySide6.QtGui import QColor
        return QColor.fromHsv(int(hue) * 359 // 255, int(self.rgb["sat"]), 255).name()
