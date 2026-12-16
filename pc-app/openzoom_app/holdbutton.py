"""Hold to confirm: for resets and other deletes the button must be held down for a moment. A red fill runs across while it is
held; let go early and it drains back and nothing happens. Replaces a Yes/No box, so the action is deliberate but quick."""
import tkinter as tk
from tkinter import font as tkfont

from . import motion, theme
from . import themeimg as TI


class HoldButton(tk.Canvas):
    def __init__(self, master, text, command, hold_s=1.1, hint="Keep holding...", bg=None):
        real = theme.colors()
        c = dict(btn="#262c38", fg="#eceef2", dim="#8e96a6", bad="#f26d6d", panel="#1b1f28", bg="#13161c")
        c.update(real)
        self.c, self.z = c, theme._scale / 100.0
        f = tkfont.Font(font=theme.font(13, True))
        self.w, self.h = f.measure(max(text, hint, key=len)) + int(40 * self.z), int(38 * self.z)
        super().__init__(master, width=self.w, height=self.h, bg=bg or c["panel"], highlightthickness=0, bd=0, cursor="hand2")
        self.text, self.hint, self.command, self.hold_s = text, hint, command, hold_s
        self.frac, self._job, self._t0, self._done, self._state = 0.0, None, 0.0, False, "normal"
        self.anim = motion.Anim(self)
        self.base = self.create_image(0, 0, anchor="nw", image=self._photo("base", self.w))
        self.fill = self.create_image(0, 0, anchor="nw", state="hidden")
        self.label = self.create_text(self.w / 2, self.h / 2, text=text, font=theme.font(13, True), fill=c["fg"])
        self._imgs = {}
        self.bind("<ButtonPress-1>", self._down)
        self.bind("<ButtonRelease-1>", self._up)
        self.bind("<Leave>", self._up)

    def _photo(self, kind, w):
        w = max(self.h, int(w) // 2 * 2)
        cache = self.__dict__.setdefault("_imgs", {})
        key = (kind, w)
        if key not in cache:
            if len(cache) > 120:
                cache.clear()
            col = self.c["btn"] if kind == "base" else self.c["bad"]
            cache[key] = TI.photo(TI.rounded(w, self.h, 10 * self.z, fill=col))
        return cache[key]

    def _draw(self):
        if self.frac > 0.005:
            w = self.w * self.frac
            self.itemconfigure(self.fill, image=self._photo("fill", max(self.h, w)), state="normal")
            self.itemconfigure(self.label, text=self.hint, fill=self.c.get("accent_fg", "#10131a") if self.frac > .55 else self.c["fg"])
        else:
            self.itemconfigure(self.fill, state="hidden")
            self.itemconfigure(self.label, text=self.text, fill=self.c["fg"] if self._state == "normal" else self.c["dim"])
        self.tag_raise(self.label)

    def config(self, **kw):
        """ttk.Button-like: config(state="disabled") makes it ignore presses."""
        if "state" in kw:
            self._state = kw.pop("state")
            self.configure(cursor="hand2" if self._state == "normal" else "arrow")
            self._draw()
        if kw:
            super().configure(**kw)
    configure = config

    def _down(self, e):
        if self._done or self._state != "normal":
            return
        self.anim.cancel()
        import time
        self._t0 = time.perf_counter() - self.frac * self.hold_s
        self._tick()

    def _tick(self):
        import time
        self._job = None
        self.frac = min(1.0, (time.perf_counter() - self._t0) / self.hold_s)
        self._draw()
        if self.frac >= 1.0:
            self._complete()
        else:
            self._job = self.after(14, self._tick)

    def _up(self, e=None):
        if self._job is not None:
            self.after_cancel(self._job)
            self._job = None
        if self.frac > 0 and not self._done:
            start = self.frac

            def step(t):
                self.frac = start * (1 - motion.out3(t))
                self._draw()
            self.anim.run(240, step)

    def _complete(self):
        self._done = True
        self.itemconfigure(self.label, text="Done")
        self.after(450, self._rearm)
        self.command()

    def _rearm(self):
        self._done = False
        self.frac = 0.0
        try:
            self._draw()
        except tk.TclError:
            pass
