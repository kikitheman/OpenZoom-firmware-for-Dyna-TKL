"""The "Screen brightness" card (slider and 25/50/75/100 presets) for the Theme tab. Built by theme_tab with one call."""
import threading
import tkinter as tk
from tkinter import ttk

from . import oza, screenbright, theme


def build(owner, parent):
    """Add the card to `parent` (a frame of the Theme tab) and send the saved level to the screen."""
    s = screenbright.sync()
    c = ttk.Frame(parent, style="Card.TFrame", padding=12)
    c.pack(fill="x", pady=(0, 10))
    ttk.Label(c, text="Screen brightness", font=theme.font(15, True)).pack(anchor="w", pady=(0, 6))
    var = tk.IntVar(value=s.level)
    shown = tk.StringVar(value="%d %%" % s.level)
    pending = {"id": None}

    def release(_e=None):
        shown.set("%d %%" % s.set(var.get()))

    def moved(_v):
        shown.set("%d %%" % oza.clamp_brightness(var.get()))
        if pending["id"]:
            owner.after_cancel(pending["id"])
        pending["id"] = owner.after(250, release)           # while dragging: send when the slider rests

    row = ttk.Frame(c)
    row.pack(fill="x")
    ttk.Scale(row, from_=oza.BRIGHT_MIN, to=100, orient="horizontal", variable=var, command=moved).pack(
        side="left", fill="x", expand=True)
    ttk.Label(row, textvariable=shown, width=6).pack(side="left", padx=(8, 0))
    prow = ttk.Frame(c)
    prow.pack(fill="x", pady=(6, 0))
    for p in screenbright.PRESETS:
        def pick(p=p):
            var.set(p)
            shown.set("%d %%" % s.set(p))
        ttk.Button(prow, text="%d %%" % p, width=6, command=pick).pack(side="left", padx=(0, 6))
    def adopt(v):
        if v is None:
            shown.set("%d %%" % s.level)
            return
        var.set(v)
        shown.set("%d %%" % v)

    def read_screen():
        def work():
            v = s.read_back()
            owner.after(0, lambda: adopt(v))
        threading.Thread(target=work, daemon=True, name="openzoom-bright-read").start()

    ttk.Button(prow, text="Read from screen", command=read_screen).pack(side="left", padx=(6, 0))
    ttk.Label(c, text="Dims the backlight of the keyboard screen (needs the OpenZoom screen firmware and the USB cable). "
                      "The lowest setting is %d %%; the screen is never fully black. The keyboard has keys for it too." % oza.BRIGHT_MIN,
              foreground="gray", wraplength=330, justify="left").pack(anchor="w", pady=(6, 0))
    s.start()
