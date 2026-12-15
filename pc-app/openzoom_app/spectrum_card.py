"""The "Audio spectrum" card of the Theme tab: one checkbox that adds the spectrum page to the screen and, only while it
is ticked, captures the PC's audio and feeds the page (spectrum.py).  Off by default; with it off nothing listens.

`tab` is the ThemeTab (it has o, _card, _var, after).  Built by theme_tab with one call, stopped in its destroy()."""
import tkinter as tk
from tkinter import ttk

from . import extras_card, spectrum

COLOURS = (("sp_c1", "Low"), ("sp_c2", "Middle"), ("sp_c3", "Top"))
SETS = {"Classic": ("#00ff00", "#ffff00", "#ff0000"), "Ocean": ("#0060ff", "#00c8ff", "#d0ffff"), "Fire": ("#c00000", "#ff7000", "#ffe040"),
        "Purple": ("#5020ff", "#b030ff", "#ff60d0"), "Mint": ("#008060", "#00e0a0", "#e0ffe0"), "White": ("#909090", "#d0d0d0", "#ffffff")}


def feed_of(tab):
    if getattr(tab, "spectrum_feed", None) is None:
        tab.spectrum_feed = spectrum.SpectrumFeed(spectrum.UsbSender().send)
    return tab.spectrum_feed


def build(tab, parent):
    c = tab._card(parent, "Audio spectrum")
    ttk.Checkbutton(c, text="Audio spectrum page (the screen shows the sound this PC plays)",
                    variable=tab.v.get("bp_spectrum") or tab._var("bp_spectrum", "bool"), command=lambda: toggled(tab)).pack(anchor="w")
    tab.sp_msg = tk.StringVar(value="Off.")
    ttk.Label(c, textvariable=tab.sp_msg, foreground="gray", wraplength=330, justify="left").pack(anchor="w", pady=(6, 0))
    ttk.Label(c, text="Needs the USB cable. Turn the knob with Ctrl or press Fn+PgUp / PgDn to reach the page. The PC listens and sends "
                      "about 20 small frames a second only while this is ticked.", foreground="gray", wraplength=330,
              justify="left").pack(anchor="w", pady=(4, 0))
    row = ttk.Frame(c)
    row.pack(fill="x", pady=(8, 0))
    ttk.Label(row, text="Bar colours").pack(side="left")
    sets = tk.StringVar(value=set_name(tab.o))
    cb = ttk.Combobox(row, textvariable=sets, state="readonly", width=12, values=list(SETS) + ["Custom"])
    cb.pack(side="left", padx=8)
    grid = ttk.Frame(c)
    grid.pack(fill="x", pady=(4, 0))
    for i, (key, label) in enumerate(COLOURS):
        tab._var(key, "str")
        b = tk.Button(grid, text=label, relief="flat", borderwidth=0, padx=6, pady=3, width=10,
                      command=lambda k=key: (tab._pick(k), recoloured(tab)))
        b.grid(row=0, column=i, padx=2, pady=2)
        tab.swatch[key] = b

    def recoloured(tab):
        for key, _ in COLOURS:
            tab._paint(key)
        sets.set(set_name(tab.o))
        extras_card._pages(tab)                  # the screen changes at once

    def chosen(_e):
        for (key, _), colour in zip(COLOURS, SETS.get(sets.get(), ())):
            tab.v[key].set(colour)
        recoloured(tab)
    cb.bind("<<ComboboxSelected>>", chosen)
    for key, _ in COLOURS:
        tab._paint(key)
    if tab.o.get("bp_spectrum"):
        toggled(tab, send_pages=False)


def set_name(o) -> str:
    """The colour set the three colours belong to, or "Custom"."""
    now = tuple(str(o.get(k)).lower() for k, _ in COLOURS)
    return next((n for n, c in SETS.items() if c == now), "Custom")


def toggled(tab, send_pages=True):
    feed = feed_of(tab)
    if tab.o.get("bp_spectrum"):
        feed.start()
        _poll(tab)
    else:
        feed.stop()
        tab.sp_msg.set("Off.")
    if send_pages:
        extras_card._pages(tab)             # the screen's page mask gets or loses bit 6


def _poll(tab):
    feed = getattr(tab, "spectrum_feed", None)
    if feed is not None and feed.running and tab.o.get("bp_spectrum"):
        tab.sp_msg.set("%s  (PC load %.1f %% of one core)" % (feed.note, feed.cpu_percent()))
        tab.after(1000, lambda: _poll(tab))


def stop(tab):
    feed = getattr(tab, "spectrum_feed", None)
    if feed is not None:
        feed.stop()
