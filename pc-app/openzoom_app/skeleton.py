"""Loading placeholders with a shimmer. begin(label) swaps a text label for grey bars that shimmer; end() sweeps the real text
in from the left (the bars are wiped away along the way) instead of a hard swap."""
import math
import tkinter as tk

from . import motion, theme
from . import themeimg as TI


class Skeleton(tk.Canvas):
    SEG = 6

    def __init__(self, master, lines=(.5, .9, .7), bg=None):
        real = theme.colors()
        c = dict(soft="#262c38", btn_hi="#343c4d", panel="#1b1f28")
        c.update(real)
        self.c, z = c, theme._scale / 100.0
        self.W, self.lh, self.gap = int(430 * z), int(13 * z), int(10 * z)
        self.H = len(lines) * (self.lh + self.gap)
        super().__init__(master, width=self.W, height=self.H, bg=bg or c["panel"], highlightthickness=0, bd=0)
        self.lines, self.label, self.info, self.state = lines, None, None, "idle"
        self.segs = []                          # per line: [(item, x_mid)]
        for i, frac in enumerate(lines):
            y, row = i * (self.lh + self.gap) + self.gap // 2, []
            for x in range(0, int(self.W * frac), self.SEG):
                row.append((self.create_rectangle(x, y, min(x + self.SEG, int(self.W * frac)), y + self.lh, fill=c["soft"], width=0), x + self.SEG / 2))
            self.segs.append(row)
        self.t0, self.job, self.wipe = 0.0, None, motion.Anim(self)

    def _shimmer(self):
        import time
        self.job = None
        if self.state != "loading":
            return
        pos = ((time.perf_counter() - self.t0) * 0.9 % 1.6 - 0.3) * self.W        # a soft highlight sweeping left to right
        for row in self.segs:
            for item, x in row:
                d = abs(x - pos) / (self.W * .18)
                self.itemconfigure(item, fill=TI.mix(self.c["soft"], self.c["btn_hi"], max(0.0, 1 - d)))
        self.job = self.after(40, self._shimmer)

    def begin(self, label):
        """Show the placeholders where `label` is (a packed widget)."""
        if self.state == "loading" and self.label is label:
            return
        self.wipe.cancel()
        self.place_forget()
        if self.state != "loading" or self.info is None:
            try:
                self.info = {k: v for k, v in label.pack_info().items() if k != "in"}
            except tk.TclError:
                return
        self.label, self.state = label, "loading"
        label.pack_forget()
        self.pack(**self.info)
        import time
        self.t0 = time.perf_counter()
        if not motion.enabled():
            return
        self._shimmer()

    def end(self):
        """Hand over to the real content."""
        if self.state != "loading":
            return
        self.state = "idle"
        label, info = self.label, self.info
        self.pack_forget()
        label.pack(**info)
        if not motion.enabled():
            return
        label.update_idletasks()
        W = max(label.winfo_width(), int(self.W * .5))
        for row in self.segs:
            for item, _ in row:
                self.itemconfigure(item, fill=self.c["soft"])
        self.place(in_=label, x=0, y=0, width=W, relheight=1.0)
        tk.Misc.lift(self)

        def step(t):
            x = int(W * motion.io3(t))
            self.place(in_=label, x=x, y=0, width=max(1, W - x), relheight=1.0)
        self.wipe.run(320, step, self.place_forget)
