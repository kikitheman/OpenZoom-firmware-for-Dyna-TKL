"""A button that turns into its own progress bar while it works: press it, it narrows to a bar and fills, then it turns back
into a button that says how it went. The same call names as a ttk.Button where the app uses them (config(state=), invoke)."""
import tkinter as tk

from . import motion, theme
from . import themeimg as TI


class _BarProxy:
    """Lets existing code keep calling bar.configure(value=0..1)."""

    def __init__(self, btn):
        self.btn = btn

    def configure(self, value=None, **kw):
        if value is not None:
            self.btn.progress(value)
    config = configure


class MorphButton(tk.Canvas):
    def __init__(self, master, text, command=None, state="normal"):
        real = theme.colors()
        acc = real.get("accent", theme.DEFAULT_ACCENT)
        c = dict(TI.derive(acc), accent_off=TI.mix(acc, real.get("bg", "#13161c"), .62), trough="#323a4a", panel="#1b1f28", dim="#8e96a6")
        c.update(real)                      # (a page built without theme.apply, as in some tests, has fewer keys)
        self.c, self.z = c, theme._scale / 100.0
        self.H = int(46 * self.z)
        super().__init__(master, height=self.H, bg=c["panel"], highlightthickness=0, bd=0, cursor="hand2")
        self.text, self.command, self._state = text, command, state
        self.mode = "idle"                # idle | busy | result
        self.k = 0.0                      # 0 = button, 1 = bar
        self.frac, self.result, self.hover, self.pressed = 0.0, None, False, False
        self.anim, self.pulse = motion.Anim(self), motion.Anim(self)
        self._imgs = {}
        self.bar = _BarProxy(self)
        self.item = self.create_image(0, 0, anchor="nw")
        self.fill = self.create_image(0, 0, anchor="nw", state="hidden")
        self.label = self.create_text(0, self.H // 2, text=text, fill=c["accent_fg"], font=theme.font(14, True))
        self.bind("<Configure>", lambda e: self._draw())
        self.bind("<Enter>", lambda e: self._set(hover=True))
        self.bind("<Leave>", lambda e: self._set(hover=False, pressed=False))
        self.bind("<ButtonPress-1>", lambda e: self._set(pressed=True))
        self.bind("<ButtonRelease-1>", self._release)

    # --- ttk.Button-like surface
    def config(self, **kw):
        if "state" in kw:
            self._state = kw.pop("state")
            self.configure(cursor="hand2" if self._state == "normal" else "arrow")
        if "text" in kw:
            self.text = kw.pop("text")
        if kw:
            super().configure(**kw)
        self._draw()
    configure = config

    def invoke(self):
        if self._state == "normal" and self.mode == "idle" and self.command:
            self.command()

    def _set(self, **kw):
        for k, v in kw.items():
            setattr(self, k, v)
        if self.mode != "busy":
            self._draw()

    def _release(self, e):
        was = self.pressed
        self._set(pressed=False)
        if was and 0 <= e.x <= self.winfo_width() and 0 <= e.y <= self.H:
            self.invoke()

    # --- working
    def begin(self):
        """Narrow into a bar."""
        self.mode, self.frac, self.result = "busy", 0.0, None
        self.pulse.cancel()
        a = self.k
        self.anim.run(260, lambda t: self._morph(motion.lerp(a, 1.0, motion.io3(t))))

    def progress(self, f):
        self.frac = max(0.0, min(1.0, float(f)))
        if self.mode == "busy":
            self._draw()

    def finish(self, text, ok=True, hold_ms=2200):
        """Turn back into a button that shows `text` (green when ok, red otherwise), then return to the normal label."""
        self.mode, self.result = "result", (text, ok)
        self.frac = 1.0 if ok else self.frac
        a = self.k
        self.anim.run(300, lambda t: self._morph(motion.lerp(a, 0.0, motion.io3(t))),
                      lambda: self.after(hold_ms, self.reset))

    def reset(self):
        if self.mode == "result":
            self.mode, self.result = "idle", None
            self._draw()

    def _morph(self, k):
        self.k = k
        self._draw()

    # --- drawing
    def _img(self, w, h, kind):
        w, h = max(8, int(w) // 2 * 2), max(4, int(h))
        key = (kind, w, h)
        if key not in self._imgs:
            if len(self._imgs) > 200:
                self._imgs.clear()
            c, z = self.c, self.z
            r = min(10 * z, h / 2) if kind != "fill" else h / 2
            if kind == "btn":
                im = TI.rounded(w, h, r, top=c["accent_hi"], bot=c["accent_lo"])
            elif kind == "hov":
                im = TI.rounded(w, h, r, top=TI.lighten(c["accent_hi"], .18), bot=TI.lighten(c["accent"], .05))
            elif kind == "dn":
                im = TI.rounded(w, h, r, top=c["accent_lo"], bot=TI.darken(c["accent_lo"], .12))
            elif kind == "off":
                im = TI.rounded(w, h, r, top=c["accent_off"], bot=TI.darken(c["accent_off"], .1))
            elif kind == "ok":
                im = TI.rounded(w, h, r, fill=c.get("good", "#30d18c"))
            elif kind == "bad":
                im = TI.rounded(w, h, r, fill=c.get("bad", "#f26d6d"))
            elif kind == "track":
                im = TI.rounded(w, h, h / 2, fill=c["trough"])
            else:
                im = TI.rounded(w, h, h / 2, fill=c["accent"])
            self._imgs[key] = TI.photo(im)
        return self._imgs[key]

    def _draw(self):
        W = self.winfo_width()
        if W < 20:
            return
        k, H, z = self.k, self.H, self.z
        w = motion.lerp(W, W * .94, k)
        bar_h = max(6, int(10 * z))
        h = motion.lerp(H, bar_h, k)
        x, y = (W - w) / 2, (H - h) / 2
        if k > .5 or self.mode == "busy":
            self.itemconfigure(self.item, image=self._img(w, h, "track"))
            fw = max(h, w * self.frac) if self.frac > 0 else 0
            if fw:
                self.itemconfigure(self.fill, image=self._img(fw, h, "fill"), state="normal")
                self.coords(self.fill, x, y)
            else:
                self.itemconfigure(self.fill, state="hidden")
            self.itemconfigure(self.label, text="")
        else:
            self.itemconfigure(self.fill, state="hidden")
            if self.result:
                kind, text = ("ok" if self.result[1] else "bad"), self.result[0]
            elif self._state != "normal":
                kind, text = "off", self.text
            else:
                kind, text = ("dn" if self.pressed else "hov" if self.hover else "btn"), self.text
            self.itemconfigure(self.item, image=self._img(w, h, kind))
            self.itemconfigure(self.label, text=text if k < .4 else "", fill=self.c["accent_fg"] if self._state == "normal" or self.result else self.c["dim"])
        self.coords(self.item, x, y)
        self.coords(self.label, W / 2, H / 2)
