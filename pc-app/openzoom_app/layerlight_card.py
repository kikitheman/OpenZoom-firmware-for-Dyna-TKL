"""The "Layers" page of the Lighting tab: each of layers 1 to 3 can have its own lighting, which the keyboard switches to by itself
when that layer is the one in use (no PC needed, works over Bluetooth and 2.4 GHz too). Needs the firmware with zd_layerlight."""
import tkinter as tk
from tkinter import ttk

from . import via as V

NAMES = {1: "Layer 1 (while Fn is held)", 2: "Layer 2", 3: "Layer 3"}
DEFAULT = {"on": False, "effect": 1, "hue": 0, "sat": 255, "brightness": 255}


def build(tab, light_nb):
    """Add the page to the Lighting notebook; `tab` is the KeyboardTab (uses tab.via and tab._do)."""
    f = ttk.Frame(light_nb, padding=16)
    light_nb.add(f, text="Layers")
    ttk.Label(f, foreground="gray", wraplength=620, justify="left",
              text="Give a layer its own lighting. The keyboard switches to it when you use that layer and back to your normal lighting "
                   "when you leave it. Press Save to keep it after unplugging. Needs keyboard firmware with this feature.").pack(anchor="w", pady=(0, 10))
    tab.ll_rows = {}
    for n in (1, 2, 3):
        card = ttk.Frame(f, style="Card.TFrame", padding=12)
        card.pack(fill="x", pady=(0, 10))
        row = {"on": tk.BooleanVar(), "effect": tk.StringVar(value=dict(V.EFFECTS)[1]), "hue": tk.IntVar(), "sat": tk.IntVar(value=255),
               "brightness": tk.IntVar(value=255)}
        tab.ll_rows[n] = row
        ttk.Checkbutton(card, text=NAMES[n], variable=row["on"], command=lambda n=n: send(tab, n)).grid(row=0, column=0, columnspan=4, sticky="w")
        ttk.Label(card, text="Effect").grid(row=1, column=0, sticky="w", pady=2)
        cb = ttk.Combobox(card, textvariable=row["effect"], state="readonly", width=20, values=[x for _, x in V.EFFECTS])
        cb.grid(row=1, column=1, sticky="w", padx=8)
        cb.bind("<<ComboboxSelected>>", lambda e, n=n: send(tab, n))
        for i, (k, label) in enumerate((("hue", "Hue"), ("sat", "Saturation"), ("brightness", "Brightness"))):
            ttk.Label(card, text=label).grid(row=2 + i, column=0, sticky="w")
            s = ttk.Scale(card, from_=0, to=255, variable=row[k], length=240)
            s.grid(row=2 + i, column=1, sticky="w", padx=8, pady=2)
            s.bind("<ButtonRelease-1>", lambda e, n=n: send(tab, n))
    bar = ttk.Frame(f)
    bar.pack(fill="x")
    ttk.Button(bar, text="Read from keyboard", command=lambda: read(tab)).pack(side="left")
    ttk.Button(bar, text="Save to keyboard", style="Accent.TButton", command=lambda: save(tab)).pack(side="left", padx=8)
    tab.ll_msg = tk.StringVar(value="")
    ttk.Label(f, textvariable=tab.ll_msg, foreground="gray", wraplength=620, justify="left").pack(anchor="w", pady=(8, 0))
    return f


def values(tab, n):
    """The entry of layer n as the firmware takes it (clamped)."""
    r = tab.ll_rows[n]
    names = {name: i for i, name in V.EFFECTS}
    clamp = lambda v: max(0, min(255, int(float(v))))
    return {"on": bool(r["on"].get()), "effect": names.get(r["effect"].get(), 1),
            "hue": clamp(r["hue"].get()), "sat": clamp(r["sat"].get()), "brightness": clamp(r["brightness"].get())}


def show(tab, entries):
    for n, e in zip((1, 2, 3), entries):
        r = tab.ll_rows[n]
        r["on"].set(e["on"])
        r["effect"].set(dict(V.EFFECTS).get(e["effect"], dict(V.EFFECTS)[1]))
        for k in ("hue", "sat", "brightness"):
            r[k].set(e[k])


def send(tab, n):
    if not getattr(tab, "via", None):
        tab.ll_msg.set("Connect the keyboard first.")
        return
    d = values(tab, n)
    tab._do(lambda: (tab.via.layerlight_set(n, d), True)[1], "Setting layer %d lighting" % n)


def read(tab):
    got = {}
    if tab._do(lambda: got.setdefault("v", tab.via.layerlight_get()) or True, "Reading layer lighting"):
        if got["v"] is None:
            tab.ll_msg.set("This keyboard firmware has no lighting per layer. Update the firmware first.")
        else:
            show(tab, got["v"])
            tab.ll_msg.set("Read from the keyboard.")


def save(tab):
    if tab._do(lambda: (tab.via.tool_save(), True)[1], "Saving layer lighting"):
        tab.ll_msg.set("Saved on the keyboard (together with its other settings).")
