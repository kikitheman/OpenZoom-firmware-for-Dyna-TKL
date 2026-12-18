"""What the main screen designs (designs.py) are made with: a picture painted on the PC as the background, and the live parts
(clock, date, battery, connection, values) placed on it. The kit leaves out what the options hide, picks letter sizes that
fit and keeps the theme within the screen's limits.

    @design("Name", text="#ffffff", dim="#a0b0c0", back=("#101020", "#302050"))
    def name(k):
        im, d = k.canvas()                       # 1280 x 688, four times the screen: paint, it is scaled down smoothly
        ...
        k.paint(im)
        small = k.font("segoeui.ttf,arial.ttf", 20)
        k.clock(160, 50, 300, 64, "segoeuil.ttf,arial.ttf", CENTRE, "#ffffff")
        k.weekday(12, 120, small, LEFT, "#c0d0ff")

All colours are "#rrggbb", all places are screen pixels (320 x 172)."""
import struct

from . import screentheme as T
from .screentheme import CENTRE, HEIGHT, LEFT, RIGHT, WIDTH     # noqa: F401  (for the designs)

SIZES = (18, 22, 26)         # line heights of the text for the option text_size: small, medium, large
SS = 4                       # the canvas is this many times larger than the screen
DESIGNS = {}                 # name -> (function, preset options)


def design(name, text, dim, back, accent=None, caps="#ffd040"):
    """Registers a design. text, dim and back (two colours) are for the pages that follow it (system monitor)."""
    def add(fn):
        look = {"design": name, "bg": back[0], "clock": text, "text": text, "dim": dim, "accent": accent or text, "caps": caps,
                "back_kind": T.B_VGRADIENT, "back_c1": back[0], "back_c2": back[1], "show_date": True, "show_weekday": True,
                "text_font_try": "segoeui.ttf,arial.ttf", "text_font_px": 22}
        DESIGNS[name] = (fn, look)
        T.PRESETS[name] = look                   # in the app's list of presets
        return fn
    return add


def rgb(c):
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


def mix(a, b, t):
    """The colour t (0 to 1) of the way from a to b, as "#rrggbb"."""
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(rgb(a), rgb(b)))


