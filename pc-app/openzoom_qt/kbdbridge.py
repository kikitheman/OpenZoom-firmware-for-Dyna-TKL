"""Keyboard pages backend for the GPU interface: one persistent VIA connection (the classic app's via.py, unchanged), every device call on
one worker thread, results back as signals. Lighting, lighting per layer, keymap and the keyboard's own settings live here."""
from openzoom_app import applog
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QObject, Property, QTimer, Signal, Slot

from openzoom_app import extras as X, keycodes as K, macros as M, screenflash, settings, via as V
from openzoom_app import kbd_layout
from openzoom_app import perkey as P
from . import keynames

OPTION_BITS = {"split_space": 0, "split_lshift": 1, "iso_enter": 2, "split_rshift": 3, "split_bspace": 4}
OPTION_MASK = sum(1 << b for b in OPTION_BITS.values())
PERKEY_EFFECT = 8           # ZD_PERKEY, see via.EFFECTS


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


# the names of the jobs that keep something on the keyboard (what= of _run)
RETRY_MS = 3000
SAVES = ("Saving", "Writing the key", "Writing the layout", "Putting", "Resetting", "Restoring", "Clearing", "Selecting")


class KeyboardBridge(QObject):
    profile_light = None          # the per-program engine (set by Services): it knows the user's own lighting while a program's is on
    connectionChanged = Signal()
    audioChanged = Signal()
    toolChanged = Signal()
    dataChanged = Signal()
    busyChanged = Signal()
    savingChanged = Signal()
    message = Signal(str, bool)            # text, ok
    edited = Signal()                      # something in the app is not on the keyboard yet
    _back = Signal(object)                 # run a callable on the UI thread

    def __init__(self, parent=None):
        super().__init__(parent)
        self._ex = ThreadPoolExecutor(max_workers=1, thread_name_prefix="oz-qt-kbd")
        self._back.connect(lambda fn: fn())
        self._logged = ""                  # what the log says instead of the message (_tell)
        self.message.connect(self._log_message)
        self.via = None
        self.transport = None
        self.layers = 0
        self.keymap = []
        self.enc = {}
        self.rgb = {"brightness": 0, "effect": 0, "speed": 0, "hue": 0, "sat": 0}
        self._rgb_out, self._rgb_sent, self._rgb_was, self._ll_out, self._ll_next, self._ll_sent = False, dict(self.rgb), 0, False, set(), None      # writes of the lights under way
        self.ll = [dict(on=False, effect=1, hue=0, sat=255, brightness=255) for _ in range(3)]
        self.ll_ok = True
        self.rgb_kept, self.ll_kept = dict(self.rgb), [dict(d) for d in self.ll]          # what the keyboard keeps without power
        self.first = None                  # (keymap, knob, board) when this app first saw the keyboard
        self.tool_draft, self.socd_draft, self.extras_kept, self.pk_kept = {}, None, None, None
        self.fw = ""
        self.opts = dict(settings.load().get("layout_opts", {}))
        self._connected = False
        self._busy = False
        self._saves = 0                    # jobs under way that keep something on the keyboard
        self._info = "Use the USB cable, then press Connect."
        self._pending = {}
        self._timers = {}
        self.open_fn = None                # tests inject (transport, via)
        self.backup_dir = lambda: screenflash.backup_dir()

    # ---- plumbing
    def _log_message(self, text, ok):
        applog.write("message", ("" if ok else "ERROR: ") + (self._logged or text))       # everything the window says about the keyboard

    def _tell(self, text, ok, logged):
        """A message that holds what the user typed or a path of theirs: the window shows it, the log gets the other text."""
        self._logged = logged
        try:
            self.message.emit(text, ok)
        finally:
            self._logged = ""

    def _run(self, work, done=None, what="Keyboard", quiet=False, failed=None):
        """work() on the worker thread; done(result) or failed() on the UI thread. Errors become a message (not for quiet background jobs)."""
        saves = not quiet and what.startswith(SAVES)
        if saves:
            self._saving(1)

        def go():
            start = time.perf_counter()
            took = lambda: "%d ms" % ((time.perf_counter() - start) * 1000)
            if not quiet:                       # the quiet ones repeat all the time: they appear when they fail
                applog.write("job", what + ": started")
            try:
                via = self.via if saves else None
                self._lamps(via, "saving")
                try:
                    r = work()
                finally:
                    if saves:
                        self._back.emit(lambda: self._saving(-1))
                        self._lamps(via, "done")
            except (V.TransportError, V.ViaError) as e:
                applog.write("job", "%s: FAILED%s: %s: %s" % (what, " (quiet)" if quiet else "", type(e).__name__, e), took())
                if not quiet:
                    self._back.emit(lambda err=e: self.message.emit("%s failed: %s" % (what, err), False))
                if failed:
                    self._back.emit(failed)
                return
            except Exception as e:
                applog.error("job", e)
                applog.write("job", "%s: FAILED%s: %r" % (what, " (quiet)" if quiet else "", e), took())
                if not quiet:
                    self._back.emit(lambda err=e: self.message.emit("%s failed: %r" % (what, err), False))
                if failed:
                    self._back.emit(failed)
                return
            if not quiet:
                applog.write("job", what + ": done", took())
            if done:
                self._back.emit(lambda: done(r))
        self._ex.submit(go)

    def read_again(self, read, done, what, tries=4):
        """A quiet read at the start of a connection. One lost answer must not leave a page without its settings until the next connection:
        it is asked for again while the same connection lasts."""
        via = self.via

        def failed():
            if tries > 1 and self.via is via:
                QTimer.singleShot(RETRY_MS, lambda: self.read_again(read, done, what, tries - 1) if self.via is via else None)
        self._run(read, lambda r: done(r) if self.via is via else None, what, quiet=True, failed=failed)

    @staticmethod
    def _lamps(via, what):
        """The three lamps on the keyboard do what the drawn ones do (Trio.qml), unless movement is switched off in the app."""
        if via is not None and settings.load().get("animations") is not False:
            via.lamps(what)

    def _saving(self, n):
        was, self._saves = self._saves > 0, self._saves + n
        if was != (self._saves > 0):
            self.savingChanged.emit()

    @Property(bool, notify=savingChanged)
    def saving(self):
        """Settings are on their way to the keyboard's memory (not: trying a light while a slider moves)."""
        return self._saves > 0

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
                self._lamps(via, "connecting")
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
                if self.profile_light:
                    self.profile_light.check_light_keys(via)
                r["rgb"] = via.rgb_get()
                r["tool"] = via.tool_get()
                r["damaged"] = getattr(via, "damaged_blocks", list)()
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
                self._lamps(via, "done")
                return r
            except Exception:
                self._lamps(via, "stopped")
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
            drafts = self._light_drafts()
            # what waits for Save belongs to this kind of keyboard only
            self._same_board = bool(self.keymap) and len(self.keymap) == len(r["keymap"]) and self.he_board == (r["tool"].get("charge_weak") is not None)
            self.transport, self.via, self.fw, self.layers = r["tr"], r["via"], r["fw"], r["layers"]
            self.keymap, self.enc, self.rgb = r["keymap"], r["enc"], r["rgb"]
            self.opts.update(unpack_options(r["lopts"]))
            settings.update(layout_opts=dict(self.opts))
            self.lopts, self.tool = r["lopts"], r["tool"]
            if not self._same_board:
                self.tool_draft = {}
            self.he_board = r["tool"].get("charge_weak") is not None
            self.toolChanged.emit()
            self.ll_ok = r["ll"] is not None
            self.tl_ok = r["tl"] is not None
            if r["ll"]:
                self.ll = r["ll"]
            self.rgb_kept = dict(self.rgb)
            own = self.profile_light.light_saved if self.profile_light else None
            if own:                                   # a program's lighting is still on the keyboard: show and keep the user's own
                self.rgb.update(own)
                self.rgb_kept = dict(self.rgb)
            self.ll_kept = [dict(d) for d in self.ll]
            if self._same_board:
                self._keep_light_drafts(drafts, own)
            if self.first is None or self.first[2] != self.he_board or len(self.first[0]) != len(self.keymap):
                self.first = [[list(row) for row in l] for l in self.keymap], dict(self.enc), self.he_board
            self._set_state(True, "Firmware %s, %d layers%s" % (self.fw, self.layers, " (Bluetooth)" if self.overRadio else ""))
            self.dataChanged.emit()
            self.afterConnect()
            if r.get("damaged"):
                self.message.emit("The keyboard found these settings damaged and set them back to their defaults: %s. Set them again and press "
                                  "Save, or restore a backup." % ", ".join(r["damaged"]), False)

        def fail(e):
            self._busy = False
            self.busyChanged.emit()
            self._set_state(False, "Connect failed: %s" % e)

        def go():
            applog.write("job", "Connecting: started")
            try:
                r = work()
            except Exception as e:
                applog.error("job", e)
                self._back.emit(lambda err=e: fail(err))
                return
            self._back.emit(lambda: done(r))
        self._ex.submit(go)

    def _light_drafts(self):
        """Lighting that is not saved yet -> ({name: (edit, saved)}, {layer: {name: (edit, saved)}})"""
        rgb = {k: (v, self.rgb_kept[k]) for k, v in self.rgb.items() if k in self.rgb_kept and v != self.rgb_kept[k]}
        ll = {i: {k: (v, kept[k]) for k, v in d.items() if v != kept[k]} for i, (d, kept) in enumerate(zip(self.ll, self.ll_kept))}
        return rgb, {i: d for i, d in ll.items() if d}

    def _keep_light_drafts(self, drafts, own):
        """After a new connection. The keyboard may still run an edit (only the link was lost), or have gone back to what it
        saved (it was switched off): either way the edit waits for Save as before. Anything else was changed on the keyboard
        meanwhile, and that counts."""
        rgb, layers = drafts
        for k, (edit, saved) in ({} if own else rgb).items():
            now = self.rgb.get(k)
            if now in (edit, saved):
                self.rgb_kept[k] = saved
                if now != edit:
                    self.setRgb(k, edit)
        for i, d in (layers.items() if self.ll_ok else ()):
            for k, (edit, saved) in d.items():
                now = self.ll[i][k]
                if now in (edit, saved):
                    self.ll_kept[i][k] = saved
                    if now != edit:
                        self.setLayerLight(i + 1, k, edit)

    def afterConnect(self):
        """The other keyboard pages load their data when the keyboard connects."""
        self._macros_read(fresh=False)
        self._extras_read(fresh=False)
        self.socdLoad()
        self.perkeyAttach()

    def _set_state(self, ok, text):
        applog.write("keyboard", ("connected%s: " % (" over Bluetooth" if self.overRadio else " by cable") if ok else "not connected: ") + str(text))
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

    he_board = False           # the keyboard connected last has our Hall Effect board; stays set after it is unplugged (see updatebridge)
    tl_ok = False              # the keyboard's firmware has the Theme picture effect
    themeFrames = None         # set in main.py: the LED frames of the last theme (ThemeBridge.lightFrames)

    @Property("QVariantList", notify=dataChanged)
    def effects(self):
        return [[i, n] for i, n in V.EFFECTS if (i != V.THEME_EFFECT or self.tl_ok) and (i <= 7 or not self.he_board)]

    @Slot(str, int)
    def setRgb(self, key, value):
        """Live change: shown at once, sent about 20 times a second while it is dragged, never more than one write under way."""
        value = max(0, min(255, int(value)))
        self._rgb_was = self.rgb[key]
        self.rgb[key] = value
        if self.profile_light:
            self.profile_light.own_light_changed(key, value)
        self.dataChanged.emit()
        if not self.via:
            return
        t = self._timers.get("rgb")
        if t is None:
            t = self._timers["rgb"] = QTimer(self)
            t.setSingleShot(True)
            t.setInterval(50)
            t.timeout.connect(self._flush_rgb)
        if not self._pending and not self._rgb_out:
            self._rgb_sent = dict(self.rgb, **{key: self._rgb_was})
        self._pending[key] = True
        if not self._rgb_out and not t.isActive():
            t.start()

    def _flush_rgb(self):
        keys, self._pending = list(self._pending), {}
        g = dict(self.rgb)
        via = self.via
        if not keys:
            return
        self._rgb_out = True

        def done(_):
            self._rgb_out, self._rgb_sent = False, g
            if self._pending:
                self._timers["rgb"].start()

        def failed():                              # back to what the keyboard last took
            self._rgb_out, self._pending = False, {}
            self.rgb.update(self._rgb_sent)
            self.dataChanged.emit()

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
        self._run(work, done, "Setting the lights", failed=failed)

    @Slot()
    def saveLighting(self):
        via = self.via
        if not via:
            return
        self._flush_rgb()                          # a value still waiting for its write goes first
        now = dict(self.rgb)
        profiles = self.profile_light

        def work():
            if profiles:
                profiles.check_light_keys(via)     # a lighting key may have ended the program's lighting
            if profiles and profiles.light_saved:  # a program's lighting is on: the user's own goes on the keyboard to be saved
                own = profiles.light_saved
                via.rgb_set("effect", own["effect"])
                via.rgb_set("color", own["hue"], own["sat"])
                via.rgb_set("brightness", own["brightness"])
            via.rgb_save()
            kept = via.rgb_get()                   # what the keyboard holds, not what was meant to get there
            if profiles and profiles.light_saved:
                profiles.light_applied = None      # the program's lighting comes back at the next look
            return kept

        def done(kept):
            self.rgb_kept = dict(now, **kept)
            differs = any(kept.get(k) != now.get(k) for k in ("effect", "hue", "sat", "brightness"))
            if differs and self.rgb == now and not self._pending:
                self.rgb = dict(self.rgb_kept)
            self.dataChanged.emit()
            self.message.emit("Saved, but the keyboard holds other values than were shown; they are shown now." if differs
                              else "Lighting saved on the keyboard.", not differs)
        self._run(work, done, "Saving the lighting")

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
        if self._ll_sent is None:
            self._ll_sent = [dict(x) for x in self.ll]
        d[key] = bool(value) if key == "on" else max(0, min(255, int(value)))
        self.dataChanged.emit()
        if not self.via:
            if not self._ll_out:                       # else the write under way still needs it
                self._ll_sent = None
            return
        self._ll_next.add(n)
        if not self._ll_out:
            self._ll_flush()

    def _ll_flush(self):
        """One write at a time: while it is under way only the newest state waits."""
        via, n = self.via, self._ll_next.pop()
        snap, self._ll_out = dict(self.ll[n - 1]), True

        def done(_):
            self._ll_out, self._ll_sent[n - 1] = False, snap
            if self._ll_next and self.via:
                self._ll_flush()
            else:
                self._ll_next, self._ll_sent = set(), None

        def failed():
            for x, was in zip(self.ll, self._ll_sent):
                x.update(was)
            self._ll_out, self._ll_next, self._ll_sent = False, set(), None
            self.dataChanged.emit()
        self._run(lambda: via.layerlight_set(n, snap), done, "Setting the lights of layer %d" % n, failed=failed)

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
                self.ll_kept = [dict(d) for d in v]
                self.message.emit("Read from the keyboard.", True)
            self.dataChanged.emit()
        self._run(lambda: via.layerlight_get(), done, "Reading layer lighting")

    @Slot()
    def saveSettings(self):
        via = self.via
        if not via:
            return
        now = [dict(d) for d in self.ll]
        waiting = {n: dict(self.ll[n - 1]) for n in self._ll_next}   # layer lights not sent yet go before the save
        self._ll_next.clear()

        def work():
            for n, d in sorted(waiting.items()):
                via.layerlight_set(n, d)
            via.tool_save()

        def done(_):
            self.ll_kept = now
            self.dataChanged.emit()
            self.message.emit("Saved on the keyboard.", True)
        self._run(work, done, "Saving")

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
        have = bool(self.keymap or self.enc)
        for i, k in enumerate(kbd_layout.build(options=self.opts, encoders=bool(self.enc) or not have)):
            r, c = k.cells[0]
            code = self.code(layer, r, c) if have else 0
            thru = layer > 0 and code == 1                  # does what the key does on the base layer
            out.append({"i": i, "x": k.x, "y": k.y, "w": k.w, "h": k.h, "kind": k.kind, "code": code,
                        "label": V.keycode_name(code) if have else "", "extra": len(k.cells) - 1, "thru": thru,
                        "cap": keynames.shown(V.keycode_name(self.code(0, r, c) if thru else code)) if have else keynames.printed((r, c)),
                        "changed": have and self._was(layer, r, c) != code,
                        "caption": ("knob left" if k.cells[0][1] == 0 else "knob right") if k.kind == "enc" else ""})
        return out

    @Property("QVariantList", constant=True)
    def layoutSize(self):
        return list(kbd_layout.total_size())

    def _cells(self, i):
        return kbd_layout.build(options=self.opts, encoders=bool(self.enc))[i].cells

    def _was(self, layer, r, c):
        """The code this key had when the app first saw the keyboard."""
        if self.first is None:
            return self.code(layer, r, c)
        km, enc, _ = self.first
        return enc.get((layer, c), self.code(layer, r, c)) if r == "enc" else km[layer][r][c]

    @Slot(int, int, result="QVariant")
    def describe(self, layer, i):
        """The chosen key: its own name, what it does (tap and hold), what it did when the app opened."""
        ks = kbd_layout.build(options=self.opts, encoders=bool(self.enc))
        if not 0 <= i < len(ks) or not self.keymap:
            return {}
        r, c = ks[i].cells[0]
        code, was = self.code(layer, r, c), self._was(layer, r, c)
        name = V.keycode_name(code)
        two = 0x2000 <= code < 0x5000 and " / " in name
        tap, hold = name.split(" / ", 1) if two else (name, "")
        return {"key": keynames.printed((r, c)), "tap": keynames.shown(tap) or tap, "tapName": tap, "hold": hold, "plain": code & 0xFF if two else code, "canHold": r != "enc" and (two or 4 <= code <= 0xFF),
                "code": "0x%04X" % code, "thru": layer > 0 and code == 1, "was": (keynames.shown(V.keycode_name(was)) or V.keycode_name(was)) if was != code else "",
                "wasCode": was, "knob": r == "enc" or ks[i].kind == "knob", "extra": len(ks[i].cells) - 1}

    @Slot(result="QVariantList")
    def changes(self):
        """What is different since the app first saw the keyboard: [{layer, i, key, was, now, wasCode}]"""
        out = []
        for i, k in enumerate(kbd_layout.build(options=self.opts, encoders=bool(self.enc)) if self.first else ()):
            r, c = k.cells[0]
            for l in range(self.layers):
                a, b = self._was(l, r, c), self.code(l, r, c)
                if a != b:
                    out.append({"layer": l, "i": i, "key": keynames.printed((r, c)), "was": keynames.shown(V.keycode_name(a)) or "None", "now": keynames.shown(V.keycode_name(b)) or "None", "wasCode": a})
        return sorted(out, key=lambda d: d["layer"])

    @Slot()
    def putAllBack(self):
        from openzoom_app import keymaphistory
        via, layers = self.via, self.layers
        if not via or not self.first:
            return
        v = {"keymap": self.first[0], "knob": {"%d,%d" % k: c for k, c in self.first[1].items()}}

        def done(n):
            self.message.emit("Keymap put back: %d change%s." % (n, "" if n == 1 else "s"), True)
            self.connect()
        self._run(lambda: keymaphistory.restore(via, v, layers), done, "Putting the keymap back")

    @Slot(result="QStringList")
    def hints(self):
        """Things in the keymap that cannot work the way they look."""
        import re
        if not self.keymap:
            return []
        self._macro_init(), self._extras_init()
        out = []
        cells = [k.cells[0] for k in kbd_layout.build(options=self.opts, encoders=bool(self.enc))]
        now = [[self.code(l, *rc) for rc in cells] for l in range(self.layers)]

        def reached(codes):
            return {int(m.group(1)) for c in codes for m in [re.search(r"(?:\(|Layer )(\d)\)?$", V.keycode_name(c))] if m}
        before = reached(self._was(l, *rc) for l in range(self.layers) for rc in cells)
        gone = sorted(before - reached(c for l in now for c in l) - {0})
        out += ["No key reaches %s any more." % ("the Fn layer" if l == 1 else "layer %d" % l) for l in gone]
        if self.macro_ok and self.macro_image:
            empty = sorted({c - V.MACRO_BASE for l in now for c in l if 0 <= c - V.MACRO_BASE < V.MACRO_COUNT and not self.scripts[c - V.MACRO_BASE].strip()} - {V.MACRO_COUNT - 1})
            out += ["Macro %d is on a key but has nothing in it." % n for n in empty]
        seen = {}
        for i, row in enumerate(self.extra_rows[X.COMBO]):
            pair = frozenset(x.strip().upper() for x in row[:2])
            if len(pair) == 2 and "" not in pair:
                if pair in seen:
                    out.append("Combos %d and %d use the same two keys." % (seen[pair], i))
                seen.setdefault(pair, i)
        on, _, pairs = self.socd_draft or self._socd_kept()
        names = {V.keycode_name(c).split(" / ")[0] for c in now[0]}
        if on:
            out += ["%s is in a key pair for games but not on the Base layer." % n for n in dict.fromkeys(x for p in pairs for x in p) if n != "(none)" and n not in names]
            twice = [x for p in pairs for x in p if x != "(none)"]
            out += ["%s is in two key pairs for games: only the first of them works." % n for n in dict.fromkeys(twice) if twice.count(n) > 1]
        return out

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
        return [{"label": n, "name": keynames.full(n), "code": c} for n, c in items if q in n.lower() or q in keynames.full(n).lower()]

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


    # ---- what the keyboard would forget, or does not have yet (see uxbridge.SyncState)
    def unsaved(self):
        """[(key, name)]"""
        if not self._connected:
            return []
        self._macro_init(), self._extras_init(), self._socd_init(), self._pk_init()
        d = self._tool_changed()
        socd = self.socd_draft is not None and self.socd_draft != self._socd_kept()
        all_ = [("rgb", "Key lights", self.rgb != self.rgb_kept), ("layers", "Lights per layer", self.ll != self.ll_kept),
                ("perkey", "Colours of single keys", self.pk_ok and self.pk_kept is not None and self.pk_colors != self.pk_kept),
                ("macros", "Macros", self.macro_ok and bool(self.macro_image) and self.scripts != M.unpack(self.macro_image, V.MACRO_COUNT)),
                ("extras", "Advanced keys", self.extras_kept is not None and self.extra_rows != self.extras_kept), ("socd", "Key pairs", self.socd_ok and socd),
                ("tool", ", ".join(n for n, ks in (("Speed", {"rate", "mode", "ms"}), ("Sleep times", {"lights", "screen", "dim"}), ("Deep sleep", {"deep"})) if ks & d), bool(d))]
        return [(k, n) for k, n, on in all_ if on]

    def keep(self, auto=False):
        """Save everything that waits. auto: by itself after a moment, so a half-made pair of keys is left alone."""
        for k, _ in self.unsaved():
            if k == "rgb":
                self.saveLighting()
            elif k == "layers":
                self.saveSettings()
            elif k == "perkey":
                self.perkeySave()
            elif k == "macros":
                self.macroSave(auto)
            elif k == "extras":
                self.extrasSave()
            elif k == "socd":
                on, mode, pairs = self.socd_draft
                if not auto or not on or all(("(none)" in p) == (p[0] == p[1]) for p in pairs):
                    self.socdApply(on, mode, pairs)
            elif k == "tool":
                self.toolApply(self.toolState())

    def forget(self):
        """Undo: back to what the keyboard keeps."""
        for k, _ in self.unsaved():
            if k == "rgb":
                for n, v in self.rgb_kept.items():
                    if self.rgb.get(n) != v:
                        self.setRgb(n, v)
            elif k == "layers":
                for i, d in enumerate(self.ll_kept):
                    if self.ll[i] != d:
                        self.ll[i] = dict(d)
                        self.setLayerLight(i + 1, "on", d["on"])
            elif k == "perkey":
                self.pk_dirty |= {i for i, c in enumerate(self.pk_kept) if c != self.pk_colors[i]}
                self.pk_colors = list(self.pk_kept)
                self._pk_flush()
                self.perkeyChanged.emit()
            elif k == "macros":
                self.scripts = M.unpack(self.macro_image, V.MACRO_COUNT)
                self._macro_count()
                self.macrosChanged.emit()
            elif k == "extras":
                self.extra_rows = {t: [list(r) for r in rows] for t, rows in self.extras_kept.items()}
                self.extrasChanged.emit()
            elif k == "socd":
                self.socd_draft = None
                self.socdChanged.emit()
            elif k == "tool":
                self.tool_draft = {}
                self.toolChanged.emit()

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
        self._macros_read(fresh=True)

    def _macros_read(self, fresh):
        """fresh: as the keyboard has them. Else (the keyboard connected again) what is edited here and not saved yet stays."""
        self._macro_init()
        via = self.via
        if not via:
            return

        def work():
            try:
                return via.macro_read()
            except V.ViaError:                       # a lost answer is something else: it says nothing about the firmware
                return None

        def done(img):
            if img is None:
                self.macro_ok, self.macro_note = False, "This firmware has no macro storage."
            else:
                was = M.unpack(self.macro_image, V.MACRO_COUNT) if self.macro_image and not fresh else self.scripts
                self.macro_ok, self.macro_image = True, img
                self.scripts = [t if self.scripts[i] == was[i] else self.scripts[i] for i, t in enumerate(M.unpack(img, V.MACRO_COUNT))]
                self._macro_count()
            self.macrosChanged.emit()
        if fresh:
            self._run(work, done, "Reading the macros")
        else:
            self.read_again(work, done, "Reading the macros")

    @Slot()
    def macroRefresh(self):
        """The page opens: read them again (Fn+M may have made one), unless something here is not saved yet."""
        self._macro_init()
        if self.via and self.macro_ok and self.macro_image and self.scripts == M.unpack(self.macro_image, V.MACRO_COUNT):
            self.macroLoad()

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

    @Slot()
    def macroSave(self, auto=False):
        self._macro_init()
        via = self.via
        if not via or not self.macro_image:
            return
        try:
            new = M.pack(self.scripts, len(self.macro_image))
        except M.MacroError as e:
            self._tell(("Not saved: %s" % e) if auto else str(e), False, "the macros were not saved, a step in them is not understood")
            return
        old, mine = self.macro_image, list(self.scripts)

        def work():
            now = via.macro_read()                     # Fn+M on the keyboard may have saved a macro meanwhile
            image = new
            if now != old:
                was, there = M.unpack(old, V.MACRO_COUNT), M.unpack(now, V.MACRO_COUNT)
                image = M.pack([there[i] if m == was[i] else m for i, m in enumerate(mine)], len(now))
            via.macro_write(now, image)
            return image

        def done(image):
            self.macro_image = image
            if image != new:
                self.scripts = [t if self.scripts[i] == mine[i] else self.scripts[i] for i, t in enumerate(M.unpack(image, V.MACRO_COUNT))]
            self._macro_count()
            self.macrosChanged.emit()
            self.message.emit("Macros saved.", True)
        self._run(work, done, "Saving the macros")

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
        self._extras_read(fresh=True)

    def _extras_read(self, fresh):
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
                kept, was = {t: [[]] * X.COUNT for t in self.extra_rows}, None if fresh else self.extras_kept
                for (t, i), d in data.items():
                    kept[t][i] = list(X.decode(t, d))
                    if was is None or self.extra_rows[t][i] == was[t][i]:       # not over an edit that waits
                        self.extra_rows[t][i] = list(kept[t][i])
                self.extras_kept = kept
            self.extrasChanged.emit()
        if fresh:
            self._run(work, done, "Reading the advanced keys")
        else:
            self.read_again(work, done, "Reading the advanced keys")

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
        self.edited.emit()

    @Slot()
    def extrasSave(self):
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
                    self._tell("%s, row %d: %s" % (title, i, e), False, "%s, row %d is not understood" % (title, i))
                    return

        def work():
            for t, i, d in out:
                via.extras_set(t, i, d)
            via.tool_save()
        now = {t: [list(r) for r in rows] for t, rows in self.extra_rows.items()}

        def done(_):
            self.extras_kept = now
            self.edited.emit()
            self.message.emit("Advanced keys saved.", True)
        self._run(work, done, "Saving the advanced keys")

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
        on, mode, pairs = self.socd_draft or self._socd_kept()
        return {"enabled": on, "mode": mode, "pairs": pairs}

    def _socd_kept(self):
        self._socd_init()
        by = {v: n for v, n in self.SOCD_KEYS}
        names = [["(none)" if not a else by.get(a, "(none)"), "(none)" if not b else by.get(b, "(none)")] for a, b in self.socd["pairs"]]
        mode = dict(V.SOCD["modes"]).get(self.socd["mode"] or 1, V.SOCD["modes"][1][1])
        return self.socd["enabled"], mode, names

    @Slot()
    def socdLoad(self):
        self._socd_init()
        via = self.via
        if not via:
            return

        def work():
            return via.socd_get()                    # None: this firmware has none

        def done(cfg):
            self.socd_ok = cfg is not None
            if cfg:
                self.socd = {"mode": cfg["mode"], "enabled": cfg["enabled"], "pairs": [tuple(p) if all(p) else (0, 0) for p in cfg["pairs"]]}
            self.socdChanged.emit()
        self.read_again(work, done, "Reading the key pairs")

    @Slot(bool, str, "QVariantList")
    def socdEdit(self, enabled, mode, pairs):
        """An edit on the page; it goes to the keyboard with Save (or by itself, see keep)."""
        self.socd_draft = bool(enabled), str(mode), [[str(x) for x in p] for p in pairs]
        self.socdChanged.emit()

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
        draft = self.socd_draft

        def work():
            via.socd_set(m, bool(enabled), codes)
            via.tool_save()

        def done(_):
            self.socd = {"mode": m, "enabled": bool(enabled), "pairs": codes}
            if self.socd_draft == draft:                      # else it was edited meanwhile: that waits for the next save
                self.socd_draft = None
            self.socdChanged.emit()
            self.message.emit("Key pairs saved.", True)
        self._run(work, done, "Saving the key pairs")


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
        edits = []                                         # colours that wait for Save, see _keep_light_drafts
        if self.pk_kept is not None and getattr(self, "_same_board", True):
            edits = [(i, e, k) for i, (e, k) in enumerate(zip(self.pk_colors, self.pk_kept)) if e != k]
        self.pk_client, self.pk_ok, self.pk_colors = client, True, [tuple(c) for c in colors]
        self.pk_kept = list(self.pk_colors)
        for i, edit, saved in edits:
            if self.pk_colors[i] in (edit, saved):
                self.pk_kept[i] = saved
                if self.pk_colors[i] != edit:
                    self.pk_colors[i] = edit
                    self.pk_dirty.add(i)
        self._pk_flush()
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
            out.append({"x": k.x, "y": k.y, "w": k.w, "h": k.h, "leds": list(leds), "label": V.keycode_name(code) if self.keymap else "", "cap": keynames.shown(V.keycode_name(code)) if self.keymap else keynames.printed((r, c)),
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
        if not t.isActive():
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
                self._pk_on(note)

        self._run(work, done, "Writing the colours")

    @Slot()
    def perkeySave(self):
        self._pk_init()
        client = self.pk_client
        if not client:
            return
        self._pk_flush()
        now = list(self.pk_colors)

        def done(_):
            self.pk_kept = now
            self.perkeyChanged.emit()
            self.message.emit("Colours of single keys saved.", True)
        self._run(lambda: client.save(), done, "Saving the colours")

    def _pk_on(self, text):
        """The keyboard runs (and keeps) the per-key effect now."""
        self.pk_text = text
        self.rgb["effect"] = self.rgb_kept["effect"] = PERKEY_EFFECT
        self.perkeyChanged.emit()
        self.dataChanged.emit()

    @Slot()
    def perkeyRead(self):
        self._pk_init()
        client = self.pk_client
        if not client:
            return

        def done(r):
            self.pk_colors, self.pk_dirty = [tuple(c) for c in r], set()
            self.pk_kept = list(self.pk_colors)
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

        self._run(lambda: client.mode(True), lambda _: self._pk_on("Per-key effect is ON."), "Selecting the per-key effect")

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
        d = self._tool_kept()
        return {**d, **self.tool_draft} if d["ok"] else d

    def _tool_changed(self):
        d = self._tool_kept()
        return {k for k, v in self.tool_draft.items() if d.get(k) != v}

    @Slot(str, "QVariant")
    def toolEdit(self, key, value):
        """rate, mode, ms, deep, lights, screen or dim: goes to the keyboard with Save."""
        self.tool_draft[key] = value if isinstance(value, str) else int(value)
        self.toolChanged.emit()

    def _tool_kept(self):
        t = getattr(self, "tool", None)
        if not t:
            return {"ok": False}
        return {"ok": True, "rateOk": t["usb_rate"] is not None, "chargeOk": t.get("charge_weak") is not None, "charge": bool(t.get("charge_weak")),
                "rate": dict(V.USB_RATES).get(t["usb_rate"], str(t["usb_rate"])),
                "mode": dict(V.DEBOUNCE_MODES).get(t["debounce_mode"], str(t["debounce_mode"])), "ms": t["debounce_ms"] or 0,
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

        draft = dict(self.tool_draft)

        def done(t):
            self.tool = t                                 # what was edited while this was on its way waits for the next save
            self.tool_draft = {k: x for k, x in self.tool_draft.items() if k not in draft or draft[k] != x}
            self.toolChanged.emit()
            self.message.emit("Keyboard settings saved.", True)
        self._run(work, done, "Saving the keyboard settings")

    @Slot(bool)
    def setChargeWeak(self, on):
        """Hall Effect board: charge from weak USB ports with the key lights off, or from strong ports only. Applied and saved at once."""
        via = self.via
        if not via or not self.toolState().get("chargeOk"):
            return

        def work():
            via.tool_set(V.TOOL_CHARGE_WEAK, int(on))
            via.tool_save()
            return via.tool_get()

        def done(t):
            self.tool = t
            self.toolChanged.emit()
            self.message.emit("Charging setting saved.", True)
        self._run(work, done, "Saving the charging setting")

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
            b = backup.read(via)
            backup.save(b, path)
            return backup.missing(b)

        def done(no):
            text = "Settings saved to %s." + ((" NOT in the file: %s. %s" % (", ".join(no), "Use the USB cable to save the macros too."
                                               if self.overRadio else "This firmware does not have them.")) if no else "")
            self._tell(text.replace("%s", path, 1), not no, text.replace("%s", "<path>", 1))
        self._run(work, done, "Saving the settings file")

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
            self._tell("Cannot read that file: %s" % e, False, "cannot read the settings file (%s)" % type(e).__name__)
            return
        layers, no, folder = self.layers, [], self.backup_dir()

        def work():
            before, _ = backup.save_auto(via, folder)          # the way back from a wrong file
            return before, backup.apply_backup(via, b, via.read_keymap(layers), layers, skipped=no)

        def done(r):
            before, changes = r
            text = "Settings restored: %s.%s The settings from before are in " % (
                ", ".join(changes) if changes else "nothing differed from the keyboard",
                " NOT restored: %s%s." % (", ".join(no), " (use the USB cable)" if self.overRadio else "") if no else "")
            self._tell(text + before, not no, text + "<path>")
            if backup.RECONNECT in changes:
                QTimer.singleShot(3000, self.connect)
            else:
                self.connect()
        self._run(work, done, "Restoring the settings")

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
