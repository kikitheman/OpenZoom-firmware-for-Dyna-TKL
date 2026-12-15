"""The "Now playing page" and "Notifications page" cards of the Theme tab: what these pages show. The PC designs them
(screentheme.now_playing_page, notifications_page) and the live feed sends them to the screen when their content or an
option here changes, within about a second."""
import tkinter as tk
from tkinter import ttk

from . import screentheme as T

CHECKS = (("np_cover", "Album cover"), ("np_artist", "Artist"), ("np_elapsed", "Elapsed time"), ("np_left", "Time left (-2:31)"),
          ("np_bar", "Progress line"))
SONG = {"On several rows": True, "One row, scrolling": False}
SIZES = {"Small": 2, "Medium": 3, "Large": 4}
COLOURS = (("np_c1", "Artist"), ("np_c2", "Song name"), ("np_c3", "Elapsed time"), ("np_c5", "Time left"),
           ("np_c4", "Time bar"), ("np_c6", "Bar, empty part"), ("np_bg", "Background"))
SETS = {"Classic": ("#00ffff", "#ffffff", "#ffffff", "#ffffff", "#00ff00", "#202428", "#000000"),          # in the order of COLOURS
        "Ocean": ("#60c8ff", "#ffffff", "#a0d8ff", "#6090b0", "#0090ff", "#102840", "#000818"),
        "Fire": ("#ffb040", "#fff0d0", "#ff9040", "#b06030", "#ff4000", "#401808", "#100400"),
        "Purple": ("#d090ff", "#ffffff", "#c0a0ff", "#8060b0", "#a040ff", "#281840", "#080010"),
        "Mint": ("#60e0b0", "#f0fff8", "#a0e0c8", "#609080", "#00d090", "#103028", "#000c08"),
        "White": ("#c0c0c0", "#ffffff", "#c0c0c0", "#808080", "#ffffff", "#303030", "#000000")}


def set_name(o) -> str:
    """The colour set that the colours belong to, or "Custom"."""
    now = tuple(str(o.get(k)).lower() for k, _ in COLOURS)
    return next((n for n, c in SETS.items() if c == now), "Custom")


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
    row = ttk.Frame(c)
    row.pack(fill="x", pady=(8, 0))
    ttk.Label(row, text="Colours", width=12).pack(side="left")
    sets = tk.StringVar(value=set_name(tab.o))
    cb = ttk.Combobox(row, textvariable=sets, state="readonly", width=20, values=list(SETS) + ["Custom"])
    cb.pack(side="left", padx=4)
    ttk.Label(c, text="or click one to change it:", foreground="gray").pack(anchor="w", pady=(4, 0))
    grid = ttk.Frame(c)
    grid.pack(fill="x")

    def picked(key):
        show()
        tab._pick(key)
        sets.set(set_name(tab.o))

    def chosen(_e):
        show()
        for (key, _), colour in zip(COLOURS, SETS.get(sets.get(), ())):
            tab.v[key].set(colour)
            tab._paint(key)
        sets.set(set_name(tab.o))
    cb.bind("<<ComboboxSelected>>", chosen)
    for i, (key, label) in enumerate(COLOURS):
        tab._var(key, "str")
        b = tk.Button(grid, text=label, relief="flat", borderwidth=0, padx=6, pady=3, width=14, command=lambda k=key: picked(k))
        b.grid(row=i // 3, column=i % 3, padx=2, pady=2)
        tab.swatch[key] = b
        tab._paint(key)
    ttk.Label(c, text="The screen follows within about a second while the live feed runs. A song name that fits two rows is shown in "
                      "large letters, a longer one in small letters on up to four.", foreground="gray", wraplength=330,
              justify="left").pack(anchor="w", pady=(6, 0))


SHOW = {"App names only": T.NOTIF_APP, "App and sender": T.NOTIF_SENDER, "App, sender and message": T.NOTIF_MESSAGE}
EXAMPLE = [("WhatsApp", "Anna", "Are you coming tonight? We start at eight, bring something to drink."), ("Slack", "Team", "Build is green"),
           ("Slack", "Max", "Thanks!"), ("Outlook", "Newsletter", "This week")]


def build_notifications(tab, parent):
    c = tab._card(parent, "Notifications page")
    show = lambda: tab.page_v.set("Notifications")
    row = ttk.Frame(c)
    row.pack(fill="x")
    ttk.Label(row, text="Show", width=12).pack(side="left")
    var = tk.StringVar(value=next((n for n, v in SHOW.items() if v == tab.o["nt_show"]), list(SHOW)[0]))
    cb = ttk.Combobox(row, textvariable=var, state="readonly", width=24, values=list(SHOW))
    cb.pack(side="left", padx=4)
    real = tab._var("nt_show", "int")
    real.trace_add("write", lambda *a: var.set(next((n for n, v in SHOW.items() if v == real.get()), var.get())))
    cb.bind("<<ComboboxSelected>>", lambda e: (show(), real.set(SHOW[var.get()])))
    row = ttk.Frame(c)
    row.pack(fill="x", pady=(6, 0))
    ttk.Label(row, text="Leave out", width=12).pack(side="left")
    ttk.Entry(row, textvariable=tab._var("nt_hide", "str"), width=26).pack(side="left", padx=4)
    note = tk.StringVar(value="")
    ttk.Label(c, foreground="gray", wraplength=330, justify="left", text="With senders or messages shown, Fn+Enter on this page opens them one by "
              "one: Ctrl + knob or Fn+PgUp / Fn+PgDn go through them, Fn+Esc goes back.").pack(anchor="w", pady=(4, 0))
    for kw in ({"text": "Apps to leave out, separated by commas, for example: Claude, Steam"}, {"textvariable": note},
               {"text": "The page shows what is in the Windows notification pane; clear a notification there and it leaves the screen. "
                        "Anyone who sees the keyboard can read what the screen shows. The texts go to the screen only and are not saved."}):
        ttk.Label(c, foreground="gray", wraplength=330, justify="left", **kw).pack(anchor="w", pady=(4, 0))

    def poll():
        if c.winfo_exists():
            src = getattr(tab, "x_sources", {}).get("notif")
            on = src and tab.o.get("x_notif") and tab.o.get("live_feed")
            note.set(src.note if on else "Off: tick the live feed and Notifications under Screen extras.")
            c.after(2000, poll)
    c.after(500, poll)


def preview_notifications(tab, img, page, mask):
    """With the notifications in the pane, or an example."""
    src = getattr(tab, "x_sources", {}).get("notif")
    items = src.items() if src and src.list else EXAMPLE
    return T.render(img, T.State(ms=tab.preview_ms), page, mask, notif=T.notifications_page(tab.o, items))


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