class Kit:
    def __init__(self, o):
        self.o = o
        self.fonts, self._ids = [], {}
        self.widgets = []
        self.letters = T.system_font(o)
        self.pic = None
        self.mid_row = False                     # rows() put something below the clock
        self.missing = []                        # spot_ options without a place or room here

    # ---- the picture
    def canvas(self, colour="#000000"):
        """-> (image, draw) four times the size of the screen."""
        from PIL import Image, ImageDraw
        im = Image.new("RGB", (WIDTH * SS, HEIGHT * SS), colour)
        return im, ImageDraw.Draw(im)

    def gradient(self, stops, angle=90):
        """-> a canvas-sized image: colours at places, [(0.0, "#..."), (0.5, "#..."), (1.0, "#...")]; angle 0 = left to right,
        90 = top to bottom."""
        import math
        from PIL import Image
        w, h = WIDTH, HEIGHT
        dx, dy = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        ends = [x * dx + y * dy for x in (0, w) for y in (0, h)]
        lo, span = min(ends), (max(ends) - min(ends)) or 1
        table = []
        for i in range(1025):
            t = i / 1024
            for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
                if t <= p1 or p1 == stops[-1][0]:
                    f = min(1, max(0, (t - p0) / ((p1 - p0) or 1)))
                    table.append(tuple(a + (b - a) * f for a, b in zip(rgb(c0), rgb(c1))))
                    break
        im = Image.new("RGB", (w, h))
        im.putdata([tuple(round(v) for v in table[int((x * dx + y * dy - lo) / span * 1024)]) for y in range(h) for x in range(w)])
        return im.resize((w * SS, h * SS), Image.BICUBIC)

    def glow(self, im, x, y, r, colour, strength=0.6):
        """Adds a soft round light (screen pixels) to a canvas-sized image -> the new image."""
        from PIL import Image, ImageDraw, ImageFilter
        small = Image.new("L", (WIDTH, HEIGHT), 0)
        ImageDraw.Draw(small).ellipse([x - r * 0.6, y - r * 0.6, x + r * 0.6, y + r * 0.6], fill=round(255 * strength))
        small = small.filter(ImageFilter.GaussianBlur(r * 0.35)).resize(im.size, Image.BICUBIC)
        return Image.composite(Image.new("RGB", im.size, colour), im, small)

    def panel(self, im, x, y, w, h, r, fill, alpha=0.35, line=None, line_alpha=0.5):
        """A see-through rounded card with an optional thin edge (screen pixels) -> the new image."""
        from PIL import Image, ImageDraw
        mask = Image.new("L", im.size, 0)
        box = [x * SS, y * SS, (x + w) * SS - 1, (y + h) * SS - 1]
        ImageDraw.Draw(mask).rounded_rectangle(box, r * SS, fill=round(255 * alpha))
        im = Image.composite(Image.new("RGB", im.size, fill), im, mask)
        if line:
            mask = Image.new("L", im.size, 0)
            ImageDraw.Draw(mask).rounded_rectangle(box, r * SS, outline=round(255 * line_alpha), width=SS)
            im = Image.composite(Image.new("RGB", im.size, line), im, mask)
        return im

    def paint(self, im):
        """Makes the canvas the background."""
        self.pic = T.picture(im)

    def motion(self, kind, colour, count, size=2, speed=20, box=(0, 0, WIDTH, HEIGHT), second=None):
        """Small moving dots over the picture; they pass behind the live parts. kind: "fall" (snow, petals), "rise" (bubbles,
        sparks), "twinkle" (stars that stay in place), "drift" (fireflies) or "rain"; count 1 to 32, size 1 to 4 pixels, speed 1 to
        100 (20 = about 18 pixels a second), box = x, y, w, h where they live; every fourth dot has the second colour."""
        kinds = {"fall": T.M_FALL, "rise": T.M_RISE, "twinkle": T.M_TWINKLE, "drift": T.M_DRIFT, "rain": T.M_RAIN}
        if self.o.get("motion", True):
            x, y, w, h = box
            self.widgets.append(T.Widget(T.T_MOTION, x, y, 0, size, LEFT, w=w, h=h, fg=T.hex565(colour), alt=T.hex565(second) if second else 0,
                                         flags=kinds[kind], dec=count, aperiod=speed))

    def sprite(self, frames, legend, kind, count=1, speed=20, box=(0, 0, WIDTH, HEIGHT), trail=0, trail_colour=None, trail_row=0, pace=2, first=0):
        """Small pictures that move along a path and pass behind the live parts, like motion() but drawn by you. frames = one or
        more pictures of rows of letters (all the same size, at most 128 x 128; they play in turn), legend = the colour
        of each letter ("." or " " = see-through), kind: "right", "left" (a light cycle with a fading trail of
        `trail` pixels in trail_colour at row trail_row), "fall", "rise" (they sway as they go), "streak" (a shooting star that
        crosses now and then), "bob" (stays put and bobs), "spin" (stays at the box's corner and only plays its frames) or "float" (a bird drifting across). count 1 to 8, speed 1 to 100
        (about 1/16 pixel per step of 50 ms for each unit), box = x, y, w, h where they live. A frame may also be a PIL picture (RGBA):
        up to 254 colours, and soft edges from its alpha. Up to 64
        frames, each shown for `pace` steps of 50 ms, starting with frame `first` (pictures that use the same frames are stored once)."""
        if not self.o.get("motion", True):
            return
        from PIL import Image
        kinds = {"right": T.S_RIGHT, "left": T.S_LEFT, "fall": T.S_FALL, "rise": T.S_RISE, "streak": T.S_STREAK, "bob": T.S_BOB, "float": T.S_FLOAT, "infall": T.S_INFALL, "blink": T.S_BLINK, "patrol": T.S_PATROL, "spin": T.S_SPIN}
        ims = []
        for art in frames:
            if isinstance(art, Image.Image):          # a picture of your own (RGBA) instead of letters
                ims.append(art)
                continue
            rows = art.strip("\n").split("\n")
            im = Image.new("RGBA", (max(len(r) for r in rows), len(rows)), (0, 0, 0, 0))
            for y, r in enumerate(rows):
                for x, ch in enumerate(r):
                    if ch not in ". ":
                        im.putpixel((x, y), tuple(int(legend[ch][i:i + 2], 16) for i in (1, 3, 5)) + (255,))
            ims.append(im)
        data, sw, sh, n = T.sprite_data(ims, T.hex565(trail_colour) if trail else 0)
        x, y, w, h = box
        self.widgets.append(T.Widget(T.T_SPRITE, x, y, 0, 1, LEFT, w=w, h=h, fg=sw, bg=sh, flags=kinds[kind] | (T.S_TRAIL if trail else 0) | T.S_FINE,
                                     dec=count, warn=n | (trail_row if trail else first % n) << 8, slot=pace, crit=trail, aperiod=speed, pic=data))

    # ---- letters
    def font(self, names, px):
        """-> the id of the first installed font of "a.ttf,b.ttf" (0 = the screen's own small font if none is). px is the line
        height, at most 64; at most four different fonts in a design."""
        path = T.look_font(self.o, names)
        if not path:
            return 0
        key = (path, px)
        if key not in self._ids:
            self.fonts.append(T.font_from_file(path, px, 4))
            self._ids[key] = len(self.fonts)
        return self._ids[key]

    def face(self, fid):
        return self.fonts[fid - 1] if fid else None

    def width(self, fid, text):
        return sum(T._glyph_width(self.face(fid), 1, c) for c in text) if fid else self.letters.width(text, 0, 2)

    def height(self, fid):
        return self.face(fid).height if fid else 16

    def _add(self, type_, x, y, fid, align, fg, **kw):
        kw.setdefault("flags", 0)
        kw["flags"] |= T.F_TRANS if type_ != T.T_CAPS else T.F_BACKERASE
        w = T.Widget(type_, x, y, fid, kw.pop("scale", 1 if fid else 2), align, fg=T.hex565(fg), bg=kw.pop("bg", 0), **kw)
        self.widgets.append(w)
        return w

    # ---- the live parts. y is the top of the line; x its left edge, middle or right edge (align)
    def clock(self, x, y, w, h, names, align, fg, pulse=None, big=None):
        """The time, as large as fits w x h with the seconds and AM/PM the options ask for, centred in the height.
        big = (y, h): more height for it when the row below the clock is empty (and the option big_clock is on)."""
        o = self.o
        if big and o.get("big_clock", True) and not self.mid_row:
            y, h = big
        flags = (T.TIME_SECONDS if o["seconds"] else 0) | (T.TIME_12H if o["hour12"] else 0) | (T.TIME_AMPM if o["hour12"] and o["ampm"] else 0)
        widest = ("12:" if o["hour12"] else "20:") + "00" + (":00" if o["seconds"] else "") + (" PM" if o["hour12"] and o["ampm"] else "")
        kw = {"anim": T.A_PULSE, "aperiod": 40, "alt": T.hex565(pulse)} if pulse else {}
        path = T.look_font(o, names)
        if not path:
            sc = max(1, min(8, w // (6 * len(widest)), h // 8))
            return self._add(T.T_TIME, x, y + (h - 8 * sc) // 2, 0, align, fg, flags=flags, scale=sc, **kw)
        for px in range(min(T.FONT_MAX, h), 15, -2):
            f = T.font_from_file(path, px, 4, last=ord("P" if o["hour12"] and o["ampm"] else ":"))      # digits, ":", "-" (A, M, P)
            if sum(T._glyph_width(f, 1, c) for c in widest) <= w:
                break
        self.fonts.append(f)
        return self._add(T.T_TIME, x, y + (h - f.height) // 2, len(self.fonts), align, fg, flags=flags, **kw)

    def weekday(self, x, y, fid, align, fg):
        if self.o["show_weekday"]:
            self._add(T.T_WEEKDAY, x, y, fid, align, fg)

    def date(self, x, y, fid, align, fg):
        if self.o["show_date"]:
            self._add(T.T_DATE, x, y, fid, align, fg, flags=int(self.o["date_format"]) & 3)

    def connection(self, x, y, fid, align, fg):
        if self.o["show_conn"]:
            self._add(T.T_CONN, x, y, fid, align, fg)

    def battery(self, x, y, fid, align, fg, charging="#50e080", low="#ff5050"):
        if self.o["show_battery_text"]:
            self._add(T.T_BATTERY, x, y, fid, align, fg, alt=T.hex565(charging), alt2=T.hex565(low))

    def battery_icon(self, x, y, fg, charging="#50e080", low="#ff5050"):
        """A slim battery, 29 x 14 pixels, its right edge at x."""
        if self.o["show_battery_icon"]:
            w = self._add(T.T_BATTERY_ICON, x - 29, y, 0, LEFT, fg, scale=1, alt=T.hex565(charging), alt2=T.hex565(low))
            w.flags = 1

    def layer(self, x, y, fid, align, fg):
        if self.o["label"]:
            self._add(T.T_TEXT, x, y, fid, align, fg, text=self.o["label"][:T.TEXT_MAX])
        elif self.o["show_layer"]:
            self._add(T.T_LAYER, x, y, fid, align, fg, text="LAYER ")

    def system(self, x, y, fid, align, fg):
        if self.o["show_os"]:
            self._add(T.T_OS, x, y, fid, align, fg)

    def caps(self, x, y, fid, align, fg, fill):
        """The Caps Lock badge: letters fg on a box of colour fill, there only while Caps Lock is on."""
        if self.o["show_caps"]:
            self._add(T.T_CAPS, x, y, fid, align, fg, alt=T.hex565(fill))

    def spot(self, key, x, y, w, fid, align, fg):
        """The value the user chose for "spot_top", "spot_mid" or "spot_low", at most w pixels wide; nothing if none is chosen.
        Every design has a place for all three."""
        name = self.o.get(key)
        if name not in T.SPOTS:
            return
        slot, long, short, widest = T.SPOTS[name]
        for unit in (long, short):
            if unit and self.width(fid, widest + unit) <= w:
                self._add(T.T_VALUE, x, y, fid, align, fg, slot=T.SLOTS[slot], text=unit)
                return
        self.missing.append(key)

    # ---- the rows of text
    def _wide(self, names, px, *texts):
        """Pixels the widest of the texts takes in this font and size."""
        path = T.look_font(self.o, names)
        if not path:
            return max(self.letters.width(t, 0, 2) for t in texts)
        if (path, px) not in _faces:
            _faces[path, px] = T.font_from_file(path, px, 4)
        return max(sum(T._glyph_width(_faces[path, px], 1, c) for c in t) for t in texts)

    def rows(self, names, top, mid, low, x0, x1, conn, date, value, battery, label, caps, mid_at=CENTRE):
        """All text around the clock, in the size the option text_size asks for, or smaller where it would not fit.
        Top row: connection, weekday and date in the middle, "spot_top" next to the battery. Middle row: "spot_mid" (and the weekday
        if the top row has no room for it). Low row: layer, Caps Lock, "spot_low", system. top, mid and low are the
        middles of the rows, x0 and x1 their ends, caps = (letters, box); the rest are colours."""
        o = self.o
        steps = range(min(max(int(o.get("text_size", 1)), 0), 2), -1, -1)

        def units(key):
            s = T.SPOTS.get(o.get(key))
            return [(T.SLOTS[s[0]], u, s[3] + u) for i, u in enumerate(s[1:3]) if u or not i] if s else [None]

        def put_value(slot_unit, x, y, fid, align):
            if slot_unit:
                self._add(T.T_VALUE, x, y, fid, align, value, slot=slot_unit[0], text=slot_unit[1])

        def line(px, centre):
            fid = self.font(names, px)
            return fid, centre - self.height(fid) // 2

        # top row
        dates = (("2028-08-28",), ("28.08.2028",), ("08/28/2028",), tuple("28 " + T._MONTHS[i:i + 3] for i in range(0, 36, 3)))[int(o["date_format"]) & 3]
        days = [T._DAYS[i:i + 3] for i in range(0, 21, 3)]

        def top_parts(px, day, icon, unit):
            gap = px // 3
            c = self._wide(names, px, "USB", "2.4G", "BT2") + gap if o["show_conn"] else 0
            d = self._wide(names, px, *days) if day else 0
            t = self._wide(names, px, *dates) if o["show_date"] else 0
            v = self._wide(names, px, unit[2]) + gap if unit else 0
            b = self._wide(names, px, "100%") + gap if o["show_battery_text"] else 0
            i = 35 if icon else 0
            return c, d, t, v, b, i, (px // 3 if d and t else 0)
        wish = [(px, day, icon, u) for px in (SIZES[s] for s in steps) for day, icon, u in
                [(o["show_weekday"], o["show_battery_icon"], u) for u in units("spot_top")] +
                [(False, o["show_battery_icon"], u) for u in units("spot_top")] + [(False, False, units("spot_top")[-1])]]
        for px, day, icon, unit in wish + [(SIZES[0], False, False, None)]:
            c, d, t, v, b, i, space = top_parts(px, day, icon, unit)
            if c + d + space + t + v + b + i <= x1 - x0:
                break
        if o.get("spot_top") in T.SPOTS and not unit:
            self.missing.append("spot_top")
        fid, y = line(px, top)
        self.connection(x0, y, fid, LEFT, conn)
        if icon:
            self.battery_icon(x1, top - 6, battery)
        self.battery(x1 - i, y, fid, RIGHT, battery)
        put_value(unit, x1 - i - b, y, fid, RIGHT)
        left, right = x0 + c, x1 - i - b - v
        start = max(left, min(160 - (d + space + t) // 2, right - d - space - t))
        if day:
            self.weekday(start + d, y, fid, RIGHT, date)
        self.date(start + d + space, y, fid, LEFT, date)

        # middle row: empty unless something was chosen for it
        moved = o["show_weekday"] and not day
        for px, unit in [(SIZES[s], u) for s in steps for u in units("spot_mid")]:
            if not unit or self._wide(names, px, unit[2]) + (self._wide(names, px, *days) * 2 + px if moved else 0) <= x1 - x0:
                break
        self.mid_row = bool(unit or moved)
        if self.mid_row:
            fid, y = line(px, mid)
            if moved:
                alone = not unit and mid_at == CENTRE
                self.weekday(160 if alone else x0, y, fid, CENTRE if alone else LEFT, date)
            after = self._wide(names, px, *days) + px // 2 if moved and mid_at == LEFT else 0      # beside the weekday, not on it
            put_value(unit, {LEFT: x0 + after, CENTRE: 160, RIGHT: x1}[mid_at], y, fid, mid_at)

        # low row
        layer = o["label"][:T.TEXT_MAX] or ("LAYER 8" if o["show_layer"] else "")
        for px, unit in [(SIZES[s], u) for s in steps for u in units("spot_low")] + [(SIZES[0], None)]:
            gap = px // 3
            a = self._wide(names, px, layer) + gap if layer else 0
            c = self._wide(names, px, "CAPS") + 4 + gap if o["show_caps"] else 0
            v = self._wide(names, px, unit[2]) + gap if unit else 0
            s = self._wide(names, px, "WIN", "MAC") if o["show_os"] else 0
            if a + c + v + s <= x1 - x0:
                break
        if o.get("spot_low") in T.SPOTS and not unit:
            self.missing.append("spot_low")
        fid, y = line(px, low)
        self.layer(x0, y, fid, LEFT, label)
        self.caps(x0 + a + 2, y, fid, LEFT, *caps)
        if unit:
            left, right, w = x0 + a + c, x1 - s - gap, v - gap
            put_value(unit, max(left + w // 2 + 1, min(160, right - w // 2 - 1)), y, fid, CENTRE)
        self.system(x1, y, fid, RIGHT, label)

    def theme(self):
        ws = [T.Widget(T.T_BACKDROP, flags=T.B_PICTURE if len(self.pic) == T.PICTURE_BYTES else T.B_PHOTO, pic=self.pic)] + self.widgets
        return T.Theme(T.hex565(self.o["bg"]), int(self.o["start_page"]), ws, self.fonts)


def build(o):
    """The design named in the options -> (Theme, spot_ options without room)."""
    key = repr(sorted((n, v) for n, v in o.items() if n in _USED or n.startswith(("show_", "spot_"))))
    if key not in _made:                         # painting takes a moment: the last few stay
        while len(_made) >= 4:
            _made.pop(next(iter(_made)))
        k = Kit(o)
        DESIGNS[o["design"]][0](k)
        _made[key] = k
    k = _made[key]
    th = k.theme()
    th.fonts = list(th.fonts)
    return th, list(k.missing)


_made, _faces = {}, {}
_USED = ("design", "motion", "bg", "start_page", "hour12", "seconds", "ampm", "date_format", "label", "text_size", "big_clock", "screen_font")
