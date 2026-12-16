"""Settings > Program profiles: change keys depending on the program in front. See appprofiles.py.
Shares the USB connection of the Keyboard page (app.kbd_tab)."""
import tkinter as tk
from tkinter import messagebox, ttk

from . import appprofiles as AP
from . import theme
from . import via as V


class AppProfilesSection(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master, style="Card.TFrame", padding=14)
        self.app = app
        self.kbd = getattr(app, "kbd_tab", None)
        from .hostremap import HostRemap
        self.host = HostRemap()
        self.engine = AP.Engine(self._state, host=self.host)
        self.cfg = self.engine.cfg
        self._loading = False
        ttk.Label(self, text="Program profiles", font=theme.font(16, True)).pack(anchor="w", pady=(0, 6))
        ttk.Label(self, foreground="gray", justify="left", wraplength=700,
                  text="Replace keys while a program is in front, for example Caps Lock sending Ctrl+Z in an editor. The app "
                       "watches the active window (Windows) and sends the replacements to the keyboard; they are kept in the "
                       "keyboard's RAM, nothing is written to its memory, and they end when the app closes or the keyboard "
                       "is unplugged. Needs the USB cable and the app running. Works on the base layer only (not while Fn is "
                       "held), and the result can be a key or a modifier combination, not a macro. Built, not yet tested on hardware."
                  ).pack(anchor="w", pady=(0, 8))
        self.en = tk.BooleanVar(value=self.cfg["enabled"])
        ttk.Checkbutton(self, text="Change keys for the program in front", variable=self.en, command=self._toggle).pack(anchor="w")
        self.wl = tk.BooleanVar(value=self.cfg.get("wireless", True))
        ttk.Checkbutton(self, text="Also work over Bluetooth and 2.4 GHz (the app types the replacement on this PC; Windows only)",
                        variable=self.wl, command=self._toggle).pack(anchor="w")
        self.status = ttk.Label(self, text="", foreground="gray", wraplength=700, justify="left")
        self.status.pack(anchor="w", pady=(4, 8))

        body = ttk.Frame(self)
        body.pack(fill="x")
        left = ttk.Frame(body)
        left.pack(side="left", anchor="n", padx=(0, 16))
        ttk.Label(left, text="Programs").pack(anchor="w")
        self.plist = tk.Listbox(left, height=7, width=26, exportselection=False)
        self.plist.pack()
        self.plist.bind("<<ListboxSelect>>", lambda e: self._select())
        r = ttk.Frame(left)
        r.pack(anchor="w", pady=(6, 0))
        ttk.Label(r, text="Program file").grid(row=0, column=0, sticky="w")
        self.exe = tk.StringVar()
        ttk.Entry(r, textvariable=self.exe, width=22).grid(row=1, column=0, columnspan=2, sticky="w")
        ttk.Button(r, text="Detect (3 s)", command=self._detect).grid(row=2, column=0, sticky="w", pady=(4, 0))
        ttk.Button(r, text="Add", command=self._add).grid(row=2, column=1, sticky="w", pady=(4, 0), padx=4)
        ttk.Button(left, text="Remove program", command=self._remove).pack(anchor="w", pady=(6, 0))

        right = ttk.Frame(body)
        right.pack(side="left", anchor="n")
        self.rtitle = ttk.Label(right, text="Select or add a program")
        self.rtitle.pack(anchor="w")
        self.rlist = tk.Listbox(right, height=7, width=40, exportselection=False)
        self.rlist.pack()
        rr = ttk.Frame(right)
        rr.pack(anchor="w", pady=(6, 0))
        self.src, self.dst = tk.StringVar(), tk.StringVar()
        ttk.Label(rr, text="Key (as on the base layer)").grid(row=0, column=0, sticky="w")
        ttk.Label(rr, text="Sends").grid(row=0, column=2, sticky="w")
        ttk.Entry(rr, textvariable=self.src, width=14).grid(row=1, column=0)
        ttk.Label(rr, text="  becomes  ").grid(row=1, column=1)
        ttk.Entry(rr, textvariable=self.dst, width=18).grid(row=1, column=2)
        ttk.Button(rr, text="Add rule", command=self._add_rule).grid(row=1, column=3, padx=6)
        ttk.Button(right, text="Remove rule", command=self._remove_rule).pack(anchor="w", pady=(6, 0))
        ttk.Label(right, foreground="gray", wraplength=420, justify="left",
                  text="Key names: CAPS, A, F5, ESC, SPC ... Sends: A, Ctrl+Z, Ctrl+Shift+T, F13, MUTE ...").pack(anchor="w", pady=(6, 0))

        lf = ttk.Frame(right)
        lf.pack(anchor="w", pady=(10, 0), fill="x")
        self.lon = tk.BooleanVar(value=False)
        ttk.Checkbutton(lf, text="Also change the lighting while this program is in front (not saved on the keyboard)",
                        variable=self.lon, command=self._light_changed).grid(row=0, column=0, columnspan=4, sticky="w")
        self.leff = tk.StringVar()
        ttk.Label(lf, text="Effect").grid(row=1, column=0, sticky="w")
        cb = ttk.Combobox(lf, textvariable=self.leff, state="readonly", width=18, values=[n for _, n in V.EFFECTS])
        cb.grid(row=1, column=1, sticky="w", padx=6, pady=2)
        cb.bind("<<ComboboxSelected>>", lambda e: self._light_changed())
        self.lval = {}
        for i, (k, label) in enumerate((("hue", "Hue"), ("sat", "Saturation"), ("brightness", "Brightness"))):
            self.lval[k] = tk.IntVar(value=AP.LIGHT_DEFAULT[k])
            ttk.Label(lf, text=label).grid(row=2 + i, column=0, sticky="w")
            ttk.Scale(lf, from_=0, to=255, variable=self.lval[k], length=220,
                      command=lambda v: self._light_changed()).grid(row=2 + i, column=1, columnspan=2, sticky="w", padx=6)
        self.sel = None
        self._fill_programs()
        self._job = self.after(500, self._tick)
        if self.kbd is not None:
            self.kbd.listeners.append(self._connection)

    # ---- connection / polling
    def _state(self):
        k = self.kbd
        if k is None or k.via is None or not getattr(k, "keymap", None):
            return None, None
        return k.via, k.keymap

    def _connection(self, on):
        self.engine.reset()

    def _tick(self):
        try:
            sent = self.engine.tick()
        except Exception:
            sent = False
        e = self.engine
        if not self.cfg["enabled"]:
            txt = "Off."
        elif self._state()[0] is None and not self.cfg.get("wireless", True):
            txt = "Waiting for the keyboard (USB)."
        elif self._state()[0] is None:
            p = AP.find_profile(self.cfg, e.current)
            txt = "No USB connection: the app types the replacements on this PC. In front: %s. %s" % (
                e.current or "unknown", ("Profile: %s." % p["name"]) if p else "No profile, normal keys.")
            if e.host_errors:
                txt += " Problem: " + "; ".join(e.host_errors)
        else:
            p = AP.find_profile(self.cfg, e.current)
            txt = "In front: %s. %s" % (e.current or "unknown", ("Profile: %s." % p["name"]) if p else "No profile, normal keys.")
            if e.errors:
                txt += " Problem: " + "; ".join(e.errors)
        self.status.config(text=txt)
        self._job = self.after(500, self._tick)

    def stop(self):
        """Called when the app quits: give the keyboard its normal keys back."""
        try:
            self.host.set_rules({})
        except Exception:
            pass
        try:
            if self.engine.applied is not None and self._state()[0] is not None:
                self._state()[0].appmap_set([])
        except Exception:
            pass
        try:
            if self._state()[0] is not None:
                self.engine.sync_light(self._state()[0], None)         # the keyboard's own lighting back
        except Exception:
            pass

    def destroy(self):
        try:
            self.after_cancel(self._job)
        except Exception:
            pass
        super().destroy()

    # ---- editing
    def _save(self):
        self.cfg["enabled"] = self.en.get()
        self.cfg["wireless"] = self.wl.get()
        AP.save(self.cfg)
        self.engine.cfg = self.cfg
        self.engine.applied = None

    def _toggle(self):
        self._save()
        if not self.en.get() and self._state()[0] is not None:
            try:
                self._state()[0].appmap_set([])
            except (V.TransportError, V.ViaError):
                pass

    def _fill_programs(self):
        self.plist.delete(0, "end")
        for p in self.cfg["profiles"]:
            self.plist.insert("end", "%s  (%d)" % (p["exe"], len(p["rules"])))
        if self.sel is not None and self.sel < len(self.cfg["profiles"]):
            self.plist.selection_set(self.sel)
        self._fill_rules()

    def _fill_rules(self):
        self.rlist.delete(0, "end")
        if self.sel is None or self.sel >= len(self.cfg["profiles"]):
            self.rtitle.config(text="Select or add a program")
            return
        p = self.cfg["profiles"][self.sel]
        self.rtitle.config(text="Keys in %s" % p["exe"])
        for r in p["rules"]:
            self.rlist.insert("end", "%s  becomes  %s" % (r["src"], r["dst"]))

    def _select(self):
        s = self.plist.curselection()
        self.sel = s[0] if s else None
        self._fill_rules()
        self._fill_light()

    def _fill_light(self):
        """Show the selected program's lighting in the controls."""
        p = self.cfg["profiles"][self.sel] if self.sel is not None and self.sel < len(self.cfg["profiles"]) else None
        L = AP.clean_light(p.get("light", {})) if p else AP.LIGHT_DEFAULT
        self._loading = True
        self.lon.set(L["on"])
        self.leff.set(dict(V.EFFECTS)[L["effect"]])
        for k in self.lval:
            self.lval[k].set(L[k])
        self._loading = False

    def _light_changed(self):
        if self._loading or self.sel is None or self.sel >= len(self.cfg["profiles"]):
            return
        names = {n: i for i, n in V.EFFECTS}
        self.cfg["profiles"][self.sel]["light"] = AP.clean_light({"on": self.lon.get(), "effect": names.get(self.leff.get(), 1),
                                                                  **{k: int(v.get()) for k, v in self.lval.items()}})
        self._save()

    def _add(self):
        exe = self.exe.get().strip().lower()
        if not exe:
            return
        if AP.find_profile(self.cfg, exe):
            self.sel = [p["exe"] for p in self.cfg["profiles"]].index(exe)
        else:
            self.cfg["profiles"].append({"name": exe, "exe": exe, "rules": []})
            self.sel = len(self.cfg["profiles"]) - 1
        self._save()
        self._fill_programs()

    def _remove(self):
        if self.sel is None:
            return
        del self.cfg["profiles"][self.sel]
        self.sel = None
        self._save()
        self._fill_programs()

    def _detect(self):
        self.status.config(text="Switch to the program now; reading it in 3 seconds...")
        self.after(3000, self._detected)

    def _detected(self):
        exe = AP.foreground_exe()
        if exe:
            self.exe.set(exe)

    def _add_rule(self):
        if self.sel is None:
            messagebox.showinfo("Program profiles", "Add or select a program first.")
            return
        rule = {"src": self.src.get().strip(), "dst": self.dst.get().strip()}
        base = self._state()[1]
        try:
            if base:
                AP.rule_entries(rule, base[0])
            else:
                from . import extras as X
                X.parse_basic(rule["src"]), X.parse_code(rule["dst"])
        except Exception as e:
            messagebox.showerror("Program profiles", str(e))
            return
        self.cfg["profiles"][self.sel]["rules"].append(rule)
        self.src.set("")
        self.dst.set("")
        self._save()
        self._fill_programs()

    def _remove_rule(self):
        s = self.rlist.curselection()
        if self.sel is None or not s:
            return
        del self.cfg["profiles"][self.sel]["rules"][s[0]]
        self._save()
        self._fill_programs()
