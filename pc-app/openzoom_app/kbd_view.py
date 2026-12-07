"""Vector drawing of the TKL (our own art, drawn with Tk canvas; no vendor images).

Optional: put your own photo at pc-app/assets/keyboard_photo.png; keys are then drawn as translucent
overlays on it (compose_overlay). The photo is ignored by git.
"""
import os
import tkinter as tk

from . import kbd_layout as L
from . import via as V
from . import theme

PHOTO = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "keyboard_photo.png")

PAL = {
    "dark": dict(bg="#0d0f13", case="#9aa1ab", case_hi="#c9ced6", plate="#2a2d33", cap="#d9dde3", cap_top="#eef0f4",
                 cap_side="#aab0ba", shadow="#15171a", text="#20242b", accent="#4cc2ff", mod="#ffb454",
                 fn="#e3d3f5", knob="#3a3f47"),
    "light": dict(bg="#eef0f4", case="#aab0b9", case_hi="#d7dbe1", plate="#3b3f46", cap="#e4e7ec", cap_top="#f7f8fa",
                  cap_side="#b6bcc6", shadow="#8b9099", text="#20242b", accent="#0a74c9", mod="#d97706",
                  fn="#e7dcf5", knob="#555b64"),
}


def key_rects(keys, unit, ox, oy):
    """-> list of (key, x0, y0, x1, y1) in canvas px."""
    gap = max(2, unit * 0.06)
    out = []
    for k in keys:
        x0 = ox + k.x * unit + gap / 2
        y0 = oy + k.y * unit + gap / 2
        out.append((k, x0, y0, x0 + k.w * unit - gap, y0 + k.h * unit - gap))
    return out


def compose_overlay(photo, size, rects, alpha=90):
    """Pure PIL: scale the photo to size and paint translucent key rectangles. Returns an RGB image."""
    from PIL import Image, ImageDraw
    base = photo.convert("RGBA").resize(size)
    ov = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for x0, y0, x1, y1 in rects:
        d.rounded_rectangle((x0, y0, x1, y1), radius=4, fill=(255, 255, 255, alpha), outline=(255, 255, 255, 200))
    return Image.alpha_composite(base, ov).convert("RGB")


