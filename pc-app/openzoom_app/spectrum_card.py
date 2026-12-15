"""The "Audio spectrum" card of the Theme tab: one checkbox that adds the spectrum page to the screen and, only while it
is ticked, captures the PC's audio and feeds the page (spectrum.py).  Off by default; with it off nothing listens.

`tab` is the ThemeTab (it has o, _card, _var, after).  Built by theme_tab with one call, stopped in its destroy()."""
import tkinter as tk
from tkinter import ttk

from . import extras_card, spectrum


def feed_of(tab):
    if getattr(tab, "spectrum_feed", None) is None:
        tab.spectrum_feed = spectrum.SpectrumFeed(spectrum.UsbSender().send)
    return tab.spectrum_feed


def build(tab, parent):
    c = tab._card(parent, "Audio spectrum")
    ttk.Checkbutton(c, text="Audio spectrum page (the screen shows the sound this PC plays)",
                    variable=tab._var("bp_spectrum", "bool"), command=lambda: toggled(tab)).pack(anchor="w")
    tab.sp_msg = tk.StringVar(value="Off.")
    ttk.Label(c, textvariable=tab.sp_msg, foreground="gray", wraplength=330, justify="left").pack(anchor="w", pady=(6, 0))
    ttk.Label(c, text="Needs the USB cable. Turn the knob with Ctrl or press Fn+PgUp / PgDn to reach the page. The PC listens and sends "
                      "about 20 small frames a second only while this is ticked.", foreground="gray", wraplength=330,
              justify="left").pack(anchor="w", pady=(4, 0))
    if tab.o.get("bp_spectrum"):
        toggled(tab, send_pages=False)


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
