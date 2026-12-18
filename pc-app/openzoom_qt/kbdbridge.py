"""Keyboard pages backend for the GPU interface: one persistent VIA connection (the classic app's via.py, unchanged), every device call on
one worker thread, results back as signals. Lighting, lighting per layer, keymap and the keyboard's own settings live here."""
import threading
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QObject, Property, QTimer, Signal, Slot

from openzoom_app import extras as X, keycodes as K, macros as M, settings, via as V
from openzoom_app import kbd_layout
from openzoom_app import perkey as P

OPTION_BITS = {"split_space": 0, "split_lshift": 1, "iso_enter": 2, "split_rshift": 3, "split_bspace": 4}
OPTION_MASK = sum(1 << b for b in OPTION_BITS.values())


def pack_options(o):
    return sum(1 << b for k, b in OPTION_BITS.items() if o.get(k))


def unpack_options(v):
    return {k: bool(v >> b & 1) for k, b in OPTION_BITS.items()}


def qmk_hsv_to_rgb(h, s, v):
    """Integer HSV -> RGB exactly as QMK's hsv_to_rgb_nocie (same as colorwheel.py, which needs tkinter)."""
    if s == 0:
        return v, v, v
    region = h // 43
    rem = (h - region * 43) * 6
    p = (v * (255 - s)) >> 8
    q = (v * (255 - ((s * rem) >> 8))) >> 8
    t = (v * (255 - ((s * (255 - rem)) >> 8))) >> 8
    return [(v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v), (v, p, q)][min(region, 5)]


def hexrgb(c):
    return "#%02x%02x%02x" % tuple(c)


