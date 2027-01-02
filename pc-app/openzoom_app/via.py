"""VIA / Via-protocol client for the OpenZoom firmware (pure, transport-agnostic).

Verified against: QMK quantum/via.c / via.h (commands, VIA protocol 0x000D) and
firmware/qmk/keyboards/meletrix/zoom_dyna/zd_tune.c (custom channel 0, value 4).
A transport is any object with exchange(bytes32) -> bytes32 (raises TransportError).

Never sends bootloader-jump (0x0B), EEPROM reset (0x0A) or macro commands.
"""
import time
import zlib

from . import applog, hidlog, keycodes as K

REPORT = 32
ROWS, COLS = 6, 16  # keyboard.json / via.json matrix

# command ids (quantum/via.h)
GET_PROTOCOL, GET_KB_VALUE, SET_KB_VALUE = 0x01, 0x02, 0x03
GET_KEYCODE, SET_KEYCODE, KEYMAP_RESET = 0x04, 0x05, 0x06
CUSTOM_SET, CUSTOM_GET, CUSTOM_SAVE = 0x07, 0x08, 0x09
GET_LAYER_COUNT, GET_BUFFER, SET_BUFFER = 0x11, 0x12, 0x13
MACRO_SIZE, MACRO_GET, MACRO_SET = 0x0D, 0x0E, 0x0F  # QMK VIA macro buffer (the reset command 0x10 is deliberately not used)
GET_ENCODER, SET_ENCODER = 0x14, 0x15
KB_LAYOUT_OPTIONS = 0x02
UNHANDLED = 0xFF
KB_UPTIME, KB_FIRMWARE_VERSION, KB_KEYCODES_VERSION = 0x01, 0x04, 0x06

CH_TOOL, CH_RGB = 0, 3
TOOL_VALUE_ID = 4  # zd_tune.c TUNE_VALUE_ID
TOOL_USB_RATE, TOOL_DEBOUNCE_MS, TOOL_DEBOUNCE_MODE = 0, 1, 2
TOOL_DEEP_SLEEP = 5  # OpenZoom addition: deep sleep minutes on battery (0 = firmware default 15)
DEEP_SLEEP = {"default": 15, "max": 240}  # minutes (a dict: the test that bans command ids 0x0A/0x0B looks at int constants)
TOOL_LIGHTS, TOOL_SCREEN, TOOL_DIM = 6, 7, 8  # OpenZoom additions, stored in 5 s steps (lights), minutes (screen), seconds (BT dim)
TOOL_CHARGE_WEAK = 12  # Hall Effect board only (zoom_dyna_he.c): 1 = charge from 500 mA USB ports with the key lights off, 0 = strong ports only
TIMERS = {"lights_default_s": 60, "lights_max_s": 1275, "lights_step_s": 5, "screen_max_min": 240, "dim_default_s": 20, "dim_max_s": 255}  # screen 0 = firmware default (3 min on Bluetooth, 10 min otherwise)
SOCD_VALUE_ID = 5  # zd_tune.c SOCD_VALUE_ID: sub 0 = [mode, enabled], sub 1..4 = pair [key a, key b]
APPMAP_MAX = 24  # zd_appmap.h ZD_APPMAP_MAX
LAYERLIGHT_VALUE_ID = 8  # zd_tune.c LAYERLIGHT_VALUE_ID: lighting per layer, saved with the tool settings (zd_layerlight.h)
LAYERLIGHT_LAYERS = 3  # layers 1..3
THEMELIGHT_VALUE_ID = 9  # zd_tune.c THEMELIGHT_VALUE_ID: the LED frames of the theme on the screen (zd_themelight.h)
THEME_EFFECT = 12  # ZD_THEME, below in EFFECTS
APPMAP_VALUE_ID = 7  # zd_tune.c APPMAP_VALUE_ID: per-program key replacements in RAM (zd_appmap.h)
GAME_VALUE_ID = 10  # zd_tune.c GAME_VALUE_ID: game mode, SOCD and steering for the game in front (zd_game.h)
BLOCKS_VALUE_ID = 16      # settings blocks found damaged at start, see zd_blocks.h
PROGLIGHT_VALUE_ID = 17  # OpenZoom: a program's lighting profile is on, see zd_proglight.h
GAME_OPTIONS = {"win": 1, "plain": 2, "awake": 4}
STEER_VALUE_ID = 11  # zd_tune.c STEER_VALUE_ID: smooth steering (zd_steer.h)
# zd_steer_core.h ZS_...: keys, times in 10 ms steps, percent
STEER_FIELDS = ("pad", "left", "right", "gas", "brake", "precise", "full", "turn", "back", "catch", "pedal", "max", "precise_max", "curve", "skip", "skip_pedal")
STEER_BUTTONS = (("A", 0x1000), ("B", 0x2000), ("X", 0x4000), ("Y", 0x8000), ("LB", 0x100), ("RB", 0x200), ("View", 0x20), ("Menu", 0x10),
                 ("Left stick press", 0x40), ("Right stick press", 0x80), ("D-pad up", 1), ("D-pad down", 2), ("D-pad left", 4), ("D-pad right", 8))  # zd_pad_bit
