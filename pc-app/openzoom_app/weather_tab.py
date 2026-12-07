"""Weather tab: look up a city (Open-Meteo) and send the weather frame to the keyboard screen over USB."""
import threading
import tkinter as tk
from tkinter import messagebox, ttk

from . import settings, weather as W

AUTO_MS = 30 * 60 * 1000


class WeatherTab(ttk.Frame):
    def __init__(self, master, set_status):
        super().__init__(master, padding=16)
        self.set_status = set_status
        self.data = None
        cfg = settings.load()
        self.city = tk.StringVar(value=cfg.get("weather_city", ""))
        self.icon_sel = tk.StringVar(value="Auto")
        self.dry = tk.BooleanVar(value=True)  # safe default: show the frame, do not send
        self.auto = tk.BooleanVar(value=False)
        self.summary = tk.StringVar(value="No weather looked up yet.")
        self._auto_job = None

        card = ttk.Frame(self, style="Card.TFrame", padding=16)
        card.pack(fill="x")
        ttk.Label(card, text="Keyboard screen weather", font=("Segoe UI Semibold", -17)).pack(anchor="w")
        row = ttk.Frame(card)
        row.pack(fill="x", pady=(10, 4))
        ttk.Label(row, text="City").pack(side="left")
        e = ttk.Entry(row, textvariable=self.city)
        e.pack(side="left", fill="x", expand=True, padx=8)
        e.bind("<Return>", lambda ev: self.lookup())
        ttk.Button(row, text="Look up", command=self.lookup).pack(side="left")
        ttk.Label(card, textvariable=self.summary, justify="left", font=("Segoe UI Semibold", -15)).pack(anchor="w", pady=(8, 4))
        row = ttk.Frame(card)
        row.pack(fill="x", pady=4)
        ttk.Label(row, text="Icon").pack(side="left")
        self.cb = ttk.Combobox(row, textvariable=self.icon_sel, state="readonly", width=40,
                               values=["Auto"] + ["%d - %s" % (i, n) for i, n in W.ICON_NAMES.items()])
        self.cb.pack(side="left", padx=8)
        self.cb.bind("<<ComboboxSelected>>", lambda e: self._show_frame())
        ttk.Checkbutton(card, text="Dry run: only show the frame bytes, do not send", variable=self.dry,
                        command=self._show_frame).pack(anchor="w", pady=(6, 0))
        ttk.Checkbutton(card, text="Auto-refresh and send every 30 minutes while the app is open", variable=self.auto,
                        command=self._auto_changed).pack(anchor="w")
        self.send_btn = ttk.Button(card, text="Send to keyboard", style="Accent.TButton", command=self.send, state="disabled")
        self.send_btn.pack(anchor="w", pady=(12, 0))
        self.out = tk.Text(self, height=6, wrap="word")
        self.out.pack(fill="both", expand=True, pady=(12, 0))
        self.note = ttk.Label(self, foreground="gray", justify="left", wraplength=800,
                              text="Only the city name goes to Open-Meteo's geocoding service; the forecast request carries the "
                                   "resulting coordinates. Celsius only (as the vendor page). Needs the USB cable. Icon meaning on the "
                                   "screen is unverified: try the icon override. " + "Frame format read from the vendor page and firmware; not yet tested on hardware.")
        self.note.pack(anchor="w", pady=(8, 0), fill="x")
        self.bind("<Configure>", lambda e: self.note.config(wraplength=max(200, self.winfo_width() - 40)))

    # ------------------------------------------------------------ helpers
    def _icon(self):
        s = self.icon_sel.get()
        return self.data["icon"] if s == "Auto" or not self.data else int(s.split(" ")[0])

    def _report(self):
        d = self.data
        return W.weather_report(self._icon(), d["temp"], d["tmax"], d["tmin"])

    def _show_frame(self):
        if not self.data:
            return
        rep = self._report()
        self.out.delete("1.0", "end")
        self.out.insert("end", "Report (32 bytes, Raw HID 0x1C):\n%s\n\nScreen frame: %s\n" % (rep.hex(" "), rep[8:8 + rep[5]].hex(" ")))

    # ------------------------------------------------------------ lookup
    def lookup(self, then=None):
        city = self.city.get()
        settings.update(weather_city=city)
        self.summary.set("Looking up...")

        def work():
            try:
                res = W.lookup(city)
                self.after(0, lambda: self._got(res, then))
            except W.WeatherError as e:
                self.after(0, lambda m=str(e): self._failed(m, then))
        threading.Thread(target=work, daemon=True).start()

    def _got(self, d, then):
        self.data = d
        self.summary.set("%s, %s: %.1f C (min %.1f / max %.1f), %s\nScreen icon %d (%s)" % (
            d["name"], d["country"], d["temp"], d["tmin"], d["tmax"], d["text"], d["icon"], W.ICON_NAMES[d["icon"]]))
        self.send_btn.config(state="normal")
        self._show_frame()
        if then:
            then()

    def _failed(self, msg, then):
        self.summary.set(msg)
        if not then:
            messagebox.showerror("Weather", msg)
        else:
            self.set_status("Error", "Weather: " + msg)

    # ------------------------------------------------------------ send
    def send(self, quiet=False):
        if not self.data:
            return
        self._show_frame()
        if self.dry.get():
            self.set_status("Idle", "Dry run: frame shown, nothing sent")
            return
        from . import hid_win, via
        try:
            path = hid_win.find_raw_path()
            if not path:
                raise via.TransportError("Keyboard not found. Connect it with the USB cable.")
            t = hid_win.Transport(path)
            try:
                ack = t.exchange(self._report())
            finally:
                t.close()
            if not W.ack_ok(ack):
                raise via.TransportError("The keyboard did not accept the frame (reply %s)." % bytes(ack[:4]).hex(" "))
        except via.TransportError as e:
            self.set_status("Error", str(e))
            if not quiet:
                messagebox.showerror("Weather", str(e))
            return
        self.set_status("Done", "Weather sent to keyboard")

    # ------------------------------------------------------------ auto refresh
    def _auto_changed(self):
        if self._auto_job:
            self.after_cancel(self._auto_job)
            self._auto_job = None
        if self.auto.get():
            self._tick()

    def _tick(self):
        if not self.auto.get():
            return
        self.lookup(then=lambda: self.send(quiet=True))
        self._auto_job = self.after(AUTO_MS, self._tick)
