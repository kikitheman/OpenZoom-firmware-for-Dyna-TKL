# SPDX-License-Identifier: GPL-3.0-or-later
"""The keyboard in the middle of the new window: one row per key, only the rows that change are drawn again. A new job for a key shows
at once and is written in the background by kbdbridge; when the keyboard refuses, the key goes back and `refused` says why."""
import re

from PySide6.QtCore import QAbstractListModel, QModelIndex, Property, Qt, QTimer, Signal, Slot
from PySide6.QtGui import QImage
from PySide6.QtQuick import QQuickImageProvider

from openzoom_app import extras, kbd_layout, perkey, settings, themelight, via as V
from . import boardshape, keynames

ROLES = ("idx", "kx", "ky", "kw", "kh", "kind", "dark", "legend", "hold", "thru", "changed", "waits", "says")
LAYERS = ("Base", "Fn", "Layer 2", "Layer 3")
# plain names for the picker, instead of the firmware's own
JOBS = {"TO": "Go to %s", "MO": "Hold for %s", "DF": "Start on %s", "TG": "Switch %s", "TT": "Hold or tap: %s"}
LIGHTS = {"TOGG": "on/off", "ON": "on", "OFF": "off", "NEXT": "next effect", "PREV": "last effect", "HUEU": "colour +", "HUED": "colour −", "SATU": "saturation +", "SATD": "saturation −",
          "VALU": "brighter", "VALD": "darker", "SPDU": "faster", "SPDD": "slower"}
GROUPS = {"Letters / Numbers": "Letters", "Punctuation": "Signs", "Layer": "Layers", "RGB": "Lights"}
LAMP = 1000                                 # number of the first light that is not under a key
GRID = 4                                    # pixels per key width in the picture with a colour per key
EYE = [round(255 * (v / 255) ** (1 / 2.2)) for v in range(256)]     # the theme's lamp values are linear (themelight.LINEAR): this is how bright they look
PLUG = "Plug in the USB cable. The app finds the keyboard by itself."


def layer_name(n):
    return LAYERS[n] if n < len(LAYERS) else "Layer %d" % n


ARROWS = {"Up": "↑", "Down": "↓", "Left": "←", "Right": "→"}


def short(name):
    """For the print on a key: the key lights are called like the lights, no soft hyphens."""
    return keynames.shown("UG_" + name[3:] if name.startswith("RM_") else name).replace("\u00ad", "") if name else ""


def job(name):
    """'MO(2)' -> 'Hold for Layer 2', 'RM_HUEU' -> 'Lights: colour +'."""
    m = re.fullmatch(r"(TO|MO|DF|TG|TT)\((\d)\)", name)
    if m:
        return "Fn" if name == "MO(1)" else JOBS[m.group(1)] % layer_name(int(m.group(2)))
    m = re.fullmatch(r"(UG|RM)_(\w+)", name)
    if m and m.group(2) in LIGHTS:
        return "%s: %s" % ("Lights" if m.group(1) == "UG" else "Key lights", LIGHTS[m.group(2)])
    return keynames.full(name)


