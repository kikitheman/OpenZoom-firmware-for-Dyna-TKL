"""Lighting > Per-key colours: click LEDs on the keyboard drawing, pick a colour, it is written live.

Needs the firmware with zd_perkey.c (raw HID 0x2A). Everything written goes to the real LEDs through
perkey.PerKeyClient; nothing here is a preview-only. Not hardware-tested until the owner flashes the build.
"""
import tkinter as tk
from . import bgio
from tkinter import colorchooser, messagebox, ttk

from . import kbd_layout as L
from . import perkey as P
from . import theme
from .colorwheel import ColorWheel, qmk_hsv_to_rgb
from .kbd_view import PAL, key_rects

WHITE = (255, 255, 255)


def hexrgb(c):
    return "#%02x%02x%02x" % tuple(c)


def text_on(c):
    return "#101418" if (c[0] * 299 + c[1] * 587 + c[2] * 114) / 1000 > 140 else "#f4f6f8"


class PerKeyView(tk.Canvas):
    """Keyboard drawing in which each key is filled with its LED colour. Multi-select by click, Ctrl-click, rubber band."""

    def __init__(self, master, get_color, get_label, on_select, theme_name="dark"):
        self.p = PAL["light" if theme_name == "light" else "dark"]
        super().__init__(master, bg=self.p["bg"], highlightthickness=0, height=260)
        self.get_color, self.get_label, self.on_select = get_color, get_label, on_select
        self.options = {}
        self.keys = self._keys()
        self.selected = set()  # LED indices
        self._items = []       # (leds, x0, y0, x1, y1, label, round)
        self._size, self._job, self._drag = (0, 0), None, None
        self.bind("<Configure>", self._on_configure)
        self.bind("<Button-1>", self._press)
        self.bind("<B1-Motion>", self._motion)
        self.bind("<ButtonRelease-1>", self._release)

    def _keys(self):
        return [k for k in L.build(options=self.options, encoders=False) if k.kind == "key" and P.key_leds(k.cells)]

    def set_options(self, options):
        self.options = dict(options)
        self.keys = self._keys()
        self.selected = set()
        self.redraw()

    def _on_configure(self, e):
        if (e.width, e.height) == self._size:
            return
        self._size = (e.width, e.height)
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(60, self.redraw)

    def _geometry(self):
        w, h = max(self.winfo_width(), 200), max(self.winfo_height(), 120)
        tw, th = L.total_size()
        th += 1.5  # underglow LEDs + captions
        unit = min((w - 24) / (tw + 0.8), (h - 24) / (th + 0.8))
        return unit, (w - unit * (tw + 0.8)) / 2 + unit * 0.4, (h - unit * (th + 0.8)) / 2 + unit * 0.4

    def layout_items(self):
        """Pure geometry of the current size: [(leds, x0, y0, x1, y1, label, is_round)]."""
        unit, ox, oy = self._geometry()
        items = [(P.key_leds(k.cells), a, b, c, d, self.get_label(k.cells[0]), False) for k, a, b, c, d in key_rects(self.keys, unit, ox, oy)]
        tw, th = L.total_size()
        r = unit * 0.32
        gap = unit * 1.0
        y = oy + (th + 0.75) * unit
        # front LEDs: centred under the arrow keys (left, down, right)
        arrows = sorted((it for it in items if it[0] and it[0][0] in (89, 90, 91)), key=lambda it: it[1])
        if arrows:
            xs = [(it[1] + it[3]) / 2 for it in arrows]
        else:
            xs = [ox + (tw - 3 + i) * unit for i in range(3)]
        for led, xc in zip(P.UNDERGLOW_FRONT, xs):
            items.append(((led,), xc - r, y - r, xc + r, y + r, P.UNDERGLOW_LABELS[led], True))
        # corner LEDs: bottom-left corner of the drawing, outside (far left) to inside
        for i, led in enumerate(P.UNDERGLOW_CORNER):
            xc = ox + unit * 0.4 + i * gap
            items.append(((led,), xc - r, y - r, xc + r, y + r, P.UNDERGLOW_LABELS[led], True))
        return items

    def redraw(self):
        self._job = None
        self.delete("all")
        p = self.p
        self._items = self.layout_items()
        unit = self._geometry()[0]
        fs = -max(7, int(unit * 0.28))
        for leds, a, b, c, d, label, rnd in self._items:
            col = self.get_color(leds[0])
            sel = all(l in self.selected for l in leds)
            if rnd:
                self.create_oval(a, b, c, d, fill=hexrgb(col), outline=p["accent"] if sel else "#7b828d", width=4 if sel else 1)
            else:
                self.create_rectangle(a, b, c, d, fill=hexrgb(col), outline=p["accent"] if sel else "#5a606a", width=4 if sel else 1)
            self.create_text((a + c) / 2, (b + d) / 2, text=label[:8], fill=text_on(col), font=(theme.ui_family(True), fs))
        cor = [it for it in self._items if it[5].startswith("C") and it[6]]
        if cor:
            ya = cor[0][4] + unit * 0.3
            xa, xb = cor[0][1], cor[-1][3]
            self.create_line(xa, ya, xb, ya, arrow="last", fill="#9aa1ab", width=2)
            self.create_text(xa, ya + unit * 0.3, anchor="w", text="corner LEDs: case edge  ->  inside", fill="#9aa1ab", font=(theme.ui_family(), fs))
        fr = [it for it in self._items if it[5].startswith("F") and it[6]]
        if fr:
            self.create_text((fr[0][1] + fr[-1][3]) / 2, fr[0][4] + unit * 0.3, text="front LEDs", fill="#9aa1ab", font=(theme.ui_family(), fs))
        if self._drag and self._drag[2]:
            x0, y0, x1, y1 = self._drag[0], self._drag[1], self._drag[3], self._drag[4]
            self.create_rectangle(x0, y0, x1, y1, outline=p["accent"], dash=(4, 3))

    def _hit(self, x0, y0, x1, y1):
        x0, x1, y0, y1 = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
        return [leds for leds, a, b, c, d, _l, _r in self._items if a <= x1 and c >= x0 and b <= y1 and d >= y0]

    def _press(self, e):
        self._drag = [e.x, e.y, False, e.x, e.y, bool(e.state & 0x4 or e.state & 0x1)]

    def _motion(self, e):
        if not self._drag:
            return
        d = self._drag
        d[3], d[4] = e.x, e.y
        if abs(e.x - d[0]) > 4 or abs(e.y - d[1]) > 4:
            d[2] = True
            self.redraw()

    def _release(self, e):
        if not self._drag:
            return
        x0, y0, dragged, x1, y1, add = self._drag
        self._drag = None
        hit = self._hit(x0, y0, e.x, e.y) if dragged else self._hit(e.x, e.y, e.x, e.y)
        new = {l for leds in hit for l in leds}
        if dragged:
            self.selected = (self.selected | new) if add else new
        elif add and new:
            self.selected = (self.selected - new) if new <= self.selected else (self.selected | new)
        else:
            self.selected = new
        self.redraw()
        self.on_select(set(self.selected))

    def select(self, leds):
        self.selected = set(leds)
        self.redraw()
        self.on_select(set(self.selected))


