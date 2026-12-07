"""HSV colour wheel for the Lighting tab (own code).

Angle = hue (QMK hue 0..255 spans the whole circle: 256 steps = 360 deg, 0 = red at 3 o'clock, counter-clockwise),
radius = saturation (centre = white/0, rim = 255). Value is fixed at 255; the keyboard's brightness is a separate control.
Colours use QMK's own integer HSV->RGB (hsv_to_rgb_nocie) so the wheel shows what the LEDs show.
The wheel image is rendered once per size and cached; it is rebuilt only after the canvas size has stopped changing.
"""
import math
import tkinter as tk


def hue_to_angle(h: int) -> float:
    """QMK hue (0..255) -> degrees, 0 = red, counter-clockwise."""
    return (h % 256) * 360.0 / 256.0


def angle_to_hue(deg: float) -> int:
    return int(round((deg % 360.0) * 256.0 / 360.0)) % 256


def point_to_hue_sat(x, y, cx, cy, radius):
    """Screen point -> (hue 0..255, saturation 0..255). Centre = sat 0, rim and beyond = 255.
    At the exact centre the hue is 0 (callers keep the previous hue there)."""
    dx, dy = x - cx, cy - y  # screen y points down
    sat = int(round(min(1.0, math.hypot(dx, dy) / max(radius, 1e-9)) * 255))
    return angle_to_hue(math.degrees(math.atan2(dy, dx))), sat


def hue_sat_to_point(h, s, cx, cy, radius):
    a, r = math.radians(hue_to_angle(h)), radius * max(0, min(255, s)) / 255.0
    return cx + r * math.cos(a), cy - r * math.sin(a)


def qmk_hsv_to_rgb(h, s, v):
    """Integer HSV -> RGB exactly as QMK's hsv_to_rgb_nocie."""
    if s == 0:
        return v, v, v
    region = h // 43
    rem = (h - region * 43) * 6
    p = (v * (255 - s)) >> 8
    q = (v * (255 - ((s * rem) >> 8))) >> 8
    t = (v * (255 - ((s * (255 - rem)) >> 8))) >> 8
    return [(v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v), (v, p, q)][min(region, 5)]


def hex_color(h, s, v=255):
    return "#%02x%02x%02x" % qmk_hsv_to_rgb(int(h) % 256, max(0, min(255, int(s))), v)


MAX_RENDER = 360  # px; larger wheels are rendered at this size and scaled up (keeps a redraw ~0.1 s)


def wheel_image(diameter):
    """RGBA disc: hue by angle, saturation by radius, anti-aliased rim, transparent outside."""
    from PIL import Image
    n = max(8, int(diameter))
    r0 = n / 2.0
    cache = {}
    px = []
    for j in range(n):
        dy = r0 - (j + 0.5)
        for i in range(n):
            dx = (i + 0.5) - r0
            d = math.hypot(dx, dy)
            edge = r0 - d
            if edge <= 0:
                px.append((0, 0, 0, 0))
                continue
            h = angle_to_hue(math.degrees(math.atan2(dy, dx)))
            s = min(255, int(d / r0 * 255 + 0.5))
            c = cache.get((h, s))
            if c is None:
                c = cache[(h, s)] = qmk_hsv_to_rgb(h, s, 255)
            px.append(c + (255 if edge >= 1 else int(edge * 255),))
    img = Image.new("RGBA", (n, n))
    img.putdata(px)
    return img


class ColorWheel(tk.Canvas):
    """Fills its grid cell; draws a square wheel scaled to the smaller side. on_change(hue, sat) while dragging."""

    def __init__(self, master, on_change, bg="#1c1c1c", min_size=120):
        super().__init__(master, width=min_size, height=min_size, bg=bg, highlightthickness=0)
        self.on_change = on_change
        self.hue, self.sat = 0, 255
        self._img, self._img_d, self._job = None, 0, None
        self._cx = self._cy = self._r = 0.0
        self._pending = (0, 0)
        self.enabled = True
        self.bind("<Configure>", self._on_configure)
        self.bind("<Button-1>", self._pick)
        self.bind("<B1-Motion>", self._pick)

    # geometry --------------------------------------------------------
    def _layout(self):
        w, h = max(self.winfo_width(), 1), max(self.winfo_height(), 1)
        self._cx, self._cy = w / 2.0, h / 2.0
        self._r = max(8.0, min(w, h) / 2.0 - 8)

    def _on_configure(self, e):
        if (e.width, e.height) == self._pending:
            return
        self._pending = (e.width, e.height)
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(80, self._rebuild)  # debounce: one render after the resize storm

    def _rebuild(self):
        self._job = None
        self._layout()
        d = int(self._r * 2)
        if d < 16:
            return
        if d != self._img_d:
            from PIL import ImageTk
            im = wheel_image(min(d, MAX_RENDER))
            if im.size[0] != d:
                from PIL import Image
                im = im.resize((d, d), Image.BICUBIC)
            self._img, self._img_d = ImageTk.PhotoImage(im), d  # keep a reference
        self.delete("all")
        self.create_image(self._cx, self._cy, image=self._img)
        self._marker()

    def _marker(self):
        self.delete("marker")
        x, y = hue_sat_to_point(self.hue, self.sat, self._cx, self._cy, self._r)
        m = max(6, self._r * 0.06)
        self.create_oval(x - m - 1, y - m - 1, x + m + 1, y + m + 1, outline="#000000", width=2, tags="marker")
        self.create_oval(x - m, y - m, x + m, y + m, outline="#ffffff", width=2, fill=hex_color(self.hue, self.sat), tags="marker")

    # interaction -----------------------------------------------------
    def _pick(self, e):
        if not self.enabled:
            return
        self._layout()
        h, s = point_to_hue_sat(e.x, e.y, self._cx, self._cy, self._r)
        if s == 0:
            h = self.hue  # centre: keep the hue
        self.hue, self.sat = h, s
        self._marker()
        self.on_change(h, s)

    def set(self, hue, sat):
        self.hue, self.sat = int(hue) % 256, max(0, min(255, int(sat)))
        if self._img is not None:
            self._marker()