class Board(QAbstractListModel):
    shapeChanged = Signal()
    layerChanged = Signal()
    linkChanged = Signal()
    lightChanged = Signal()
    singlesChanged = Signal()
    searchWanted = Signal(str)
    keysChanged = Signal()                  # what a key does, on any layer
    written = Signal(int)
    refused = Signal(int, str)

    def __init__(self, kbd, parent=None, calm=False):
        super().__init__(parent)
        self.calm = calm
        self._jobs = None
        self.kbd, self._layer, self._rows, self._keys = kbd, 0, [], []
        self._undone = None                              # (layer, i, code) the keyboard refused last, for Try again
        self._ahead, self._queue = {}, []                # {(layer, i): code} shown before the keyboard has it; the writes under way in order
        self._seen_map, self._light, self._lit_key = None, {}, None
        self._singles_rev = 0
        self._link, self._why, self.lights_rev = "none" if not settings.load().get("kbd_seen") else "off", "", 0
        self._tick = QTimer(self)                        # many signals at once -> one look
        self._tick.setSingleShot(True)
        self._tick.setInterval(0)
        self._tick.timeout.connect(self._look)
        kbd.dataChanged.connect(self._tick.start)
        kbd.perkeyChanged.connect(self._tick.start)
        kbd.perkeyChanged.connect(self._look_singles)
        kbd.connectionChanged.connect(self._state)
        kbd.busyChanged.connect(self._state)
        kbd.keyWritten.connect(self._done)
        kbd.keyWriteFailed.connect(self._failed)
        self._shape()
        self._state()
        self._look()

    # ---- the rows
    def roleNames(self):
        return {Qt.ItemDataRole.UserRole + n: r.encode() for n, r in enumerate(ROLES)}

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._rows)

    def data(self, index, role=0):
        n = role - Qt.ItemDataRole.UserRole
        return self._rows[index.row()][n] if index.isValid() and 0 <= n < len(ROLES) else None

    def _shape(self):
        have = bool(self.kbd.keymap or self.kbd.enc)
        opts = settings.load().get("board_shape") or {}
        self._screen, self._knob = bool(opts.get("screen", True)), bool(opts.get("knob", True))
        self._keys = boardshape.place(self.kbd.opts, bool(self.kbd.enc) or not have, self._screen, self._knob)

    def code(self, layer, i):
        k = next((k for k in self._keys if k["i"] == i), None)
        if k is None:
            return 0
        return self._ahead.get((layer, i), self.kbd.code(layer, *k["cells"][0]))

    def _row(self, k):
        have, i, l = bool(self.kbd.keymap), k["i"], self._layer
        name = keynames.printed(k["cells"][0])
        code = self.code(l, i) if have else 0
        thru = have and l > 0 and code == 1
        shown = V.keycode_name(self.code(0, i) if thru else code) if have else ""
        tap, _, hold = shown.partition(" / ") if " / " in shown else (shown, "", "")
        legend = short(tap) if have else ARROWS.get(name, name)
        if legend == "Backspace" and k["w"] < 1.5:
            legend = "Bksp"
        if legend == "Space" and k["w"] > 2:
            legend = ""
        was = self.kbd._was(l, *k["cells"][0]) if have else 0
        says = name + (": " + job(shown) if have and shown and keynames.full(shown) != name else "") + (", as on Base" if thru else "")
        return (i, k["x"], k["y"], k["w"], k["h"], k["kind"], k["dark"], legend, short(hold), thru, have and was != code, (l, i) in self._ahead, says)

    def _look(self):
        kbd = self.kbd
        if self._layer >= max(1, kbd.layerCount):
            self.layer = 0                               # a keyboard with fewer layers than the one before
        shape = (tuple(sorted(k for k, v in kbd.opts.items() if v)), bool(kbd.enc), bool(kbd.keymap))
        now = (shape, self._layer, tuple(self._ahead.items()), str(kbd.keymap), str(kbd.enc), kbd.first is None)
        if now != self._seen_map:
            if self._seen_map is None or shape != self._seen_map[0]:
                self._shape()
            self._seen_map = now
            self._set([self._row(k) for k in self._keys])
            self.keysChanged.emit()
        self._look_light()

    def _set(self, rows):
        old = self._rows
        if [r[:7] for r in rows] != [r[:7] for r in old]:
            self.beginResetModel()
            self._rows = rows
            self.endResetModel()
            self.shapeChanged.emit()
            return
        self._rows = rows
        for n, (a, b) in enumerate(zip(old, rows)):
            if a != b:
                self.dataChanged.emit(self.index(n), self.index(n), [Qt.ItemDataRole.UserRole + j for j in range(len(ROLES)) if a[j] != b[j]])

    @Slot(int, result="QVariant")
    def at(self, i):
        """The row of key number i as an object; {} when there is none."""
        r = next((r for r in self._rows if r[0] == i), None)
        return dict(zip(ROLES, r)) if r else {}

    @Slot(float, float, result=int)
    def hit(self, x, y):
        """The key at this place of the field, in key widths; -1 = none."""
        for r in self._rows:
            nib = 0.25 if r[4] > 1 and y < r[2] + 1 else 0          # the corner of the tall Enter
            if r[5] == "key" and r[1] - nib <= x < r[1] + r[3] and r[2] <= y < r[2] + r[4]:
                return r[0]
        return -1

    @Slot(int, int, int, result=int)
    def beside(self, i, dx, dy):
        """The nearest key in that direction (arrow keys)."""
        keys = [r for r in self._rows if r[5] != "enc"]
        a = next((r for r in keys if r[0] == i), None)
        if a is None:
            enc = next((r for r in self._rows if r[0] == i), None)       # a turn of the knob: from the knob itself
            a = next((r for r in keys if r[5] == "knob"), None) if enc else None
            if a is None:
                return keys[0][0] if keys else -1
        ax, ay, best, far = a[1] + a[3] / 2, a[2] + a[4] / 2, i, 1e9
        for r in keys:
            x, y = r[1] + r[3] / 2 - ax, r[2] + r[4] / 2 - ay
            # how far beside the row or column: nothing while the two keys overlap
            along = x * dx + y * dy
            off = max(0, abs(y) - (r[4] + a[4]) / 2 + 0.1) if dx else max(0, abs(x) - (r[3] + a[3]) / 2 + 0.1)
            if r[0] == a[0] or along < 0.4 or (dx and off > 0.4):
                continue
            s = along + off * (100 if dx else 2) + (abs(x) * 0.1 if dy else 0)      # to the side: the same row first
            if s < far:
                best, far = r[0], s
        return best

    @Slot(float, float, float, float, result="QVariantList")
    def within(self, x0, y0, x1, y1):
        """The keys that a box touches, in key widths."""
        x0, x1, y0, y1 = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
        return [r[0] for r in self._rows if r[5] == "key" and r[1] <= x1 and r[1] + r[3] - 0.08 >= x0 and r[2] <= y1 and r[2] + r[4] - 0.08 >= y0]

    @Slot("QVariantList", result="QVariantList")
    def numbers(self, names):
        """The keys that have these names on Base: "CAPS", "A", "LSFT"; for each its number, -1 = on no key."""
        out = []
        for n in names:
            try:
                code = extras.parse_basic(str(n))
            except Exception:
                code = 0
            out.append(next((k["i"] for k in self._keys if k["kind"] == "key" and code and self.code(0, k["i"]) & (0xFF if self.code(0, k["i"]) >= 0x2000 else 0xFFFF) == code), -1))
        return out

    @Slot("QVariantList", result=int)
    def byCell(self, cell):
        cell = tuple(int(c) for c in cell)
        return next((k["i"] for k in self._keys if cell in [tuple(c) for c in k["cells"] if c[0] != "enc"]), -1)

    @Property(int, constant=True)
    def fnCode(self):
        return next((c for name, c in V.categories().get("Layer", []) if name == "MO(1)"), 0)

    @Property("QVariantList", notify=shapeChanged)
    def rescue(self):
        """Both Shift keys and B by their place, whatever they were changed to: together they start flash mode while the firmware runs (at power-up only Esc counts)."""
        return [k["i"] for k in self._keys if k["kind"] == "key" and keynames.printed(k["cells"][0]) in ("B", "Shift")]

    @Slot(int, result=int)
    def macroCode(self, n):
        return next((c for name, c in V.categories().get("Macros", []) if name == "Macro %d" % n), 0)

    @Slot(str)
    def look(self, words):
        """Search the jobs of the Keymap page for these words."""
        self.searchWanted.emit(words)

    @Slot(int, result="QVariantList")
    def carrying(self, code):
        """Where a job lies: [{i, layer, says}]."""
        if not self.kbd.keymap:
            return []
        return [{"i": k["i"], "layer": l, "says": keynames.printed(k["cells"][0]) + ("" if l == 0 else " on " + layer_name(l))} for l in range(max(1, self.kbd.layerCount)) for k in self._keys if self.code(l, k["i"]) == code]

    # ---- a colour for every light. Keys by their number, the lights of the case from LAMP on
    @Slot("QVariantList", result="QVariantList")
    def leds(self, ids):
        out, by = [], {k["i"]: k for k in self._keys}
        for i in (int(n) for n in ids):
            out += [i - LAMP] if i >= LAMP else list(perkey.key_leds(by[i]["cells"])) if i in by and by[i]["kind"] == "key" else []
        return out

    @Slot(result="QVariantList")
    def everyLight(self):
        return [k["i"] for k in self._keys if k["kind"] == "key"] + [LAMP + n for n in perkey.UNDERGLOW]

    @Property("QVariantList", notify=singlesChanged)
    def caseLights(self):
        """[{id, label, colour, front}]: three in front (the lamps above the arrows), five at the corner."""
        c = getattr(self.kbd, "pk_colors", None) or [(255, 255, 255)] * perkey.LED_COUNT
        return [{"id": LAMP + n, "label": perkey.UNDERGLOW_LABELS[n], "front": n in perkey.UNDERGLOW_FRONT, "colour": "#%02x%02x%02x" % tuple(c[n])} for n in perkey.UNDERGLOW_FRONT + perkey.UNDERGLOW_CORNER]

    @Property("QVariantMap", notify=singlesChanged)
    def singles(self):
        """The colours of single keys as a light for the drawing, whatever the keyboard shows now."""
        return {"effect": 8, "hue": 0, "sat": 0, "val": 255, "speed": 0, "loop": 0, "picture": "image://keylight/keys%d" % self._singles_rev}

    def _look_singles(self):
        self._singles_rev += 1
        self.singlesChanged.emit()

    # ---- shape and layer
    @Property("QVariantList", constant=True)
    def wells(self):
        return [list(w) for w in boardshape.WELLS]

    @Property(bool, notify=shapeChanged)
    def screenFitted(self):
        return self._screen

    @Property(bool, notify=shapeChanged)
    def knobFitted(self):
        return self._knob

    @Slot(str, bool)
    def setFitted(self, what, on):
        settings.update(board_shape=dict(settings.load().get("board_shape") or {}, **{what: bool(on)}))
        self._shape()
        self._set([self._row(k) for k in self._keys])
        self.shapeChanged.emit()

    @Property("QVariantList", notify=shapeChanged)
    def knob(self):
        """The numbers of [turn left, press, turn right]; -1 = not on this keyboard."""
        enc = [r[0] for r in self._rows if r[5] == "enc"]
        press = next((r[0] for r in self._rows if r[5] == "knob"), -1)
        return [enc[0] if enc else -1, press, enc[1] if len(enc) > 1 else -1]

    @Property(int, notify=layerChanged)
    def layer(self):
        return self._layer

    @layer.setter
    def layer(self, n):
        n = max(0, min(int(n), max(1, self.kbd.layerCount) - 1))
        if n != self._layer:
            self._layer = n
            self.layerChanged.emit()
            self._look()

    @Property("QStringList", notify=linkChanged)
    def layerNames(self):
        return [layer_name(n) for n in range(max(1, self.kbd.layerCount))]

    # ---- writing a key
    @Slot(int, int, int)
    def write(self, layer, i, code):
        if not self.kbd.connected:
            self._undone = (layer, i, code)
            self.refused.emit(i, "The keyboard is not connected.")
            return
        self._ahead[(layer, i)] = code
        self._queue.append((layer, i, code))
        self._look()
        self.kbd.assign(layer, i, code)

    def _next(self, i):
        at = next((n for n, q in enumerate(self._queue) if q[1] == i), None)
        if at is None:
            return None
        layer, i, code = self._queue.pop(at)
        if not any(q[:2] == (layer, i) for q in self._queue):
            self._ahead.pop((layer, i), None)
        self._look()
        return layer, i, code

    def _done(self, i):
        self._next(i)
        self.written.emit(i)

    def _failed(self, i, why):
        self._undone = self._next(i)
        self.refused.emit(i, "The keyboard did not take the change." if self.kbd.connected else "The keyboard was unplugged before the change arrived.")

    @Slot(result=int)
    def refusedLayer(self):
        """The layer of the change the keyboard refused last, -1 = none."""
        return self._undone[0] if self._undone else -1

    @Slot()
    def writeAgain(self):
        """Send the refused change once more: that one, not whichever was written last."""
        again, self._undone = self._undone, None
        if again:
            self.write(*again)

    @Slot(int, int, result="QVariant")
    def about(self, layer, i):
        """The chosen key in words, with a change that is still on its way counted as done."""
        k = next((k for k in self._keys if k["i"] == i), None)
        if k is None:
            return {}
        cell = k["cells"][0]
        out = {"key": keynames.printed(cell), "knob": k["kind"] != "key", "have": bool(self.kbd.keymap), "waits": (layer, i) in self._ahead}
        if not out["have"]:
            return out
        code, was = self.code(layer, i), self.kbd._was(layer, *cell)
        name = V.keycode_name(code)
        two = 0x2000 <= code < 0x5000 and " / " in name
        tap, hold = name.split(" / ", 1) if two else (name, "")
        return dict(out, tap=job(tap) or "Nothing", tapName=tap, hold=hold, plain=code & 0xFF if two else code, code=code, canHold=cell[0] != "enc" and (two or 4 <= code <= 0xFF),
                    thru=layer > 0 and code == 1, changed=was != code, was=job(V.keycode_name(was)) or "Nothing", wasShort=short(V.keycode_name(was)) or "nothing", wasCode=was)

    @Slot(result="QVariantList")
    def changes(self):
        """What is different since the app first saw the keyboard, in words."""
        now = {(c["layer"], c["i"]): c for c in self.kbd.changes()}
        return [dict(c, was=job(V.keycode_name(c["wasCode"])) or "Nothing", now=job(V.keycode_name(self.code(l, i))) or "Nothing") for (l, i), c in now.items()]

    @Property(bool, notify=linkChanged)
    def moves(self):
        """The app's own switch when the owner has used it, else what Windows is set to."""
        own = settings.load().get("animations")
        return bool(own) if own is not None else not self.calm

    # ---- the link, in one word: none (never seen one), off, busy, on, lost (unplugged while in use), failed
    def _state(self):
        k, was = self.kbd, self._link
        text = k.info
        if k.busy:
            now = "busy"
        elif k.connected:
            now = "on"
            if not settings.load().get("kbd_seen"):
                settings.update(kbd_seen=True)
        elif text.startswith("Connect failed"):
            now = "failed"
        elif was in ("on", "lost") or "unplugged" in text:
            now = "lost"
        else:
            now = "off" if settings.load().get("kbd_seen") else "none"
        if now in ("lost", "failed", "off", "none") and self._queue:
            self._queue.clear()
            self._ahead.clear()
            self._tick.start()
        self._why = text[len("Connect failed: "):] if now == "failed" else ""
        if now != was:
            self._link = now
            self.layer = self._layer
        self.linkChanged.emit()

    @Property(str, notify=linkChanged)
    def link(self):
        return self._link

    @Property("QVariantMap", notify=linkChanged)
    def linkSays(self):
        """{short: for the top line, title and text: for the bench while there is no keyboard}"""
        return {"none": {"short": "No keyboard", "title": "Connect your keyboard", "text": PLUG + " Later it also works over Bluetooth, through the screen."},
                "off": {"short": "No keyboard", "title": "No keyboard found", "text": PLUG},
                "busy": {"short": "Connecting", "title": "Reading the keyboard", "text": "Keys, layers and lights."},
                "on": {"short": "Bluetooth" if self.kbd.overRadio else "USB cable", "title": "", "text": ""},
                "lost": {"short": "Unplugged", "title": "The keyboard was unplugged", "text": "Changes that were already on it are kept. Plug it in again to go on."},
                "failed": {"short": "No answer", "title": "The keyboard did not answer", "text": "Unplug the cable, wait two seconds and plug it in again. Close other programs that use the keyboard."}}[self._link]

    @Property(str, notify=linkChanged)
    def linkWhy(self):
        return self._why

    @Property(bool, notify=linkChanged)
    def still(self):
        """The owner has switched movement off in this app. The lights and lamps follow only this, not Windows: they show what the
        keyboard does, they are no decoration."""
        return settings.load().get("animations") is False

    @Property("QVariantList", notify=shapeChanged)
    def lamps(self):
        """Every key that has a light: its place on the drawing in key widths, and the light's place in the keyboard's own numbers."""
        out = []
        for k in self._keys:
            led = next(iter(perkey.key_leds(k["cells"])), None) if k["kind"] == "key" else None
            if led is not None:
                out.append({"x": k["x"], "y": k["y"], "w": k["w"], "h": k["h"], "lx": themelight.LEDS[led][0], "ly": themelight.LEDS[led][1], "led": led})
        return out

    @Slot(result=float)
    def loudness(self):
        """0..1 while the app follows the sound of this PC, -1: it does not."""
        m = self.kbd._audio_meter
        return m.level() / 255 if m is not None and self.kbd._audio is not None else -1.0

    # ---- the light on the drawing
    def _look_light(self):
        k = self.kbd
        d = {"effect": int(k.rgb["effect"]), "hue": k.rgb["hue"], "sat": k.rgb["sat"], "val": k.rgb["brightness"], "speed": k.rgb["speed"]}
        pic = d["effect"] if d["effect"] in (8, V.THEME_EFFECT) else 0
        key = (pic, tuple(getattr(k, "pk_colors", ()) or ()) if pic == 8 else ())
        if key != self._lit_key:
            self._lit_key = key
            self.lights_rev += 1
        d["picture"] = "image://keylight/%d" % self.lights_rev if pic and any(self._frames(pic == 8)) else ""       # "": no theme sent yet, the keyboard shows the plain colour
        d["loop"] = themelight.LOOP_MS if pic == V.THEME_EFFECT else 0
        if d != self._light:
            self._light = d
            self.lightChanged.emit()

    @Property("QVariantMap", notify=lightChanged)
    def light(self):
        return self._light

    def _frames(self, own=False):
        """The colours of the lamps, one list per picture: the user's own, or the moving ones of the theme on the screen."""
        if self._light.get("effect") == V.THEME_EFFECT and not own:
            fr = self.kbd.themeFrames() if self.kbd.themeFrames else None
            return [[tuple(f[n:n + 3]) for n in range(0, len(f), 3)] for f in fr[0]] if fr and fr[0] else []
        return [getattr(self.kbd, "pk_colors", None) or []]

    def picture(self, own=False):
        """The light of the lamps, a few pixels per key, running softly from key to key as it does under real caps; the pictures of a moving
        theme lie one below the other."""
        from PIL import Image, ImageDraw, ImageFilter
        theme = self._light.get("effect") == V.THEME_EFFECT and not own
        w, h, frames = int(boardshape.SIZE[0] * GRID), int(boardshape.SIZE[1] * GRID), self._frames(own) or [[]]
        spots = []
        for k in self._keys:
            led = next(iter(perkey.key_leds(k["cells"])), None) if k["kind"] == "key" else None
            if led is not None:
                x, y = int(k["x"] * GRID), int(k["y"] * GRID)
                spots.append((led, (x, y, x + int(k["w"] * GRID) - 1, y + int(k["h"] * GRID) - 1)))
        out = Image.new("RGB", (w, h * len(frames)))
        for n, colours in enumerate(frames):
            one = Image.new("RGB", (w, h))
            d = ImageDraw.Draw(one)
            for far in (GRID // 2, 0):                      # first a little larger, so that no dark gap between the keys is mixed in
                for led, (x0, y0, x1, y1) in spots:
                    if led < len(colours):
                        c = colours[led]
                        d.rectangle((x0 - far, y0 - far, x1 + far, y1 + far), fill=tuple(EYE[v] for v in c) if theme else tuple(c))
            out.paste(one.filter(ImageFilter.GaussianBlur(1.0 if theme else 0.6)), (0, n * h))
        return QImage(out.tobytes(), w, out.height, w * 3, QImage.Format.Format_RGB888).copy()

    # ---- the picker
    @Property("QVariantList", constant=True)
    def jobs(self):
        """[{name, title, items: [{code, name, find}]}] in the order of via.categories()."""
        if self._jobs is None:
            self._jobs = [{"name": c, "title": GROUPS.get(c, c), "items": [{"code": code, "name": job(n), "find": (n + " " + job(n) + " " + keynames.full(n)).lower()} for n, code in v]} for c, v in V.categories().items()]
        return self._jobs

    @Slot(str, result="QVariantList")
    def found(self, words):
        """For each group, one letter per job: 1 = has these words in it."""
        q = words.strip().lower()
        return ["".join("1" if q in x["find"] else "0" for x in g["items"]) for g in self.jobs]

    @Slot(int, result=str)
    def jobName(self, code):
        return job(V.keycode_name(code)) or "Nothing"


def lamps(name):
    """The lamps that are lit, for KeyLight.qml: x.y.w.h.strength (of 10000).rrggbb, joined by "-"; GRID points to a key."""
    from PIL import Image
    w, h = int(boardshape.SIZE[0] * GRID), int(boardshape.SIZE[1] * GRID)
    out = Image.new("RGBA", (w, h))
    for k in name.split("-"):
        x, y, kw, kh, on, c = k.split(".")
        x, y, on, c = int(x), int(y), int(on) / 10000, bytes.fromhex(c)
        out.paste((*(round(v * on) for v in c), round(255 * on)), (x, y, x + int(kw), y + int(kh)))
    return QImage(out.tobytes(), w, h, w * 4, QImage.Format.Format_RGBA8888_Premultiplied).copy()


class KeyLightProvider(QQuickImageProvider):
    def __init__(self, board):
        super().__init__(QQuickImageProvider.ImageType.Image)
        self._b = board

    def requestImage(self, name, size, wanted):
        img = lamps(name[6:]) if name.startswith("lamps/") else self._b.picture(name.startswith("keys"))
        size.setWidth(img.width())
        size.setHeight(img.height())
        return img