class KeyboardView(tk.Canvas):
    def __init__(self, master, on_select, get_code, theme="dark"):
        self.p = PAL["light" if theme == "light" else "dark"]
        super().__init__(master, bg=self.p["bg"], highlightthickness=0, height=300)
        self.on_select, self.get_code = on_select, get_code
        self.options = {}
        self.keys = L.build(options=self.options)
        self.selected = None  # a Key
        self.flash = set()    # cells recently written
        self._photo = None
        self._size = (0, 0)
        self._job = None
        self.bind("<Configure>", self._on_configure)
        self.bind("<Button-1>", self._click)
        self._rects = []

    def _on_configure(self, e):
        """Resize storms: redraw once, shortly after the size stops changing."""
        if (e.width, e.height) == self._size:
            return
        self._size = (e.width, e.height)
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(60, self._redraw_now)

    def _redraw_now(self):
        self._job = None
        self.redraw()

    def _geometry(self):
        w, h = max(self.winfo_width(), 200), max(self.winfo_height(), 120)
        tw, th = L.total_size()
        unit = min((w - 24) / (tw + 0.8), (h - 24) / (th + 0.8))
        return unit, (w - unit * (tw + 0.8)) / 2 + unit * 0.4, (h - unit * (th + 0.8)) / 2 + unit * 0.4

    def _click(self, e):
        for k, x0, y0, x1, y1 in self._rects:
            if x0 <= e.x <= x1 and y0 <= e.y <= y1:
                self.selected = k
                self.redraw()
                self.on_select(k)
                return

    def set_options(self, options):
        cells = self.selected.cells if self.selected else None
        self.options = dict(options)
        self.keys = L.build(options=self.options)
        self.selected = None
        if cells:
            for k in self.keys:
                if cells[0] in k.cells:
                    self.selected = k
        self.redraw()

    def select_cell(self, cell):
        for k in self.keys:
            if cell in k.cells:
                self.selected = k
        self.redraw()

    def redraw(self):
        self.delete("all")
        p = self.p
        unit, ox, oy = self._geometry()
        tw, th = L.total_size()
        pad = unit * 0.4
        r = unit * 0.5
        self._rects = key_rects(self.keys, unit, ox, oy)
        photo = None
        if os.path.exists(PHOTO):
            try:
                from PIL import Image, ImageTk
                w, h = self.winfo_width(), self.winfo_height()
                im = compose_overlay(Image.open(PHOTO), (w, h),
                                     [(a, b, c, d) for k, a, b, c, d in self._rects if k.kind == "key"])
                self._photo = photo = ImageTk.PhotoImage(im)
                self.create_image(0, 0, anchor="nw", image=photo)
            except Exception:
                photo = None
        if photo is None:
            # aluminium case: outer rounded body, bright top edge, dark plate
            x0, y0, x1, y1 = ox - pad, oy - pad, ox + tw * unit + pad, oy + th * unit + pad
            self._round(x0, y0 + 3, x1, y1 + 3, r, p["shadow"])
            self._round(x0, y0, x1, y1, r, p["case"])
            self._round(x0 + 2, y0 + 2, x1 - 2, y1 - 3, r, p["case_hi"])
            self._round(x0 + 5, y0 + 6, x1 - 5, y1 - 6, r * 0.7, p["case"])
            self._round(x0 + unit * 0.25, y0 + unit * 0.25, x1 - unit * 0.25, y1 - unit * 0.25, r * 0.5, p["plate"])
            # screen module next to the knob (approximate position)
            sx = ox + 19.2 * unit
            self.create_rectangle(sx, oy + 0.1 * unit, sx + 2.4 * unit, oy + 1.5 * unit, fill="#050607", outline="#454b55", width=2)
            self.create_text(sx + 1.2 * unit, oy + 0.8 * unit, text="screen", fill="#58606c", font=(theme.ui_family(), -max(7, int(unit * 0.28))))
        fs = -max(7, int(unit * 0.30))  # canvas fonts in pixels so legends scale with the key size
        for k, a, b, c, d in self._rects:
            names = [V.keycode_name(self.get_code(cell)) for cell in k.cells[:1]]
            txt = names[0]
            sel = self.selected is k
            if k.kind == "knob":
                self.create_text((a + c) / 2, d + unit * 0.3, text="knob press", fill="#9aa1ab", font=(theme.ui_family(), -max(6, int(unit * 0.24))))
                self.create_oval(a, b, c, d, fill=p["knob"], outline=p["accent"] if sel else "#7b828d", width=3 if sel else 1)
                self.create_oval(a + unit * .3, b + unit * .3, c - unit * .3, d - unit * .3, fill="#4a5059", outline="")
                self.create_text((a + c) / 2, (b + d) / 2, text=txt, fill="#e8eaee", font=(theme.ui_family(), fs))
                continue
            if photo is None:
                self.create_rectangle(a, b + 2, c, d + 2, fill=p["shadow"], outline="")
                self.create_rectangle(a, b, c, d, fill=p["cap_side"], outline="")
                m = unit * 0.09
                top = p["fn"] if txt.startswith(("MO(", "TO(", "TG(", "TT(", "DF(")) or self.get_code(k.cells[0]) >= 0x7000 else (
                    p["cap_top"] if len(txt) <= 1 else p["cap"])
                self.create_rectangle(a + m, b + m * 0.6, c - m, d - m * 1.6, fill=top, outline="")
            else:
                self.create_rectangle(a, b, c, d, outline="#ffffff", width=1)
            if k.kind == "enc":
                self.create_text((a + c) / 2, d + unit * 0.22, text="knob left" if k.cells[0][1] == 0 else "knob right",
                                 fill="#9aa1ab", font=(theme.ui_family(), -max(6, int(unit * 0.24))))
            if sel:
                self.create_rectangle(a - 2, b - 2, c + 2, d + 2, outline=p["accent"], width=4)
            self.create_text((a + c) / 2, (b + d) / 2 - 1, text=txt[:10], fill=p["text"] if photo is None else "#ffffff",
                             font=(theme.ui_family(True), -max(6, int(-fs * (1.0 if len(txt) <= 3 else 3.2 / len(txt) + 0.1)))))
            if any(cell in self.flash for cell in k.cells):
                self.create_oval(c - 9, b + 3, c - 3, b + 9, fill=p["mod"], outline="")

    def _round(self, x0, y0, x1, y1, r, fill):
        pts = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1, x1 - r, y1, x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]
        self.create_polygon(pts, smooth=True, fill=fill, outline="")
