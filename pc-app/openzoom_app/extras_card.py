"""The "Screen extras" card of the Theme tab: built-in pages, weather, notification counts, now playing, timer, banners.

Kept out of theme_tab.py so that file stays small.  `tab` is the ThemeTab (it has o, _card, _var, feeder, feed_msg)."""
try:
    import tkinter as tk
    from tkinter import ttk
except ImportError:        # the GPU interface is packed without tkinter and only uses page_mask() from here
    tk = ttk = None

from . import looks, screenextras as X, screenfeed, screentheme as T, settings, weather

PAGES = (("bp_system", "System information"), ("bp_weather", "Weather"), ("bp_notif", "Notifications"),
         ("bp_media", "Now playing"), ("bp_timer", "Timer and Pomodoro"), ("bp_pet", "Typing pet"))


def page_mask(o) -> int:
    return (sum(1 << i for i, (k, _) in enumerate(PAGES) if o.get(k)) | (0x40 if o.get("bp_spectrum") else 0)   # bit 6: spectrum_card
            | (0x80 if o.get("bp_calendar") else 0) | (0x100 if o.get("bp_layers") else 0) | (0x200 if o.get("bp_links") else 0))


def toast_flags(o) -> int:
    return (1 if o.get("toast_layer") else 0) | (2 if o.get("toast_battery") else 0)


def pages(o) -> bytes:
    return X.pages_frame(page_mask(o), toast_flags(o), looks.spectrum_colours(o), (o.get("bp_menu", 0), o.get("bp_icons", 0)), o.get("bp_look", looks.GLASS))


def attach(tab, collector):
    """Give the live feed its extra sources, driven by the card's checkboxes (read every second)."""
    city = lambda: tab.o.get("x_city") or settings.load().get("weather_city", "")
    tab.x_sources = {"weather": X.WeatherSource(city), "notif": X.PaneSource(), "media": X.MediaSource()}
    tab.x_sources["media"].options = tab.x_sources["notif"].options = lambda: tab.o

    class Live(list):                                   # the enabled sources only
        def __iter__(self):
            for key in ("media", "notif"):
                if not tab.o.get("x_" + key):
                    tab.x_sources[key].stop()           # unticked: end its helper process
            return iter([src for key, src in tab.x_sources.items() if tab.o.get("x_" + key)])
    collector.extras = Live()
    collector.periodic = lambda: [pages(tab.o)]


def stop(tab):
    for key in ("media", "notif"):
        src = getattr(tab, "x_sources", {}).get(key)
        if src is not None:
            src.close()


def send(tab, frames):
    """Send frames through the feeder's sender, in the background (the keyboard may not be connected)."""
    import threading

    def run():
        try:
            if tab.feeder is None:
                tab.feeder = screenfeed.Feeder(screenfeed.Collector(), screenfeed.usb_sender())
            tab.feeder.send(frames)
            tab.x_msg.set("Sent.")
        except Exception as e:
            tab.x_msg.set(str(e))
    threading.Thread(target=run, daemon=True).start()


