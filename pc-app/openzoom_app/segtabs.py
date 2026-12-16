"""A segmented tab strip with a gliding highlight, for a ttk.Notebook: attach(nb) hides the notebook's own tabs and puts the
strip above it. The notebook keeps doing the real work (tabs, selection, events); the strip only draws and forwards clicks."""
import tkinter as tk
from tkinter import font as tkfont

from . import motion, theme
from . import themeimg as TI


class SegBar(tk.Canvas):
    def __init__(self, master, nb):
        c = theme.colors()
        self.z = theme._scale / 100.0
        self.h = int(44 * self.z)
        super().__init__(master, height=self.h, bg=c["bg"], highlightthickness=0, bd=0, cursor="hand2")
        self.nb, self.c = nb, c
        self.font = theme.font(13, True)
        self.spans, self.titles, self.sel = [], [], 0
        self.edges = (0, 0)
        self.anim = motion.Anim(self)
        self._imgs = {}
        self.bind("<Button-1>", self._click)
        nb.bind("<<NotebookTabChanged>>", lambda e: self.sync(), add="+")
        nb.bind("<Map>", lambda e: self.refresh(), add="+")

    def refresh(self):
        """Re-read the tab titles (tabs can be added after attach) and redraw."""
        tabs = self.nb.tabs()
        titles = [self.nb.tab(t, "text") for t in tabs]
        if titles == self.titles and self.spans:
            return
        self.titles = titles
        f = tkfont.Font(font=self.font)
        pad, x = int(20 * self.z), int(4 * self.z)
        self.spans = []
        for t in titles:
            w = f.measure(t) + 2 * pad
            self.spans.append((x, x + w))
            x += w
        total = x + int(4 * self.z)
        self.configure(width=total)
        self.delete("all")
        self._imgs = {"track": TI.photo(TI.rounded(total, self.h, 12 * self.z, fill=self.c["panel"]))}
        self.create_image(0, 0, anchor="nw", image=self._imgs["track"])
        self.pill = self.create_image(0, 0, anchor="nw")
        self.labels = [self.create_text((a + b) / 2, self.h / 2, text=t, font=self.font, fill=self.c["dim"]) for (a, b), t in zip(self.spans, titles)]
        self.sel = self._index()
        a, b = self.spans[self.sel] if self.spans else (0, 0)
        self._draw(a, b)

    def _index(self):
        try:
            return self.nb.index("current")
        except tk.TclError:
            return 0

    def _draw(self, left, right):
        self.edges = (left, right)
        w = max(8, int(round(right - left)))
        key = w
        if key not in self._imgs:
            if len(self._imgs) > 120:
                self._imgs = {"track": self._imgs["track"]}
            self._imgs[key] = TI.photo(TI.rounded(w, self.h - 2 * int(4 * self.z), 9 * self.z, fill=self.c["btn_hi"]))
        self.itemconfigure(self.pill, image=self._imgs[key])
        self.coords(self.pill, left, int(4 * self.z))
        self.tag_lower(self.pill, self.labels[0]) if self.labels else None
        for (a, b), lab in zip(self.spans, self.labels):
            mid = (a + b) / 2
            self.itemconfigure(lab, fill=self.c["accent"] if left <= mid <= right else self.c["dim"])

    def sync(self):
        self.refresh()
        if not self.spans:
            return
        new = self._index()
        if new == self.sel and not self.anim.running:
            return
        (ol, orr), (nl, nr) = self.edges, self.spans[new]
        right = new > self.sel
        self.sel = new

        def step(t):
            lead, trail = motion.out3(t), motion.out3(motion.seg(t, .2, 1.0))
            kl, kr = (trail, lead) if right else (lead, trail)
            self._draw(motion.lerp(ol, nl, kl), motion.lerp(orr, nr, kr))
        self.anim.run(280, step)

    def _click(self, e):
        for i, (a, b) in enumerate(self.spans):
            if a <= e.x <= b:
                self.nb.select(i)
                return


def attach(nb):
    """Hide nb's own tab strip and show a SegBar above it. Returns the bar."""
    nb.configure(style="Hidden.TNotebook")
    bar = SegBar(nb.master, nb)
    bar.pack(side="top", anchor="w", pady=(0, 10), before=nb)
    nb.after(60, bar.refresh)
    return bar
