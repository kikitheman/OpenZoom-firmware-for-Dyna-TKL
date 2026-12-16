"""The "Layout" card of the Theme tab: pick a widget of the page shown in the preview (in the list or by clicking it) and move it,
change its size or colour, or hide it. The edits are kept as options["layout"] (screentheme.apply_layout), so they follow the
theme into the settings file and onto the screen.  `tab` is the ThemeTab."""
import tkinter as tk
from tkinter import colorchooser, ttk

from . import screentheme as T

SCALE = 2                               # the preview shows the 320 x 172 screen at 640 x 344


def build(tab, parent):
    c = tab._card(parent, "Layout")
    ttk.Label(c, foreground="gray", wraplength=600, justify="left",
              text="Click a part in the preview (or choose it in the list) and drag it, or set its place with the arrows. Works on the "
                   "status page and the theme's own pages; the built-in pages (weather, notifications...) are fixed.").pack(anchor="w", pady=(0, 6))
    row = ttk.Frame(c)
    row.pack(fill="x")
    tab.lay_list = tk.Listbox(row, height=9, width=34, exportselection=False)
    tab.lay_list.pack(side="left", anchor="n")
    tab.lay_list.bind("<<ListboxSelect>>", lambda e: _chosen(tab))
    box = ttk.Frame(row)
    box.pack(side="left", anchor="n", padx=14)
    tab.lay_v = {"x": tk.IntVar(), "y": tk.IntVar(), "scale": tk.IntVar()}
    for i, (k, label, hi) in enumerate((("x", "Across (x)", T.WIDTH - 1), ("y", "Down (y)", T.HEIGHT - 1), ("scale", "Size", 8))):
        ttk.Label(box, text=label).grid(row=i, column=0, sticky="w", pady=2)
        sp = ttk.Spinbox(box, from_=1 if k == "scale" else 0, to=hi, width=6, textvariable=tab.lay_v[k], command=lambda k=k: _spun(tab, k))
        sp.grid(row=i, column=1, padx=6)
        sp.bind("<Return>", lambda e, k=k: _spun(tab, k))
        sp.bind("<FocusOut>", lambda e, k=k: _spun(tab, k))
    tab.lay_hide = tk.BooleanVar()
    ttk.Checkbutton(box, text="Hide it", variable=tab.lay_hide, command=lambda: _edit(tab, hide=bool(tab.lay_hide.get()))).grid(row=3, column=0, columnspan=2, sticky="w", pady=2)
    ttk.Button(box, text="Colour...", command=lambda: _colour(tab)).grid(row=4, column=0, sticky="w", pady=2)
    ttk.Button(box, text="Reset this", command=lambda: _reset(tab, False)).grid(row=4, column=1, padx=6)
    ttk.Button(box, text="Reset all", command=lambda: _reset(tab, True)).grid(row=5, column=0, columnspan=2, sticky="w", pady=2)
    tab.lay_items, tab.lay_sel, tab.lay_drag = [], None, None
    tab.canvas.bind("<Button-1>", lambda e: _press(tab, e))
    tab.canvas.bind("<B1-Motion>", lambda e: _drag(tab, e))
    tab.canvas.bind("<ButtonRelease-1>", lambda e: setattr(tab, "lay_drag", None))
    return c


# ---------------------------------------------------------------- what the list shows
def _page_index(tab):
    """The theme page the preview shows (0 = status page), or None for a built-in page."""
    name = tab.page_v.get()
    if name == "Status page":
        return 0
    if name.startswith("Theme page "):
        try:
            return int(name.split()[-1])
        except ValueError:
            return None
    return None


def base_items(tab):
    o = dict(tab.o, layout={})
    return T.layout_items(tab._theme(o))


def refresh(tab):
    """After every preview refresh: list the widgets of the shown page, keep the selection by key."""
    page = _page_index(tab)
    items = [it for it in base_items(tab) if it["page"] == page] if page is not None else []
    lay = T.clean_layout(tab.o.get("layout"))
    tab.lay_items = items
    tab.lay_list.delete(0, "end")
    for it in items:
        e = lay.get(it["key"], {})
        label = (it["text"] or "").strip()[:14]
        tab.lay_list.insert("end", "%s%s%s" % (it["name"], (" \"%s\"" % label) if label else "", "  (hidden)" if e.get("hide") else ""))
    keys = [it["key"] for it in items]
    if tab.lay_sel in keys:
        tab.lay_list.selection_set(keys.index(tab.lay_sel))
    else:
        tab.lay_sel = None
    _show(tab)


