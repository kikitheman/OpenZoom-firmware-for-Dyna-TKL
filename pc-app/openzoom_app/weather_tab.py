"""Weather tab: type a city, the weather is looked up by itself; one click sends it (and the PC time) to the keyboard screen.

All network and USB work runs on worker threads; results come back to the UI thread by polling (never blocks the UI).
"""
import datetime as _dt
import threading
import time
import tkinter as tk
from tkinter import ttk

from . import screentime, settings, sysinfo, theme, weather as W
from .skeleton import Skeleton

DEBOUNCE_MS = 800
STALE_S = 5 * 60  # "Send" looks up again when the cached result is older than this


class WeatherTab(ttk.Frame):
    def __init__(self, master, set_status, fetch=None, sender=None, now=None, monitor=None):
        super().__init__(master, padding=16)
        self.set_status = set_status
        self.fetch = fetch                      # injectable HTTP layer (tests); None = real network
        self.sender = sender or W.send_report   # injectable USB layer (tests)
        self.now = now or _dt.datetime.now
        self.monitor = monitor or sysinfo.Monitor()   # injectable sensor layer (tests)
        self._mon_job = None
        self._mon_busy = False
        self.mon_on = tk.BooleanVar(value=settings.get("sysinfo_enabled"))
        self.mon_info = tk.StringVar(value="Waiting for the first reading...")
        self.data, self.data_city, self.data_time = None, None, 0.0
        self._gen = 0                           # newest lookup wins
        self._debounce_job = self._auto_job = self._clock_job = None
        cfg = settings.load()
        self.city = tk.StringVar(value=cfg.get("weather_city", ""))
        self.icon_sel = tk.StringVar(value="Auto")
        self.auto = tk.BooleanVar(value=False)
        self.summary = tk.StringVar(value="Type a city name; the weather appears here by itself.")
        self.time_auto = tk.BooleanVar(value=settings.get("time_autosync"))
        self.time_info = tk.StringVar(value="Not synced yet.")
        self._last_wall = time.time()
        self._next_time_sync = 0.0
        self._time_busy = False

        card = ttk.Frame(self, style="Card.TFrame", padding=16)
        card.pack(fill="x")
        ttk.Label(card, text="Keyboard screen weather", font=theme.font(17, True)).pack(anchor="w")
        row = ttk.Frame(card)
        row.pack(fill="x", pady=(10, 4))
        ttk.Label(row, text="City").pack(side="left")
        self.entry = ttk.Entry(row, textvariable=self.city)
        self.entry.pack(side="left", fill="x", expand=True, padx=8)
        self.city.trace_add("write", lambda *a: self._typed())
        ttk.Label(card, textvariable=self.summary, justify="left", font=theme.font(15, True), wraplength=700).pack(anchor="w", pady=(8, 4))
        self.sum_lbl = card.winfo_children()[-1]
        self.sk_sum = Skeleton(card, lines=(.55, .8))                 # shown while the weather is looked up
        row = ttk.Frame(card)
        row.pack(fill="x", pady=4)
        ttk.Label(row, text="Icon").pack(side="left")
        self.cb = ttk.Combobox(row, textvariable=self.icon_sel, state="readonly", width=40,
                               values=["Auto"] + ["%d - %s" % (i, n) for i, n in W.ICON_NAMES.items()])
        self.cb.pack(side="left", padx=8)
        self.cb.bind("<<ComboboxSelected>>", lambda e: self._show_frame())
        self.auto_cb = ttk.Checkbutton(card, variable=self.auto, command=self._auto_changed)
        self.auto_cb.pack(anchor="w", pady=(6, 0))
        self._auto_label()
        self.send_btn = ttk.Button(card, text="Send to keyboard", style="Accent.TButton", command=self.send)
        self.send_btn.pack(anchor="w", pady=(12, 0))

        tc = ttk.Frame(self, style="Card.TFrame", padding=16)
        tc.pack(fill="x", pady=(12, 0))
        ttk.Label(tc, text="Time and date", font=theme.font(17, True)).pack(anchor="w")
        ttk.Label(tc, text="Sets the keyboard screen clock from this PC's local time (24-hour; the screen has no 12-hour mode).",
                  foreground="gray", wraplength=700).pack(anchor="w", pady=(2, 6))
        r = ttk.Frame(tc)
        r.pack(fill="x")
        self.sync_btn = ttk.Button(r, text="Sync now", style="Accent.TButton", command=self.sync_time)
        self.sync_btn.pack(side="left")
        self.time_cb = ttk.Checkbutton(r, variable=self.time_auto, command=self._time_auto_changed)
        self.time_cb.pack(side="left", padx=14)
        self._time_label()
        ttk.Label(tc, textvariable=self.time_info, justify="left").pack(anchor="w", pady=(6, 0))

        mc = ttk.Frame(self, style="Card.TFrame", padding=16)
        mc.pack(fill="x", pady=(12, 0))
        ttk.Label(mc, text="System monitor", font=theme.font(17, True)).pack(anchor="w")
        ttk.Label(mc, text="Sends CPU temperature, GPU temperature, fan speed and network speed to the screen's system info page "
                           "while the app is open and the keyboard is connected by USB. A value the PC cannot provide is shown as "
                           "unavailable here (the screen gets 0 for it).", foreground="gray", wraplength=700).pack(anchor="w", pady=(2, 6))
        self.mon_cb = ttk.Checkbutton(mc, variable=self.mon_on, command=self._mon_toggled)
        self.mon_cb.pack(anchor="w")
        self._mon_label()
        self.mon_lbl = ttk.Label(mc, textvariable=self.mon_info, justify="left")
        self.mon_lbl.pack(anchor="w", pady=(6, 0))
        self.sk_mon = Skeleton(mc, lines=(.5, .7, .6))
        self.after(50, lambda: self.sk_mon.begin(self.mon_lbl) if self.mon_on.get() and self.mon_info.get().startswith("Waiting") else None)

        self.out = tk.Text(self, height=5, wrap="word")
        self.out.pack(fill="both", expand=True, pady=(12, 0))
        self.note = ttk.Label(self, foreground="gray", justify="left", wraplength=800,
                              text="Only the city name goes to Open-Meteo's geocoding service; the forecast request carries the "
                                   "resulting coordinates. The keyboard always receives Celsius (the screen's own format); the units setting only changes what is shown here. Needs the USB cable. "
                                   "Thunderstorms show the rain icon (the screen has no storm icon).")
        self.note.pack(anchor="w", pady=(8, 0), fill="x")
        self.bind("<Configure>", lambda e: (self.note.config(wraplength=max(200, self.winfo_width() - 40)),
                                            self.sum_lbl.config(wraplength=max(200, self.winfo_width() - 80))))
        self._clock_job = self.after(10000, self._clock_tick)
        self._mon_job = self.after(1500, self._mon_tick)
        if self.city.get().strip():
            self._debounce_job = self.after(300, self._lookup_now)

    # ------------------------------------------------------------ helpers
    def _auto_label(self):
        self.auto_cb.config(text="Auto-refresh and send every %d minutes while the app is open" % settings.get("weather_interval_min"))

    def _time_label(self):
        self.time_cb.config(text="Auto-sync: when the keyboard connects, then every %d minutes" % settings.get("time_interval_min"))

    def prefs_changed(self):
        """Settings tab changed the interval, units or time-sync options."""
        self._auto_label()
        self._time_label()
        if self.time_auto.get() != settings.get("time_autosync"):
            self.time_auto.set(settings.get("time_autosync"))
        if self.data:
            self._show_summary()
        if self.auto.get():  # restart the timer with the new interval
            self._auto_changed()
        if self.mon_on.get() != settings.get("sysinfo_enabled"):
            self.mon_on.set(settings.get("sysinfo_enabled"))
        self._mon_label()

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

    def _bg(self, work, done):
        """Run work() on a thread; done(result, error) on the UI thread."""
        box = {}

        def run():
            try:
                box["r"] = work()
            except Exception as e:
                box["e"] = e
            box["done"] = True
        threading.Thread(target=run, daemon=True, name="openzoom-bg").start()

        def poll():
            if not box.get("done"):
                self.after(30, poll)
                return
            done(box.get("r"), box.get("e"))
        self.after(30, poll)

    # ------------------------------------------------------------ lookup (automatic)
    def _typed(self):
        if self._debounce_job:
            self.after_cancel(self._debounce_job)
        self._gen += 1
        if not self.city.get().strip():
            self._debounce_job = None
            self.summary.set("Type a city name; the weather appears here by itself.")
            return
        self.summary.set("Waiting for you to finish typing...")
        self._debounce_job = self.after(DEBOUNCE_MS, self._lookup_now)

    def _lookup_now(self, then=None):
        self._debounce_job = None
        city = self.city.get().strip()
        settings.update(weather_city=self.city.get())
        self._gen += 1
        gen = self._gen
        if not city:
            return
        self.summary.set("Looking up %s..." % city)
        self.sk_sum.begin(self.sum_lbl)

        def done(res, err):
            if gen != self._gen:
                return  # the user typed on: an older answer is dropped
            self.sk_sum.end()
            if err is not None:
                msg = str(err) if isinstance(err, W.WeatherError) else "Unexpected error: %r" % (err,)
                self.summary.set(msg)
                self.set_status("Error", "Weather: " + msg)
                if then:
                    then(False)
                return
            self.data, self.data_city, self.data_time = res, city, time.monotonic()
            self._show_summary()
            self._show_frame()
            if then:
                then(True)
        self._bg(lambda: W.lookup(city, self.fetch), done)

    def _show_summary(self):
        d, u = self.data, settings.get("weather_units")
        self.summary.set("%s, %s: %s (min %s / max %s), %s\nScreen icon %d (%s)" % (
            d["name"], d["country"], settings.fmt_temp(d["temp"], u), settings.fmt_temp(d["tmin"], u),
            settings.fmt_temp(d["tmax"], u), d["text"], d["icon"], W.ICON_NAMES[d["icon"]]))

    # ------------------------------------------------------------ send (one click: look up if needed, then send)
    def _fresh(self):
        return (self.data is not None and self.data_city == self.city.get().strip()
                and time.monotonic() - self.data_time < STALE_S)

    def send(self, quiet=False):
        if not self.city.get().strip():
            self.summary.set("Enter a city name first.")
            return
        if self._debounce_job:
            self.after_cancel(self._debounce_job)
            self._debounce_job = None
        if self._fresh():
            self._send_now(quiet)
        else:
            self._lookup_now(then=lambda ok: ok and self._send_now(quiet))

    def _send_now(self, quiet=False):
        rep = self._report()
        self.send_btn.config(state="disabled")

        def done(_r, err):
            self.send_btn.config(state="normal")
            if err is not None:
                self.summary.set("%s\nNot sent: %s" % (self.summary.get().split("\nNot sent")[0], err))
                self.set_status("Error", str(err))
                return
            self.set_status("Done", "Weather sent to keyboard")
        self._bg(lambda: self.sender(rep), done)

    # ------------------------------------------------------------ auto refresh (weather)
    def _auto_changed(self):
        if self._auto_job:
            self.after_cancel(self._auto_job)
            self._auto_job = None
        if self.auto.get():
            self._tick()

    def _tick(self):
        if not self.auto.get():
            return
        self.send(quiet=True)
        self._auto_job = self.after(settings.get("weather_interval_min") * 60 * 1000, self._tick)

    # ------------------------------------------------------------ time and date
    def sync_time(self, auto=False):
        if self._time_busy:
            return
        self._time_busy = True
        self.sync_btn.config(state="disabled")
        now = self.now()
        rep = screentime.time_report(now)

        def done(_r, err):
            self._time_busy = False
            self.sync_btn.config(state="normal")
            self._next_time_sync = time.time() + settings.get("time_interval_min") * 60
            if err is not None:
                self.time_info.set("Sync failed (%s): %s" % (now.strftime("%H:%M:%S"), err))
                self.set_status("Error", "Time sync: %s" % err)
                return
            self.time_info.set("Last sync: %s (%s)" % (now.strftime("%Y-%m-%d %H:%M:%S"), ("automatic" if auto else "manual") + (", over Bluetooth" if _r == "bluetooth" else "")))
            self.set_status("Done", "Screen time set")
        def work():
            try:
                return self.sender(rep)
            except Exception as usb_err:
                if not settings.get("time_via_bluetooth"):
                    raise
                from . import ble
                try:
                    ble.sync_time(now)
                except ble.UploadError as e:
                    raise RuntimeError("no cable (%s); Bluetooth: %s" % (usb_err, e))
                return "bluetooth"
        self._bg(work, done)

    def _time_auto_changed(self):
        settings.update(time_autosync=bool(self.time_auto.get()))
        self._next_time_sync = 0.0

    def keyboard_connected(self):
        """The Keyboard tab connected to the keyboard (also after re-plugging): sync the clock once."""
        if settings.get("time_autosync"):
            self.after(1500, lambda: self.sync_time(auto=True))  # let the screen finish its own start-up

    def _clock_tick(self):
        """Every 10 s: sync when due; a jump in wall-clock time means the PC slept, so sync after waking."""
        try:
            now = time.time()
            woke = now - self._last_wall > 60
            self._last_wall = now
            if settings.get("time_autosync") and self._next_time_sync and (woke or now >= self._next_time_sync):
                self.sync_time(auto=True)
        finally:
            self._clock_job = self.after(10000, self._clock_tick)

    # ------------------------------------------------------------ system monitor
    def _mon_label(self):
        self.mon_cb.config(text="Send system info to the screen every %d seconds" % settings.get("sysinfo_interval_s"))

    def _mon_toggled(self):
        settings.update(sysinfo_enabled=bool(self.mon_on.get()))
        if not self.mon_on.get():
            self.sk_mon.end()
            self.mon_info.set("Off.")

    def _mon_tick(self):
        """Sample the sensors on a worker thread, show them, and send one 0x1C report. Errors stay in this card
        (the keyboard is often simply not connected), so the status bar is not spammed every few seconds."""
        try:
            if self.mon_on.get() and not self._mon_busy:
                self._mon_busy = True

                def work():
                    s = self.monitor.sample()
                    err = None
                    try:
                        self.sender(sysinfo.report_from_sample(s))
                    except Exception as e:
                        err = e
                    return s, err

                def done(res, err):
                    self._mon_busy = False
                    self.sk_mon.end()
                    if not self.mon_on.get():
                        return  # switched off while a reading was in flight
                    if err is not None:
                        self.mon_info.set("Reading failed: %r" % (err,))
                        return
                    s, send_err = res
                    lines = sysinfo.describe(s)
                    lines.append(("Not sent: %s" % send_err) if send_err is not None else "Sent to the keyboard.")
                    text = "\n".join(lines)
                    self.mon_info.set(text)
                self._bg(work, done)
        finally:
            self._mon_job = self.after(settings.get("sysinfo_interval_s") * 1000, self._mon_tick)

    def destroy(self):
        for j in (self._debounce_job, self._auto_job, self._clock_job, self._mon_job):
            if j:
                self.after_cancel(j)
        super().destroy()
