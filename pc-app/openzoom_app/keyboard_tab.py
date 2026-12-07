"""Keyboard tab: keymap, lighting and Tool settings over USB (VIA raw HID).

Every write happens only on a button press. Controls are labelled with how they were verified:
all of them are "from firmware source" until the owner has tested them on hardware.
"""
import tkinter as tk
from tkinter import messagebox, ttk

from . import via as V
from . import settings
from .kbd_layout import OPTION_NAMES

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

        top = ttk.Frame(self)
        top.pack(fill="x")
        self.state = ttk.Label(top, text="", font=("Segoe UI Semibold", -15))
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
        self.info.config(text="Use the USB cable. Press Connect / refresh.")

    # ---------------------------------------------------------------- connect
    def _enable(self, on):
        for w in self._writers:
            try:
                w.config(state="normal" if on else "disabled")
            except tk.TclError:
                pass

    def connect(self):
        self._close()
        try:
            if self.connect_fn:
                self.transport = self.connect_fn()
            else:
                from . import hid_win
                path = hid_win.find_raw_path()
                self.transport = hid_win.Transport(path) if path else None
        except V.TransportError as e:
            self._fail(str(e))
            return
        if self.transport is None:
            self._fail("Keyboard not found. Connect it with the USB cable (Bluetooth and 2.4 GHz cannot be configured).")
            return
        self.via = V.Via(self.transport)
        try:
            pv = self.via.protocol_version()
            fw = self.via.firmware_version()
            self.layers = max(1, min(8, self.via.layer_count()))
            self.keymap = self.via.read_keymap(self.layers)
            self.enc = self._read_encoders()
            self.lopts = self.via.layout_options()
            self.rgb = self.via.rgb_get()
            self.tool = self.via.tool_get()
        except (V.TransportError, V.ViaError) as e:
            self._fail("Keyboard found but did not answer correctly: %s" % e)
            return
        self.state.config(text="Connected (USB)")
        self.info.config(text="VIA protocol 0x%04X, firmware value 0x%08X, %d layers, keycodes %s"
                         % (pv, fw, self.layers, "0.0.%d" % (self.via.keycodes_version() & 0xFF)))
        self.set_status("Idle", "Keyboard connected")
        self.opts = unpack_options(self.lopts)  # firmware value wins
        for k, v in self.opt_vars.items():
            v.set(self.opts[k])
        self.view.set_options(self.opts)
        self._enable(True)
        self._draw_keys()
        self._load_rgb()
        self._load_tool()

    def _read_encoders(self):
        out = {}
        for l in range(self.layers):
            for cw in (0, 1):
                try:
                    out[(l, cw)] = self.via.get_encoder(l, 0, cw)
                except V.ViaError:
                    return {}  # firmware without dynamic encoders
        return out

    def _fail(self, msg):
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
        from . import theme as _theme
        self.view = KeyboardView(left, self.pick, lambda cell: self._code(self.layer.get(), *cell),
                                 _theme.get_theme())
        self.view.set_options(self.opts)
        self.view.grid(row=1, column=0, sticky="nsew")
        info = ttk.Frame(left, style="Card.TFrame", padding=10)
        info.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        self.sel_lbl = ttk.Label(info, text="Click a key on the keyboard, then click a code in the list.",
                                 font=("Segoe UI Semibold", -15))
        self.sel_lbl.pack(side="left")
        self.applied = tk.Label(info, text="", fg="white", bg="#5b6470", font=("Segoe UI Semibold", -12), padx=8)
        r = ttk.Button(info, text="Reset keymap to firmware defaults", command=self.reset_keymap)
        r.pack(side="right")
        self._writers.append(r)
        self.note_lbl = ttk.Label(left, text="Key map from firmware keyboard.json; key sizes and knob/screen position approximate. Not yet hardware-tested.",
                                  foreground="gray", justify="left")
        self.note_lbl.grid(row=3, column=0, sticky="w", pady=(4, 0))

        right = ttk.Frame(f, style="Card.TFrame", padding=10)
        right.grid(row=0, column=1, sticky="ns", padx=(12, 0))
        f.columnconfigure(1, minsize=230)
        ttk.Label(right, text="Key codes", font=("Segoe UI Semibold", -17)).pack(anchor="w")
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
                             font=("Segoe UI", -13))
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
            self.enc = self._read_encoders()
            return True
        if self._do(go, "Resetting the keymap"):
            self.view.flash.clear()
            self.view.redraw()
            self._chip("Reset to firmware defaults", "#15803d")

    # ---------------------------------------------------------------- RGB
    def _build_rgb(self):
        f = ttk.Frame(self.nb, padding=16)
        self.nb.add(f, text="Lighting")
        ttk.Label(f, text="Live changes; press Save to keep them after unplugging. " + SRC_NOTE
                  + " Effect numbering is derived from the firmware's enabled effects.", foreground="gray",
                  wraplength=700).pack(anchor="w", pady=(0, 10))
        self.v_eff = tk.StringVar()
        row = ttk.Frame(f)
        row.pack(fill="x", pady=4)
        ttk.Label(row, text="Effect", width=12).pack(side="left")
        cb = ttk.Combobox(row, textvariable=self.v_eff, values=[n for _, n in V.EFFECTS], state="readonly", width=24)
        cb.pack(side="left")
        cb.bind("<<ComboboxSelected>>", lambda e: self._send_effect())
        self.vars = {}
        self.spins = {}
        self._scales = []
        f.bind("<Configure>", lambda e: self._lazy("rgbw", self._size_scales, f))
        ws = [cb]
        for key, label in (("brightness", "Brightness"), ("speed", "Speed"), ("hue", "Hue"), ("sat", "Saturation")):
            v = tk.IntVar(value=0)
            self.vars[key] = v
            row = ttk.Frame(f)
            row.pack(fill="x", pady=4)
            ttk.Label(row, text=label, width=12).pack(side="left")
            sp = ttk.Spinbox(row, from_=0, to=255, width=5, command=lambda k=key: self._from_spin(k))
            sp.pack(side="left")
            sp.bind("<Return>", lambda e, k=key: self._from_spin(k))
            sp.bind("<FocusOut>", lambda e, k=key: self._from_spin(k))
            self.spins[key] = sp
            s = ttk.Scale(row, from_=0, to=255, variable=v, length=240, command=lambda _=None, k=key: self._rgb_changed(k))
            s.pack(side="left", padx=12)
            self._scales.append(s)
            ws += [s, sp]
        sv = ttk.Button(f, text="Save lighting to keyboard", style="Accent.TButton", command=self.rgb_save)
        sv.pack(anchor="w", pady=10)
        self._writers += ws + [sv]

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

    def _size_scales(self, f):
        n = max(160, min(560, f.winfo_width() - 260))  # stretch with the window, capped
        for sc in self._scales:
            if int(float(sc.cget("length"))) != n:
                sc.config(length=n)

    def _load_rgb(self):
        r = self.rgb
        names = dict(V.EFFECTS)
        self.v_eff.set(names.get(r["effect"], "Effect %d" % r["effect"]))
        self._loading = True
        for k in self.vars:
            self.vars[k].set(r[k])
            self.spins[k].set(r[k])
        self._loading = False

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
        ap = ttk.Button(f, text="Apply and save", style="Accent.TButton", command=self.tool_apply)
        ap.pack(anchor="w", pady=10)
        self._writers += ws + [ap]

    def _load_tool(self):
        t = self.tool
        self.t_rate.set(dict(V.USB_RATES).get(t["usb_rate"], "%d" % t["usb_rate"]))
        self.t_mode.set(dict(V.DEBOUNCE_MODES).get(t["debounce_mode"], "%d" % t["debounce_mode"]))
        self.t_ms.set(t["debounce_ms"])

    def tool_apply(self):
        try:
            rate = {n: i for i, n in V.USB_RATES}[self.t_rate.get()]
            mode = {n: i for i, n in V.DEBOUNCE_MODES}[self.t_mode.get()]
            ms = max(0, min(255, int(self.t_ms.get())))
        except (KeyError, ValueError, tk.TclError):
            messagebox.showerror("Tool", "Choose valid values first.")
            return
        def go():
            self.via.tool_set(V.TOOL_USB_RATE, rate)
            self.via.tool_set(V.TOOL_DEBOUNCE_MODE, mode)
            self.via.tool_set(V.TOOL_DEBOUNCE_MS, ms)
            self.via.tool_save()
            return True
        if self._do(go, "Saving the Tool settings"):
            self.set_status("Done", "Tool settings saved")
