"""The side menu: one canvas holding every row, with a filled pill that glides to the chosen row. The edge of the pill that
leads the way moves first and the other edge catches up (see motion.py)."""
import tkinter as tk

from . import motion, theme


class NavMenu(tk.Canvas):
    def __init__(self, master, pages, icons, on_select):
        c = theme.colors()
        z = theme._scale / 100.0
        self.z, self.rh, self.gap = z, int(44 * z), int(6 * z)
        self.w = int(200 * z)
        self.n = len(pages)
        super().__init__(master, width=self.w, height=self.n * (self.rh + self.gap), bg=c["side"], highlightthickness=0, bd=0, cursor="hand2")
        self.c, self.on_select, self.sel, self.hover = c, on_select, 0, None
        self.anim = motion.Anim(self)
        self._on, self._hov = motion.PillCache(self.w, c["accent"]), motion.PillCache(self.w, c["btn"])
        self.hov_item = self.create_image(0, 0, anchor="nw", state="hidden")
        self.pill = self.create_image(0, 0, anchor="nw")
        self.icons, self.labels = [], []
        for i, (name, _) in enumerate(pages):
            y = self._y(i) + self.rh // 2
            self.icons.append(self.create_text(int(26 * z), y, text=icons[i % len(icons)], fill=c["dim"], font=theme.font(15)))
            self.labels.append(self.create_text(int(48 * z), y, text=name, fill=c["dim"], font=theme.font(14, True), anchor="w"))
        self.edges = (self._y(0), self._y(0) + self.rh)
        self._draw(*self.edges)
        self.bind("<Button-1>", lambda e: self._row(e.y) is not None and self.on_select(self._row(e.y)))
        self.bind("<Motion>", lambda e: self._set_hover(self._row(e.y)))
        self.bind("<Leave>", lambda e: self._set_hover(None))

    def _y(self, i):
        return i * (self.rh + self.gap) + self.gap // 2

    def _row(self, y):
        i = int(y // (self.rh + self.gap))
        return i if 0 <= i < self.n else None

    def _draw(self, top, bot):
        self.itemconfigure(self.pill, image=self._on.get(bot - top))
        self.coords(self.pill, 0, top)
        self.edges = (top, bot)
        for i in range(self.n):
            mid = self._y(i) + self.rh / 2
            self._color(i, covered=top - 1 <= mid <= bot + 1)

    def _color(self, i, covered):
        c = self.c
        fg = c["accent_fg"] if covered else c["fg"] if i == self.hover else c["dim"]
        self.itemconfigure(self.icons[i], fill=fg)
        self.itemconfigure(self.labels[i], fill=fg)

    def _set_hover(self, i):
        if i == self.hover:
            return
        old, self.hover = self.hover, i
        if i is None or i == self.sel:
            self.itemconfigure(self.hov_item, state="hidden")
        else:
            self.itemconfigure(self.hov_item, image=self._hov.get(self.rh), state="normal")
            self.coords(self.hov_item, 0, self._y(i))
            self.tag_lower(self.hov_item, self.pill)
        for k in (old, i):
            if k is not None:
                top, bot = self.edges
                mid = self._y(k) + self.rh / 2
                self._color(k, covered=top - 1 <= mid <= bot + 1)

    def select(self, i, animate=True):
        """Move the pill to row i."""
        if i == self.sel and not self.anim.running:
            return
        old_top, old_bot = self.edges
        new_top = self._y(i)
        new_bot = new_top + self.rh
        up = new_top < old_top
        self.sel = i
        self._set_hover(self.hover) if self.hover == i else None
        if self.hover == i:
            self.itemconfigure(self.hov_item, state="hidden")

        def step(t):
            lead, trail = motion.out3(t), motion.out3(motion.seg(t, .22, 1.0))
            kt, kb = (lead, trail) if up else (trail, lead)
            self._draw(motion.lerp(old_top, new_top, kt), motion.lerp(old_bot, new_bot, kb))
        self.anim.run(300 if animate else 0, step)
