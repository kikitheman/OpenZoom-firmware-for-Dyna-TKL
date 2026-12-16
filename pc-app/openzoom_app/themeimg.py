"""Pictures for the app's look (theme.py): rounded gradient buttons, switches, segmented tabs, soft fields, glass cards, gradient
bars. Drawn once with PIL at 4x and shrunk (smooth edges), then given to ttk as image elements. Sizes follow the UI scale."""
from PIL import Image, ImageDraw, ImageTk

K = 4


def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def hexc(t):
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(round(v)))) for v in t)


def mix(a, b, t):
    """a towards b by t (0..1), as hex."""
    A, B = rgb(a), rgb(b)
    return hexc(tuple(A[i] + (B[i] - A[i]) * t for i in range(3)))


def lighten(c, t):
    return mix(c, "#ffffff", t)


def darken(c, t):
    return mix(c, "#000000", t)


def derive(accent):
    """The accent's family of colours: lighter, darker, a text colour that reads on it, a dim version for disabled."""
    r, g, b = rgb(accent)
    dark_text = 0.299 * r + 0.587 * g + 0.114 * b > 140
    return dict(accent=accent, accent_hi=lighten(accent, 0.28), accent_lo=darken(accent, 0.16), accent_fg="#10131a" if dark_text else "#ffffff")


def _finish(im, w, h):
    return im.resize((max(1, int(round(w))), max(1, int(round(h)))), Image.LANCZOS)


def _gradient(w, h, top, bot, horizontal=False):
    g = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(g)
    T, B = rgb(top), rgb(bot)
    n = w if horizontal else h
    for i in range(n):
        t = i / max(1, n - 1)
        col = tuple(int(T[k] + (B[k] - T[k]) * t) for k in range(3)) + (255,)
        d.line([(i, 0), (i, h)] if horizontal else [(0, i), (w, i)], fill=col)
    return g


def rounded(w, h, r, fill=None, top=None, bot=None, outline=None, ow=1.2, horizontal=False, inset=0, scale=1.0):
    """A rounded rectangle of w x h px (already scaled by the caller) with transparent corners; solid, gradient and/or outline."""
    W, H, R, I = int(w * K), int(h * K), int(r * K), int(inset * K)
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    box = (I, I, W - 1 - I, H - 1 - I)
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rounded_rectangle(box, R, fill=255)
    if top is not None:
        out.paste(_gradient(W, H, top, bot, horizontal), (0, 0), mask)
    elif fill is not None:
        out.paste(Image.new("RGBA", (W, H), rgb(fill) + (255,)), (0, 0), mask)
    if outline:
        ImageDraw.Draw(out).rounded_rectangle(box, R, outline=rgb(outline) + (255,), width=max(1, int(ow * K)))
    return _finish(out, w, h)


def circle(d, fill=None, top=None, bot=None, outline=None, ow=1.5):
    return rounded(d, d, d / 2, fill=fill, top=top, bot=bot, outline=outline, ow=ow)


def photo(im):
    return ImageTk.PhotoImage(im)