class KeyboardBridge(QObject):
    connectionChanged = Signal()
    audioChanged = Signal()
    toolChanged = Signal()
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
    def _run(self, work, done=None, what="Keyboard", quiet=False):
        """work() on the worker thread; done(result) on the UI thread. Errors become a message (not for quiet background jobs)."""
        def go():
            try:
                r = work()
            except (V.TransportError, V.ViaError) as e:
                if not quiet:
                    self._back.emit(lambda err=e: self.message.emit("%s failed: %s" % (what, err), False))
                return
            except Exception as e:
                if not quiet:
                    self._back.emit(lambda err=e: self.message.emit("%s failed: %r" % (what, err), False))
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

    @property
    def overRadio(self):
        from openzoom_app import ble_feed
        return isinstance(self.transport, ble_feed.ViaOverRadio)

    # ---- connect
    def _open(self):
        if self.open_fn:
            return self.open_fn()
        from openzoom_app import hid, hid_guard
        path = hid.find_raw_path()
        if not path:
            from openzoom_app import ble_feed
            if not ble_feed.fallback():
                return None, None
            tr = ble_feed.ViaOverRadio()
            return tr, V.Via(tr)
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
            from openzoom_app import ble_feed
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
                r["tool"] = via.tool_get()
                r["ll"] = via.layerlight_get()
                r["tl"] = via.themelight_get()
                if r["tl"] is not None and self.themeFrames and not isinstance(tr, ble_feed.ViaOverRadio):
                    from openzoom_app import themelight       # the keyboard missed the last theme (new firmware, trouble on the way)
                    fr = self.themeFrames()
                    if fr and (fr[1] or r["tl"] == (0, 0)):
                        try:
                            themelight.push(via, fr[0])
                        except Exception as e:
                            ble_feed._note("theme lights: %s" % e, "screen.log")
                return r
            except Exception:
                try:
                    tr.close()
                except Exception:
                    pass
                raise

        def done(r):
            try:
                done_inner(r)
            except Exception as e:                  # never leave the handle open or the state half set
                if r and r.get("tr") is not None and self.transport is not r["tr"]:
                    try:
                        r["tr"].close()
                    except Exception:
                        pass
                self._busy = False
                self.busyChanged.emit()
                self._set_state(False, "Connect failed: %r" % (e,))

        def done_inner(r):
            self._busy = False
            self.busyChanged.emit()
            if r is None:
                self._set_state(False, "Keyboard not found. Plug it in with the USB cable, or pair over Bluetooth.")
                return
            self.transport, self.via, self.fw, self.layers = r["tr"], r["via"], r["fw"], r["layers"]
            self.keymap, self.enc, self.rgb = r["keymap"], r["enc"], r["rgb"]
            self.opts.update(unpack_options(r["lopts"]))
            settings.update(layout_opts=dict(self.opts))
            self.lopts, self.tool = r["lopts"], r["tool"]
            self.toolChanged.emit()
            self.ll_ok = r["ll"] is not None
            self.tl_ok = r["tl"] is not None
            if r["ll"]:
                self.ll = r["ll"]
            self._set_state(True, "Firmware %s, %d layers%s" % (self.fw, self.layers, " (Bluetooth)" if self.overRadio else ""))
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
                self._back.emit(lambda err=e: fail(err))
                return
            self._back.emit(lambda: done(r))
        self._ex.submit(go)

    def afterConnect(self):
        """The other keyboard pages load their data when the keyboard connects."""
        self.macroLoad()
        self.extrasLoad()
        self.socdLoad()
        self.perkeyAttach()

    def _set_state(self, ok, text):
        self._connected, self._info = ok, text
        self.connectionChanged.emit()

    def _close(self):
        self._audio_stop()
        tr, self.transport, self.via = self.transport, None, None
        if tr is not None:
            try:
                tr.close()
            except Exception:
                pass
        if self._connected:
            self._connected = False
            self.connectionChanged.emit()

    # ---- system audio level for the Audio pulse / Audio bars effects (optional; needs the sounddevice package)
    _want = ""

    wantTabChanged = Signal()

    @Property(str, notify=wantTabChanged)
    def wantTab(self):
        """A page asks the Keyboard page to open this tab (see PageKeyboard)."""
        return self._want

    @wantTab.setter
    def wantTab(self, v):
        self._want = v
        self.wantTabChanged.emit()
    _audio = None
    _audio_meter = None
    _audio_note = ""

    @Property(str, constant=True)
    def audioMissing(self):
        from openzoom_app import audio
        try:
            return audio.LoopbackMeter.missing_reason() or ""
        except Exception as e:
            return str(e)

    @Property(bool, notify=audioChanged)
    def audioOn(self):
        return self._audio is not None

    @Property(str, notify=audioChanged)
    def audioNote(self):
        return self._audio_note

    def _audio_stop(self, note=""):
        s, self._audio = self._audio, None
        m, self._audio_meter = self._audio_meter, None
        for x in (s, m):
            try:
                if x is not None:
                    x.stop()
            except Exception:
                pass
        self._audio_note = note
        self.audioChanged.emit()

    @Slot(bool)
    def setAudio(self, on):
        if not on:
            self._audio_stop()
            return
        from openzoom_app import audio
        if not self.via or getattr(self.via, "t", None) is None:
            self._audio_stop("Connect the keyboard first.")
            return
        try:
            meter = audio.LoopbackMeter()
            meter.start()
        except Exception as e:
            self._audio_stop("Could not open the system audio device: %s" % e)
            return
        self._audio_meter = meter
        self._audio = audio.AudioSender(audio.AudioClient(self.via.t), meter)
        self._audio.start()
        self._audio_note = ""
        self.audioChanged.emit()
        if not hasattr(self, "_audio_t"):
            self._audio_t = QTimer(self)
            self._audio_t.timeout.connect(self._audio_watch)
        self._audio_t.start(1000)

    def _audio_watch(self):
        s = self._audio
        if s is None:
            self._audio_t.stop()
        elif not s.running:       # the sender stopped itself: keyboard gone or firmware without audio levels
            self._audio_stop("Audio level stopped: %s" % (s.error or "stopped"))
            self._audio_t.stop()

    def shutdown(self):
        """The app quits: stop timers, end audio, close the handle, let the worker finish its current job."""
        for t in list(self._timers.values()):
            t.stop()
        self._close()
        self._ex.shutdown(wait=False, cancel_futures=True)

    @Slot()
    def disconnect(self):
        self._close()
        self._set_state(False, "Disconnected.")

    # ---- lighting
    @Slot(str, result=int)
    def rgbValue(self, key):
        return int(self.rgb.get(key, 0))

    tl_ok = False              # the keyboard's firmware has the Theme picture effect
    themeFrames = None         # set in main.py: the LED frames of the last theme (ThemeBridge.lightFrames)

    @Property("QVariantList", notify=dataChanged)
    def effects(self):
        return [[i, n] for i, n in V.EFFECTS if i != V.THEME_EFFECT or self.tl_ok]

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
            if via is None:                        # unplugged within the debounce time
                return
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
                        "label": V.keycode_name(code) if self.keymap or self.enc else "", "extra": len(k.cells) - 1,
                        "caption": ("knob left" if k.cells[0][1] == 0 else "knob right") if k.kind == "enc" else ""})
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

    keyWritten = Signal(int)               # key index whose code the keyboard confirmed
    keyWriteFailed = Signal(int, str)

    @Slot(int, int, int)
    def assign(self, layer, i, code):
        via = self.via
        if not via:
            return
        cells = self._cells(i)

        def work():
            res = []
            try:
                for (r, c) in cells:
                    if r == "enc":
                        via.set_encoder(layer, 0, bool(c), code)
                        res.append((r, c, via.get_encoder(layer, 0, bool(c))))
                    else:
                        via.set_keycode(layer, r, c, code)
                        res.append((r, c, via.get_keycode(layer, r, c)))
            except Exception as e:
                return ("fail", str(e) or repr(e))
            return res

        def done(res):
            if isinstance(res, tuple) and res and res[0] == "fail":
                self.keyWriteFailed.emit(i, res[1])
                self.message.emit("Not applied: %s" % res[1], False)
                return
            for r, c, v in res:
                if r == "enc":
                    self.enc[(layer, c)] = v
                else:
                    self.keymap[layer][r][c] = v
            self.dataChanged.emit()
            self.keyWritten.emit(i)
            self.message.emit("Applied to keyboard: %s." % V.keycode_name(code), True)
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
        return hexrgb(qmk_hsv_to_rgb(int(hue) % 256, int(self.rgb["sat"]), 255))


    # ---- auto save (the same "auto_save" setting as the classic app)
    def _auto(self, name, fn, ms=1500):
        if not settings.get("auto_save") or not self.via:
            return
        t = self._timers.get(name)
        if t is None:
            t = self._timers[name] = QTimer(self)
            t.setSingleShot(True)
            t.timeout.connect(fn)
        t.start(ms)

    # ---- macros
    macrosChanged = Signal()

    def _macro_init(self):
        if not hasattr(self, "macro_image"):
            self.macro_image, self.scripts, self.macro_ok, self.macro_note = b"", [""] * V.MACRO_COUNT, True, ""

    @Property(int, constant=True)
    def macroCount(self):
        return V.MACRO_COUNT

    @Property(str, notify=macrosChanged)
    def macroNote(self):
        self._macro_init()
        return self.macro_note

    @Property(bool, notify=macrosChanged)
    def macroAvailable(self):
        self._macro_init()
        return self.macro_ok

    @Slot()
    def macroLoad(self):
        self._macro_init()
        via = self.via
        if not via:
            return

        def work():
            try:
                return via.macro_read()
            except (V.TransportError, V.ViaError):
                return None

        def done(img):
            if img is None:
                self.macro_ok, self.macro_note = False, "This firmware has no macro storage."
            else:
                self.macro_ok, self.macro_image = True, img
                self.scripts = M.unpack(img, V.MACRO_COUNT)
                self._macro_count()
            self.macrosChanged.emit()
        self._run(work, done, "Reading the macros")

    def _macro_count(self):
        try:
            self.macro_note = "%d of %d bytes used" % (M.used_bytes(self.scripts) + 1, len(self.macro_image) - 1 if self.macro_image else 0)
        except M.MacroError:
            self.macro_note = "(fix the highlighted line first)"

    @Slot(int, result=str)
    def macroText(self, i):
        self._macro_init()
        return self.scripts[i]

    @Slot(int, str)
    def setMacroText(self, i, text):
        self._macro_init()
        if self.scripts[i] == text:
            return
        self.scripts[i] = text
        self._macro_count()
        self.macrosChanged.emit()
        self._auto("macro", lambda: self.macroSave(True))

    @Slot()
    def macroSave(self, auto=False):
        self._macro_init()
        via = self.via
        if not via or not self.macro_image:
            return
        try:
            new = M.pack(self.scripts, len(self.macro_image))
        except M.MacroError as e:
            self.message.emit(("Not saved: %s" % e) if auto else str(e), False)
            return
        old = self.macro_image

        def done(_):
            self.macro_image = new
            self._macro_count()
            self.macrosChanged.emit()
            self.message.emit("Macros saved.", True)
        self._run(lambda: via.macro_write(old, new), done, "Saving the macros")

    # ---- advanced keys (tap dance, combos, key overrides)
    extrasChanged = Signal()
    EXTRA_SECTIONS = [(X.TAPDANCE, "Tap dance", "Put 'Tap dance n' on a key. What it sends depends on how you press it.", ["Tap", "Hold", "Double tap", "Tap, then hold"]),
                      (X.COMBO, "Combos", "Press two keys together (within 30 ms) to get something else. The keys are normal keys.", ["Key 1", "Key 2", "Result"]),
                      (X.OVERRIDE, "Key overrides", "While the modifier is held, the key sends the replacement instead (Shift+BSPC gives DEL). Modifiers: Ctrl, Shift, Alt, GUI.", ["Modifier", "Key", "Sends"])]

    def _extras_init(self):
        if not hasattr(self, "extra_rows"):
            self.extra_rows = {t: [[""] * len(cols) for _ in range(X.COUNT)] for t, _, _, cols in self.EXTRA_SECTIONS}
            self.extras_ok, self.extras_note = True, ""

    @Property("QVariantList", constant=True)
    def extraSections(self):
        return [{"table": t, "title": n, "note": note, "cols": cols} for t, n, note, cols in self.EXTRA_SECTIONS]

    @Property(int, constant=True)
    def extraRowCount(self):
        return X.COUNT

    @Property(bool, notify=extrasChanged)
    def extrasAvailable(self):
        self._extras_init()
        return self.extras_ok

    @Property(str, notify=extrasChanged)
    def extrasNote(self):
        self._extras_init()
        return self.extras_note

    @Slot()
    def extrasLoad(self):
        self._extras_init()
        via = self.via
        if not via:
            return

        def work():
            return {(t, i): via.extras_get(t, i) for t, *_ in self.EXTRA_SECTIONS for i in range(X.COUNT)}

        def done(data):
            if any(v is None for v in data.values()):
                self.extras_ok, self.extras_note = False, "This firmware has no advanced keys."
            else:
                self.extras_ok, self.extras_note = True, ""
                for (t, i), d in data.items():
                    self.extra_rows[t][i] = list(X.decode(t, d))
            self.extrasChanged.emit()
        self._run(work, done, "Reading the advanced keys")

    @Slot(int, int, result="QStringList")
    def extraRow(self, table, i):
        self._extras_init()
        return self.extra_rows[table][i]

    @Slot(int, int, int, str)
    def setExtra(self, table, i, col, text):
        self._extras_init()
        if self.extra_rows[table][i][col] == text:
            return
        self.extra_rows[table][i][col] = text
        self._auto("extras", lambda: self.extrasSave(True), 1200)

    @Slot()
    def extrasSave(self, auto=False):
        self._extras_init()
        via = self.via
        if not via:
            return
        out = []
        for t, title, _, _ in self.EXTRA_SECTIONS:
            for i, row in enumerate(self.extra_rows[t]):
                try:
                    out.append((t, i, X.encode(t, list(row))))
                except (X.ExtrasError, ValueError) as e:
                    self.message.emit("%s, row %d: %s" % (title, i, e), False)
                    return

        def work():
            for t, i, d in out:
                via.extras_set(t, i, d)
            via.tool_save()
        self._run(work, lambda _: self.message.emit("Advanced keys saved.", True), "Saving the advanced keys")

    # ---- SOCD cleaning
    socdChanged = Signal()
    SOCD_KEYS = sorted(((v, n[3:]) for n, v in K.BASIC.items() if 4 <= v <= 231), key=lambda t: t[0])

    def _socd_init(self):
        if not hasattr(self, "socd"):
            self.socd = {"mode": 1, "enabled": False, "pairs": [(0, 0)] * V.SOCD["pairs"]}
            self.socd_ok = False

    @Property("QStringList", constant=True)
    def socdModes(self):
        return [n for i, n in V.SOCD["modes"] if i]

    @Property("QStringList", constant=True)
    def socdKeys(self):
        return ["(none)"] + [n for v, n in self.SOCD_KEYS]

    @Property(int, constant=True)
    def socdPairCount(self):
        return V.SOCD["pairs"]

    @Property(bool, notify=socdChanged)
    def socdAvailable(self):
        self._socd_init()
        return self.socd_ok

    @Slot(result="QVariant")
    def socdState(self):
        self._socd_init()
        by = {v: n for v, n in self.SOCD_KEYS}
        names = [["(none)" if not a else by.get(a, "(none)"), "(none)" if not b else by.get(b, "(none)")] for a, b in self.socd["pairs"]]
        mode = dict(V.SOCD["modes"]).get(self.socd["mode"] or 1, V.SOCD["modes"][1][1])
        return {"enabled": self.socd["enabled"], "mode": mode, "pairs": names}

    @Slot()
    def socdLoad(self):
        self._socd_init()
        via = self.via
        if not via:
            return

        def work():
            try:
                return via.socd_get()
            except (V.TransportError, V.ViaError):
                return None

        def done(cfg):
            self.socd_ok = cfg is not None
            if cfg:
                self.socd = {"mode": cfg["mode"], "enabled": cfg["enabled"], "pairs": [tuple(p) if all(p) else (0, 0) for p in cfg["pairs"]]}
            self.socdChanged.emit()
        self._run(work, done, "Reading SOCD")

    @Slot(bool, str, "QVariantList")
    def socdAuto(self, enabled, mode, pairs):
        """An edit in the SOCD panel: saved by itself after a moment when "Save changes automatically" is on (invalid pairs are skipped)."""
        by = {n for _, n in self.SOCD_KEYS}
        try:
            for a, b in pairs:
                ka, kb = [x in ("", "(none)") for x in (a, b)]
                if enabled and (ka != kb or (a == b and not ka)):
                    return
        except (TypeError, ValueError):
            return
        args = (bool(enabled), str(mode), [list(p) for p in pairs])
        self._socd_pending = args
        self._auto("socd", lambda: self.socdApply(*self._socd_pending), 1200)

    @Slot(bool, str, "QVariantList")
    def socdApply(self, enabled, mode, pairs):
        """pairs: [[name a, name b], ...] with '(none)' for empty."""
        self._socd_init()
        via = self.via
        if not via:
            return
        by = {n: v for v, n in self.SOCD_KEYS}
        try:
            m = {n: i for i, n in V.SOCD["modes"]}[mode]
            codes = []
            for i, (a, b) in enumerate(pairs, 1):
                ka, kb = [0 if x in ("", "(none)") else by[x.strip().upper()] for x in (a, b)]
                if bool(ka) != bool(kb) or (ka == kb and ka):
                    if enabled:
                        raise ValueError("Pair %d needs two different keys (or leave both empty)." % i)
                    ka = kb = 0                                   # switched off: an unfinished pair is just cleared
                codes.append((ka, kb))
        except (KeyError, ValueError) as e:
            self.message.emit(str(e) if isinstance(e, ValueError) else "Choose keys from the list.", False)
            return
        self.socd = {"mode": m, "enabled": bool(enabled), "pairs": codes}

        def work():
            via.socd_set(m, bool(enabled), codes)
            via.tool_save()
        self._run(work, lambda _: self.message.emit("SOCD settings saved.", True), "Saving SOCD")


    # ---- per-key colours (raw HID 0x2A through perkey.PerKeyClient)
    perkeyChanged = Signal()

    def _pk_init(self):
        if not hasattr(self, "pk_colors"):
            self.pk_colors, self.pk_dirty, self.pk_client = [(255, 255, 255)] * P.LED_COUNT, set(), None
            self.pk_text, self.pk_ok = "Not connected", False

    @Property(bool, notify=perkeyChanged)
    def perkeyAvailable(self):
        self._pk_init()
        return self.pk_ok

    @Property(str, notify=perkeyChanged)
    def perkeyText(self):
        self._pk_init()
        return self.pk_text

    pk_autosave = True

    @Property(bool, notify=perkeyChanged)
    def perkeyAutosave(self):
        return self.pk_autosave

    @Slot(bool)
    def perkeySetAutosave(self, v):
        v = bool(v)
        if v != self.pk_autosave:
            self.pk_autosave = v
            t = self._timers.get("pksave")
            if t is not None and not v:
                t.stop()
            self.perkeyChanged.emit()

    @Slot()
    def perkeyAttach(self):
        self._pk_init()
        via = self.via
        if not via or getattr(via, "t", None) is None:
            return
        client = P.PerKeyClient(via.t)
        self.pk_text = "Reading the colours..."
        self.perkeyChanged.emit()

        def fail(_):
            pass

        def go():
            try:
                r = (client.info(), client.read_all())
            except Exception as e:
                self._back.emit(lambda err=e: self._pk_failed(client, err))
                return
            self._back.emit(lambda: self._pk_attached(client, *r))
        self._ex.submit(go)

    def _pk_failed(self, client, e):
        if self.via is None:
            return
        self.pk_client, self.pk_ok, self.pk_text = None, False, str(e) or "This firmware has no per-key colours."
        self.perkeyChanged.emit()

    def _pk_attached(self, client, info, colors):
        if self.via is None:
            return
        self.pk_client, self.pk_ok, self.pk_colors = client, True, [tuple(c) for c in colors]
        self.pk_text = self._pk_info(info)
        self.perkeyChanged.emit()

    @staticmethod
    def _pk_info(info):
        on = info["mode"] == info["effect_id"]
        return "Per-key effect is %s. Colours %s." % ("ON" if on else "OFF (press the button to see them)", "saved" if info["saved"] else "not saved yet")

    @Slot(result="QVariantList")
    def perkeyKeys(self):
        self._pk_init()
        out = []
        for k in kbd_layout.build(options=self.opts, encoders=False):
            leds = P.key_leds(k.cells) if k.kind == "key" else ()
            if not leds:
                continue
            r, c = k.cells[0]
            code = self.code(0, r, c) if self.keymap else 0
            out.append({"x": k.x, "y": k.y, "w": k.w, "h": k.h, "leds": list(leds), "label": V.keycode_name(code) if self.keymap else "",
                        "colour": hexrgb(self.pk_colors[leds[0]])})
        return out

    @Slot(result="QVariantList")
    def perkeyUnderglow(self):
        self._pk_init()
        return [{"led": l, "label": P.UNDERGLOW_LABELS.get(l, str(l)), "colour": hexrgb(self.pk_colors[l])} for l in P.UNDERGLOW]

    @Slot("QVariantList", int, int, int)
    def perkeyAssign(self, leds, r, g, b):
        self._pk_init()
        for l in leds:
            self.pk_colors[int(l)] = (int(r), int(g), int(b))
            self.pk_dirty.add(int(l))
        self.perkeyChanged.emit()
        t = self._timers.get("pk")
        if t is None:
            t = self._timers["pk"] = QTimer(self)
            t.setSingleShot(True)
            t.setInterval(70)
            t.timeout.connect(self._pk_flush)
        t.start()

    @Slot("QVariantList", int, int, int)
    def perkeyAssignHsv(self, leds, h, s, v):
        self.perkeyAssign(leds, *qmk_hsv_to_rgb(int(h) % 256, max(0, min(255, int(s))), max(0, min(255, int(v)))))

    @Slot(int, result=str)
    def perkeyColour(self, led):
        self._pk_init()
        return hexrgb(self.pk_colors[led])

    def _pk_flush(self):
        client = getattr(self, "pk_client", None)
        if not self.pk_dirty or not client:
            return
        d, self.pk_dirty = self.pk_dirty, set()
        colors = list(self.pk_colors)

        def failed():
            self.pk_dirty |= d                   # not written: they go with the next write or the save

        def work():
            try:
                info = client.info()
                note = None
                if info["mode"] != info["effect_id"]:
                    client.mode(True)
                    note = "Per-key effect is ON (switched on automatically)."
                client.write(colors, d)
            except Exception:
                self._back.emit(failed)
                raise
            return note

        def done(note):
            if note:
                self.pk_text = note
                self.perkeyChanged.emit()
            if self.pk_autosave and self.via:
                t = self._timers.get("pksave")
                if t is None:
                    t = self._timers["pksave"] = QTimer(self)
                    t.setSingleShot(True)
                    t.timeout.connect(lambda: self.perkeySave(True))
                t.start(1500)

        self._run(work, done, "Writing the colours")

    @Slot()
    def perkeySave(self, quiet=False):
        self._pk_init()
        client = self.pk_client
        if not client:
            return
        self._pk_flush()
        self._run(lambda: client.save(), lambda _: (self.message.emit("Per-key colours saved.", True) if not quiet else None), "Saving the colours")

    @Slot()
    def perkeyRead(self):
        self._pk_init()
        client = self.pk_client
        if not client:
            return

        def done(r):
            self.pk_colors, self.pk_dirty = [tuple(c) for c in r], set()
            self.perkeyChanged.emit()
            self.message.emit("Colours read from the keyboard.", True)
        self._run(client.read_all, done, "Reading the colours")

    @Slot()
    def perkeyUseEffect(self):
        self._pk_init()
        client = self.pk_client
        if not client:
            return
        self._pk_flush()

        def done(_):
            self.pk_text = "Per-key effect is ON."
            self.perkeyChanged.emit()
        self._run(lambda: client.mode(True), done, "Selecting the per-key effect")

    @Property(int, constant=True)
    def ledCount(self):
        return P.LED_COUNT


    # ---- the keyboard's own settings (Tool page), backup and flash mode
    @Property("QStringList", constant=True)
    def usbRates(self):
        return [n for _, n in V.USB_RATES]

    @Property("QStringList", constant=True)
    def debounceModes(self):
        return [n for _, n in V.DEBOUNCE_MODES]

    @Property(int, constant=True)
    def deepSleepMax(self):
        return V.DEEP_SLEEP["max"]

    @Slot(result="QVariant")
    def toolState(self):
        t = getattr(self, "tool", None)
        if not t:
            return {"ok": False}
        return {"ok": True, "rate": dict(V.USB_RATES).get(t["usb_rate"], str(t["usb_rate"])),
                "mode": dict(V.DEBOUNCE_MODES).get(t["debounce_mode"], str(t["debounce_mode"])), "ms": t["debounce_ms"],
                "deepOk": bool(t.get("deep_sleep_min")), "deep": t.get("deep_sleep_min") or V.DEEP_SLEEP["default"],
                "timersOk": t.get("lights_s") is not None, "lights": t.get("lights_s") or V.TIMERS["lights_default_s"],
                "screen": t.get("screen_min") or 0, "dim": t.get("dim_s") or V.TIMERS["dim_default_s"]}

    @Slot("QVariant")
    def toolApply(self, v):
        v = v.toVariant() if hasattr(v, "toVariant") else v          # a QML object arrives as a QJSValue
        via = self.via
        if not via:
            return
        st = self.toolState()
        try:
            rate = {n: i for i, n in V.USB_RATES}[v["rate"]]
            mode = {n: i for i, n in V.DEBOUNCE_MODES}[v["mode"]]
            ms = max(0, min(255, int(v["ms"])))
            deep = max(1, min(V.DEEP_SLEEP["max"], int(v["deep"])))
            lights = max(1, min(255, round(int(v["lights"]) / V.TIMERS["lights_step_s"])))
            screen = max(0, min(V.TIMERS["screen_max_min"], int(v["screen"])))
            dim = max(1, min(V.TIMERS["dim_max_s"], int(v["dim"])))
        except (KeyError, ValueError, TypeError):
            self.message.emit("Choose valid values first.", False)
            return

        def work():
            via.tool_set(V.TOOL_USB_RATE, rate)
            via.tool_set(V.TOOL_DEBOUNCE_MODE, mode)
            via.tool_set(V.TOOL_DEBOUNCE_MS, ms)
            if st.get("deepOk"):
                via.tool_set(V.TOOL_DEEP_SLEEP, deep)
            if st.get("timersOk"):
                via.tool_set(V.TOOL_LIGHTS, lights)
                via.tool_set(V.TOOL_SCREEN, screen)
                via.tool_set(V.TOOL_DIM, dim)
            via.tool_save()
            return via.tool_get()

        def done(t):
            self.tool = t
            self.toolChanged.emit()
            self.message.emit("Keyboard settings saved.", True)
        self._run(work, done, "Saving the keyboard settings")

    @Slot(str)
    def backupExport(self, path):
        from urllib.parse import unquote
        from PySide6.QtCore import QUrl
        from openzoom_app import backup
        if path.startswith("file:"):
            path = QUrl(path).toLocalFile()
        via = self.via
        if not via:
            return

        def work():
            b = backup.make_backup(via, self.layers, self.lopts, self.enc)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(backup.dumps(b))
        self._run(work, lambda _: self.message.emit("Settings saved to %s" % path, True), "Saving the settings file")

    @Slot(str)
    def backupRestore(self, path):
        from PySide6.QtCore import QUrl
        from openzoom_app import backup
        if path.startswith("file:"):
            path = QUrl(path).toLocalFile()
        via = self.via
        if not via:
            return
        try:
            with open(path, encoding="utf-8") as fh:
                b = backup.loads(fh.read(), V.ROWS, V.COLS)
        except (OSError, ValueError) as e:
            self.message.emit("Cannot read that file: %s" % e, False)
            return
        keymap, layers = self.keymap, self.layers

        def done(changes):
            self.message.emit("Settings restored: " + (", ".join(changes) if changes else "nothing differed from the keyboard"), True)
            self.connect()
        self._run(lambda: backup.apply_backup(via, b, keymap, layers), done, "Restoring the settings")

    @Slot()
    def enterDfu(self):
        via = self.via
        if not via:
            return

        def done(_):
            self.message.emit("Flash mode requested. If the keyboard does not show as 2E3C:DF11, unplug and re-plug the cable.", True)
            self._close()
            self._set_state(False, "Flash mode requested")
        self._run(lambda: via.enter_dfu(), done, "Entering flash mode")
