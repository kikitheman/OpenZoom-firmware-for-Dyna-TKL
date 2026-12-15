"""The "Now playing page" card of the Theme tab: what the page shows. The PC designs the page (screentheme.now_playing_page)
and the live feed sends it to the screen when the song or an option here changes, within about a second."""
import tkinter as tk
from tkinter import ttk

from . import screentheme as T

CHECKS = (("np_cover", "Album cover"), ("np_artist", "Artist"), ("np_elapsed", "Elapsed time"), ("np_left", "Time left (-2:31)"),
          ("np_bar", "Progress line"))
SONG = {"On several rows": True, "One row, scrolling": False}
SIZES = {"Small": 2, "Medium": 3, "Large": 4}
COLOURS = (("np_c1", "Artist"), ("np_c2", "Song"), ("np_c3", "Time"), ("np_c4", "Line"))


def build(tab, parent):
    c = tab._card(parent, "Now playing page")
    show = lambda: tab.page_v.set("Now playing")         # the preview turns to the page being changed
    grid = ttk.Frame(c)
    grid.pack(fill="x")
    for i, (key, label) in enumerate(CHECKS):
        ttk.Checkbutton(grid, text=label, variable=tab._var(key, "bool"), command=show).grid(row=i // 2, column=i % 2, sticky="w", padx=(0, 12))
    for label, key, names in (("Song name", "np_rows", SONG), ("Time size", "np_time_size", SIZES)):
        row = ttk.Frame(c)
        row.pack(fill="x", pady=(6, 0))
        ttk.Label(row, text=label, width=12).pack(side="left")
        var = tk.StringVar(value=next((n for n, v in names.items() if v == tab.o[key]), list(names)[0]))
        cb = ttk.Combobox(row, textvariable=var, state="readonly", width=20, values=list(names))
        cb.pack(side="left", padx=4)
        real = tab._var(key, "bool" if key == "np_rows" else "int")
        real.trace_add("write", lambda *a, v=var, r=real, n=names: v.set(next((t for t, x in n.items() if x == r.get()), v.get())))
        cb.bind("<<ComboboxSelected>>", lambda e, v=var, r=real, n=names: (show(), r.set(n[v.get()])))
    grid = ttk.Frame(c)
    grid.pack(fill="x", pady=(8, 0))
    for i, (key, label) in enumerate(COLOURS):
        tab._var(key, "str")
        b = tk.Button(grid, text=label, relief="flat", borderwidth=0, padx=6, pady=3, width=8,
                      command=lambda k=key: (show(), tab._pick(k)))
        b.grid(row=0, column=i, padx=2, pady=2)
        tab.swatch[key] = b
        tab._paint(key)
    ttk.Label(c, text="The screen follows within about a second while the live feed runs. A song name that fits two rows is shown in "
                      "large letters, a longer one in small letters on up to four.", foreground="gray", wraplength=330,
              justify="left").pack(anchor="w", pady=(6, 0))


def preview(tab, img, page, mask):
    """The page as the screen shows it, with the track that is playing or an example."""
    media = getattr(tab, "x_sources", {}).get("media")
    info = media.info if media else None
    from .screenextras import screen_text
    artist, title = (screen_text(info["artist"]), screen_text(info["title"])) if info else ("Artist", "A song with a long name")
    S = T.SLOTS
    st = T.State(values={S["media_pos"]: 83, S["media_left"]: -148, S["media_progress"]: 36}, strings=["", "", "", "", artist, title],
                 ms=tab.preview_ms)
    px = list(T.render(img, st, page, mask, media=T.now_playing_page(tab.o, artist, title)))
    if tab.o.get("np_cover"):
        data = media.cover()[1] if info else b""
        for i in range(T.COVER ** 2):
            x, y = i % T.COVER, i // T.COVER
            if data:
                k = data[512 + i]
                v = data[2 * k] << 8 | data[2 * k + 1]
            else:
                v = T.rgb565(40 + x // 2, 40 + y // 2, 120)
            px[(T.COVER_Y + y) * T.WIDTH + T.COVER_X + x] = v
    return px