BATLOG_VALUE_ID = 12  # zd_tune.c BATLOG_VALUE_ID: battery log, read only (zd_batlog.h)
SMART_VALUE_ID = 13  # zd_tune.c SMART_VALUE_ID: switch health, macros after the fact, cat mode, Mod-Tap (zd_smart.h)
AUTOCORRECT_VALUE_ID = 15  # zd_tune.c AUTOCORRECT_VALUE_ID (zd_autocorrect.h)
AUTOCORRECT_WAIT_S = 60    # for one 2 KB sector: the keyboard waits until nobody types
SMART_FIELDS = ("health", "retro_s", "retro_slot", "cat", "tap")  # zd_smart_t
LAMPS_VALUE_ID = 14  # zd_tune.c LAMPS_VALUE_ID: the three lamps above the arrow keys show what the app does (zd_lamps.h)
LAMPS = {"connecting": 1, "done": 2, "saving": 3, "stopped": 4}
EXTRAS_VALUE_ID = 6  # zd_tune.c EXTRAS_VALUE_ID: sub = (table << 4) | index, then the entry bytes (zd_extras.h)
SOCD = {"pairs": 4, "modes": [(0, "Off"), (1, "Last key wins"), (2, "Neutral (both = nothing)"), (3, "First key wins")]}
TOOL_DFU, DFU_MAGIC = 9, 0xD5  # OpenZoom: starts the flash-mode (DFU) bootloader after ~300 ms; the keyboard disappears from USB
RGB_BRIGHTNESS, RGB_EFFECT, RGB_SPEED, RGB_COLOR = 1, 2, 3, 4

# RGB matrix effect ids: QMK enum order of the effects enabled in keyboard.json
# (solid_color is always compiled in). Derived by reading, NOT hardware-verified.
# Custom effects (rules.mk RGB_MATRIX_CUSTOM_KB) come after the built-ins, in rgb_matrix_kb.inc order:
# 8 = ZD_PERKEY (set from the per-key tab, not listed here), 9..12 = the effects below (built, not hardware-tested).
EFFECTS = [(0, "Off"), (1, "Solid colour"), (2, "Breathing"), (3, "Cycle all"),
           (4, "Cycle left-right"), (5, "Cycle up-down"), (6, "Rainbow chevron"),
           (7, "Reactive (simple)"), (9, "Snow"), (10, "Audio pulse"), (11, "Audio bars"), (THEME_EFFECT, "Theme picture")]
DEBOUNCE_MODES = [(0, "None"), (1, "Eager"), (2, "Deferred")]
USB_RATES = [(1, "1000 Hz"), (2, "2000 Hz"), (4, "4000 Hz"), (8, "8000 Hz")]  # firmware rounds others down


class TransportError(Exception):
    pass


# How many bytes at the start of an answer are those of the question (QMK quantum/via.c fills the values in behind them).
_ABOUT = {GET_KB_VALUE: 2, SET_KB_VALUE: 2, CUSTOM_SAVE: 2, CUSTOM_GET: 3, CUSTOM_SET: 3,
          **dict.fromkeys((GET_KEYCODE, SET_KEYCODE, MACRO_GET, MACRO_SET, GET_BUFFER, SET_BUFFER, GET_ENCODER, SET_ENCODER), 4)}


def foreign(asked: bytes, got: bytes) -> bool:
    """Whether a report is the answer to somebody else's question. Windows and Linux give every report of the keyboard to everyone who has it open,
    so the answers to the live screen data (0x1C) also reach the one who reads the keymap. An answer to a command starts with the command, or
    with 0xFF for one the keyboard does not know. The screen's own channel (0x1C) sorts its reports itself."""
    if asked[0] == 0x1C:
        return False
    if got[0] != asked[0]:
        return got[0] != 0xFF
    # The keyboard answers with the question filled in. A late answer to the question before may start with the same command, so
    # what it was about has to agree too: the place in the keymap or the macros, or which setting and which part of it.
    n = _ABOUT.get(asked[0], 1)
    if asked[0] in (CUSTOM_GET, CUSTOM_SET) and asked[1] == CH_TOOL:
        n = 4
    return got[:n] != asked[:n]


class LostError(TransportError):
    """The connection is dead: the keyboard left the USB bus, or started anew on it."""


RECONNECT_S = 4.0       # it is back about a second after it left


def same_path(mine, there):
    """The keyboard to open again. With one keyboard it is that one, wherever it is now; with several only the one that was in use."""
    if mine in there:
        return mine
    return there[0] if len(there) == 1 else None


class Reconnects:
    """The keyboard connects anew by itself: when the Xbox controller is switched on or off (at the next save), and after the PC slept. The open
    connection is dead then, although the keyboard is there, and every save failed until the app was started again. A settings command that meets
    a dead connection opens the keyboard again and is sent once more. A transport has _exchange, _open_at(path), _release and _find."""
    _shut = False       # close() was called: stay closed

    def exchange(self, data: bytes) -> bytes:
        with self._xlock:
            start = time.perf_counter()
            took = lambda: "%d ms" % ((time.perf_counter() - start) * 1000)
            try:
                try:
                    r = self._exchange(data)
                except LostError as e:
                    # the VIA commands only (all may be repeated): the screen's channels have sessions of their own and their own way back
                    applog.write("link", "the connection is dead: %s (%s)" % (e, hidlog.line(data)))
                    if data[0] > SET_ENCODER or not self._reopen():
                        applog.write("link", "not opened again")
                        raise
                    applog.write("link", "opened again, the command is sent once more", took())
                    r = self._exchange(data)
            except Exception as e:
                applog.write("hid", "%s | FAILED: %s: %s" % (hidlog.line(data), type(e).__name__, e), took())
                raise
            applog.write("hid", hidlog.line(data, r), took())
            return r

    def _reopen(self) -> bool:
        if self._shut:
            return False
        self._release()
        end = time.monotonic() + RECONNECT_S
        while True:
            path = self._find()
            if path:
                try:
                    self._open_at(path)
                    return True
                except TransportError:
                    pass
            if time.monotonic() >= end:
                return False
            time.sleep(0.2)