def build_pages(tab, parent):
    """The "Pages on the screen" card, at the top of the options: which built-in pages the knob and Fn+PgUp / PgDn go through."""
    from . import spectrum_card
    tab.x_msg = tk.StringVar(value="")
    c = tab._card(parent, "Pages on the screen")
    grid = ttk.Frame(c)
    grid.pack(fill="x")
    for i, (key, label) in enumerate(PAGES + (("bp_spectrum", "Audio spectrum"), ("bp_calendar", "Calendar (the date)"), ("bp_layers", "Layers (shows the active one)"), ("bp_links", "Connections (USB, Bluetooth 1 to 3, 2.4 GHz)"))):
        changed = (lambda: spectrum_card.toggled(tab)) if key == "bp_spectrum" else (lambda: _pages(tab))
        ttk.Checkbutton(grid, text=label, variable=tab._var(key, "bool"), command=changed).grid(row=i // 2, column=i % 2, sticky="w", padx=(0, 12))
    ttk.Label(c, text="Untick a page and the screen skips it at once. The status page and the picture always stay. The app tells the "
                      "screen again at every start; without the app the screen shows its usual pages.", foreground="gray", wraplength=330,
              justify="left").pack(anchor="w", pady=(6, 0))


def build(tab, parent):
    c = tab._card(parent, "Screen extras")
    ttk.Label(c, text="Data for those pages (needs the live feed)").pack(anchor="w")
    row = ttk.Frame(c)
    row.pack(fill="x", pady=(2, 0))
    ttk.Checkbutton(row, text="Weather for", variable=tab._var("x_weather", "bool")).pack(side="left")
    ttk.Entry(row, textvariable=tab._var("x_city", "str"), width=18).pack(side="left", padx=6)
    ttk.Label(row, text="(blank = the Screen tab's city)", foreground="gray").pack(side="left")
    ttk.Checkbutton(c, text="Notifications (the Windows notification pane; starts a small PowerShell helper)", variable=tab._var("x_notif", "bool")).pack(anchor="w", pady=(2, 0))
    ttk.Checkbutton(c, text="Show a new notification as a banner on the screen, whichever page it is on", variable=tab._var("x_notif_banner", "bool")).pack(anchor="w", padx=(18, 0))
    ttk.Checkbutton(c, text="Now playing (Windows media session; starts a small PowerShell helper)", variable=tab._var("x_media", "bool")).pack(anchor="w")
    ttk.Label(c, text="Banners the screen shows by itself").pack(anchor="w", pady=(6, 0))
    ttk.Checkbutton(c, text="Layer change", variable=tab._var("toast_layer", "bool"), command=lambda: _pages(tab)).pack(anchor="w")
    ttk.Checkbutton(c, text="Low battery", variable=tab._var("toast_battery", "bool"), command=lambda: _pages(tab)).pack(anchor="w")
    row = ttk.Frame(c)
    row.pack(fill="x", pady=(6, 0))
    ttk.Button(row, text="Set keyboard lighting to the theme's accent colour", command=lambda: sync_lighting(tab)).pack(side="left")
    ttk.Label(c, text="Uses the Keyboard tab's connection (connect there first); it changes the lighting colour, not the effect.",
              foreground="gray", wraplength=360, justify="left").pack(anchor="w")
    ttk.Label(c, text="Timer on the screen").pack(anchor="w", pady=(6, 0))
    row = ttk.Frame(c)
    row.pack(fill="x", pady=(2, 0))
    tab.x_minutes = tk.StringVar(value="5")
    ttk.Button(row, text="Stopwatch", command=lambda: send(tab, [X.timer_frame(X.TIMER_STOPWATCH)])).pack(side="left")
    ttk.Button(row, text="Pause / resume", command=lambda: send(tab, [X.timer_frame(X.TIMER_PAUSE)])).pack(side="left", padx=4)
    ttk.Button(row, text="Stop", command=lambda: send(tab, [X.timer_frame(X.TIMER_RESET)])).pack(side="left")
    row = ttk.Frame(c)
    row.pack(fill="x", pady=(4, 0))
    ttk.Entry(row, textvariable=tab.x_minutes, width=5).pack(side="left")
    ttk.Button(row, text="Minute countdown", command=lambda: _countdown(tab)).pack(side="left", padx=4)
    ttk.Button(row, text="Pomodoro 25/5", command=lambda: send(tab, [X.timer_frame(X.TIMER_POMODORO, 25, 5)])).pack(side="left")
    row = ttk.Frame(c)
    row.pack(fill="x", pady=(6, 0))
    tab.x_toast = tk.StringVar(value="Hello from the PC")
    ttk.Entry(row, textvariable=tab.x_toast, width=26).pack(side="left")
    ttk.Button(row, text="Show banner", command=lambda: send(tab, [X.toast_frame(tab.x_toast.get(), 5)])).pack(side="left", padx=4)
    ttk.Label(c, textvariable=tab.x_msg, foreground="gray", wraplength=360, justify="left").pack(anchor="w", pady=(4, 0))


def sync_lighting(tab):
    """Keyboard lighting hue / saturation from the theme's connection (accent) colour, through the Keyboard tab's VIA link."""
    kbd = getattr(tab.winfo_toplevel(), "kbd_tab", None)
    via = getattr(kbd, "via", None)
    if not via:
        tab.x_msg.set("Connect the keyboard on the Keyboard tab first.")
        return
    try:
        hue, sat = X.colour_to_hs(tab.o.get("accent") or "#00ffff")
        via.rgb_set("color", hue, sat)
        tab.x_msg.set("Lighting colour set (hue %d, saturation %d). Save it on the Keyboard tab to keep it." % (hue, sat))
    except Exception as e:
        tab.x_msg.set("Could not set the lighting: %s" % e)


def _countdown(tab):
    try:
        minutes = float(tab.x_minutes.get().replace(",", "."))
    except ValueError:
        tab.x_msg.set("Enter the minutes as a number.")
        return
    send(tab, [X.countdown_frame(round(minutes * 60))])


def _pages(tab):
    send(tab, [pages(tab.o)])