def _item(tab, key):
    for it in tab.lay_items:
        if it["key"] == key:
            return it
    return None


def _now(tab, key):
    """The item as edited: base values with the layout's changes."""
    it = _item(tab, key)
    if it is None:
        return None
    e = T.clean_layout(tab.o.get("layout")).get(key, {})
    return dict(it, **{k: e[k] for k in ("x", "y", "scale", "fg") if k in e}, hide=e.get("hide", False))


def _show(tab):
    it = _now(tab, tab.lay_sel) if tab.lay_sel else None
    tab._lay_loading = True
    try:
        for k in ("x", "y", "scale"):
            tab.lay_v[k].set(it[k] if it else 0)
        tab.lay_hide.set(bool(it and it["hide"]))
    finally:
        tab._lay_loading = False


# ---------------------------------------------------------------- editing
def _chosen(tab):
    s = tab.lay_list.curselection()
    tab.lay_sel = tab.lay_items[s[0]]["key"] if s and s[0] < len(tab.lay_items) else None
    _show(tab)
    tab._schedule()                                             # the preview marks the chosen part


def _edit(tab, **changes):
    if tab.lay_sel is None or getattr(tab, "_lay_loading", False):
        return
    lay = {k: dict(v) for k, v in T.clean_layout(tab.o.get("layout")).items()}
    lay.setdefault(tab.lay_sel, {}).update(changes)
    tab._set("layout", T.clean_layout(lay))


def _spun(tab, k):
    try:
        _edit(tab, **{k: int(tab.lay_v[k].get())})
    except (ValueError, tk.TclError):
        pass


def _colour(tab):
    it = _now(tab, tab.lay_sel) if tab.lay_sel else None
    if it is None:
        return
    got = colorchooser.askcolor(color=it["fg"], title="Choose a colour")
    if got and got[1]:
        _edit(tab, fg=got[1])


def _reset(tab, everything):
    lay = {} if everything else {k: v for k, v in T.clean_layout(tab.o.get("layout")).items() if k != tab.lay_sel}
    tab._set("layout", lay)


# ---------------------------------------------------------------- the preview
def box_of(it):
    """Where a widget is on the screen, about: its own width and height if it has them, else a guess from its text and size."""
    sc = max(1, it["scale"])
    w = it["w"] or max(30, 6 * sc * max(4, len((it["text"] or "").strip()) + (2 if it["type"] in (T.T_TIME, T.T_DATE) else 3)))
    h = it["h"] or 8 * sc + 4
    return it["x"], it["y"], w, h


def pick_at(items, x, y):
    """The widget under the point (screen pixels): the last drawn one that covers it, else the nearest corner within 24 pixels."""
    hit = None
    for it in items:
        bx, by, bw, bh = box_of(it)
        if bx <= x < bx + bw and by <= y < by + bh:
            hit = it
    if hit:
        return hit
    best = min(items, key=lambda it: abs(it["x"] - x) + abs(it["y"] - y), default=None)
    return best if best and abs(best["x"] - x) + abs(best["y"] - y) <= 24 else None


def _press(tab, e):
    if _page_index(tab) is None or not tab.lay_items:
        return
    items = [_now(tab, it["key"]) for it in tab.lay_items]
    hit = pick_at([it for it in items if not it["hide"]], e.x // SCALE, e.y // SCALE)
    if hit is None:
        return
    tab.lay_sel = hit["key"]
    tab.lay_drag = (e.x, e.y, hit["x"], hit["y"])
    keys = [it["key"] for it in tab.lay_items]
    tab.lay_list.selection_clear(0, "end")
    tab.lay_list.selection_set(keys.index(hit["key"]))
    _show(tab)
    tab._schedule()


def _drag(tab, e):
    if not tab.lay_drag or tab.lay_sel is None:
        return
    x0, y0, ox, oy = tab.lay_drag
    nx = max(0, min(T.WIDTH - 1, ox + (e.x - x0) // SCALE))
    ny = max(0, min(T.HEIGHT - 1, oy + (e.y - y0) // SCALE))
    _edit(tab, x=nx, y=ny)
    _show(tab)


def mark(tab, pic):
    """The preview picture with a thin frame round the chosen widget."""
    it = _now(tab, tab.lay_sel) if tab.lay_sel and tab.lay_items else None
    if it is None or it["hide"]:
        return pic
    from PIL import ImageDraw
    x, y, w, h = box_of(it)
    ImageDraw.Draw(pic).rectangle((x * SCALE - 2, y * SCALE - 2, (x + w) * SCALE + 2, (y + h) * SCALE + 2), outline=(255, 190, 60))
    return pic