class ViaError(Exception):
    pass


def pad(cmd: bytes) -> bytes:
    if len(cmd) > REPORT:
        raise ValueError("command longer than 32 bytes")
    return cmd + bytes(REPORT - len(cmd))


class Via:
    def __init__(self, transport):
        self.t = transport

    def _x(self, *cmd):
        data = pad(bytes(cmd))
        r = bytes(self.t.exchange(data))
        # The keyboard also sends report 0x1C on its own (screen status, acks of other programs' screen
        # data, e.g. the system monitor). That is not the answer to this command: ask again (VIA commands
        # are idempotent), a few times.
        for _ in range(6):
            if len(r) == REPORT and r[0] != cmd[0] and r[0] != UNHANDLED:
                r = bytes(self.t.exchange(data))
            else:
                break
        if len(r) != REPORT:
            raise ViaError("short reply (%d bytes)" % len(r))
        if r[0] == UNHANDLED:
            raise ViaError("the keyboard does not support command 0x%02X" % cmd[0])
        if r[0] != cmd[0]:
            raise ViaError("unexpected reply 0x%02X to 0x%02X" % (r[0], cmd[0]))
        return r

    # --- read-only info
    def protocol_version(self) -> int:
        r = self._x(GET_PROTOCOL)
        return (r[1] << 8) | r[2]

    def kb_value(self, vid) -> int:
        r = self._x(GET_KB_VALUE, vid)
        return int.from_bytes(r[2:6], "big")

    def firmware_version(self): return self.kb_value(KB_FIRMWARE_VERSION)
    def keycodes_version(self): return self.kb_value(KB_KEYCODES_VERSION)
    def uptime_ms(self): return self.kb_value(KB_UPTIME)

    def layout_options(self) -> int:
        """32-bit VIA layout options (EEPROM). Bit 0 = 'Split Space' per firmware via.json."""
        return self.kb_value(KB_LAYOUT_OPTIONS)

    def set_layout_options(self, value: int):
        self._x(SET_KB_VALUE, KB_LAYOUT_OPTIONS, *(value & 0xFFFFFFFF).to_bytes(4, "big"))

    def get_encoder(self, layer, index, clockwise) -> int:
        r = self._x(GET_ENCODER, layer, index, 1 if clockwise else 0)
        return (r[4] << 8) | r[5]

    def set_encoder(self, layer, index, clockwise, code):
        self._x(SET_ENCODER, layer, index, 1 if clockwise else 0, code >> 8, code & 255)

    def layer_count(self) -> int:
        return self._x(GET_LAYER_COUNT)[1]

    # --- keymap
    def get_keycode(self, layer, row, col) -> int:
        r = self._x(GET_KEYCODE, layer, row, col)
        return (r[4] << 8) | r[5]

    def set_keycode(self, layer, row, col, code):
        if not 0 <= code <= 0xFFFF:
            raise ValueError("keycode out of range")
        self._x(SET_KEYCODE, layer, row, col, code >> 8, code & 255)

    def read_keymap(self, layers):
        """Whole keymap via the buffer command (28 bytes per read). -> [layer][row][col]"""
        total = layers * ROWS * COLS * 2
        buf = bytearray()
        while len(buf) < total:
            n = min(28, total - len(buf))
            r = self._x(GET_BUFFER, len(buf) >> 8, len(buf) & 255, n)
            buf += r[4:4 + n]
        it = iter(range(0, total, 2))
        return [[[(buf[i] << 8) | buf[i + 1] for i in (next(it) for _ in range(COLS))]
                 for _ in range(ROWS)] for _ in range(layers)]

    # --- macro buffer (send_string bytes, see macros.py)
    def macro_size(self):
        r = self._x(MACRO_SIZE)
        return (r[1] << 8) | r[2]

    def macro_read(self):
        total, buf = self.macro_size(), bytearray()
        while len(buf) < total:
            n = min(28, total - len(buf))
            buf += self._x(MACRO_GET, len(buf) >> 8, len(buf) & 255, n)[4:4 + n]
        return bytes(buf)

    def macro_write(self, old, new):
        """Write `new` over `old` (both whole-buffer images); only the 28-byte blocks that differ are sent.
        The last byte must stay zero (QMK ignores macros when it is not)."""
        if len(old) != len(new) or new[-1:] != b"\x00":
            raise ViaError("Bad macro buffer image")
        changed = [off for off in range(0, len(new), 28) if new[off:off + 28] != old[off:off + 28]]
        if not changed:
            return
        # VIA's own order: the last byte is not zero while the buffer is half written, so the keyboard plays none of it
        last = len(new) - 1
        self._x(MACRO_SET, last >> 8, last & 255, 1, 0xFF)
        for off in changed:
            blk = new[off:min(off + 28, last)]
            if blk:
                self._x(MACRO_SET, off >> 8, off & 255, len(blk), *blk)
        self._x(MACRO_SET, last >> 8, last & 255, 1, 0)

    def reset_keymap(self):
        """QMK id_dynamic_keymap_reset: restores the keymap compiled into the firmware."""
        self._x(KEYMAP_RESET)

    # --- custom values
    def custom_get(self, channel, vid, *extra) -> bytes:
        return self._x(CUSTOM_GET, channel, vid, *extra)

    def custom_set(self, channel, vid, *vals):
        self._x(CUSTOM_SET, channel, vid, *vals)

    def custom_save(self, channel):
        self._x(CUSTOM_SAVE, channel)

    # RGB (QMK via.c RGB matrix channel)
    def rgb_get(self):
        return {
            "brightness": self.custom_get(CH_RGB, RGB_BRIGHTNESS)[3],
            "effect": self.custom_get(CH_RGB, RGB_EFFECT)[3],
            "speed": self.custom_get(CH_RGB, RGB_SPEED)[3],
            "hue": self.custom_get(CH_RGB, RGB_COLOR)[3],
            "sat": self.custom_get(CH_RGB, RGB_COLOR)[4],
        }

    def rgb_set(self, key, *vals):
        vid = {"brightness": RGB_BRIGHTNESS, "effect": RGB_EFFECT, "speed": RGB_SPEED, "color": RGB_COLOR}[key]
        self.custom_set(CH_RGB, vid, *vals)

    def rgb_save(self):
        self.custom_save(CH_RGB)

    def light_lend(self, own):
        """own: the user's lighting while a program's goes on the keyboard, None: that is over. A lighting key on the keyboard
        then works on `own` (zd_proglight.c). -> False: this firmware cannot."""
        vals = (1, own["effect"], own["hue"], own["sat"], own["brightness"]) if own else (0, 0, 0, 0, 0)
        try:
            self.custom_set(CH_TOOL, PROGLIGHT_VALUE_ID, 0, *vals)
        except ViaError:
            return False
        return True

    def light_lent(self):
        """-> True / False: the keyboard still shows a program's lighting / does not; None: this firmware cannot tell."""
        try:
            return bool(self.custom_get(CH_TOOL, PROGLIGHT_VALUE_ID, 0)[4])
        except ViaError:
            return None

    # Tool page (zd_tune.c)
    def tool_get(self):
        g = lambda sub: self.custom_get(CH_TOOL, TOOL_VALUE_ID, sub)[4]
        try:
            charge = g(TOOL_CHARGE_WEAK)
        except ViaError:
            charge = None
        try:
            t = {"usb_rate": g(TOOL_USB_RATE), "debounce_ms": g(TOOL_DEBOUNCE_MS), "debounce_mode": g(TOOL_DEBOUNCE_MODE)}
        except ViaError:
            if charge is None:
                raise
            t = dict.fromkeys(("usb_rate", "debounce_ms", "debounce_mode"))  # the Hall Effect board has none of these
        t["charge_weak"] = charge
        try:  # firmware older than this setting answers "unhandled"
            t["deep_sleep_min"] = g(TOOL_DEEP_SLEEP) or DEEP_SLEEP["default"]
        except ViaError:
            t["deep_sleep_min"] = None
        try:
            t["lights_s"] = (g(TOOL_LIGHTS) * TIMERS["lights_step_s"]) or TIMERS["lights_default_s"]
            t["screen_min"] = g(TOOL_SCREEN)
            t["dim_s"] = g(TOOL_DIM) or TIMERS["dim_default_s"]
        except ViaError:
            t["lights_s"] = t["screen_min"] = t["dim_s"] = None
        return t

    def tool_set(self, sub, value):
        self.custom_set(CH_TOOL, TOOL_VALUE_ID, sub, value)

    def socd_get(self):
        """{'mode', 'enabled', 'pairs': [(key a, key b)] } or None when the firmware has no SOCD setting."""
        try:
            m = self.custom_get(CH_TOOL, SOCD_VALUE_ID, 0)
            pairs = []
            for i in range(1, SOCD["pairs"] + 1):
                r = self.custom_get(CH_TOOL, SOCD_VALUE_ID, i)
                pairs.append((r[4], r[5]))
        except ViaError:
            return None
        return {"mode": m[4], "enabled": bool(m[5]), "pairs": pairs}

    def socd_set(self, mode, enabled, pairs):
        """Write the SOCD settings (not saved until tool_save)."""
        pairs = list(pairs)[:SOCD["pairs"]] + [(0, 0)] * (SOCD["pairs"] - len(pairs))
        for i, (a, b) in enumerate(pairs, 1):
            self.custom_set(CH_TOOL, SOCD_VALUE_ID, i, a, b)
        self.custom_set(CH_TOOL, SOCD_VALUE_ID, 0, mode, 1 if enabled else 0)

    def extras_get(self, table, index):
        """The entry bytes of one tap dance / combo / key override slot, or None when the firmware lacks them."""
        from . import extras as X
        try:
            r = self.custom_get(CH_TOOL, EXTRAS_VALUE_ID, (table << 4) | index)
        except ViaError:
            return None
        return bytes(r[4:4 + X.SIZES[table]])

    def extras_set(self, table, index, data):
        """Write one slot (not saved until tool_save)."""
        self.custom_set(CH_TOOL, EXTRAS_VALUE_ID, (table << 4) | index, *data)

    def appmap_set(self, entries):
        """Replace the per-program key replacements (RAM only): entries = [(row, col, keycode)], at most APPMAP_MAX.
        An empty list clears them. Raises ViaError on firmware without the feature."""
        entries = list(entries)[:APPMAP_MAX]
        self.custom_set(CH_TOOL, APPMAP_VALUE_ID, 0)
        for i, (r, c, kc) in enumerate(entries, 1):
            self.custom_set(CH_TOOL, APPMAP_VALUE_ID, i, r, c, kc & 255, kc >> 8)

    def appmap_count(self):
        """Number of replacements now active, or None when the firmware lacks the feature."""
        try:
            return self.custom_get(CH_TOOL, APPMAP_VALUE_ID, 0)[4]
        except ViaError:
            return None

    # Game mode (RAM, only the options are saved with tool_save)
    BLOCKS = ((1, "SOCD"), (2, "advanced keys"), (4, "lights per layer"), (8, "keyboard behaviour"), (16, "smooth steering"),
              (32, "screen and light timers"), (64, "key colours"))

    def damaged_blocks(self):
        """Settings the keyboard found damaged when it started (power lost while saving); they are at their defaults."""
        try:
            mask = self.custom_get(CH_TOOL, BLOCKS_VALUE_ID, 0)[4]
        except ViaError:
            return []                       # older firmware
        return [name for bit, name in self.BLOCKS if mask & bit]

    def game_get(self):
        """{on, app, user, socd, steer, pad, options} or None when the firmware has no game mode."""
        try:
            r = self.custom_get(CH_TOOL, GAME_VALUE_ID, 0)
            o = self.custom_get(CH_TOOL, GAME_VALUE_ID, 2)[4]
        except ViaError:
            return None
        return {"on": bool(r[4]), "app": bool(r[5]), "user": r[6], "socd": r[7], "steer": bool(r[8]), "pad": bool(r[9]), "options": o}

    def game_set(self, game, socd, steer):
        """What the program in front asks for. socd: 0 the keyboard's own setting, 1 on, 2 off."""
        self.custom_set(CH_TOOL, GAME_VALUE_ID, 1, int(game), socd, int(steer))

    def game_options(self, mask):
        self.custom_set(CH_TOOL, GAME_VALUE_ID, 2, mask)

    def steer_get(self):
        """The keyboard's own steering settings by STEER_FIELDS name, "buttons" = the keys of STEER_BUTTONS; None when the firmware
        has no steering."""
        try:
            r = self.custom_get(CH_TOOL, STEER_VALUE_ID, 0)
            b = self.custom_get(CH_TOOL, STEER_VALUE_ID, 2)
        except ViaError:
            return None
        return {**dict(zip(STEER_FIELDS, r[4:4 + len(STEER_FIELDS)])), "buttons": list(b[4:4 + len(STEER_BUTTONS)])}

    def steer_set(self, d, game=False):
        """game: for the game in front only (kept in RAM until steer_own), else the keyboard's own (tool_save keeps them)."""
        self.custom_set(CH_TOOL, STEER_VALUE_ID, 5 if game else 2, *d["buttons"])
        self.custom_set(CH_TOOL, STEER_VALUE_ID, 4 if game else 0, *[int(d[k]) for k in STEER_FIELDS])

    def steer_own(self):
        self.custom_set(CH_TOOL, STEER_VALUE_ID, 6)

    def steer_limit(self, percent):
        """Largest angle at the car's present speed; the keyboard forgets it after a second."""
        self.custom_set(CH_TOOL, STEER_VALUE_ID, 3, percent)

    def steer_live(self):
        """{wheel -1..1, gas 0..1, brake 0..1, buttons [names], on, present}"""
        r = self.custom_get(CH_TOOL, STEER_VALUE_ID, 1)
        bits = r[8] | r[9] << 8
        return {"wheel": int.from_bytes(r[4:6], "little", signed=True) / 32767, "gas": r[6] / 255, "brake": r[7] / 255,
                "buttons": [n for n, b in STEER_BUTTONS if bits & b], "on": bool(r[10]), "present": bool(r[11])}

    def batlog_info(self):
        """{first, next, now, percent, mv, flags} or None when the firmware has no battery log."""
        try:
            r = self.custom_get(CH_TOOL, BATLOG_VALUE_ID, 0)
        except ViaError:
            return None
        n = lambda at, size: int.from_bytes(r[at:at + size], "little")
        return {"first": n(5, 4), "next": n(9, 4), "now": n(13, 4), "percent": r[17], "mv": n(18, 2), "flags": r[20], "calibrated": r[21] == 1, "adjusting": r[21] == 2} if r[4] == 1 else None

    def batlog_read(self, first, end):
        """The raw 8-byte records first..end-1."""
        out = []
        answers = self._many([pad(bytes((CUSTOM_GET, CH_TOOL, BATLOG_VALUE_ID, 1)) + i.to_bytes(4, "little")) for i in range(first, end, 3)])
        for a in answers:
            out += [a[8 + 8 * k:16 + 8 * k] for k in range(3)]
        return out[:end - first]

    # Switch health, macros after the fact, cat mode, Mod-Tap (zd_smart.h)
    def smart_get(self):
        """The settings by SMART_FIELDS name, or None when the firmware lacks them."""
        try:
            r = self.custom_get(CH_TOOL, SMART_VALUE_ID, 0)
        except ViaError:
            return None
        return dict(zip(SMART_FIELDS, r[4:4 + len(SMART_FIELDS)]))

    def smart_set(self, d):
        """Used at once, kept with tool_save."""
        self.custom_set(CH_TOOL, SMART_VALUE_ID, 0, *[int(d[k]) for k in SMART_FIELDS])

    def health_read(self):
        """The counts of every key as {(row, column): 8 raw bytes} (cable only). The keyboard renews them once a minute."""
        cells = ROWS * COLS
        answers = self._many([pad(bytes((CUSTOM_GET, CH_TOOL, SMART_VALUE_ID, 1, i))) for i in range(0, cells, 3)])
        raw = b"".join(a[8:32] for a in answers)
        return {(i // COLS, i % COLS): raw[8 * i:8 * i + 8] for i in range(cells)}

    def health_reset(self, row=None, col=None):
        """Forget the counts of one key (a new switch), or of all."""
        self.custom_set(CH_TOOL, SMART_VALUE_ID, 2, 0xFF if row is None else row * COLS + col)

    def cat_state(self):
        """(locked by cat mode, a macro waits at a blank)"""
        r = self.custom_get(CH_TOOL, SMART_VALUE_ID, 3)
        return bool(r[4]), bool(r[5])

    def cat_lock(self, on):
        self.custom_set(CH_TOOL, SMART_VALUE_ID, 3, int(on))

    def taphold_read(self):
        """What the Mod-Tap keys learned: [{code, tap, hold, taps, holds, misses, wait, with_key}], times in ms (cable only)."""
        out = []
        for a in self._many([pad(bytes((CUSTOM_GET, CH_TOOL, SMART_VALUE_ID, 4, i))) for i in range(16)]):
            n = lambda at: a[8 + at] | a[9 + at] << 8
            if n(0):
                out.append({"code": n(0), "tap": a[10] * 2, "hold": a[12] * 2, "taps": n(6), "holds": n(8), "misses": n(10), "wait": n(12), "with_key": n(14)})
        return out

    def taphold_forget(self):
        self.custom_set(CH_TOOL, SMART_VALUE_ID, 5, 0xFF)

    def layerlight_get(self):
        """The lighting of layers 1..3 as [{"on", "effect", "hue", "sat", "brightness"}], or None when the firmware lacks the feature."""
        out = []
        try:
            for n in range(1, LAYERLIGHT_LAYERS + 1):
                r = self.custom_get(CH_TOOL, LAYERLIGHT_VALUE_ID, n)
                out.append({"on": bool(r[4]), "effect": r[5], "hue": r[6], "sat": r[7], "brightness": r[8]})
        except ViaError:
            return None
        return out

    def layerlight_set(self, layer, d):
        """One layer's lighting (RAM; tool_save keeps it). layer 1..3."""
        self.custom_set(CH_TOOL, LAYERLIGHT_VALUE_ID, layer, 1 if d["on"] else 0, d["effect"], d["hue"], d["sat"], d["brightness"])

    def themelight_get(self):
        """(frames, checksum) of the theme picture the keyboard holds for the lights, (0, 0) for none, or None when the firmware lacks the effect."""
        try:
            r = self.custom_get(CH_TOOL, THEMELIGHT_VALUE_ID, 0)
        except ViaError:
            return None
        return (r[7], int.from_bytes(r[10:14], "little")) if r[4] == 1 else None

    def themelight_load(self, data, count, step_ms, crc):
        """The LED frames of a theme (zd_themelight.h) into the keyboard, which goes on showing the old ones until themelight_show()."""
        self.custom_set(CH_TOOL, THEMELIGHT_VALUE_ID, 1, count, *step_ms.to_bytes(2, "little"), *crc.to_bytes(4, "little"))
        self._many([pad(bytes((CUSTOM_SET, CH_TOOL, THEMELIGHT_VALUE_ID, 2)) + at.to_bytes(2, "little") + data[at:at + 26])
                    for at in range(0, len(data), 26)])

    def themelight_show(self):
        """Shows the loaded frames. The keyboard checks their checksum and stores them itself."""
        self.custom_set(CH_TOOL, THEMELIGHT_VALUE_ID, 3)

    def _many(self, reports, window=8):
        """Reports that may be repeated and differ in their first 6 bytes, a few at a time: one by one each costs about 30 ms, because exchange()
        first waits for stray reports. -> the answers, in the order of the reports."""
        got = {}
        if reports:
            applog.write("hid", "%d reports at once, the first: %s" % (len(reports), hidlog.line(reports[0])))
        if not (hasattr(self.t, "write") and hasattr(self.t, "read")):      # over the radio
            return [self._x(*r) for r in reports]
        for i in range(0, len(reports), window):
            part = reports[i:i + window]
            for _ in range(4):
                for r in part:
                    if not self.t.write(r):
                        raise TransportError("Write to the keyboard failed (was it unplugged?).")
                while part:
                    a = self.t.read(0.5)
                    if a is None:
                        break                                               # an answer was lost: the rest of this group again
                    if not a:
                        raise TransportError("Read from the keyboard failed (was it unplugged?).")
                    if a[0] == UNHANDLED and any(a[1:6] == r[1:6] for r in part):
                        raise ViaError("the keyboard refused the data")
                    if any(a[:6] == r[:6] for r in part):
                        got[bytes(a[:6])] = bytes(a)
                    part = [r for r in part if a[:6] != r[:6]]              # anything else is a stray report
                if not part:
                    break
            else:
                raise TransportError("The keyboard did not answer.")
        return [got[bytes(r[:6])] for r in reports]

    # Auto-correct (zd_autocorrect.h). area: 0 word lists, 1 own words. The keyboard never gives words back.
    def autocorrect_get(self):
        """What the keyboard says about it, or None when the firmware lacks it. rests: bits, see zd_autocorrect.h."""
        try:
            r = self.custom_get(CH_TOOL, AUTOCORRECT_VALUE_ID, 0)
        except ViaError:
            return None
        n = lambda at, size: int.from_bytes(r[4 + at:4 + at + size], "little")
        return {"on": bool(r[5] & 1), "enter": bool(r[5] & 2), "rests": r[6], "store": r[7], "entries": (n(4, 2), n(10, 2)), "crc": (n(6, 4), n(12, 4)),
                "room": (r[20] * 2048, r[21] * 2048), "count": n(18, 4)} if r[4] == 1 else None

    def autocorrect_set(self, on, enter):
        """Used at once, kept with tool_save."""
        self.custom_set(CH_TOOL, AUTOCORRECT_VALUE_ID, 0, int(on) | int(enter) << 1)

    def autocorrect_pause(self, why):
        """1 = a program where it is off is in front, 2 = a password field, 0 = go on. Ends by itself after a minute."""
        self.custom_set(CH_TOOL, AUTOCORRECT_VALUE_ID, 6, why)

    def autocorrect_count_reset(self):
        self.custom_set(CH_TOOL, AUTOCORRECT_VALUE_ID, 7)

    def _autocorrect_stored(self):
        """Wait until the keyboard has written to its flash; it does that only while nobody types."""
        end = time.monotonic() + AUTOCORRECT_WAIT_S
        while True:
            s = self.autocorrect_get()
            if s is None or s["store"] == 2:
                raise ViaError("the keyboard could not store the words")
            if s["store"] == 0:
                return
            if time.monotonic() > end:
                raise ViaError("the keyboard was busy for too long. Do not type while the words are sent")
            time.sleep(0.03)

    def autocorrect_clear(self, area):
        self._autocorrect_stored()
        self.custom_set(CH_TOOL, AUTOCORRECT_VALUE_ID, 5, area)
        self._autocorrect_stored()

    def autocorrect_load(self, area, blob, progress=None):
        """Words into the keyboard (cable only). Auto-correct works without this area until all of it has arrived."""
        self._autocorrect_stored()
        self.custom_set(CH_TOOL, AUTOCORRECT_VALUE_ID, 1, area)
        sectors = (len(blob) + 2047) // 2048
        for s in range(sectors):
            data = blob[s * 2048:(s + 1) * 2048].ljust(2048, b"\xff")
            self._many([pad(bytes((CUSTOM_SET, CH_TOOL, AUTOCORRECT_VALUE_ID, 2, s, i)) + data[26 * i:26 * i + 26]) for i in range(79)])
            self.custom_set(CH_TOOL, AUTOCORRECT_VALUE_ID, 3, area, s, *zlib.crc32(data).to_bytes(4, "little"))
            self._autocorrect_stored()
            if progress:
                progress((s + 1) / sectors)
        self.custom_set(CH_TOOL, AUTOCORRECT_VALUE_ID, 4, area)

    no_lamps = False

    def lamps(self, what):
        """The keyboard's own three lamps move as the ones in the app do. Only for the eye: never raises, and firmware without it is asked once."""
        if self.no_lamps:
            return
        try:
            self.custom_set(CH_TOOL, LAMPS_VALUE_ID, 0, LAMPS[what])
        except ViaError:
            self.no_lamps = True
        except TransportError:
            pass                                    # what comes next says so

    def enter_dfu(self):
        """Ask the firmware to start its DFU bootloader. The keyboard then leaves USB, so a late or missing reply is normal."""
        try:
            self.custom_set(CH_TOOL, TOOL_VALUE_ID, TOOL_DFU, DFU_MAGIC)
        except (TransportError, ViaError):
            pass

    def tool_save(self):
        self.custom_save(CH_TOOL)


# ---- keycode names
CUSTOM = {  # zoom_dyna.h / wireless.h (QK_KB_n = 0x7E00 + n)
    0x7E00: "Lock keyboard (cat mode)", 0x7E01: "Save typed keys as macro", 0x7E02: "Auto-correct on/off",
    0x7E08: "USB mode", 0x7E09: "Bluetooth 1", 0x7E0A: "Bluetooth 2", 0x7E0B: "Bluetooth 3",
    0x7E0D: "2.4 GHz mode", 0x7E0E: "Game mode on/off", 0x7E0F: "Steering on/off",
    0x7E10: "Screen up", 0x7E11: "Screen down", 0x7E12: "Screen enter", 0x7E13: "Screen back",
    0x7E14: "Screen on/off", 0x7E15: "Battery level", 0x7E16: "Sleep now", 0x7E1A: "SOCD on/off",
    0x7E1B: "Screen dimmer", 0x7E1C: "Screen brighter", 0x7E1D: "Screen stopwatch", 0x7E1E: "Screen Pomodoro", 0x7E1F: "Screen timer reset",
}
EXTRAS = {  # QMK features switched on in keyboard.json: Caps Word, Repeat Key (values from quantum/keycodes.h)
    0x7C73: "Caps Word", 0x7C79: "Repeat key", 0x7C7A: "Alt repeat key",
}
EXTRAS.update({0x5700 + i: "Tap dance %d" % i for i in range(8)})
MACRO_BASE, MACRO_COUNT = 0x7700, 16  # QK_MACRO_0..15, filled in from the Macros page
SPECIAL = {0x7C00: "Bootloader", 0x7C01: "Reboot"}  # shown, never offered in the picker
HOLD_MODS = [("Ctrl", 0x01), ("Shift", 0x02), ("Alt", 0x04), ("Win", 0x08), ("RCtrl", 0x11), ("RShift", 0x12), ("RAlt", 0x14), ("RWin", 0x18)]
HOLDS = [n for n, _ in HOLD_MODS] + ["Layer %d" % i for i in range(1, 4)]
LAYER_BASES = [(0x5200, "TO"), (0x5220, "MO"), (0x5240, "DF"), (0x5260, "TG"), (0x52C0, "TT")]


def _names():
    d = {}
    for n, v in list(K.BASIC.items()) + list(K.RGB.items()):
        d.setdefault(v, n.replace("KC_", ""))
    d.update(EXTRAS)
    d.update({MACRO_BASE + i: "Macro %d" % i for i in range(MACRO_COUNT)})
    d[0] = "None"
    d[1] = "Trans"
    d.update(CUSTOM)
    d.update(SPECIAL)
    return d


NAMES = _names()


def two_job_code(tap, hold):
    """The code of a key that types `tap` (a key code up to 255) and is `hold` (one of HOLDS) while held."""
    if not 4 <= tap <= 0xFF:
        raise ValueError("only a normal key can be the tap")
    if hold.startswith("Layer "):
        return 0x4000 | int(hold[6:]) << 8 | tap      # QK_LAYER_TAP
    return 0x2000 | dict(HOLD_MODS)[hold] << 8 | tap  # QK_MOD_TAP


def keycode_name(code: int) -> str:
    if code in NAMES:
        return NAMES[code]
    if 0x2000 <= code < 0x5000 and code & 0xFF:
        mods = {m: n for n, m in HOLD_MODS}
        hold = "Layer %d" % (code >> 8 & 15) if code >= 0x4000 else mods.get(code >> 8 & 31)
        if hold:
            return "%s / %s" % (NAMES.get(code & 0xFF, "0x%02X" % (code & 0xFF)), hold)
    for base, n in LAYER_BASES:
        if base <= code < base + 0x20:
            return "%s(%d)" % (n, code - base)
    return "0x%04X" % code


def picker_entries():
    """[(label, code)] for the searchable list (no bootloader/reboot)."""
    out = [(keycode_name(v), v) for v in sorted(set(K.BASIC.values()) | set(K.RGB.values()))]
    out += [(n, c) for c, n in sorted(CUSTOM.items())]
    for base, n in LAYER_BASES:
        out += [("%s(%d)" % (n, i), base + i) for i in range(4)]
    return out


def categories():
    """{category: [(label, code)]} for the palette. No bootloader/reboot."""
    B = K.BASIC

    def grab(names, src=B):
        return [(keycode_name(src[n]), src[n]) for n in names if n in src]

    letters = ["KC_" + c for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ1234567890"]
    punct = "KC_MINS KC_EQL KC_LBRC KC_RBRC KC_BSLS KC_NUHS KC_SCLN KC_QUOT KC_GRV KC_COMM KC_DOT KC_SLSH KC_NUBS".split()
    fkeys = ["KC_F%d" % i for i in range(1, 25)]
    lock = "KC_CAPS KC_NUM KC_SCRL".split()
    mods = "KC_LCTL KC_LSFT KC_LALT KC_LGUI KC_RCTL KC_RSFT KC_RALT KC_RGUI".split()
    media = "KC_MUTE KC_VOLU KC_VOLD KC_MNXT KC_MPRV KC_MSTP KC_MPLY KC_BRIU KC_BRID KC_CALC KC_MYCM KC_WHOM KC_MAIL KC_WSCH KC_WBAK KC_WFWD KC_WREF KC_PWR KC_SLEP KC_WAKE".split()
    used = set(letters + punct + fkeys + lock + mods + media)
    basic_names = [n for n in B if n not in used]
    out = {
        "Basic": grab(basic_names),
        "Letters / Numbers": grab(letters),
        "F keys": grab(fkeys),
        "Punctuation": grab(punct),
        "Lock": grab(lock),
        "Modifiers": grab(mods),
        "Media": grab(media),
        "Layer": [("%s(%d)" % (n, i), base + i) for base, n in LAYER_BASES for i in range(4)],
        "RGB": grab(list(K.RGB), K.RGB),
        "OpenZoom": [(n, c) for c, n in sorted(CUSTOM.items())],
        "Extras": [(n, c) for c, n in sorted(EXTRAS.items())],
        "Macros": [("Macro %d" % i, MACRO_BASE + i) for i in range(MACRO_COUNT)],
    }
    return out

def parse_custom_keycode(text):
    """Hex text ('0x7C16', '7c16') to an int 0..0xFFFF, or None when it is not valid."""
    t = (text or "").strip().lower()
    if t.startswith("0x"):
        t = t[2:]
    if not t or len(t) > 4 or any(ch not in "0123456789abcdef" for ch in t):
        return None
    return int(t, 16)


def is_risky_keycode(code):
    """QMK system codes (0x7C00-0x7C5F: bootloader, reboot, clear EEPROM, debug, ...) that the picker never offers."""
    return 0x7C00 <= code <= 0x7C5F
