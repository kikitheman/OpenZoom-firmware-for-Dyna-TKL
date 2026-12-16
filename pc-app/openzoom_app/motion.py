"""Small motion toolkit for the app's controls: easing curves, a time-based animator and the rounded pills the menus draw.
Everything is drawn frame by frame on Tk canvases (about 60 steps a second at most); the Settings page has a switch to turn
the motion off, and every control then jumps to its end state at once."""
import time
import tkinter as tk

from . import settings


def enabled():
    try:
        return bool(settings.get("animations"))
    except Exception:
        return True


def clamp(t):
    return max(0.0, min(1.0, t))


def lerp(a, b, t):
    return a + (b - a) * t


def out3(t):
    return 1 - (1 - t) ** 3


def io3(t):
    return 4 * t ** 3 if t < .5 else 1 - (-2 * t + 2) ** 3 / 2


def seg(t, a, b):
    """t re-scaled so that a..b becomes 0..1 (clamped): lets one edge start later than the other."""
    return clamp((t - a) / (b - a)) if b > a else (1.0 if t >= b else 0.0)


class Anim:
    """One animation at a time on a widget: run(ms, step) calls step(t) for t = 0..1 and then done(). A new run cancels the old
    one. With motion switched off it calls step(1) at once."""

    def __init__(self, widget):
        self.w, self.job = widget, None

    @property
    def running(self):
        return self.job is not None

    def run(self, ms, step, done=None):
        self.cancel()
        if not enabled() or ms <= 0:
            step(1.0)
            if done:
                done()
            return
        t0 = time.perf_counter()

        def tick():
            self.job = None
            t = min(1.0, (time.perf_counter() - t0) * 1000.0 / ms)
            try:
                step(t)
            except tk.TclError:
                return
            if t < 1.0:
                self.job = self.w.after(12, tick)
            elif done:
                done()
        tick()

    def cancel(self):
        if self.job is not None:
            try:
                self.w.after_cancel(self.job)
            except tk.TclError:
                pass
            self.job = None


class PillCache:
    """Rounded pills of a fixed width and any height, as Tk images (kept so that they are not freed while shown)."""

    def __init__(self, width, color):
        self.width, self.color, self._c = width, color, {}

    def get(self, height):
        h = max(2, int(round(height)))
        if h not in self._c:
            from . import themeimg as TI
            if len(self._c) > 160:
                self._c.clear()
            self._c[h] = TI.photo(TI.rounded(self.width, h, h / 2 if h < 80 else 20, fill=self.color))
        return self._c[h]
