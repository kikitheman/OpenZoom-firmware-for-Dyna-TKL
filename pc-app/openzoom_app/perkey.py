"""Per-LED colours: raw-HID protocol (report 0x2A) and LED <-> key mapping. Pure, no Tk.

Protocol source of truth: firmware/qmk/keyboards/meletrix/zoom_dyna/zd_perkey.c (header comment).
Transport: any object with exchange(bytes32) -> bytes32 (same as via.Via).
LED indices are the order of keyboard.json rgb_matrix.layout: 0..91 key LEDs, 92..99 underglow.
"""
from .layout_data import LEDS
from . import via as V

HID_ID = 0x2A
LED_COUNT = 100
KEY_LEDS = 92  # key LEDs 0..91 (92..99 are underglow)
UNDERGLOW = tuple(range(KEY_LEDS, LED_COUNT))
# Underglow LEDs (checked on hardware 2026-12-07). Three sit on the front next to the arrow keys,
# listed left to right; five are in the case corner, listed from the outside to the inside.
UNDERGLOW_FRONT = (98, 93, 94)
UNDERGLOW_CORNER = (99, 92, 97, 96, 95)
UNDERGLOW_LABELS = {led: "F%d" % (i + 1) for i, led in enumerate(UNDERGLOW_FRONT)}
UNDERGLOW_LABELS.update({led: "C%d" % (i + 1) for i, led in enumerate(UNDERGLOW_CORNER)})
MAX_BATCH = 9
SUB_INFO, SUB_SET1, SUB_SETN, SUB_GETN, SUB_SAVE, SUB_MODE, SUB_FILL = range(7)

# matrix cell (row, col) -> LED index. The real chain differs from a plain row-major list in the
# bottom rows: left and right shift each have TWO LEDs (65+66 and 77+78); Z..slash are 67..76.
from .layout_data import LED_INDEX as CELL_TO_LED
EXTRA_LEDS = {}   # second LED under a key's cell (none: both shift keys have both cells in keyboard.json)


def key_leds(cells):
    """LED indices of a drawn key (all its switch positions that have an LED; knob/encoder have none)."""
    out = []
    for c in cells:
        for led in ((CELL_TO_LED[c],) if c in CELL_TO_LED else ()) + EXTRA_LEDS.get(c, ()):
            if led not in out:
                out.append(led)
    return tuple(out)


class PerKeyError(Exception):
    pass


def _rgb(c):
    r, g, b = (int(x) for x in c)
    if not all(0 <= x <= 255 for x in (r, g, b)):
        raise ValueError("colour component out of range")
    return r, g, b


def enc_info():
    return bytes([HID_ID, SUB_INFO])


def enc_set_one(led, rgb):
    if not 0 <= led < LED_COUNT:
        raise ValueError("LED index out of range")
    return bytes([HID_ID, SUB_SET1, led, *_rgb(rgb)])


def enc_set_batch(start, colors):
    if not 1 <= len(colors) <= MAX_BATCH or not 0 <= start or start + len(colors) > LED_COUNT:
        raise ValueError("bad batch")
    return bytes([HID_ID, SUB_SETN, start, len(colors)]) + b"".join(bytes(_rgb(c)) for c in colors)


def enc_get(start, count):
    if not 1 <= count <= MAX_BATCH or start < 0 or start + count > LED_COUNT:
        raise ValueError("bad range")
    return bytes([HID_ID, SUB_GETN, start, count])


def enc_save():
    return bytes([HID_ID, SUB_SAVE])


def enc_mode(on):
    return bytes([HID_ID, SUB_MODE, 1 if on else 0])


def enc_fill(rgb):
    return bytes([HID_ID, SUB_FILL, *_rgb(rgb)])


def dec_info(r):
    return {"version": r[3], "leds": r[4], "effect_id": r[5], "mode": r[6], "saved": bool(r[7]), "underglow_first": r[8]}


def dec_get(r):
    start, n = r[3], r[4]
    return start, [tuple(r[5 + 3 * i:8 + 3 * i]) for i in range(n)]


def runs(dirty):
    """Set of LED indices -> [(start, count)] of contiguous runs of at most MAX_BATCH LEDs."""
    out = []
    for i in sorted(dirty):
        if out and out[-1][0] + out[-1][1] == i and out[-1][1] < MAX_BATCH:
            out[-1][1] += 1
        else:
            out.append([i, 1])
    return [(s, n) for s, n in out]


def _log(msg):
    try:
        import os, time
        with open(os.path.join(__import__("tempfile").gettempdir(), "openzoom_perkey.log"), "a") as f:
            f.write("%s %s\n" % (time.strftime("%H:%M:%S"), msg))
    except Exception:
        pass


class PerKeyClient:
    def __init__(self, transport):
        self.t = transport

    def _x(self, cmd):
        r = bytes(self.t.exchange(V.pad(cmd)))
        # Anything that is not the answer to this command (screen-link reports 0x1C, a late reply
        # to an earlier command) is skipped: ask again (all commands are idempotent), a few times.
        for _ in range(6):
            if len(r) == V.REPORT and not (r[0] == HID_ID and r[1] == cmd[1]) and r[0] != V.UNHANDLED:
                _log("stray reply %s for command %02X %02X" % (r[:4].hex(" "), cmd[0], cmd[1]))
                r = bytes(self.t.exchange(V.pad(cmd)))
            else:
                break
        if len(r) != V.REPORT:
            raise PerKeyError("short reply (%d bytes)" % len(r))
        if r[0] == V.UNHANDLED:
            raise PerKeyError("This firmware has no per-key colour support (flash the per-key firmware build).")
        if r[0] != HID_ID or r[1] != cmd[1]:
            raise PerKeyError("unexpected reply %02X %02X" % (r[0], r[1]))
        if r[2] != 0:
            raise PerKeyError("the keyboard rejected the command (status %d)" % r[2])
        return r

    def info(self):
        return dec_info(self._x(enc_info()))

    def set_one(self, led, rgb):
        self._x(enc_set_one(led, rgb))

    def set_batch(self, start, colors):
        self._x(enc_set_batch(start, colors))

    def write(self, colors, dirty):
        """Send the LEDs in `dirty` from the full list `colors`."""
        for s, n in runs(dirty):
            self.set_batch(s, [colors[i] for i in range(s, s + n)])

    def read_all(self):
        out = []
        while len(out) < LED_COUNT:
            n = min(MAX_BATCH, LED_COUNT - len(out))
            start, got = dec_get(self._x(enc_get(len(out), n)))
            if start != len(out) or len(got) != n:
                raise PerKeyError("unexpected read-back")
            out += got
        return out

    def save(self):
        self._x(enc_save())

    def mode(self, on):
        self._x(enc_mode(on))

    def fill(self, rgb):
        self._x(enc_fill(rgb))