class PerKeyPanel(ttk.Frame):
    """get_label(cell) -> legend text; set_status(state, text) as in the other tabs."""

    AUTOSAVE_MS = 1500

    def __init__(self, master, get_label, set_status):
        super().__init__(master, padding=10)
        self.set_status = set_status
        self.client = None
        self.colors = [WHITE] * P.LED_COUNT
        self.dirty = set()
        self._flush_job = self._save_job = None
        self.autosave = tk.BooleanVar(value=True)
        self.columnconfigure(0, weight=3)
        self.columnconfigure(1, weight=1, minsize=210)
        self.rowconfigure(1, weight=1)

        self.note = ttk.Label(self, foreground="gray", justify="left", wraplength=600,
                              text="Click a key (Ctrl-click adds, drag a box for several), then pick a colour: it is written to the keyboard "
                                   "at once. The keyboard must run the per-key effect (button on the right) and the brightness on the "
                                   "Effects page still scales everything. Needs the per-key firmware build. Not yet tested on hardware.")
        self.note.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        self.bind("<Configure>", lambda e: self.note.config(wraplength=max(200, self.winfo_width() - 30)))
        self.view = PerKeyView(self, lambda i: self.colors[i], get_label, self._selection_changed, theme.get_theme())
        self.view.grid(row=1, column=0, sticky="nsew")

        side = ttk.Frame(self, style="Card.TFrame", padding=10)
        side.grid(row=1, column=1, sticky="ns", padx=(10, 0))
        self.sel_lbl = ttk.Label(side, text="No key selected", font=theme.font(14, True))
        self.sel_lbl.pack(anchor="w")
        self.wheel = ColorWheel(side, self._wheel_picked, bg=theme.colors()["panel"])
        self.wheel.pack(fill="both", expand=True, pady=6)
        row = ttk.Frame(side)
        row.pack(fill="x")
        ttk.Label(row, text="Value").pack(side="left")
        self.val = tk.IntVar(value=255)
        self.sc = ttk.Scale(row, from_=0, to=255, variable=self.val, command=lambda _=None: self._wheel_picked(self.wheel.hue, self.wheel.sat))
        self.sc.pack(side="left", fill="x", expand=True, padx=6)
        self.swatch = tk.Frame(side, height=22, highlightthickness=1, highlightbackground=theme.colors()["border"])
        self.swatch.pack(fill="x", pady=4)
        self.btns = []
        for text, fn in (("Choose exact colour...", self._choose), ("Selected keys off", self._off),
                         ("Select all", self._select_all), ("Apply wheel colour to all", self._all),
                         ("Clear all (off)", self._clear), ("Read from keyboard", self.read_back),
                         ("Use per-key effect on keyboard", self._use_effect), ("Save to keyboard", self.save)):
            b = ttk.Button(side, text=text, command=fn)
            b.pack(fill="x", pady=2)
            self.btns.append(b)
        ttk.Checkbutton(side, text="Save automatically", variable=self.autosave).pack(anchor="w", pady=(4, 0))
        self.state_lbl = ttk.Label(side, text="Not connected", foreground="gray", wraplength=200, justify="left")
        self.state_lbl.pack(anchor="w", pady=(4, 0))
        self._set_enabled(False)

    # ---- connection
    def _set_enabled(self, on):
        self.wheel.enabled = on
        for b in self.btns:
            b.config(state="normal" if on else "disabled")

    def attach(self, client):
        self.client = client
        self.state_lbl.config(text="Reading the colours...")
        bgio.run(self, lambda: (client.info(), client.read_all()), lambda r: self._attached(client, *r), lambda e: self._attach_failed(client, e))

    def _attach_failed(self, client, e):
        if self.client is not client:
            return
        self.client = None
        self._set_enabled(False)
        self.state_lbl.config(text=str(e))
        self.view.redraw()

    def _attached(self, client, info, colors):
        if self.client is not client:                 # disconnected or reconnected while reading
            return
        self.colors = colors
        self._set_enabled(True)
        self.effect_id = info["effect_id"]
        self._info_text(info)
        self.view.redraw()

    def _info_text(self, info):
        on = info["mode"] == info["effect_id"]
        self.state_lbl.config(text="Per-key effect is %s. Colours %s." % ("ON" if on else "OFF (press the button to see them)",
                                                                       "saved" if info["saved"] else "not saved yet"))

    def detach(self):
        self.client = None
        self._set_enabled(False)
        self.state_lbl.config(text="Not connected")

    def _guard(self, fn, what):
        try:
            return fn()
        except Exception as e:
            messagebox.showerror("Per-key colours", "%s failed:\n%s" % (what, e))
            return None

    # ---- editing
    def _selection_changed(self, sel):
        self.sel_lbl.config(text=("%d LED%s selected" % (len(sel), "" if len(sel) == 1 else "s")) if sel else "No key selected")
        if sel:
            c = self.colors[min(sel)]
            self.swatch.config(bg=hexrgb(c))

    def _wheel_picked(self, hue, sat):
        rgb = qmk_hsv_to_rgb(int(hue), int(sat), int(float(self.val.get())))
        self.swatch.config(bg=hexrgb(rgb))
        self.assign(self.view.selected, rgb)

    def assign(self, leds, rgb):
        rgb = tuple(int(x) for x in rgb)
        for l in leds:
            self.colors[l] = rgb
            self.dirty.add(l)
        self.view.redraw()
        self._schedule_flush()

    def _schedule_flush(self):
        if self._flush_job:
            self.after_cancel(self._flush_job)
        self._flush_job = self.after(70, self.flush)

    def flush(self):
        self._flush_job = None
        if not self.dirty or not self.client:
            return
        d, self.dirty = self.dirty, set()
        if self._guard(lambda: (self._ensure_effect(), self.client.write(self.colors, d), True)[2], "Writing the colours"):
            if self.autosave.get():
                if self._save_job:
                    self.after_cancel(self._save_job)
                self._save_job = self.after(self.AUTOSAVE_MS, self._autosave)
        else:
            self.dirty |= d

    def _ensure_effect(self):
        """Colours set here must show: switch the keyboard to the per-key effect if the Effects page (or a key) changed it."""
        info = self.client.info()
        if info["mode"] != info["effect_id"]:
            self.client.mode(True)
            self.state_lbl.config(text="Per-key effect is ON (switched on automatically).")

    def _autosave(self):
        self._save_job = None
        self.save(quiet=True)

    def save(self, quiet=False):
        if not self.client:
            return
        self.flush()
        if self._guard(lambda: (self.client.save(), True)[1], "Saving the colours") and not quiet:
            self.set_status("Done", "Per-key colours saved")
        if self.client:
            self.state_lbl.config(text=self.state_lbl.cget("text").replace("not saved yet", "saved"))

    def read_back(self):
        if not self.client:
            return
        r = self._guard(self.client.read_all, "Reading the colours")
        if r:
            self.colors = r
            self.dirty.clear()
            self.view.redraw()
            self.set_status("Done", "Colours read from keyboard")

    def _use_effect(self):
        self.flush()
        if self._guard(lambda: (self.client.mode(True), True)[1], "Selecting the per-key effect"):
            self.state_lbl.config(text="Per-key effect is ON.")

    def _choose(self):
        if not self.view.selected:
            return
        c = colorchooser.askcolor(color=hexrgb(self.colors[min(self.view.selected)]), parent=self)[0]
        if c:
            self.assign(self.view.selected, [int(round(x)) for x in c])

    def _off(self):
        self.assign(self.view.selected, (0, 0, 0))

    def _select_all(self):
        self.view.select(range(P.LED_COUNT))

    def _all(self):
        self.assign(range(P.LED_COUNT), qmk_hsv_to_rgb(int(self.wheel.hue), int(self.wheel.sat), int(float(self.val.get()))))

    def _clear(self):
        self.assign(range(P.LED_COUNT), (0, 0, 0))

    def destroy(self):
        for j in (self._flush_job, self._save_job):
            if j:
                self.after_cancel(j)
        super().destroy()
