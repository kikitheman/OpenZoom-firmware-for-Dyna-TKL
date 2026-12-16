"""A title with a search icon at its right end. Click the icon and the icon unrolls into a search field while the title slides
aside and fades; with nothing typed, leaving the field (or Esc) rolls it back."""
import tkinter as tk

from . import motion, theme
from . import themeimg as TI


class SearchRow(tk.Frame):
    def __init__(self, master, title, var, bg=None):
        real = theme.colors()
        c = dict(panel="#1b1f28", soft="#262c38", fg="#eceef2", dim="#8e96a6", accent="#ff8a3d", btn="#262c38")
        c.update(real)
        self.c, z = c, theme._scale / 100.0
        self.bgc = bg or c["panel"]
        self.h = int(36 * z)
        super().__init__(master, height=self.h, bg=self.bgc)
        self.pack_propagate(False)
        self.var, self.k, self.open = var, 0.0, False
        self.anim = motion.Anim(self)
        self.title = tk.Label(self, text=title, font=theme.font(17, True), bg=self.bgc, fg=c["fg"])
        self.title.place(x=0, rely=.5, anchor="w")
        self.field = tk.Frame(self, bg=c["soft"])
        self.entry = tk.Entry(self.field, textvariable=var, bd=0, relief="flat", bg=c["soft"], fg=c["fg"], insertbackground=c["fg"],
                              highlightthickness=0, font=theme.font(13))
        self.entry.pack(fill="both", expand=True, padx=(int(34 * z), 8), pady=6)
        self.icon = tk.Canvas(self, width=self.h, height=self.h, bg=self.bgc, highlightthickness=0, bd=0, cursor="hand2")
        self._glass()
        self.icon.place(relx=1.0, x=0, y=0, anchor="ne")
        self.icon.bind("<Button-1>", lambda e: self.toggle())
        self.entry.bind("<Escape>", lambda e: (var.set(""), self.close()))
        self.entry.bind("<FocusOut>", lambda e: self.close() if not var.get() else None)
        self.bind("<Configure>", lambda e: self._layout())

    def _glass(self):
        z = theme._scale / 100.0
        self.icon.delete("all")
        col = self.c["accent"] if self.k > .5 else self.c["dim"]
        cx, cy, r = self.h * .44, self.h * .44, 6 * z
        self.icon.create_oval(cx - r, cy - r, cx + r, cy + r, outline=col, width=2)
        self.icon.create_line(cx + r * .7, cy + r * .7, cx + r * 1.7, cy + r * 1.7, fill=col, width=2, capstyle="round")

    def _layout(self):
        W = max(self.winfo_width(), 60)
        k = self.k
        fw = int(motion.lerp(self.h, W, k))
        if k > .02:
            self.field.place(x=W - fw, y=0, width=fw, height=self.h)
            tk.Misc.lift(self.icon)
        else:
            self.field.place_forget()
        slide = int(60 * k)
        self.title.place(x=-slide, rely=.5, anchor="w")
        self.title.configure(fg=TI.mix(self.c["fg"], self.bgc, motion.clamp(k * 1.6)))
        self.field.configure(bg=self.c["soft"])

    def toggle(self):
        self.close() if self.open and not self.var.get() else self.expand()

    def expand(self):
        if self.open:
            self.entry.focus_set()
            return
        self.open = True
        a = self.k
        self.anim.run(280, lambda t: self._step(motion.lerp(a, 1.0, motion.io3(t))), self.entry.focus_set)

    def close(self):
        if not self.open:
            return
        self.open = False
        a = self.k
        self.anim.run(260, lambda t: self._step(motion.lerp(a, 0.0, motion.io3(t))))

    def _step(self, k):
        self.k = k
        self._glass()
        self._layout()
