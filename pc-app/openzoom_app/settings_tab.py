"""Settings tab: preferences of the app itself, plus the Keyboard section (the keyboard's own settings, over the shared USB connection). App prefs are saved at once in the settings file."""
import os
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
from tkinter import messagebox, ttk

from . import protocol as P, settings, theme
from . import via as V
from .keyboard_tab import SRC_NOTE

LICENSE = "GPL-3.0-or-later"


def restart_command():
    """argv that starts a fresh copy of this app (exe, python -m, or script)."""
    if getattr(sys, "frozen", False):
        return [sys.executable]
    main = sys.modules.get("__main__")
    spec = getattr(main, "__spec__", None)
    if spec and spec.name:
        return [sys.executable, "-m", spec.name.split(".")[0]]
    return [sys.executable] + sys.argv


class SettingsTab(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self._loading = False
        # the page scrolls when the cards do not fit (small window)
        self._canvas = tk.Canvas(self, highlightthickness=0, bd=0, bg=theme.colors()["bg"])
        bar = ttk.Scrollbar(self, orient="vertical", command=self._canvas.yview)
        self._canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self._canvas.pack(side="left", fill="both", expand=True)
        self.body = ttk.Frame(self._canvas, padding=16)
        win = self._canvas.create_window(0, 0, window=self.body, anchor="nw",
                                         width=max(480, (master.winfo_width() or 0) - 30))   # not 1 px wide: wrapped texts would be laid out at that width first
        self.body.bind("<Configure>", lambda e: self._canvas.configure(scrollregion=self._canvas.bbox("all")))
        self._canvas.bind("<Configure>", lambda e: self._canvas.itemconfigure(win, width=e.width))
        self._canvas.bind("<Enter>", lambda e: self._canvas.bind_all("<MouseWheel>", self._wheel))
        self._canvas.bind("<Leave>", lambda e: self._canvas.unbind_all("<MouseWheel>"))
        self.body.columnconfigure(0, weight=1, uniform="c")
        self.body.columnconfigure(1, weight=1, uniform="c")
        self.v = {}
        self._cards = []

        def card(col, row, title):
            c = ttk.Frame(self.body, style="Card.TFrame", padding=14)
            self._cards.append((c, col, row))
            c.grid(row=row, column=col, sticky="nsew", padx=(0, 12) if col == 0 else 0, pady=(0, 12))
            # the unit text (column 2) takes the spare room and is cut first when the card is narrow;
            # the spin box column keeps its size, otherwise grid shrinks it to nothing
            c.columnconfigure(2, weight=1)
            ttk.Label(c, text=title, font=theme.font(16, True)).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 8))
            return c

        def spin(c, r, label, key, lo, hi, unit="", step=1):
            ttk.Label(c, text=label).grid(row=r, column=0, sticky="w", pady=3)
            var = tk.StringVar()
            self.v[key] = var
            sp = ttk.Spinbox(c, from_=lo, to=hi, increment=step, width=6, textvariable=var,
                             command=lambda: self._commit(key))
            sp.grid(row=r, column=1, sticky="w", padx=10, pady=3)
            sp.bind("<Return>", lambda e: self._commit(key))
            sp.bind("<FocusOut>", lambda e: self._commit(key))
            if unit:
                ttk.Label(c, text=unit, foreground="gray").grid(row=r, column=2, sticky="w")
            return sp

        def check(c, r, label, key):
            var = tk.BooleanVar()
            self.v[key] = var
            ttk.Checkbutton(c, text=label, variable=var, command=lambda: self._commit(key)).grid(
                row=r, column=0, columnspan=3, sticky="w", pady=2)

        def combo(c, r, label, key, values):
            ttk.Label(c, text=label).grid(row=r, column=0, sticky="w", pady=3)
            var = tk.StringVar()
            self.v[key] = var
            cb = ttk.Combobox(c, textvariable=var, values=values, state="readonly", width=10)
            cb.grid(row=r, column=1, sticky="w", padx=10, pady=3)
            cb.bind("<<ComboboxSelected>>", lambda e: self._commit(key))

        a = card(0, 0, "Appearance")
        spin(a, 1, "UI scale", "ui_scale", 75, 200, "%  (75-200)", 5)
        spin(a, 2, "Font size", "font_size", 9, 24, "px  (default 13)")
        combo(a, 3, "Theme", "theme", ["dark", "light", "system"])
        self._build_look(a)
        self.restart_lbl = ttk.Label(a, text="", foreground=theme.colors()["amber"], wraplength=300, justify="left")
        self.restart_lbl.grid(row=6, column=0, columnspan=3, sticky="w", pady=(6, 0))
        self.restart_btn = ttk.Button(a, text="Restart now to apply", command=self.restart)

        s = card(0, 1, "Startup")
        check(s, 1, "Open on the last used tab", "start_last_tab")
        check(s, 2, "Remember window size and position", "remember_window")
        check(s, 3, "Connect to the keyboard automatically (USB)", "auto_connect")
        if sys.platform == "win32":
            check(s, 4, "Keep running in the tray when the window is closed", "close_to_tray")
            check(s, 5, "Start with Windows (hidden in the tray)", "start_with_windows")
        check(s, 6, "Smooth animations (menu, tabs, buttons)", "animations")

        d = card(1, 0, "Defaults")
        spin(d, 1, "Default GIF speed", "default_gif_speed", 0, P.SPEED_LEVELS, "of %d  (0 = last used)" % P.SPEED_LEVELS)
        spin(d, 2, "Weather refresh", "weather_interval_min", 5, 720, "minutes")
        combo(d, 3, "Temperature units", "weather_units", ["C", "F"])
        check(d, 5, "Save changes to the keyboard automatically (Advanced keys, Macros, SOCD)", "auto_save")
        ttk.Label(d, text="Units change what the app shows; the keyboard screen always gets Celsius.",
                  foreground="gray", wraplength=300, justify="left").grid(row=4, column=0, columnspan=3, sticky="w", pady=(4, 0))

        t = card(1, 1, "Screen time")
        check(t, 1, "Set the screen clock from this PC automatically\n(when the keyboard connects, then repeatedly)",
              "time_autosync")
        spin(t, 2, "Repeat every", "time_interval_min", 5, 720, "minutes")
        check(t, 3, "Without the USB cable, set the clock over Bluetooth\n(close the phone app first; weather needs the cable)", "time_via_bluetooth")

        m = card(2, 0, "System monitor")
        check(m, 1, "Send CPU/GPU temperature, fan and network speed to the screen", "sysinfo_enabled")
        spin(m, 2, "Update every", "sysinfo_interval_s", 1, 600, "seconds")
        self.sens_lbl = ttk.Label(m, text="", foreground="gray", wraplength=300, justify="left")
        self.sens_lbl.grid(row=3, column=0, columnspan=3, sticky="w", pady=(8, 4))
        br = ttk.Frame(m)
        br.grid(row=4, column=0, columnspan=3, sticky="w")
        self.sens_btn = ttk.Button(br, text="Set up full sensors", command=self._sensors_setup)
        self.sens_btn.pack(side="left")
        self.sens_rm = ttk.Button(br, text="Remove", command=self._sensors_remove)
        self.sens_rm.pack(side="left", padx=(8, 0))
        self._sensors_status()

        ab = card(0, 2, "About")
        ttk.Label(ab, text="OpenZoomTKL Toolbox %s" % __import__("openzoom_app").__version__, font=theme.font(14, True)).grid(
            row=1, column=0, columnspan=3, sticky="w")
        self.about = ttk.Label(ab, justify="left", foreground="gray", wraplength=300,
                               text="Open-source companion app for the Meletrix Zoom TKL Dyna.\nLicence: %s\n"
                                    "No data leaves this PC except the weather lookup you start.\n"
                                    "Weather data by Open-Meteo.com (CC BY 4.0)." % LICENSE)
        self.about.grid(row=2, column=0, columnspan=3, sticky="w", pady=(4, 8))
        from .holdbutton import HoldButton
        HoldButton(ab, "Reset to defaults", self.reset).grid(row=3, column=0, columnspan=3, sticky="w", pady=(4, 0))
        self.kbd_section = KeyboardSection(self.body, app)
        self.kbd_section.grid(row=3, column=0, columnspan=3, sticky="nsew", pady=(0, 12))
        from .socd_tab import SocdSection
        self.socd_section = SocdSection(self.body, app)
        self.socd_section.grid(row=4, column=0, columnspan=3, sticky="nsew", pady=(0, 12))
        from .appprofiles_tab import AppProfilesSection
        self.appprofiles_section = AppProfilesSection(self.body, app)
        self.appprofiles_section.grid(row=5, column=0, columnspan=3, sticky="nsew", pady=(0, 12))
        self.bind("<Configure>", lambda e: self._wrap())
        self.load()

    def _wheel(self, e):
        if self.body.winfo_reqheight() > self._canvas.winfo_height():
            self._canvas.yview_scroll(-1 if e.delta > 0 else 1, "units")

    def _layout_cards(self, narrow):
        """Two columns normally; one column when the window is narrow."""
        if narrow == getattr(self, "_narrow", None):
            return
        self._narrow = narrow
        if narrow:
            self.body.columnconfigure(1, weight=0, uniform="")
            for i, (c, col, row) in enumerate(self._cards):
                c.grid_configure(column=0, row=i, columnspan=2, padx=0)
        else:
            self.body.columnconfigure(1, weight=1, uniform="c")
            for c, col, row in self._cards:
                c.grid_configure(column=col, row=row, columnspan=1, padx=(0, 12) if col == 0 else 0)
        self.kbd_section.grid_configure(row=len(self._cards) if narrow else 3)
        self.socd_section.grid_configure(row=len(self._cards) + 1 if narrow else 4)

    def _wrap(self):
        self._layout_cards(self.winfo_width() < 900)
        w = max(180, (self.winfo_width() - 90) if self._narrow else self.winfo_width() // 2 - 70)
        for lb in (self.restart_lbl, self.about, self.sens_lbl):
            lb.config(wraplength=w)

    # ------------------------------------------------------------------ full hardware sensors
    def _sensors_status(self, extra=""):
        from . import hwsensors
        if sys.platform != "win32":
            txt, can = "CPU temperature and fans come from the kernel sensors (psutil).", False
        elif hwsensors.is_outdated():
            txt, can = ("The sensor helper on this PC is an older version and is not used. Click Update "
                        "(one Windows prompt) to replace it."), True
            self.sens_lbl.config(text=(extra + "\n\n" if extra else "") + txt)
            self.sens_btn.config(text="Update", state="normal")
            self.sens_rm.config(state="normal")
            return
        elif hwsensors.is_installed():
            txt, can = ("Full sensors are set up: CPU temperature and fan speeds come from LibreHardwareMonitor "
                        "(a small helper that runs with administrator rights while the app asks for data)."), True
        else:
            txt, can = ("Without setup the screen gets GPU temperature, GPU fan and network speed only. "
                        "Set up full sensors for CPU temperature and fan speeds: needs administrator rights once "
                        "(one Windows prompt)."), False
        self.sens_lbl.config(text=(extra + "\n\n" if extra else "") + txt)
        self.sens_btn.config(text="Set up again" if can else "Set up full sensors",
                             state="normal" if sys.platform == "win32" else "disabled")
        self.sens_rm.config(state="normal" if can else "disabled")

    def _sensors_run(self, fn, done_text):
        import threading
        self.sens_btn.config(state="disabled")
        self.sens_rm.config(state="disabled")
        self.sens_lbl.config(text="Waiting for the Windows administrator prompt...")
        box = {}

        def work():
            try:
                box["r"] = fn()
            except Exception as e:
                box["r"] = (False, "Unexpected error: %s" % e)

        def poll():
            if "r" not in box:
                self.after(200, poll)
                return
            ok, msg = box["r"]
            self._sensors_status("" if ok else msg)
            if ok:
                self.app.set_status("Done", done_text)
            else:
                messagebox.showwarning("Full hardware sensors", msg)
        threading.Thread(target=work, daemon=True).start()
        self.after(200, poll)

    def _sensors_setup(self):
        from . import hwsensors
        self._sensors_run(hwsensors.install, "Full sensors set up")

    def _sensors_remove(self):
        from . import hwsensors
        self._sensors_run(hwsensors.uninstall, "Full sensors removed")

    # ------------------------------------------------------------------
    DEFAULT_FONT = "(system default)"

    def _build_look(self, a):
        """Accent colour (presets or any colour) and the app's typeface (any installed font). Both apply after a restart."""
        ttk.Label(a, text="Accent colour").grid(row=4, column=0, sticky="w", pady=3)
        self.v["accent"] = tk.StringVar()
        row = ttk.Frame(a, style="CardIn.TFrame")
        row.grid(row=4, column=1, columnspan=2, sticky="w", padx=10, pady=3)
        self._swatches = {}
        for name, hexc in theme.ACCENTS:
            b = tk.Label(row, bg=hexc, width=3, height=1, cursor="hand2", bd=2, relief="flat", highlightthickness=0)
            b.pack(side="left", padx=2)
            b.bind("<Button-1>", lambda e, h=hexc: self._set_accent(h))
            self._swatches[hexc] = b
        pick = ttk.Button(row, text="Other...", command=self._pick_accent)
        pick.pack(side="left", padx=(8, 0))
        ttk.Label(a, text="Typeface").grid(row=5, column=0, sticky="w", pady=3)
        self.v["ui_font"] = tk.StringVar()
        from tkinter import font as tkfont
        fams = sorted({f for f in tkfont.families(self) if not f.startswith("@")}, key=str.lower)
        cb = ttk.Combobox(a, textvariable=self.v["ui_font"], values=[self.DEFAULT_FONT] + fams, width=24)
        cb.grid(row=5, column=1, columnspan=2, sticky="w", padx=10, pady=3)
        cb.bind("<<ComboboxSelected>>", lambda e: self._set_font())
        cb.bind("<Return>", lambda e: self._set_font())
        cb.bind("<FocusOut>", lambda e: self._set_font())

    def _set_accent(self, hexc):
        self.v["accent"].set(hexc)
        self._mark_accent()
        self._commit("accent")

    def _mark_accent(self):
        cur = str(self.v["accent"].get()).lower()
        for h, b in self._swatches.items():
            b.config(relief="solid" if h == cur else "flat", bd=2 if h == cur else 2)

    def _pick_accent(self):
        from tkinter import colorchooser
        got = colorchooser.askcolor(color=self.v["accent"].get() or theme.DEFAULT_ACCENT, title="Accent colour")
        if got and got[1]:
            self._set_accent(got[1])

    def _set_font(self):
        name = self.v["ui_font"].get().strip()
        if name == self.DEFAULT_FONT:
            self._loading = True
            self.v["ui_font"].set("")
            self._loading = False
            name = ""
        self._commit("ui_font")
        if not name:
            self._loading = True
            self.v["ui_font"].set(self.DEFAULT_FONT)
            self._loading = False

    def load(self):
        self._loading = True
        for k, var in self.v.items():
            var.set(settings.get(k))
        if not self.v["ui_font"].get():
            self.v["ui_font"].set(self.DEFAULT_FONT)
        self._mark_accent()
        if sys.platform == "win32":  # the registry is the truth for the startup entry
            from . import tray
            self.v["start_with_windows"].set(tray.startup_enabled())
        self._loading = False

    def _commit(self, key):
        if self._loading:
            return
        raw = self.v[key].get()
        val = settings.sanitize(key, raw)
        if val != raw and not isinstance(raw, bool):
            self._loading = True
            self.v[key].set(val)
            self._loading = False
        if settings.load().get(key) == val:
            return
        settings.update(**{key: val})
        if key in ("ui_scale", "font_size", "theme", "accent", "ui_font"):
            self.restart_lbl.config(text="Appearance changes apply after restarting the app.")
            self.restart_lbl.grid()
            self.restart_btn.grid(row=7, column=0, columnspan=3, sticky="w", pady=(6, 0))
        self.app.pref_changed(key, val)

    def reset(self):
        """Called by the hold-to-confirm button (keyboard settings are not affected)."""
        settings.reset_prefs()
        self.load()
        import threading
        from . import screenbright
        threading.Thread(target=screenbright.sync().push, daemon=True).start()   # the screen gets the default level too
        self.restart_lbl.config(text="Appearance changes apply after restarting the app.")
        self.restart_btn.grid(row=7, column=0, columnspan=3, sticky="w", pady=(6, 0))
        for k in settings.DEFAULTS:
            self.app.pref_changed(k, settings.get(k))

    def restart(self):
        self.app.restart()


class KeyboardSection(ttk.Frame):
    """Settings > Keyboard: the keyboard's own settings (formerly the Keyboard > Tool tab).

    There is no second HID connection: everything goes through the KeyboardTab (app.kbd_tab), which owns the
    connection (via / transport / connect / _do) and tells this section when the keyboard (dis)connects."""

    def __init__(self, master, app):
        super().__init__(master, style="Card.TFrame", padding=14)
        self.app = app
        self.kbd = getattr(app, "kbd_tab", None)
        self.tool = None
        self.deep_ok = self.timers_ok = False
        self._notes = []  # grey help labels; their wrap width follows the card width
        ttk.Label(self, text="Keyboard", font=theme.font(16, True)).pack(anchor="w", pady=(0, 8))
        f = self
        self._intro = ttk.Label(f, text="Needs the USB cable and a connected keyboard (Keyboard page). "
                          "Debounce applies at once. A new USB rate applies after re-plugging the cable. " + SRC_NOTE,
                  foreground="gray", wraplength=700, justify="left")
        self._notes.append(self._intro)
        self._intro.pack(anchor="w", pady=(0, 10))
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
        n = ttk.Label(row, text="minutes idle on battery (default 10). The screen goes off then too if that is sooner.",
                      foreground="gray", justify="left", wraplength=400)
        n.pack(side="left", padx=8, fill="x", expand=True)
        self._notes.append(n)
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
            n = ttk.Label(row, text=note, foreground="gray", justify="left", wraplength=400)
            n.pack(side="left", padx=8, fill="x", expand=True)
            self._notes.append(n)
            self.t_timer_sps.append(w)
            ws.append(w)
        ap = ttk.Button(f, text="Apply and save", style="Accent.TButton", command=self.tool_apply)
        ap.pack(anchor="w", pady=10)
        ttk.Separator(f).pack(fill="x", pady=8)
        ttk.Label(f, text="Backup and update", font=theme.font(11, True)).pack(anchor="w")
        bk = ttk.Label(f, text="A backup holds the keymap, knob, layout options, lighting and the Tool settings above (not per-key colours or the screen). "
                          "Restoring writes them to the keyboard.", foreground="gray", wraplength=700, justify="left")
        bk.pack(anchor="w", pady=(0, 6))
        self._notes.append(bk)
        br = ttk.Frame(f)
        br.pack(fill="x", anchor="w")
        self._br = br
        b1 = ttk.Button(br, text="Save settings to file...", command=self.backup_export)
        b2 = ttk.Button(br, text="Restore settings from file...", command=self.backup_import)
        b3 = ttk.Button(br, text="Enter flash mode (DFU)...", command=self.enter_dfu)
        b4 = ttk.Button(br, text="How to flash...", command=self.flash_help)
        b5 = ttk.Button(br, text="Update firmware...", command=self.update_firmware)
        self._btns = [b1, b2, b3, b5, b4]
        self._flow_cols = 0
        self.bind("<Configure>", lambda e: self._reflow(e.width))
        self._reflow(900)
        self._writers = ws + [ap, b1, b2, b3]
        self.set_connected(False)
        if self.kbd is not None:
            self.kbd.listeners.append(self.set_connected)
            if self.kbd.via is not None:
                self.set_connected(True)

    def _reflow(self, width):
        """Fit the help texts and the button row to the card width (small windows)."""
        for lb in self._notes:
            lb.config(wraplength=max(160, width - 60 if lb in (self._intro,) or lb.master is self else width - 330))
        cols = max(1, min(len(self._btns), (width - 40) // 210))
        if cols != self._flow_cols:
            self._flow_cols = cols
            for i, b in enumerate(self._btns):
                b.grid(row=i // cols, column=i % cols, sticky="w", padx=(0, 8), pady=3)

    # ---------------------------------------------------------------- shared keyboard connection
    @property
    def via(self):
        return self.kbd.via if self.kbd is not None else None

    def set_status(self, state, detail=""):
        self.app.set_status(state, detail)

    def _do(self, fn, what):
        return self.kbd._do(fn, what)

    def set_connected(self, on):
        """Called by the KeyboardTab: enable the controls that write to the keyboard and refresh their values."""
        for w in self._writers:
            try:
                w.config(state="normal" if on else "disabled")
            except tk.TclError:
                pass
        if on:
            self._load_tool()

    def _load_tool(self):
        t = self.tool = self.kbd.tool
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
        b = self._do(lambda: backup.make_backup(self.via, self.kbd.layers, self.kbd.lopts, self.kbd.enc), "Reading the settings")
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
        changes = self._do(lambda: backup.apply_backup(self.via, b, self.kbd.keymap, self.kbd.layers), "Restoring the settings")
        if changes is None:
            return
        self.kbd.connect()  # read everything back
        msg = "Settings restored: " + (", ".join(changes) if changes else "nothing differed from the keyboard")
        self.set_status("Done", msg)
        messagebox.showinfo("Restore settings", msg)

    def enter_dfu(self):
        if not messagebox.askyesno("Enter flash mode", "The keyboard will stop working as a keyboard and show up as a flash device (2E3C:DF11) "
                                   "until you flash it or unplug the cable and plug it in again.\n\nContinue?"):
            return
        self._do(lambda: (self.via.enter_dfu(), True)[1], "Entering flash mode")
        self.kbd.state.config(text="Flash mode requested")
        self.kbd.info.config(text="If the keyboard does not show as 2E3C:DF11, unplug and re-plug the cable.")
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
            kind = U.beta_mark(rel) + U.older_note(rel)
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
            if already:  # flash mode looks the same on every board
                if not messagebox.askyesno(
                        "Update firmware", "A keyboard is already in flash mode, and the app cannot tell which board it is. The releases are for the "
                        "stock Zoom TKL Dyna only, not the Hall Effect board.\n\nIs it the stock board?", icon="warning"):
                    self.set_status("Idle", "Flash cancelled; nothing was changed")
                    return
            else:
                if not self.via:
                    messagebox.showerror("Update firmware", "Connect the keyboard with the USB cable first "
                                         "(or put it in flash mode yourself), then try again.")
                    return
                if self.kbd.tool.get("charge_weak") is not None:
                    messagebox.showerror("Update firmware", "This keyboard has the Hall Effect board. The releases have no firmware for it yet, "
                                         "so nothing was changed.")
                    return
                if self._do(lambda: (self.via.enter_dfu(), True)[1], "Entering flash mode") is None:
                    return
                self.kbd._close()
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
