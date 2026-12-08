"""Keyboard tab: keymap, lighting and Tool settings over USB (VIA raw HID).

Every write happens only on a button press. Controls are labelled with how they were verified:
all of them are "from firmware source" until the owner has tested them on hardware.
"""
import tempfile
import threading
import time
import tkinter as tk
from tkinter import messagebox, ttk

from . import via as V
from . import settings, theme
from .kbd_layout import OPTION_NAMES
from .colorwheel import hex_color
from .autoconnect import Watcher, next_action
from .perkey import PerKeyClient

# VIA layout-options bits (VIA packs the LAST label of via.json at bit 0):
OPTION_BITS = {"split_space": 0, "split_lshift": 1, "iso_enter": 2, "split_rshift": 3, "split_bspace": 4}
OPTION_MASK = sum(1 << b for b in OPTION_BITS.values())


def pack_options(opts):
    return sum(1 << b for k, b in OPTION_BITS.items() if opts.get(k))


def unpack_options(value):
    return {k: bool(value >> b & 1) for k, b in OPTION_BITS.items()}


SRC_NOTE = "Checked against the firmware source only; not yet tested on hardware."


class KeyboardTab(ttk.Frame):
    def __init__(self, master, set_status, connect=None):
        super().__init__(master, padding=16)
        self.set_status = set_status
        self.connect_fn = connect  # () -> Transport or None; injectable for tests
        self.via = None
        self.transport = None
        self.layers = 0
        self.keymap = []
        self.enc = {}  # (layer, clockwise) -> code
        self.opts = dict(settings.load().get("layout_opts", {}))
        self.layer = tk.IntVar(value=0)
        self._rgb_job = None
        self._busy, self._next_try, self._conn_time = False, 0.0, 0.0
        self.auto_connect = bool(settings.get("auto_connect"))
        self.on_connected = None  # callback: the keyboard was just connected (gui wires the screen time sync)

        top = ttk.Frame(self)
        top.pack(fill="x")
        self.state = ttk.Label(top, text="", font=theme.font(15, True))
        self.state.pack(side="left")
        ttk.Button(top, text="Connect / refresh", command=self.connect).pack(side="right")
        self.info = ttk.Label(self, text="", foreground="gray")
        self.info.pack(anchor="w", pady=(2, 8))

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True)
        self._build_keymap()
        self._build_rgb()
        self._build_tool()
        self._enable(False)
        self.state.config(text="Not connected")
        self.watcher = Watcher(self._probe)
        if self.auto_connect:
            self.info.config(text="Use the USB cable. The app connects by itself when the keyboard is plugged in.")
            self.watcher.start()
        else:
            self.info.config(text="Use the USB cable. Press Connect / refresh.")
        self._tick_job = self.after(500, self._watch_tick)

    # ---------------------------------------------------------------- connect
    def _enable(self, on):
        self.wheel.enabled = on
        for w in self._writers:
            try:
                w.config(state="normal" if on else "disabled")
            except tk.TclError:
                pass

    def connect(self):
        """Manual connect/refresh (button). The HID work runs on a worker thread; the UI stays responsive."""
        self._start_connect()

    def _probe(self):
        if self.connect_fn:
            return True
        from . import hid
        return bool(hid.find_raw_path())

    def _start_connect(self):
        if self._busy:
            return
        self._busy = True
        self._close()
        self._enable(False)
        self.state.config(text="Connecting...")
        self.set_status("Connecting", "Looking for the keyboard...")
        box = {}

        def work():
            try:
                box["r"] = self._do_connect()
            except Exception as e:  # reported on the UI thread
                box["e"] = e
            box["done"] = True
        threading.Thread(target=work, daemon=True, name="hid-connect").start()
        self.after(40, self._poll_connect, box)

    def _do_connect(self):
        """Worker thread: open the device and read everything (reads only). Returns a dict or None if not found."""
        if self.connect_fn:
            tr = self.connect_fn()
        else:
            from . import hid
            path = hid.find_raw_path()
            tr = hid.Transport(path) if path else None
        if tr is None:
            return None
        try:
            via = V.Via(tr)
            r = {"transport": tr, "via": via, "pv": via.protocol_version(), "fw": via.firmware_version()}
            r["layers"] = max(1, min(8, via.layer_count()))
            r["keymap"] = via.read_keymap(r["layers"])
            r["enc"] = self._read_encoders(via, r["layers"])
            r["lopts"] = via.layout_options()
            r["rgb"] = via.rgb_get()
            r["tool"] = via.tool_get()
            r["kcv"] = via.keycodes_version() & 0xFF
            return r
        except Exception:
            try:
                tr.close()
            except Exception:
                pass
            raise

    def _poll_connect(self, box):
        if not box.get("done"):
            self.after(40, self._poll_connect, box)
            return
        self._busy = False
        self._next_try = time.monotonic() + 3.0  # back-off before the auto-connector tries again
        e = box.get("e")
        if isinstance(e, V.TransportError):
            self._fail(str(e))
            return
        if isinstance(e, V.ViaError):
            self._fail("Keyboard found but did not answer correctly: %s" % e)
            return
        if e is not None:
            self._fail("Unexpected error: %r" % (e,))
            return
        r = box.get("r")
        if r is None:
            self._fail("Keyboard not found. Connect it with the USB cable (Bluetooth and 2.4 GHz cannot be configured).")
            return
        self.transport, self.via = r["transport"], r["via"]
        self._conn_time = time.monotonic()
        self.layers, self.keymap, self.enc, self.lopts, self.rgb, self.tool = (
            r["layers"], r["keymap"], r["enc"], r["lopts"], r["rgb"], r["tool"])
        self.state.config(text="Connected (USB)")
        self.info.config(text="VIA protocol 0x%04X, firmware value 0x%08X, %d layers, keycodes %s"
                         % (r["pv"], r["fw"], self.layers, "0.0.%d" % r["kcv"]))
        self.set_status("Idle", "Keyboard connected")
        self.opts = unpack_options(self.lopts)  # firmware value wins
        for k, v in self.opt_vars.items():
            v.set(self.opts[k])
        self.view.set_options(self.opts)
        self.perkey.view.set_options(self.opts)
        self._enable(True)
        self._draw_keys()
        if getattr(self.via, "t", None) is not None:
            self.perkey.attach(PerKeyClient(self.via.t))
        self._load_rgb()
        self._load_tool()
        if self.on_connected:
            self.on_connected()

    # ---------------------------------------------------------------- auto-connect
    def set_auto_connect(self, on):
        self.auto_connect = bool(on)
        if on:
            self.watcher.start()
        else:
            self.watcher.stop()

    def _watch_tick(self):
        try:
            # the watcher result can be up to 2 s old: do not call a just-made connection "unplugged"
            seen = (self.watcher.present or time.monotonic() - self._conn_time < 3.5 or not self.watcher.running)                 if self.via is not None else self.watcher.present
            act = next_action(self.auto_connect, seen, self.via is not None, self._busy)
            if act == "connect" and time.monotonic() >= self._next_try:
                self._start_connect()
            elif act == "disconnect":
                self._fail("Keyboard unplugged. It reconnects by itself when plugged in again."
                           if self.auto_connect else "Keyboard unplugged. Press Connect / refresh after plugging it in.")
                self.set_status("Idle", "Keyboard disconnected")
        finally:
            self._tick_job = self.after(1000, self._watch_tick)

    def destroy(self):
        self.watcher.stop()
        if getattr(self, "_tick_job", None):
            self.after_cancel(self._tick_job)
        super().destroy()

    @staticmethod
    def _read_encoders(via, layers):
        out = {}
        for l in range(layers):
            for cw in (0, 1):
                try:
                    out[(l, cw)] = via.get_encoder(l, 0, cw)
                except V.ViaError:
                    return {}  # firmware without dynamic encoders
        return out

    def _perkey_label(self, cell):
        return V.keycode_name(self._code(0, *cell)) if self.keymap else ""

    def _fail(self, msg):
        self.perkey.detach()
        self._close()
        self.state.config(text="Keyboard not connected")
        self.info.config(text=msg)
        self._enable(False)

    def _close(self):
        if self.transport:
            try:
                self.transport.close()
            except Exception:
                pass
        self.transport = self.via = None

    def _do(self, fn, what):
        try:
            return fn()
        except (V.TransportError, V.ViaError) as e:
            messagebox.showerror("Keyboard", "%s failed:\n%s" % (what, e))
            return None

    # ---------------------------------------------------------------- keymap
    def _build_keymap(self):
        from .kbd_view import KeyboardView
        f = ttk.Frame(self.nb, padding=10)
        self.nb.add(f, text="Keymap")
        self._writers = []
        f.columnconfigure(0, weight=1)
        f.rowconfigure(0, weight=1)
        left = ttk.Frame(f)
        left.grid(row=0, column=0, sticky="nsew")
        left.rowconfigure(1, weight=1)
        left.columnconfigure(0, weight=1)
        self.layer_row = ttk.Frame(left)
        self.layer_row.grid(row=0, column=0, sticky="w", pady=(0, 6))
        self.opt_vars = {}
        opt = ttk.Frame(left)
        opt.grid(row=0, column=0, sticky="e")
        self._opt_frame, self._opt_cols, self._opt_btns = opt, 0, []
        for key, label in OPTION_NAMES:
            v = tk.BooleanVar(value=bool(self.opts.get(key)))
            self.opt_vars[key] = v
            self._opt_btns.append(ttk.Checkbutton(opt, text=label, variable=v, command=lambda k=key: self._opt_changed(k)))
        left.bind("<Configure>", lambda e: self._lazy("optflow", self._flow_options, left))
        self.view = KeyboardView(left, self.pick, lambda cell: self._code(self.layer.get(), *cell),
                                 theme.get_theme())
        self.view.set_options(self.opts)
        self.view.grid(row=1, column=0, sticky="nsew")
        info = ttk.Frame(left, style="Card.TFrame", padding=10)
        info.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        self.sel_lbl = ttk.Label(info, text="Click a key on the keyboard, then click a code in the list.",
                                 font=theme.font(15, True))
        self.sel_lbl.pack(side="left")
        self.applied = tk.Label(info, text="", fg="white", bg="#5b6470", font=theme.font(12, True), padx=8)
        r = ttk.Button(info, text="Reset keymap to firmware defaults", command=self.reset_keymap)
        r.pack(side="right")
        self._writers.append(r)
        self.note_lbl = ttk.Label(left, text="Key map from firmware keyboard.json; key sizes and knob/screen position approximate. Not yet hardware-tested.",
                                  foreground="gray", justify="left")
        self.note_lbl.grid(row=3, column=0, sticky="w", pady=(4, 0))

        right = ttk.Frame(f, style="Card.TFrame", padding=10)
        right.grid(row=0, column=1, sticky="ns", padx=(12, 0))
        f.columnconfigure(1, minsize=230)
        ttk.Label(right, text="Key codes", font=theme.font(17, True)).pack(anchor="w")
        self.cats = V.categories()
        self.cat = tk.StringVar(value="Basic")
        cb = ttk.Combobox(right, textvariable=self.cat, values=["All"] + list(self.cats), state="readonly", width=24)
        cb.pack(fill="x", pady=4)
        cb.bind("<<ComboboxSelected>>", lambda e: self._filter())
        self.search = tk.StringVar()
        self.search.trace_add("write", lambda *a: self._filter())
        ttk.Entry(right, textvariable=self.search).pack(fill="x", pady=(0, 4))
        lf = ttk.Frame(right)
        lf.pack(fill="both", expand=True)
        self.lb = tk.Listbox(lf, width=22, exportselection=False, activestyle="none", relief="flat",
                             font=theme.font(13))
        sb = ttk.Scrollbar(lf, command=self.lb.yview)
        self.lb.config(yscrollcommand=sb.set)
        self.lb.pack(side="left", fill="both", expand=True)
        sb.pack(side="left", fill="y")
        self.lb.bind("<<ListboxSelect>>", lambda e: self.assign())
        self._filter()

    def _filter(self):
        q = self.search.get().lower()
        items = [e for v in self.cats.values() for e in v] if self.cat.get() == "All" else self.cats.get(self.cat.get(), [])
        self.shown = [(n, c) for n, c in items if q in n.lower()]
        self.lb.delete(0, "end")
        for n, c in self.shown:
            self.lb.insert("end", "%s    0x%04X" % (n, c))

    def _opt_changed(self, key):
        self.opts[key] = self.opt_vars[key].get()
        settings.update(layout_opts=dict(self.opts))
        self.view.set_options(self.opts)
        self.perkey.view.set_options(self.opts)
        if self.via:  # all five options live in the keyboard (via.json layout options)
            def go():
                cur = self.via.layout_options()
                self.via.set_layout_options((cur & ~OPTION_MASK) | pack_options(self.opts))
                return True
            self._do(go, "Writing the layout option")

    def _code(self, layer, r, c):
        if r == "enc":
            return self.enc.get((layer, c), 0)
        try:
            return self.keymap[layer][r][c]
        except IndexError:
            return 0

    def _draw_keys(self):
        for w in self.layer_row.winfo_children():
            w.destroy()
        ttk.Label(self.layer_row, text="Layer").pack(side="left", padx=(0, 8))
        for i in range(self.layers):
            ttk.Radiobutton(self.layer_row, text=str(i), variable=self.layer, value=i, style="Pill.TRadiobutton",
                            command=self._layer_changed).pack(side="left", padx=3)
        self.layer.set(0)
        self.view.selected = None
        self.view.redraw()

    def _layer_changed(self):
        self.view.redraw()
        if self.view.selected:
            self.pick(self.view.selected)

    def pick(self, key):
        L = self.layer.get()
        r, c = key.cells[0]
        if r == "enc":
            code = self._code(L, r, c)
            self.sel_lbl.config(text="Layer %d, knob %s: %s  0x%04X" % (L, "up/right (clockwise)" if c else "down/left (counter-clockwise)", V.keycode_name(code), code))
            return
        extra = "  (+%d more switch positions)" % (len(key.cells) - 1) if len(key.cells) > 1 else ""
        self.sel_lbl.config(text="Layer %d, key (%d,%d): %s  0x%04X%s" % (
            L, r, c, V.keycode_name(self._code(L, r, c)), self._code(L, r, c), extra))

    def assign(self):
        if not self.lb.curselection():
            return
        key = self.view.selected
        if key is None or self.via is None:
            if self.via is not None:
                messagebox.showinfo("Keymap", "Click a key on the keyboard first.")
            self.lb.selection_clear(0, "end")
            return
        name, code = self.shown[self.lb.curselection()[0]]
        L = self.layer.get()

        def go():
            for (r, c) in key.cells:
                if r == "enc":
                    self.via.set_encoder(L, 0, bool(c), code)
                    self.enc[(L, c)] = self.via.get_encoder(L, 0, bool(c))
                    continue
                self.via.set_keycode(L, r, c, code)
                self.keymap[L][r][c] = self.via.get_keycode(L, r, c)
            return True
        ok = self._do(go, "Writing the key")
        self.lb.selection_clear(0, "end")
        if ok:
            self.view.flash.update(key.cells)
            self._chip("Applied to keyboard", "#15803d")
            self.set_status("Done", "Key written")
        else:
            self._chip("Not applied", "#b91c1c")
        self.view.redraw()
        self.pick(key)

    def _chip(self, text, bg):
        self.applied.config(text=text, bg=bg)
        self.applied.pack(side="left", padx=10)

    def reset_keymap(self):
        if not messagebox.askyesno("Reset keymap", "Restore ALL layers to the keymap built into the firmware?"):
            return

        def go():
            self.via.reset_keymap()
            self.keymap = self.via.read_keymap(self.layers)
            self.enc = self._read_encoders(self.via, self.layers)
            return True
        if self._do(go, "Resetting the keymap"):
            self.view.flash.clear()
            self.view.redraw()
            self._chip("Reset to firmware defaults", "#15803d")

    # ---------------------------------------------------------------- RGB
    def _build_rgb(self):
        from .colorwheel import ColorWheel
        outer = ttk.Frame(self.nb, padding=6)
        self.nb.add(outer, text="Lighting")
        self.light_nb = ttk.Notebook(outer)
        self.light_nb.pack(fill="both", expand=True)
        f = ttk.Frame(self.light_nb, padding=16)
        self.light_nb.add(f, text="Effects")
        f.columnconfigure(0, weight=3, minsize=300)
        f.columnconfigure(1, weight=2, minsize=200)
        f.rowconfigure(1, weight=1)
        self.rgb_note = ttk.Label(f, text="Live changes; press Save to keep them after unplugging. " + SRC_NOTE
                                  + " Effect numbering is derived from the firmware's enabled effects.", foreground="gray",
                                  wraplength=600, justify="left")
        self.rgb_note.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        f.bind("<Configure>", lambda e: self._lazy("rgbw", lambda: self.rgb_note.config(wraplength=max(200, f.winfo_width() - 40)), ms=60))
        ctl = ttk.Frame(f)
        ctl.grid(row=1, column=0, sticky="new", padx=(0, 16))
        ctl.columnconfigure(1, weight=1)
        self.v_eff = tk.StringVar()
        ttk.Label(ctl, text="Effect").grid(row=0, column=0, sticky="w", pady=4)
        cb = ttk.Combobox(ctl, textvariable=self.v_eff, values=[n for _, n in V.EFFECTS], state="readonly", width=24)
        cb.grid(row=0, column=1, columnspan=2, sticky="ew", padx=(12, 0), pady=4)
        cb.bind("<<ComboboxSelected>>", lambda e: self._send_effect())
        self.vars, self.spins = {}, {}
        ws = [cb]
        for i, (key, label) in enumerate((("brightness", "Brightness"), ("speed", "Speed"), ("sat", "Saturation"), ("hue", "Hue (0-255)")), 1):
            v = tk.IntVar(value=0)
            self.vars[key] = v
            ttk.Label(ctl, text=label).grid(row=i, column=0, sticky="w", pady=4)
            if key != "hue":  # hue is picked on the wheel; the number box gives exact entry
                s = ttk.Scale(ctl, from_=0, to=255, variable=v, command=lambda _=None, k=key: self._rgb_changed(k))
                s.grid(row=i, column=1, sticky="ew", padx=12, pady=4)
                ws.append(s)
            sp = ttk.Spinbox(ctl, from_=0, to=255, width=5, command=lambda k=key: self._from_spin(k))
            sp.grid(row=i, column=2 if key != "hue" else 1, sticky="w" if key == "hue" else "e", padx=(12, 0) if key == "hue" else 0, pady=4)
            sp.bind("<Return>", lambda e, k=key: self._from_spin(k))
            sp.bind("<FocusOut>", lambda e, k=key: self._from_spin(k))
            self.spins[key] = sp
            ws.append(sp)
        ttk.Label(ctl, text="Colour").grid(row=5, column=0, sticky="w", pady=4)
        self.swatch = tk.Frame(ctl, height=28, highlightthickness=1, highlightbackground=theme.colors()["border"])
        self.swatch.grid(row=5, column=1, columnspan=2, sticky="ew", padx=(12, 0), pady=4)
        sv = ttk.Button(ctl, text="Save lighting to keyboard", style="Accent.TButton", command=self.rgb_save)
        sv.grid(row=6, column=0, columnspan=3, sticky="w", pady=14)
        self.wheel = ColorWheel(f, self._wheel_picked, bg=theme.colors()["bg"])
        self.wheel.grid(row=1, column=1, sticky="nsew")
        self._writers += ws + [sv]
        from .perkey_tab import PerKeyPanel
        self.perkey = PerKeyPanel(self.light_nb, self._perkey_label, self.set_status)
        self.light_nb.add(self.perkey, text="Per-key colours")

    def _flow_options(self, left):
        """Layout toggles: one row if the width allows it, otherwise wrap onto several rows."""
        self.sel_lbl.config(wraplength=max(150, left.winfo_width() - 330))
        self.note_lbl.config(wraplength=max(150, left.winfo_width()))
        n = 5 if left.winfo_width() >= 1000 else 3 if left.winfo_width() >= 650 else 2
        if n == self._opt_cols:
            return
        self._opt_cols = n
        for i, b in enumerate(self._opt_btns):
            b.grid(row=i // n, column=i % n, padx=6, sticky="w")

    def _lazy(self, key, fn, *a, ms=80):
        jobs = self.__dict__.setdefault("_jobs", {})
        if key in jobs:
            self.after_cancel(jobs[key])
        jobs[key] = self.after(ms, lambda: (jobs.pop(key, None), fn(*a)))

    def _load_rgb(self):
        r = self.rgb
        names = dict(V.EFFECTS)
        self.v_eff.set(names.get(r["effect"], "Effect %d" % r["effect"]))
        self._loading = True
        for k in self.vars:
            self.vars[k].set(r[k])
            self.spins[k].set(r[k])
        self._loading = False
        self._sync_wheel()

    def _wheel_picked(self, hue, sat):
        """Wheel click/drag: same debounced VIA colour write as the number boxes."""
        if not self.via:
            return
        self._loading = True  # set the boxes without sending each one
        self.vars["hue"].set(hue)
        self.vars["sat"].set(sat)
        self.spins["hue"].set(hue)
        self.spins["sat"].set(sat)
        self._loading = False
        self._sync_wheel()
        if self._rgb_job:
            self.after_cancel(self._rgb_job)
        self._rgb_job = self.after(120, self._send_rgb, "hue")

    def _sync_wheel(self):
        h, s = int(float(self.vars["hue"].get())), int(float(self.vars["sat"].get()))
        self.wheel.set(h, s)
        self.swatch.config(bg=hex_color(h, s))

    def _from_spin(self, key):
        try:
            v = max(0, min(255, int(float(self.spins[key].get()))))
        except ValueError:
            v = int(float(self.vars[key].get()))
        self.spins[key].set(v)
        if v != int(float(self.vars[key].get())):
            self.vars[key].set(v)
            self._rgb_changed(key)
        elif not getattr(self, "_loading", False):
            self._rgb_changed(key)

    def _send_effect(self):
        n = {name: i for i, name in V.EFFECTS}[self.v_eff.get()]
        self._do(lambda: self.via.rgb_set("effect", n), "Setting the effect")

    def _rgb_changed(self, key):
        if getattr(self, "_loading", False) or not self.via:
            return
        v = max(0, min(255, int(round(float(self.vars[key].get())))))
        if str(self.spins[key].get()) != str(v):
            self.spins[key].set(v)
        self._sync_wheel()
        if self._rgb_job:
            self.after_cancel(self._rgb_job)
        self._rgb_job = self.after(120, self._send_rgb, key)

    def _send_rgb(self, key):
        g = {k: int(float(v.get())) for k, v in self.vars.items()}
        if key == "brightness":
            self._do(lambda: self.via.rgb_set("brightness", g["brightness"]), "Setting brightness")
        elif key == "speed":
            self._do(lambda: self.via.rgb_set("speed", g["speed"]), "Setting speed")
        else:
            self._do(lambda: self.via.rgb_set("color", g["hue"], g["sat"]), "Setting colour")

    def rgb_save(self):
        if self._do(lambda: (self.via.rgb_save(), True)[1], "Saving lighting"):
            self.set_status("Done", "Lighting saved")

    # ---------------------------------------------------------------- Tool
    def _build_tool(self):
        f = ttk.Frame(self.nb, padding=16)
        self.nb.add(f, text="Tool")
        ttk.Label(f, text="Debounce applies at once. A new USB rate applies after re-plugging the cable. " + SRC_NOTE,
                  foreground="gray", wraplength=700).pack(anchor="w", pady=(0, 10))
        self.t_rate, self.t_mode, self.t_ms = tk.StringVar(), tk.StringVar(), tk.IntVar(value=5)
        ws = []
        for label, var, vals in (("USB polling rate", self.t_rate, [n for _, n in V.USB_RATES]),
                                 ("Debounce mode", self.t_mode, [n for _, n in V.DEBOUNCE_MODES])):
            row = ttk.Frame(f)
            row.pack(fill="x", pady=4)
            ttk.Label(row, text=label, width=18).pack(side="left")
            c = ttk.Combobox(row, textvariable=var, values=vals, state="readonly", width=16)
            c.pack(side="left")
            ws.append(c)
        row = ttk.Frame(f)
        row.pack(fill="x", pady=4)
        ttk.Label(row, text="Debounce (ms)", width=18).pack(side="left")
        sp = ttk.Spinbox(row, from_=0, to=255, textvariable=self.t_ms, width=6)
        sp.pack(side="left")
        ws.append(sp)
        self.t_deep = tk.IntVar(value=V.DEEP_SLEEP["default"])
        row = ttk.Frame(f)
        row.pack(fill="x", pady=4)
        ttk.Label(row, text="Deep sleep after", width=18).pack(side="left")
        self.t_deep_sp = ttk.Spinbox(row, from_=1, to=V.DEEP_SLEEP["max"], textvariable=self.t_deep, width=6)
        self.t_deep_sp.pack(side="left")
        ttk.Label(row, text="minutes idle on battery (default 10). The screen goes off then too if that is sooner.",
                  foreground="gray").pack(side="left", padx=8)
        ws.append(self.t_deep_sp)
        self.t_lights, self.t_screen, self.t_dim = tk.IntVar(value=V.TIMERS["lights_default_s"]), tk.IntVar(value=0), tk.IntVar(value=V.TIMERS["dim_default_s"])
        self.t_timer_sps = []
        for label, var, lo, hi, step, note in (
                ("Lights off after", self.t_lights, V.TIMERS["lights_step_s"], V.TIMERS["lights_max_s"], V.TIMERS["lights_step_s"],
                 "seconds idle on battery (default 60, steps of 5)."),
                ("Screen off after", self.t_screen, 0, V.TIMERS["screen_max_min"], 1,
                 "minutes idle on battery. 0 = default (3 on Bluetooth, 10 otherwise)."),
                ("Bluetooth dim after", self.t_dim, 1, V.TIMERS["dim_max_s"], 1,
                 "seconds idle on Bluetooth before the lights dim (default 20).")):
            row = ttk.Frame(f)
            row.pack(fill="x", pady=4)
            ttk.Label(row, text=label, width=18).pack(side="left")
            w = ttk.Spinbox(row, from_=lo, to=hi, increment=step, textvariable=var, width=6)
            w.pack(side="left")
            ttk.Label(row, text=note, foreground="gray").pack(side="left", padx=8)
            self.t_timer_sps.append(w)
            ws.append(w)
        ap = ttk.Button(f, text="Apply and save", style="Accent.TButton", command=self.tool_apply)
        ap.pack(anchor="w", pady=10)
        ttk.Separator(f).pack(fill="x", pady=8)
        ttk.Label(f, text="Backup and update", font=theme.font(11, True)).pack(anchor="w")
        ttk.Label(f, text="A backup holds the keymap, knob, layout options, lighting and the Tool settings above (not per-key colours or the screen). "
                          "Restoring writes them to the keyboard.", foreground="gray", wraplength=700).pack(anchor="w", pady=(0, 6))
        br = ttk.Frame(f)
        br.pack(anchor="w")
        b1 = ttk.Button(br, text="Save settings to file...", command=self.backup_export)
        b2 = ttk.Button(br, text="Restore settings from file...", command=self.backup_import)
        b3 = ttk.Button(br, text="Enter flash mode (DFU)...", command=self.enter_dfu)
        b4 = ttk.Button(br, text="How to flash...", command=self.flash_help)
        b5 = ttk.Button(br, text="Update firmware...", command=self.update_firmware)
        for b in (b1, b2, b3):
            b.pack(side="left", padx=(0, 8))
        b5.pack(side="left", padx=(0, 8))
        b4.pack(side="left")
        self._writers += ws + [ap, b1, b2, b3]

    def _load_tool(self):
        t = self.tool
        self.t_rate.set(dict(V.USB_RATES).get(t["usb_rate"], "%d" % t["usb_rate"]))
        self.t_mode.set(dict(V.DEBOUNCE_MODES).get(t["debounce_mode"], "%d" % t["debounce_mode"]))
        self.t_ms.set(t["debounce_ms"])
        if t.get("deep_sleep_min"):
            self.t_deep.set(t["deep_sleep_min"])
        self.deep_ok = bool(t.get("deep_sleep_min"))
        self.t_deep_sp.config(state="normal" if self.deep_ok else "disabled")
        self.timers_ok = t.get("lights_s") is not None
        if self.timers_ok:
            self.t_lights.set(t["lights_s"])
            self.t_screen.set(t["screen_min"])
            self.t_dim.set(t["dim_s"])
        for w in self.t_timer_sps:
            w.config(state="normal" if self.timers_ok else "disabled")

    def tool_apply(self):
        try:
            rate = {n: i for i, n in V.USB_RATES}[self.t_rate.get()]
            mode = {n: i for i, n in V.DEBOUNCE_MODES}[self.t_mode.get()]
            ms = max(0, min(255, int(self.t_ms.get())))
            deep = max(1, min(V.DEEP_SLEEP["max"], int(self.t_deep.get())))
            lights = max(1, min(255, round(int(self.t_lights.get()) / V.TIMERS["lights_step_s"])))
            screen = max(0, min(V.TIMERS["screen_max_min"], int(self.t_screen.get())))
            dim = max(1, min(V.TIMERS["dim_max_s"], int(self.t_dim.get())))
        except (KeyError, ValueError, tk.TclError):
            messagebox.showerror("Tool", "Choose valid values first.")
            return
        def go():
            self.via.tool_set(V.TOOL_USB_RATE, rate)
            self.via.tool_set(V.TOOL_DEBOUNCE_MODE, mode)
            self.via.tool_set(V.TOOL_DEBOUNCE_MS, ms)
            if getattr(self, "deep_ok", False):  # older firmware has no such setting
                self.via.tool_set(V.TOOL_DEEP_SLEEP, deep)
            if getattr(self, "timers_ok", False):
                self.via.tool_set(V.TOOL_LIGHTS, lights)
                self.via.tool_set(V.TOOL_SCREEN, screen)
                self.via.tool_set(V.TOOL_DIM, dim)
            self.via.tool_save()
            return True
        if self._do(go, "Saving the Tool settings"):
            self.set_status("Done", "Tool settings saved")

    # ---------------------------------------------------------------- backup, restore, DFU
    def backup_export(self):
        from tkinter import filedialog
        from . import backup
        path = filedialog.asksaveasfilename(title="Save settings", defaultextension=".json", initialfile="openzoom-settings.json",
                                            filetypes=[("OpenZoomTKL Toolbox settings", "*.json")])
        if not path:
            return
        b = self._do(lambda: backup.make_backup(self.via, self.layers, self.lopts, self.enc), "Reading the settings")
        if b is None:
            return
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(backup.dumps(b))
        except OSError as e:
            messagebox.showerror("Save settings", str(e))
            return
        self.set_status("Done", "Settings saved to %s" % path)

    def backup_import(self):
        from tkinter import filedialog
        from . import backup
        path = filedialog.askopenfilename(title="Restore settings", filetypes=[("OpenZoomTKL Toolbox settings", "*.json")])
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as fh:
                b = backup.loads(fh.read(), V.ROWS, V.COLS)
        except (OSError, ValueError) as e:
            messagebox.showerror("Restore settings", str(e))
            return
        if not messagebox.askyesno("Restore settings", "Replace the keymap, lighting and Tool settings on the keyboard with the ones in this file?"):
            return
        changes = self._do(lambda: backup.apply_backup(self.via, b, self.keymap, self.layers), "Restoring the settings")
        if changes is None:
            return
        self.connect()  # read everything back
        msg = "Settings restored: " + (", ".join(changes) if changes else "nothing differed from the keyboard")
        self.set_status("Done", msg)
        messagebox.showinfo("Restore settings", msg)

    def enter_dfu(self):
        if not messagebox.askyesno("Enter flash mode", "The keyboard will stop working as a keyboard and show up as a flash device (2E3C:DF11) "
                                   "until you flash it or unplug the cable and plug it in again.\n\nContinue?"):
            return
        self._do(lambda: (self.via.enter_dfu(), True)[1], "Entering flash mode")
        self.state.config(text="Flash mode requested")
        self.info.config(text="If the keyboard does not show as 2E3C:DF11, unplug and re-plug the cable.")
        self.set_status("Idle", "Flash mode requested")

    # ---------------------------------------------------------------- firmware update from GitHub
    def _bg(self, fn, done):
        """Run fn in a thread, then call done(result, error) in the GUI thread."""
        box = {}

        def work():
            try:
                box["r"] = fn()
            except Exception as e:
                box["e"] = e

        def poll():
            if "r" in box or "e" in box:
                done(box.get("r"), box.get("e"))
            else:
                self.after(150, poll)
        threading.Thread(target=work, daemon=True).start()
        self.after(150, poll)

    def update_firmware(self):
        from . import updater as U
        import sys
        if sys.platform != "win32":
            messagebox.showinfo("Update firmware", "Updating from the app works on Windows only. Use the steps under How to flash.")
            return
        self.set_status("Connecting", "Looking for the newest release...")

        def got(rel, err):
            if err:
                self.set_status("Idle", "Update check failed")
                messagebox.showerror("Update firmware", str(err))
                return
            try:
                U.find_assets(rel)
            except U.UpdateError as e:
                self.set_status("Idle", "Update check failed")
                messagebox.showerror("Update firmware", str(e))
                return
            tag = rel.get("tag_name", "?")
            kind = " (pre-release)" if rel.get("prerelease") else ""
            if not messagebox.askyesno(
                    "Update firmware",
                    "Newest release: %s%s\n\nDownload it, check its checksum, and then ask before flashing?\n"
                    "Nothing is changed on the keyboard yet." % (tag, kind)):
                self.set_status("Idle", "Update cancelled")
                return
            self.set_status("Connecting", "Downloading %s..." % tag)
            tmp = tempfile.mkdtemp(prefix="openzoom_update_")

            def prog(a, b):
                self.after(0, lambda: self.set_status("Connecting", "Downloading %s... %d%%" % (tag, 100 * a // b)))
            self._bg(lambda: U.prepare(rel, tmp, prog), lambda r, e: ready(tag, r, e))

        def ready(tag, r, err):
            if err:
                self.set_status("Idle", "Update failed")
                messagebox.showerror("Update firmware", "%s" % err)
                return
            dfu, binp, digest = r
            self.set_status("Idle", "Downloaded and checked %s" % tag)
            if not messagebox.askyesno(
                    "Flash firmware %s" % tag,
                    "Downloaded and checked.\nFile: %s\nSHA-256: %s\n\n"
                    "Flash it now? The keyboard switches to flash mode and restarts when done. "
                    "Keep the USB cable connected and do not unplug it until it is finished.\n"
                    "A failed flash can leave the keyboard unusable until you flash it again from flash mode (DFU)."
                    % (U.BIN_NAME, digest), icon="warning"):
                self.set_status("Idle", "Flash cancelled; nothing was changed")
                return
            self._bg(lambda: U.dfu_present(dfu), lambda p, e: go_dfu(tag, dfu, binp, bool(p)))

        def go_dfu(tag, dfu, binp, already):
            if not already:
                if not self.via:
                    messagebox.showerror("Update firmware", "Connect the keyboard with the USB cable first "
                                         "(or put it in flash mode yourself), then try again.")
                    return
                if self._do(lambda: (self.via.enter_dfu(), True)[1], "Entering flash mode") is None:
                    return
                self._close()
            self.set_status("Connecting", "Waiting for flash mode, then flashing...")

            def job():
                if not U.wait_dfu(dfu, 25):
                    raise U.UpdateError("The keyboard did not show up as 2E3C:DF11. Nothing was flashed. "
                                        "Unplug and re-plug the cable, or enter flash mode by hand, then try again.")
                return U.flash(dfu, binp)
            self._bg(job, lambda r, e: finished(tag, r, e))

        def finished(tag, r, err):
            if err:
                self.set_status("Idle", "Update failed")
                messagebox.showerror("Update firmware", str(err))
                return
            ok, out = r
            if ok:
                self.set_status("Done", "Firmware %s flashed" % tag)
                messagebox.showinfo("Update firmware", "Flashed %s. The keyboard restarts now; the app reconnects when it is back." % tag)
            else:
                self.set_status("Idle", "Flashing failed")
                messagebox.showerror("Update firmware", "Flashing did not finish. Keep the keyboard in flash mode and try again "
                                     "(or follow How to flash).\n\n" + out[-800:])

        self._bg(U.latest_release, got)

    def flash_help(self):
        import webbrowser
        webbrowser.open("https://github.com/kikitheman/OpenZoom-firmware-for-Dyna-TKL/blob/main/docs/flashing.md")
