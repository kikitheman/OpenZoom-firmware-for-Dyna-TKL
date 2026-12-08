"""Settings tab: preferences of the app itself (not of the keyboard). Saved at once in the settings file."""
import os
import subprocess
import sys
import tkinter as tk
from tkinter import messagebox, ttk

from . import protocol as P, settings, theme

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
        super().__init__(master, padding=16)
        self.app = app
        self._loading = False
        self.columnconfigure(0, weight=1, uniform="c")
        self.columnconfigure(1, weight=1, uniform="c")
        self.v = {}

        def card(col, row, title):
            c = ttk.Frame(self, style="Card.TFrame", padding=14)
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
        self.restart_lbl = ttk.Label(a, text="", foreground="#d97706", wraplength=300, justify="left")
        self.restart_lbl.grid(row=4, column=0, columnspan=3, sticky="w", pady=(6, 0))
        self.restart_btn = ttk.Button(a, text="Restart now to apply", command=self.restart)

        s = card(0, 1, "Startup")
        check(s, 1, "Open on the last used tab", "start_last_tab")
        check(s, 2, "Remember window size and position", "remember_window")
        check(s, 3, "Connect to the keyboard automatically (USB)", "auto_connect")
        if sys.platform == "win32":
            check(s, 4, "Keep running in the tray when the window is closed", "close_to_tray")
            check(s, 5, "Start with Windows (hidden in the tray)", "start_with_windows")

        d = card(1, 0, "Defaults")
        spin(d, 1, "Default GIF speed", "default_gif_speed", 0, P.SPEED_LEVELS, "of %d  (0 = last used)" % P.SPEED_LEVELS)
        spin(d, 2, "Weather refresh", "weather_interval_min", 5, 720, "minutes")
        combo(d, 3, "Temperature units", "weather_units", ["C", "F"])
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
        ttk.Button(ab, text="Reset to defaults", command=self.reset).grid(row=3, column=0, columnspan=3, sticky="w")
        self.bind("<Configure>", lambda e: self._wrap())
        self.load()

    def _wrap(self):
        w = max(180, self.winfo_width() // 2 - 70)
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
    def load(self):
        self._loading = True
        for k, var in self.v.items():
            var.set(settings.get(k))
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
        if key in ("ui_scale", "font_size", "theme"):
            self.restart_lbl.config(text="Appearance changes apply after restarting the app.")
            self.restart_lbl.grid()
            self.restart_btn.grid(row=5, column=0, columnspan=3, sticky="w", pady=(6, 0))
        self.app.pref_changed(key, val)

    def reset(self):
        if not messagebox.askyesno("Reset settings", "Reset all app settings to their defaults?\n"
                                   "(Keyboard settings are not affected.)"):
            return
        settings.reset_prefs()
        self.load()
        self.restart_lbl.config(text="Appearance changes apply after restarting the app.")
        self.restart_btn.grid(row=5, column=0, columnspan=3, sticky="w", pady=(6, 0))
        for k in settings.DEFAULTS:
            self.app.pref_changed(k, settings.get(k))

    def restart(self):
        self.app.restart()