class Pics:
    """All pictures for one palette. `c` = the colours dict (theme.colors() plus the accent family), `s` = UI scale factor."""

    def __init__(self, c, s=1.0):
        self.c, self.s = c, s
        self.keep = []

    def _p(self, im):
        p = photo(im)
        self.keep.append(p)
        return p

    def z(self, v):
        return v * self.s

    # ------------------------------------------------------------ buttons: 9-slice, vertical gradient
    def button(self, primary):
        c, z = self.c, self.z
        w, h, r = z(44), z(36), z(10)
        if primary:
            base = {"normal": (c["accent_hi"], c["accent_lo"]), "active": (lighten(c["accent_hi"], .18), lighten(c["accent"], .05)),
                    "pressed": (c["accent_lo"], darken(c["accent_lo"], .12)), "disabled": (c["accent_off"], darken(c["accent_off"], .1))}
        else:
            t, b = lighten(c["btn"], .07), darken(c["btn"], .10)
            base = {"normal": (t, b), "active": (lighten(c["btn_hi"], .07), darken(c["btn_hi"], .05)), "pressed": (darken(c["btn"], .1), darken(c["btn"], .18)),
                    "disabled": (c["bg"], c["bg"])}
        return {k: self._p(rounded(w, h, r, top=v[0], bot=v[1])) for k, v in base.items()}, int(z(12))

    # ------------------------------------------------------------ switch (filled), transparent margin on the right for the label gap
    def switch(self):
        c, z = self.c, self.z
        W, H, gap = z(40), z(22), z(10)
        out = {}
        for name, on, dis in (("off", False, False), ("on", True, False), ("off_d", False, True), ("on_d", True, True)):
            im = Image.new("RGBA", (int((W + gap) * K), int(H * K)), (0, 0, 0, 0))
            track = (c["accent"] if on else c["trough2"]) if not dis else (c["accent_off"] if on else c["trough"])
            knob = (c["accent_fg"] if on else c["knob"]) if not dis else c["dim"]
            d = ImageDraw.Draw(im)
            d.rounded_rectangle((0, 0, W * K - 1, H * K - 1), H * K // 2, fill=rgb(track) + (255,))
            kd = (H - 6) * K
            x0 = (W - 3 - (H - 6)) * K if on else 3 * K
            d.ellipse((x0, 3 * K, x0 + kd, 3 * K + kd), fill=rgb(knob) + (255,))
            out[name] = self._p(_finish(im, W + gap, H))
        return out

    # ------------------------------------------------------------ segmented tabs
    def tab(self):
        c, z = self.c, self.z
        w, h = int(z(40)), int(z(36))
        flat = Image.new("RGBA", (w, h), rgb(c["panel"]) + (255,))
        hov = Image.new("RGBA", (w, h), rgb(mix(c["panel"], c["btn"], .5)) + (255,))
        sel = flat.copy()
        sel.alpha_composite(rounded(w - z(8), h - z(8), z(9), fill=c["btn_hi"]), (int(z(4)), int(z(4))))
        return {"normal": self._p(flat), "active": self._p(hov), "selected": self._p(sel)}, int(z(12))

    # ------------------------------------------------------------ slider and progress bar
    def scale(self):
        c, z = self.c, self.z
        H = int(z(22))
        tr = Image.new("RGBA", (int(z(16)), H), (0, 0, 0, 0))
        tr.alpha_composite(rounded(z(16), z(6), z(3), fill=c["trough"]), (0, (H - int(z(6))) // 2))
        d = int(z(20))
        knobs = {}
        for k, (t, b) in {"normal": (c["accent_hi"], c["accent_lo"]), "active": (lighten(c["accent_hi"], .2), c["accent"]), "disabled": (c["accent_off"], c["accent_off"])}.items():
            im = Image.new("RGBA", (d, H), (0, 0, 0, 0))
            im.alpha_composite(circle(d, top=t, bot=b), (0, (H - d) // 2))
            knobs[k] = self._p(im)
        return self._p(tr), knobs, int(z(6))

    def progress(self):
        c, z = self.c, self.z
        h = int(z(12))
        trough = self._p(rounded(z(24), h, h / 2, fill=c["trough"]))
        bar = self._p(rounded(z(24), h, h / 2, top=c["accent_lo"], bot=c["accent_hi"], horizontal=True))
        return trough, bar, int(h / 2)

    # ------------------------------------------------------------ soft fields (no border) and glass cards
    def field(self):
        c, z = self.c, self.z
        w, h, r = z(30), z(32), z(9)
        out = {"normal": self._p(rounded(w, h, r, fill=c["soft"])),
               "focus": self._p(rounded(w, h, r, fill=c["soft"], outline=c["accent"], ow=1.6)),
               "disabled": self._p(rounded(w, h, r, fill=c["bg"]))}
        return out, int(z(10))

    def card(self):
        c, z = self.c, self.z
        w = z(48)
        im = rounded(w, w, z(14), fill=c["panel"], outline=c["card_border"], ow=1.2)
        hi = Image.new("RGBA", im.size, (0, 0, 0, 0))                       # a faint light edge along the top
        ImageDraw.Draw(hi).line([(int(z(14)), 1), (int(w - z(14)), 1)], fill=rgb(lighten(c["panel"], .10)) + (255,), width=1)
        im.alpha_composite(hi)
        return self._p(im), int(z(16))

    # ------------------------------------------------------------ side menu pills (a plain picture, drawn on a canvas)
    def pill(self, w, h, kind):
        c = self.c
        if kind == "on":
            return self._p(rounded(w, h, h / 2, fill=c["accent"]))
        return self._p(rounded(w, h, h / 2, fill=c["btn"]))
