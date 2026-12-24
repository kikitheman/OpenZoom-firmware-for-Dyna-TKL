"""Screen themes (format OZT1, docs/screen-themes.md): build, preview and upload.

A theme describes the keyboard screen's status page: a list of widgets (connection, battery, clock, date, layer, Caps
Lock, free text, rectangles) with place, colours and font, plus up to four bitmap fonts made from any font installed on
this PC. The screen firmware (v5) draws it; `render` here draws the same picture for the preview, and the tests compare
it pixel for pixel with the firmware's own drawing code.
"""
import functools
import json
import math
import os
import struct

from . import sysfont

WIDTH, HEIGHT = 320, 172
MAGIC = b"OZT1"
HEADER = 64
FONT_MAX = 96                # letters: pixels high and wide at most (firmware: theme.h TH_FONT_MAX; 64 before image design3)
MAX_WIDGETS = 48
MAX_PAGES = 8
VALUES = 40                       # value slots the PC can feed (command 0x70)
STRINGS = 6                       # string slots (command 0x71)
MAX_FONTS = 4
AREA = 0x940000                   # bytes the screen keeps for the theme (0x6B0000..0xFF0000; older screen firmware: 2 MB, oza.theme_area)
MAX_IMAGE = AREA - 8
TEXT_MAX = 31

(T_TEXT, T_CONN, T_BATTERY, T_BATTERY_ICON, T_TIME, T_DATE, T_WEEKDAY, T_LAYER, T_OS, T_CAPS, T_RECT,
 T_VALUE, T_BAR, T_STRING, T_PAGE, T_WEEK, T_BACKDROP, T_TIMER, T_LOCK, T_PET, T_SPECTRUM, T_ICON, T_MOTION, T_PARA, T_SPRITE, T_CYCLE) = range(1, 27)
BANDS_MAX = 24                    # spectrum bands the screen can show (command 0x75)
T_NAMES = {T_TEXT: "text", T_CONN: "connection", T_BATTERY: "battery %", T_BATTERY_ICON: "battery icon", T_TIME: "clock",
           T_DATE: "date", T_WEEKDAY: "weekday", T_LAYER: "layer", T_OS: "system", T_CAPS: "caps lock", T_RECT: "rectangle",
           T_VALUE: "value", T_BAR: "bar", T_STRING: "string", T_PAGE: "page", T_WEEK: "week number",
           T_BACKDROP: "background", T_TIMER: "timer", T_LOCK: "lock key", T_PET: "pet", T_SPECTRUM: "spectrum", T_ICON: "weather icon",
           T_MOTION: "moving dots", T_PARA: "rows of text", T_SPRITE: "moving pictures", T_CYCLE: "colour cycling"}
(M_FALL, M_RISE, M_TWINKLE, M_DRIFT, M_RAIN) = range(5)     # what the dots of a T_MOTION widget do (its flags)
# A T_SPRITE moves a small picture (up to 128 x 128, 254 colours with soft edges, up to 64 frames) inside a box x y w h. Its flags: the path
# (S_*), S_TRAIL and always S_FINE; fg and bg = the picture's width and height; dec = how many (1 to 8); warn = frames | trail row << 8 (the row of the
# picture, counted from its top, where a 2 pixel high trail starts); crit = trail length in pixels (the light that is left behind a
# S_RIGHT or S_LEFT picture, in entry 255 of its palette, fading); aperiod = speed (1 to 100; 1/16 pixel a step per unit); slot = the
# steps of 50 ms a frame stays (0: 2); without a trail the high byte of warn is the frame to start with. The picture
# is a 1024 byte palette (256 times colour as RGB565, little endian, strength 0 see-through to 16 solid, 0; entry 0 is see-through) and a
# byte a pixel, frames stacked. S_FINE tells this form from the 16 colour one of before, which neither the screen nor the app takes any more.
(S_RIGHT, S_LEFT, S_FALL, S_RISE, S_STREAK, S_BOB, S_FLOAT, S_INFALL, S_BLINK, S_PATROL, S_SPIN) = range(11)
# S_SPIN stays at the box's corner and plays its frames (a planet that turns).
# S_BLINK stays at the box's corner and shows its frames at set times: frame 0 (3 steps) is the closed lid, then each further frame 4 steps (hearts
# rising), then nothing is shown until the next blink; a blink comes every 4000 / aperiod steps (at least 24). All copies blink together.
# S_INFALL spirals in from the box's edge to its centre and is gone there (a ship falling into a black hole): its frames are the picture at
# each stage of the fall (the first is the farthest, the last the smallest), the picture is centred on the path, aperiod sets how long a fall takes.
_SIN = [0, 3, 6, 9, 12, 16, 19, 22, 25, 28, 31, 34, 37, 40, 43, 46, 49, 51, 54, 57, 60, 63, 65, 68, 71, 73, 76, 78, 81, 83, 85, 88, 90, 92, 94, 96, 98, 100, 102, 104, 106, 107, 109, 111, 112, 113, 115, 116, 117, 118, 120, 121, 122, 122, 123, 124, 125, 125, 126, 126, 126, 127, 127, 127, 127]


def _tdiv(a: int, b: int) -> int:
    """a / b rounded toward zero, as C does it."""
    return -(-a // b) if a < 0 else a // b


# A T_CYCLE makes a picture background (B_PICTURE) come alive by rotating colours: box x y w h = where it is redrawn each step, fg = the first
# palette index that cycles, bg = the length n of one ramp, alt = the number of ramps; index first + g * n + p shows as first + g * n + (p + shift) mod n
# with shift = (step * aperiod >> 5) mod n (step = 50 ms). The firmware draws pictures only from the palette and indices, so a picture rendered on the
# PC in any quality (ray traced, 3D) can swirl with no RAM and no maths on the screen. At most one a page, every ramp periodic.
_CYCLE = None            # (first, n, groups, shift) while a page with colour cycling is rendered


def _cycle_ok(first, n, g, x, y, w, h):
    return 1 <= n <= 255 and g >= 1 and first + n * g <= 256 and w and h and x + w <= WIDTH and y + h <= HEIGHT


def sin256(a: int) -> int:
    """127 * sin of a / 256 turns (a table, so the firmware does the same)."""
    q, i = (a >> 6) & 3, a & 63
    v = _SIN[i] if q in (0, 2) else _SIN[64 - i]
    return v if q < 2 else -v


S_FINE, FINE_PAL, FINE_SOLID = 32, 1024, 16
S_KINDS, S_TRAIL, SPRITES_MAX, SPRITE_SIZE, SPRITE_FRAMES, TRAIL_MAX = 11, 16, 8, 128, 64, 96
DOTS_MAX = 32
# Backgrounds (the flags of a T_BACKDROP widget; fg and bg are its two colours, w its period in pixels)
(B_SOLID, B_VGRADIENT, B_HGRADIENT, B_SCANLINES, B_CHECKER, B_GRID, B_DOTS, B_DIAGONAL, B_PICTURE, B_PHOTO) = range(10)
B_NAMES = ("Plain", "Gradient down", "Gradient across", "Scan lines", "Checkerboard", "Grid", "Dots", "Diagonal stripes")
# Animations of a widget (its anim field; aperiod = tenths of a second for the whole cycle, 0 = 1 s)
(A_NONE, A_BLINK, A_PULSE, A_RAINBOW, A_TYPE) = range(5)
A_NAMES = ("None", "Blink", "Pulse (towards the second colour)", "Rainbow", "Typewriter")
F_BACKERASE = 0x200               # widget flag: keeps its own box, but what it leaves behind is the page background
F_OUTLINE = 0x400                 # widget flag: a dark edge round the letters of a theme font (screen firmware with theme.h TF_OUTLINE)
EDGE_COLOUR, EDGE = 0x0042, 2     # its colour and width; padded() leaves that much room round each letter
F_TRANS = 0x100                   # widget flag: no background box, the page's background shows through
LEFT, CENTRE, RIGHT = 0, 1, 2
TIME_SECONDS, TIME_12H, TIME_AMPM = 1, 2, 4


class ThemeError(Exception):
    pass


def rgb565(r, g, b):
    return (r >> 3) << 11 | (g >> 2) << 5 | b >> 3


def hex565(s: str) -> int:
    """'#RRGGBB' -> RGB565."""
    s = s.lstrip("#")
    if len(s) != 6:
        raise ThemeError("Colours look like #RRGGBB.")
    return rgb565(int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def to_hex(c565: int) -> str:
    r, g, b = (c565 >> 11) << 3, ((c565 >> 5) & 63) << 2, (c565 & 31) << 3
    return "#%02x%02x%02x" % (r | r >> 5, g | g >> 6, b | b >> 5)


# Value slots the PC feeds with command 0x70 (screenfeed.py) and the pages read. Units are what the screen shows.
SLOTS = {"cpu_temp": 0, "gpu_temp": 1, "cpu_load": 2, "gpu_load": 3, "ram_pct": 4, "vram_pct": 5, "cpu_mhz": 6,
         "gpu_mhz": 7, "cpu_fan": 8, "gpu_fan": 9, "case_fan": 10, "pump": 11, "coolant": 12, "power": 13,
         "net_down": 14, "net_up": 15, "ping": 16, "disk_pct": 17, "disk_read": 18, "disk_write": 19,
         "ram_used": 20, "ram_total": 21, "vram_used": 22, "vram_total": 23,
         "wx_temp": 24, "wx_hi": 25, "wx_lo": 26, "wx_hum": 27, "wx_wind": 28, "wx_code": 29, "wx_feels": 36,
         "notif_count": 30, "media_left": 31, "media_progress": 32, "media_pos": 33, "media_len": 34, "wpm": 35, "keys": 37}
# String slots: 0 now playing ("Artist - Title"), 1 weather (the city), 2 latest notification, 3 notification summary
STR_MEDIA, STR_WEATHER, STR_NOTIF, STR_NOTIF_SUM = 0, 1, 2, 3
STR_ARTIST, STR_TITLE = 4, 5             # the player's two texts on their own (screen firmware `cover1` and later)
# Slot lifetimes on the screen: 0-23 and 31-34 go back to "--" 10 s after the PC stops sending; the rest stay.
# C and % as they are; MHz and RPM as they are; speeds in 0.1 MB/s; sizes in 0.1 GB; ping in ms.

BLACK, WHITE, GREY, GREEN, YELLOW, CYAN, RED = 0x0000, 0xFFFF, 0x8410, 0x07E0, 0xFFE0, 0x07FF, 0xF800

DEGREE = "\x7f"                          # the degree sign in the built-in font and in the fonts made here

# The screen's built-in 5 x 7 font (drawn for this project): 7 rows of 5 bits, bit 4 = leftmost column.
_GLYPHS = {
    ' ': (0, 0, 0, 0, 0, 0, 0),
    '0': (14, 17, 19, 21, 25, 17, 14),
    '1': (4, 12, 4, 4, 4, 4, 14),
    '2': (14, 17, 1, 2, 4, 8, 31),
    '3': (31, 2, 4, 2, 1, 17, 14),
    '4': (2, 6, 10, 18, 31, 2, 2),
    '5': (31, 16, 30, 1, 1, 17, 14),
    '6': (6, 8, 16, 30, 17, 17, 14),
    '7': (31, 1, 2, 4, 8, 8, 8),
    '8': (14, 17, 17, 14, 17, 17, 14),
    '9': (14, 17, 17, 15, 1, 2, 12),
    ':': (0, 4, 4, 0, 4, 4, 0),
    '.': (0, 0, 0, 0, 0, 12, 12),
    '%': (24, 25, 2, 4, 8, 19, 3),
    '+': (0, 4, 4, 31, 4, 4, 0),
    '-': (0, 0, 0, 31, 0, 0, 0),
    '/': (0, 1, 2, 4, 8, 16, 0),
    'A': (14, 17, 17, 31, 17, 17, 17),
    'B': (30, 17, 17, 30, 17, 17, 30),
    'C': (14, 17, 16, 16, 16, 17, 14),
    'D': (28, 18, 17, 17, 17, 18, 28),
    'E': (31, 16, 16, 30, 16, 16, 31),
    'F': (31, 16, 16, 30, 16, 16, 16),
    'G': (14, 17, 16, 23, 17, 17, 15),
    'H': (17, 17, 17, 31, 17, 17, 17),
    'I': (14, 4, 4, 4, 4, 4, 14),
    'J': (7, 2, 2, 2, 2, 18, 12),
    'K': (17, 18, 20, 24, 20, 18, 17),
    'L': (16, 16, 16, 16, 16, 16, 31),
    'M': (17, 27, 21, 21, 17, 17, 17),
    'N': (17, 17, 25, 21, 19, 17, 17),
    'O': (14, 17, 17, 17, 17, 17, 14),
    'P': (30, 17, 17, 30, 16, 16, 16),
    'Q': (14, 17, 17, 17, 21, 18, 13),
    'R': (30, 17, 17, 30, 20, 18, 17),
    'S': (15, 16, 16, 14, 1, 1, 30),
    'T': (31, 4, 4, 4, 4, 4, 4),
    'U': (17, 17, 17, 17, 17, 17, 14),
    'V': (17, 17, 17, 17, 17, 10, 4),
    'W': (17, 17, 17, 21, 21, 21, 10),
    'X': (17, 17, 10, 4, 10, 17, 17),
    'Y': (17, 17, 10, 4, 4, 4, 4),
    'Z': (31, 1, 2, 4, 8, 16, 31),
    '!': (0x04, 0x04, 0x04, 0x04, 0x04, 0x00, 0x04),
    '"': (0x0A, 0x0A, 0x0A, 0x00, 0x00, 0x00, 0x00),
    '#': (0x0A, 0x0A, 0x1F, 0x0A, 0x1F, 0x0A, 0x0A),
    '$': (0x04, 0x0F, 0x14, 0x0E, 0x05, 0x1E, 0x04),
    '&': (0x0C, 0x12, 0x14, 0x08, 0x15, 0x12, 0x0D),
    "'": (0x04, 0x04, 0x04, 0x00, 0x00, 0x00, 0x00),
    '(': (0x02, 0x04, 0x08, 0x08, 0x08, 0x04, 0x02),
    ')': (0x08, 0x04, 0x02, 0x02, 0x02, 0x04, 0x08),
    '*': (0x00, 0x04, 0x15, 0x0E, 0x15, 0x04, 0x00),
    ',': (0x00, 0x00, 0x00, 0x00, 0x06, 0x04, 0x08),
    ';': (0x00, 0x04, 0x04, 0x00, 0x04, 0x04, 0x08),
    '<': (0x02, 0x04, 0x08, 0x10, 0x08, 0x04, 0x02),
    '=': (0x00, 0x00, 0x1F, 0x00, 0x1F, 0x00, 0x00),
    '>': (0x08, 0x04, 0x02, 0x01, 0x02, 0x04, 0x08),
    '?': (0x0E, 0x11, 0x01, 0x02, 0x04, 0x00, 0x04),
    '@': (0x0E, 0x11, 0x01, 0x0D, 0x15, 0x15, 0x0E),
    '[': (0x0E, 0x08, 0x08, 0x08, 0x08, 0x08, 0x0E),
    '\\': (0x00, 0x10, 0x08, 0x04, 0x02, 0x01, 0x00),
    ']': (0x0E, 0x02, 0x02, 0x02, 0x02, 0x02, 0x0E),
    '^': (0x04, 0x0A, 0x11, 0x00, 0x00, 0x00, 0x00),
    '_': (0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x1F),
    '`': (0x08, 0x04, 0x02, 0x00, 0x00, 0x00, 0x00),
    '{': (0x02, 0x04, 0x04, 0x08, 0x04, 0x04, 0x02),
    '|': (0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04),
    '}': (0x08, 0x04, 0x04, 0x02, 0x04, 0x04, 0x08),
    '~': (0x00, 0x00, 0x08, 0x15, 0x02, 0x00, 0x00),
    DEGREE: (0x0E, 0x0A, 0x0E, 0x00, 0x00, 0x00, 0x00),
}


class Widget:
    def __init__(self, type, x=0, y=0, font=0, scale=1, align=LEFT, w=0, h=0, fg=WHITE, bg=BLACK, alt=0, alt2=0,
                 flags=0, text="", slot=0, dec=0, warn=0, crit=0, anim=0, aperiod=0, pic=None):
        self.type, self.x, self.y, self.font, self.scale, self.align = type, x, y, font, scale, align
        self.w, self.h, self.fg, self.bg, self.alt, self.alt2, self.flags, self.text = w, h, fg, bg, alt, alt2, flags, text
        # version 2: value/bar/string slot; dec = decimals (value) or visible characters (string); warn and crit are
        # thresholds (0 = none) that switch the colour to alt and alt2; for a clock, warn is its time zone offset in minutes
        self.slot, self.dec, self.warn, self.crit = slot, dec, warn, crit
        self.anim, self.aperiod = anim, aperiod         # animation kind and cycle length
        self.pic = pic                                  # a B_PICTURE or B_PHOTO backdrop's picture (picture()); x and y hold its offset in the image

    def pack(self, text_off: int) -> bytes:
        return struct.pack("<BBBBHHHHHHHHHH", self.type, self.font, self.scale, self.align, self.x, self.y, self.w,
                           self.h, self.fg, self.bg, self.alt, self.alt2, self.flags, text_off) + \
            struct.pack("<BBhhBB", self.slot, self.dec, self.warn, self.crit, self.anim, self.aperiod)


def sprite_bytes(w: int, h: int, frames: int) -> int:
    return FINE_PAL + frames * h * w


def _fewer_colours(count, most):
    """{(r, g, b, strength): pixels} -> {each: one of at most `most`}: a median cut over the colour and the strength together."""
    def box(items):
        lo, hi = [min(c[i] for c in items) for i in range(4)], [max(c[i] for c in items) for i in range(4)]
        axis = max(range(4), key=lambda i: (hi[i] - lo[i]) * weight[i])
        return (hi[axis] - lo[axis]) * weight[axis] * math.sqrt(sum(count[c] for c in items)), axis, items
    weight = (3, 5, 2, 8)                                   # what the eye sees first: an uneven edge, then green
    boxes = [box(sorted(count))]
    while len(boxes) < most:
        k = max(range(len(boxes)), key=lambda i: boxes[i][0])
        size, axis, items = boxes[k]
        if not size:
            break
        items = sorted(items, key=lambda c: (c[axis], c))
        half, seen, cut = sum(count[c] for c in items) / 2, 0, 1
        for i, c in enumerate(items[:-1]):
            seen += count[c]
            cut = i + 1
            if seen >= half:
                break
        boxes[k:k + 1] = [box(items[:cut]), box(items[cut:])]
    out = {}
    for _, _, items in boxes:
        n = sum(count[c] for c in items)
        mean = tuple(int(sum(c[i] * count[c] for c in items) / n + 0.5) for i in range(4))
        out.update(dict.fromkeys(items, mean))
    return out


@functools.lru_cache(32)
def _fine_data(raw: bytes, trail: int, width: int) -> bytes:
    """RGBA pixels -> the palette and the pixels of a moving picture."""
    count, px = {}, []
    for i in range(0, len(raw), 4):
        r, g, b, a = raw[i:i + 4]
        lv = (a * FINE_SOLID + 127) // 255
        c = (r, g, b, lv) if lv else None
        px.append(c)
        if c:
            count[c] = count.get(c, 0) + 1
    table = _fewer_colours(count, 254) if count else {}
    entries = {}
    for c in table.values():
        entries.setdefault((rgb565(*c[:3]), c[3]), len(entries) + 1)
    pal = bytearray(FINE_PAL)
    for (col, lv), n in entries.items():
        struct.pack_into("<HB", pal, 4 * n, col, lv)
    struct.pack_into("<HB", pal, 4 * 255, trail, FINE_SOLID)
    index = {c: entries[rgb565(*m[:3]), m[3]] for c, m in table.items()}
    index[None] = 0
    out = bytearray(index[c] for c in px)
    solid = {n: col for (col, lv), n in entries.items() if lv == FINE_SOLID}
    many = sum(v for c, v in count.items() if c[3] == FINE_SOLID)
    if len(count) > 254 and len(solid) > 1:             # shaded: more colours than the palette holds
        _even_shades(raw, width, px, out, solid, sum(v * sum(abs(a - b) for a, b in zip(c[:3], table[c])) for c, v in count.items() if c[3] == FINE_SOLID) / (3 * many))
    return bytes(pal) + bytes(out)


def _even_shades(raw, width, px, out, solid, error):
    """Mixes neighbouring colours in a fine fixed pattern over the solid pixels, so soft shading shows no steps: every pixel takes the colour nearest
    to its own plus the pattern, whose strength follows the palette's mean error. Edges keep their own entries."""
    from PIL import Image, ImageChops
    size = (width, len(px) // width)
    amp = min(8, max(1, round(error * 1.2)))
    bayer = (0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5)
    cell = [round((b - 7.5) / 7.5 * amp) for b in bayer]
    im = Image.frombytes("RGBA", size, raw).convert("RGB")
    row = [bytes(max(0, s * v) for x in range(width) for v in [cell[y * 4 + x % 4]] for _ in range(3)) for s in (1, -1) for y in range(4)]
    for k, change in enumerate((ImageChops.add, ImageChops.subtract)):
        tile = b"".join(row[4 * k:4 * k + 4])
        im = change(im, Image.frombytes("RGB", size, (tile * (size[1] // 4 + 1))[:3 * width * size[1]]))
    nums = sorted(solid)
    wide = [((c >> 11) * 255 // 31, (c >> 5 & 63) * 255 // 63, (c & 31) * 255 // 31) for c in (solid[n] for n in nums)]
    pal = Image.new("P", (1, 1))
    pal.putpalette([v for c in wide + wide[:1] * (256 - len(wide)) for v in c])
    for i, v in enumerate(im.quantize(palette=pal, dither=Image.Dither.NONE).tobytes()):
        if px[i] and px[i][3] == FINE_SOLID:
            out[i] = nums[v] if v < len(nums) else nums[0]


def sprite_data(frames, trail: int = 0) -> "tuple[bytes, int, int, int]":
    """PIL RGBA images of one size (the frames of a moving picture) -> (data, width, height, frame count): at most 254 colours chosen from
    the frames; their alpha becomes soft edges (and glow, glass, smoke). trail = the trail's colour (RGB565)."""
    w, h = frames[0].size
    if not (1 <= w <= SPRITE_SIZE and 1 <= h <= SPRITE_SIZE and 1 <= len(frames) <= SPRITE_FRAMES) or any(f.size != (w, h) for f in frames):
        raise ThemeError("A moving picture is 1 to %d pixels wide and high with 1 to %d frames of one size." % (SPRITE_SIZE, SPRITE_FRAMES))
    return _fine_data(b"".join(f.convert("RGBA").tobytes() for f in frames), trail, w), w, h, len(frames)


PICTURE_BYTES = 512 + WIDTH * HEIGHT      # a B_PICTURE backdrop, whose colours can cycle: 256 colours (RGB565, high byte first), then a byte a pixel
PHOTO_BYTES = 2 * WIDTH * HEIGHT          # a B_PHOTO backdrop: every pixel its own RGB565 colour, high byte first
BACK_BYTES = {B_PICTURE: PICTURE_BYTES, B_PHOTO: PHOTO_BYTES}


def picture(im) -> bytes:
    """A PIL image (scaled to the screen) as a B_PHOTO backdrop: every colour the screen has, with a fine pattern so that gradients stay smooth."""
    from PIL import Image, ImageChops
    im = im.convert("RGB")
    if im.size != (WIDTH, HEIGHT):
        im = im.resize((WIDTH, HEIGHT), Image.LANCZOS)
    parts = []
    for band, bits in zip(im.split(), (5, 6, 5)):
        top = (1 << bits) - 1
        whole = band.point([v * top // 255 for v in range(256)])
        rest = band.point([(v * top % 255) * 64 // 255 for v in range(256)])
        up = ImageChops.subtract(rest, _pattern()).point(lambda v: 1 if v else 0)     # one level up where the rest beats the pattern
        parts.append(ImageChops.add(whole, up))
    r, g, b = parts
    high = ImageChops.add(r.point([v << 3 & 255 for v in range(256)]), g.point([v >> 3 for v in range(256)]))
    low = ImageChops.add(g.point([v << 5 & 224 for v in range(256)]), b)
    return Image.merge("LA", (high, low)).tobytes()


@functools.lru_cache(1)
def _pattern():
    """The 8 x 8 ordered pattern 0 to 63 over the whole screen."""
    from PIL import Image
    def at(x, y):
        v = 0
        for bit in range(3):
            v = v << 2 | (x >> bit & 1 ^ y >> bit & 1) << 1 | (y >> bit & 1)
        return v
    return Image.frombytes("L", (WIDTH, HEIGHT), bytes(at(x & 7, y & 7) for y in range(HEIGHT) for x in range(WIDTH)))



class Font:
    """A bitmap font: glyphs for first..first+len-1, each a width and rows of bpp-bit levels."""

    def __init__(self, height, bpp, first, glyphs, spacing=1, name=""):
        self.height, self.bpp, self.first, self.glyphs, self.spacing, self.name = height, bpp, first, glyphs, spacing, name

    def size(self) -> int:
        return 8 + 8 * len(self.glyphs) + sum(len(b) for _, b in self.glyphs)


def font_from_file(path: str, px: int, bpp: int = 4, first: int = 32, last: int = 127, spacing: int = 1, soft: int = 0) -> Font:
    """Render a TrueType/OpenType font into a bitmap font (anti-aliased with 2^bpp levels); px is the line height.
    soft 1-3 rounds the corners and softens the edges (any font looks friendlier); 0 keeps the font's own outline."""
    from PIL import Image, ImageDraw, ImageFont
    if bpp not in (1, 2, 4):
        raise ThemeError("Fonts have 1, 2 or 4 bits per pixel.")
    if not 4 <= px <= FONT_MAX:
        raise ThemeError("The text height is 4 to %d pixels." % FONT_MAX)
    try:
        size = px
        while True:                  # the largest size whose line (ascent + descent) fits px pixels
            f = ImageFont.truetype(path, size)
            asc, desc = f.getmetrics()
            if asc + desc <= px or size <= 3:
                break
            size -= 1
    except OSError as e:
        raise ThemeError(f"Cannot open the font: {e}")
    height = asc + desc
    SS = 4
    fbig = ImageFont.truetype(path, size * SS)
    top = (1 << bpp) - 1
    glyphs = []
    for code in range(first, last + 1):
        ch = "\u00b0" if chr(code) == DEGREE else chr(code)
        w = max(1, math.ceil(max(fbig.getlength(ch), fbig.getbbox(ch, anchor="la")[2]) / SS - 0.15))
        if w > FONT_MAX:
            raise ThemeError("A glyph is wider than 96 px: use a smaller size.")
        # drawn 4 times larger and shrunk by averaging: smoother than the hinted outline at this size
        big = Image.new("L", (w * SS, height * SS), 0)
        ImageDraw.Draw(big).text((0, 0), ch, font=fbig, fill=255, anchor="la")
        if soft:
            from PIL import ImageFilter
            big = big.filter(ImageFilter.GaussianBlur(soft * 1.6))     # round the corners ...
            big = big.point(lambda v: max(0, min(255, int((v - 128) * 3 + 128))))   # ... then make the edge firm again
        im = big.resize((w, height), Image.BOX)
        pix = im.tobytes()
        rowbytes = (w * bpp + 7) // 8
        out = bytearray()
        for y in range(height):
            acc, nbits, row = 0, 0, bytearray()
            for x in range(w):
                acc = acc << bpp | (pix[y * w + x] * top + 127) // 255
                nbits += bpp
                if nbits == 8:
                    row.append(acc)
                    acc, nbits = 0, 0
            if nbits:
                row.append(acc << (8 - nbits))
            out += row[:rowbytes]
        glyphs.append((w, bytes(out)))
    return Font(height, bpp, first, glyphs, spacing, os.path.basename(path))


class Theme:
    def __init__(self, bg=BLACK, start_page=0, widgets=None, fonts=None):
        self.bg, self.start_page = bg, start_page
        self.widgets = widgets or []
        self.fonts = fonts or []
        self.system = None                      # the letters without a font: None = the firmware's, sysfont.PIXEL, or a SystemFont

    def build(self) -> bytes:
        if len(self.widgets) > MAX_WIDGETS:
            raise ThemeError(f"At most {MAX_WIDGETS} items.")
        if len(self.fonts) > MAX_FONTS:
            raise ThemeError(f"At most {MAX_FONTS} fonts.")
        for w in self.widgets:
            if len(self.fonts) < w.font != sysfont.BODY and not (w.font == 6 and w.type in (T_ICON, T_PET)) or not 1 <= w.scale <= 8 or w.align > 2 or len(w.text.encode("latin-1", "replace")) > (255 if w.type == T_PARA else TEXT_MAX):
                raise ThemeError("An item has a font, scale, alignment or text the screen cannot use.")
        if sum(1 for w in self.widgets if w.type == T_PAGE) >= MAX_PAGES:
            raise ThemeError(f"At most {MAX_PAGES} pages.")
        late = False
        for w in self.widgets:
            late = False if w.type == T_PAGE else late or w.type == T_SPRITE
            if w.type == T_MOTION and late:
                raise ThemeError("On a page, moving dots come before moving pictures.")
            if w.type in (T_VALUE, T_BAR) and not 0 <= w.slot < VALUES or w.type == T_STRING and not 0 <= w.slot < STRINGS:
                raise ThemeError("An item reads a value slot the screen does not have.")
            if w.type == T_MOTION and not (1 <= w.dec <= DOTS_MAX and w.flags <= M_RAIN and w.w and w.h and w.x + w.w <= WIDTH and w.y + w.h <= HEIGHT):
                raise ThemeError("Moving dots need a box on the screen and 1 to %d dots." % DOTS_MAX)
            if w.type == T_SPECTRUM and not 1 <= w.dec <= BANDS_MAX:
                raise ThemeError("A spectrum has 1 to %d bars." % BANDS_MAX)
            if w.type == T_CYCLE and not _cycle_ok(w.fg, w.bg, w.alt, w.x, w.y, w.w, w.h):
                raise ThemeError("Colour cycling needs a box on the screen and ramps inside the 256 colours.")
            if w.type == T_SPRITE and not _sprite_ok(w.flags, w.dec, w.warn, w.crit, w.fg, w.bg, w.x, w.y, w.w, w.h, w.pic and len(w.pic)):
                raise ThemeError("A moving picture needs a box on the screen, 1 to %d copies and a picture of at most %d x %d pixels." % (SPRITES_MAX, SPRITE_SIZE, SPRITE_SIZE))
        out = bytearray(HEADER)
        woff = len(out)
        out += bytes(32 * len(self.widgets))
        text_offs = []
        for w in self.widgets:
            if w.text:
                text_offs.append(len(out))
                out += w.text.encode("latin-1", "replace") + b"\0"
            else:
                text_offs.append(0)
        pics = {}                                       # a picture used on several pages is stored once
        for w in self.widgets:
            if w.type == T_BACKDROP and w.flags in BACK_BYTES:
                if not w.pic or len(w.pic) != BACK_BYTES[w.flags]:
                    raise ThemeError("A picture background has no picture.")
                if w.pic not in pics:
                    pics[w.pic] = len(out)
                    out += w.pic
                w.x, w.y = pics[w.pic] & 0xFFFF, pics[w.pic] >> 16
        sprites = {}
        for w in self.widgets:
            if w.type == T_SPRITE:
                out += bytes(-len(out) % 4)
                if w.pic not in sprites:
                    sprites[w.pic] = len(out)
                    out += w.pic
                w.alt, w.alt2 = sprites[w.pic] & 0xFFFF, sprites[w.pic] >> 16
        for i, w in enumerate(self.widgets):
            out[woff + 32 * i:woff + 32 * i + 32] = w.pack(text_offs[i])
        font_offs = []
        for f in self.fonts:
            while len(out) % 4:
                out.append(0)
            base = len(out)
            font_offs.append(base)
            out += struct.pack("<BBBBBBBB", f.height, f.bpp, f.first, len(f.glyphs), f.spacing, 0, 0, 0)
            ent = len(out)
            out += bytes(8 * len(f.glyphs))
            for i, (gw, bits) in enumerate(f.glyphs):
                struct.pack_into("<BBBBI", out, ent + 8 * i, gw, 0, 0, 0, len(out))
                out += bits
        sys_at = 0
        if self.system is None or self.system == sysfont.PIXEL:
            sys_at = self.system or 0
        else:
            out += bytes(-len(out) % 4)
            sys_at = len(out)
            out += self.system.data
        if len(out) > MAX_IMAGE:
            raise ThemeError(f"The theme is {len(out) // 1024} KB; the screen keeps {MAX_IMAGE // 1024} KB. "
                             "Use smaller fonts, or fewer or smaller moving pictures.")
        struct.pack_into("<4sIBBBBHHI", out, 0, MAGIC, len(out), 2, len(self.widgets), self.start_page, 0, self.bg, 0, woff)
        for i, off in enumerate(font_offs):
            struct.pack_into("<I", out, 20 + 4 * i, off)
        struct.pack_into("<I", out, 36, sys_at)
        return bytes(out)


# ---------------------------------------------------------------- reading an image back (the firmware's checks)

def system_of(img: bytes) -> "sysfont.SystemFont":
    """The letters the screen uses for everything without a font of its own while this theme is on it."""
    at = struct.unpack_from("<I", img, 36)[0]
    return sysfont.default() if at == 0 else sysfont.PIXELS if at == sysfont.PIXEL else sysfont.unpack(img[at:])


def _sprite_ok(flags, dec, warn, crit, sw, sh, x, y, w, h, size) -> bool:
    """The checks on a moving picture's fields (th_valid in the firmware); size = the bytes of its picture data or None."""
    frames, kind = warn & 255, flags & 15
    return (1 <= dec <= SPRITES_MAX and kind < S_KINDS and flags & ~(15 | S_TRAIL) == S_FINE and 1 <= sw <= SPRITE_SIZE and 1 <= sh <= SPRITE_SIZE
            and 1 <= frames <= SPRITE_FRAMES and (not crit or (warn >> 8) + 2 <= sh) and 0 <= crit <= TRAIL_MAX and (not crit or kind in (S_RIGHT, S_LEFT))
            and w and h and x + w <= WIDTH and y + h <= HEIGHT and (size is None or size == sprite_bytes(sw, sh, frames)))


def parse(img: bytes):
    """-> (bg, start_page, widgets, fonts) for a valid OZT1 image; ThemeError otherwise (the checks th_valid makes)."""
    def bad():
        raise ThemeError("not a valid theme")
    if len(img) < HEADER or img[:4] != MAGIC:
        bad()
    size, version, count, start, _, bg, _, woff = struct.unpack_from("<IBBBBHHI", img, 4)
    wsize = {1: 24, 2: 32}.get(version)
    if size != len(img) or not wsize or count > MAX_WIDGETS or woff < HEADER or woff > size or (size - woff) // wsize < count:
        bad()
    def font_at(data, off):
        """The font at data[off:] (th_font_ok)."""
        if off > len(data) or len(data) - off < 8:
            bad()
        height, bpp, first, n, spacing = struct.unpack_from("<BBBBB", data, off)
        if not 1 <= height <= FONT_MAX or bpp not in (1, 2, 4) or n == 0 or first + n > 256 or spacing > 16 or len(data) - off - 8 < 8 * n:
            bad()
        glyphs = []
        for g in range(n):
            gw, goff = data[off + 8 + 8 * g], struct.unpack_from("<I", data, off + 12 + 8 * g)[0]
            row = (gw * bpp + 7) // 8
            if gw > FONT_MAX or goff > len(data) or len(data) - goff < row * height:
                bad()
            glyphs.append((gw, data[goff:goff + row * height]))
        return Font(height, bpp, first, glyphs, spacing)

    offsets = struct.unpack_from("<%dI" % MAX_FONTS, img, 20)
    fonts = [font_at(img, off) if off else None for off in offsets]
    at = struct.unpack_from("<I", img, 36)[0]                  # the system letters of the theme's own (th_sys_ok)
    if at >= 2:
        if at < HEADER or at > size or size - at < 36:
            bad()
        sys_set = img[at:]
        for off in struct.unpack_from("<9I", sys_set):
            if off:
                font = font_at(sys_set, off)
                if font.first > 32 or font.first + len(font.glyphs) < 33:      # every one has a space, the stand-in for what it lacks
                    bad()
    widgets = []
    markers = 0
    late = False
    for i in range(count):
        t, font, scale, align, x, y, w, h, fg, wbg, alt, alt2, flags, toff = struct.unpack_from("<BBBBHHHHHHHHHH", img, woff + wsize * i)
        slot = dec = warn = crit = anim = aperiod = 0
        if wsize == 32:
            slot, dec, warn, crit, anim, aperiod = struct.unpack_from("<BBhhBB", img, woff + wsize * i + 24)
        markers += t == T_PAGE
        late = False if t == T_PAGE else late or t == T_SPRITE
        if (t == 0 or t > T_RING or anim > A_TYPE or (t == T_BACKDROP and (flags > B_MADE or flags == B_MADE and w not in (1, 2) or flags in BACK_BYTES and not HEADER <= x | y << 16 <= size - BACK_BYTES[flags])) or t == T_PANEL and not (16 <= w <= WIDTH and 16 <= h <= HEIGHT and x + w <= WIDTH and y + h <= HEIGHT and (flags & 255) * 2 <= min(w, h))
                or t == T_RING and not (8 <= w <= 80 and 1 <= h <= 16 and w + h // 2 + 2 <= x < WIDTH - w - h // 2 - 2 and w + h // 2 + 2 <= y < HEIGHT - w - h // 2 - 2) or (t > T_RECT and wsize < 32) or font > sysfont.BODY + (t in (T_ICON, T_PET)) or (0 < font <= MAX_FONTS and fonts[font - 1] is None)
                or not 1 <= scale <= 8 or align > 2 or toff >= size or markers >= MAX_PAGES
                or t == T_MOTION and (late or not 1 <= dec <= DOTS_MAX or flags > M_RAIN or not w or not h or x + w > WIDTH or y + h > HEIGHT)
                or t == T_CYCLE and not _cycle_ok(fg, wbg, alt, x, y, w, h)
                or t == T_SPRITE and not (_sprite_ok(flags, dec, warn, crit, fg, wbg, x, y, w, h, None) and (alt | alt2 << 16) >= HEADER and (alt | alt2 << 16) + sprite_bytes(fg, wbg, warn & 255) <= size)
                or (t in (T_VALUE, T_BAR, T_STRING, T_PET, T_ICON) and slot >= VALUES) or (t == T_SPECTRUM and not 1 <= dec <= BANDS_MAX)):
            bad()
        text = ""
        if toff:
            e = img.index(b"\0", toff) if b"\0" in img[toff:] else size
            text = img[toff:min(e, toff + (255 if t == T_PARA else TEXT_MAX))].decode("latin-1")
        widgets.append(Widget(t, x, y, font, scale, align, w, h, fg, wbg, alt, alt2, flags, text, slot, dec, warn, crit, anim, aperiod,
                              img[x | y << 16:][:BACK_BYTES[flags]] if t == T_BACKDROP and flags in BACK_BYTES else
                              img[alt | alt2 << 16:][:sprite_bytes(fg, wbg, warn & 255)] if t == T_SPRITE else None))
    return bg, start, widgets, fonts


# ---------------------------------------------------------------- preview (mirrors firmware/screen/app/theme.h)

T_PANEL, T_RING = 27, 28                 # the looks of the built-in pages (looks.py, firmware looks.h): a panel of the background, the timer's ring
B_MADE = 10                              # a background the screen makes itself: w = the look, with the page's panels on it


class State:
    """What the status page shows: the keyboard's status frame, the clock and the date."""

    def __init__(self, charge=0, battery=87, os=1, conn=5, layer=1, leds=0, sod=13 * 3600 + 7 * 60 + 9, year=2026,
                 month=12, day=14, weekday=1, values=None, strings=None, ms=0, tsecs=0, tmode=0, flags=0, bands=None, ttotal=0):
        self.charge, self.battery, self.os, self.conn, self.layer, self.leds = charge, battery, os, conn, layer, leds
        self.sod, self.year, self.month, self.day, self.weekday = sod, year, month, day, weekday
        self.values = dict(values or {})                 # slot -> int16 (a slot that is missing shows "--")
        self.strings = list(strings or []) + [""] * STRINGS
        self.ms = ms
        self.ttotal = ttotal                             # what a countdown, focus or break began with, in seconds
        self.tsecs, self.tmode, self.flags = tsecs, tmode, flags    # the screen's own timer; flags bit 0 = Win lock on
        self.bands = list(bands or [])                   # spectrum levels 0-255 (what the screen shows; missing = 0)


_MONTHS = "JANFEBMARAPRMAYJUNJULAUGSEPOCTNOVDEC"
_DAYS = "SUNMONTUEWEDTHUFRISAT"
F_WORDS = 0x800                          # widget flag: names as words ("Focus", "December"); round bars (looks.SOFT)
_MONTH_NAMES = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")


def _blend(bg, fg, level, top):
    r = ((bg >> 11) * (top - level) + (fg >> 11) * level + top // 2) // top
    g = (((bg >> 5) & 63) * (top - level) + ((fg >> 5) & 63) * level + top // 2) // top
    b = ((bg & 31) * (top - level) + (fg & 31) * level + top // 2) // top
    return r << 11 | g << 5 | b


def iso_week(year, month, day, weekday):
    """ISO 8601 week number with the integer arithmetic the screen firmware uses (weekday 0 = Sunday)."""
    def weeks(y):
        p = (y + y // 4 - y // 100 + y // 400) % 7
        q = (y - 1 + (y - 1) // 4 - (y - 1) // 100 + (y - 1) // 400) % 7
        return 52 + (p == 4 or q == 3)
    before = (0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334)
    leap = (year % 4 == 0 and year % 100 != 0) or year % 400 == 0
    doy = before[month - 1] + day + (1 if month > 2 and leap else 0)
    w = (doy + 10 - (weekday or 7)) // 7
    if w < 1:
        return weeks(year - 1)
    return 1 if w > weeks(year) else w


def _value_text(w, s, label):
    if w.slot not in s.values:
        return "--", None
    v = int(s.values[w.slot])
    div = 10 ** min(w.dec, 3)
    a = abs(v)
    text = ("-" if v < 0 else "") + "%d" % (a // div)
    if div > 1:
        text += "." + ("%0*d" % (len(str(div)) - 1, a % div))
    return (text + label)[:TEXT_MAX], v


def _period_ms(w):
    return w.aperiod * 100 if w.aperiod else 1000


def _tri(ms, period):
    k = ms % period * 16 // period
    return k if k < 8 else 16 - k


def _rainbow(pos):
    seg, f = pos >> 7, (pos & 127) * 2
    r, g, b = ((255, f, 0), (255 - f, 255, 0), (0, 255, f), (0, 255 - f, 255), (f, 0, 255), (255, 0, 255 - f))[seg]
    return (r >> 3) << 11 | (g >> 2) << 5 | b >> 3


def _animate(w, ms, fg):
    """-> (visible, colour) for the widget's animation at time ms (what the screen firmware does)."""
    period = _period_ms(w)
    if w.anim == A_BLINK:
        return (ms % period) < period // 2, fg
    if w.anim == A_PULSE:
        return True, _blend(fg, w.alt, _tri(ms, period), 8)
    if w.anim == A_RAINBOW:
        return True, _rainbow(ms % period * 768 // period)
    return True, fg


def _content(w, s, label):
    """-> (text, fg, bg) or None when the widget shows nothing (animation included)."""
    c = _content_raw(w, s, label)
    if c is None:
        return None
    text, fg, bg = c
    vis, fg = _animate(w, s.ms, fg)
    if not vis:
        return None
    if w.anim == A_TYPE:
        text = text[:min(len(text), s.ms % _period_ms(w) * (len(text) + 4) // _period_ms(w))]
    return text, fg, bg


_BAYER = (0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5)


def _grad(c1, c2, pos, top, x, y):
    """Gradient colour at pos of 0..top, with the 4 x 4 ordered dither the screen firmware applies (th_grad)."""
    d = _BAYER[(y & 3) * 4 + (x & 3)] * top
    r = ((c1 >> 11) * (top - pos) + (c2 >> 11) * pos) * 16 + d
    g = (((c1 >> 5) & 63) * (top - pos) + ((c2 >> 5) & 63) * pos) * 16 + d
    b = ((c1 & 31) * (top - pos) + (c2 & 31) * pos) * 16 + d
    return (r // (16 * top)) << 11 | (g // (16 * top)) << 5 | b // (16 * top)


def back_at(kind, c1, c2, p, x, y):
    """The colour of a page background at a pixel (the screen firmware's th_back_at)."""
    if kind == B_MADE:                           # c1 is the finished background (looks.made)
        return c1[y * WIDTH + x]
    if kind == B_PHOTO:                          # c1 is the picture
        k = 2 * (y * WIDTH + x)
        return c1[k] << 8 | c1[k + 1]
    if kind == B_PICTURE:
        i = c1[512 + y * WIDTH + x]
        if _CYCLE and _CYCLE[0] <= i < _CYCLE[0] + _CYCLE[1] * _CYCLE[2]:
            p = (i - _CYCLE[0]) % _CYCLE[1]
            i = i - p + (p + _CYCLE[3]) % _CYCLE[1]
        k = 2 * i
        return c1[k] << 8 | c1[k + 1]
    p = max(2, p)
    if kind == B_VGRADIENT:
        return _grad(c1, c2, y, HEIGHT - 1, x, y)
    if kind == B_HGRADIENT:
        return _grad(c1, c2, x, WIDTH - 1, x, y)
    if kind == B_SCANLINES:
        return c2 if (y // p) & 1 else c1
    if kind == B_CHECKER:
        return c2 if (x // p + y // p) & 1 else c1
    if kind == B_GRID:
        return c2 if (x % p == 0 or y % p == 0) else c1
    if kind == B_DOTS:
        return c2 if (x % p < 2 and y % p < 2) else c1
    if kind == B_DIAGONAL:
        return c2 if ((x + y) // p) & 1 else c1
    return c1


def background(kind, c1, c2, p):
    """The whole page background, row by row: the same values as back_at at every pixel, without asking it 55 040 times
    (a picture is one look-up table of its 256 colours, a gradient repeats every 4 pixels across or every 4 rows)."""
    if kind == B_MADE:
        return list(c1)
    if kind == B_PHOTO and len(c1) >= PHOTO_BYTES:
        return list(struct.unpack_from(">%dH" % (WIDTH * HEIGHT), c1))
    if kind == B_PICTURE and len(c1) >= 512 + WIDTH * HEIGHT:
        table = []
        for i in range(256):
            if _CYCLE and _CYCLE[0] <= i < _CYCLE[0] + _CYCLE[1] * _CYCLE[2]:
                q = (i - _CYCLE[0]) % _CYCLE[1]
                j = i - q + (q + _CYCLE[3]) % _CYCLE[1]
            else:
                j = i
            table.append(c1[2 * j] << 8 | c1[2 * j + 1])
        return list(map(table.__getitem__, c1[512:512 + WIDTH * HEIGHT]))
    if kind == B_VGRADIENT:                          # depends on the row and on x & 3 (the dither)
        out = []
        for y in range(HEIGHT):
            out += [back_at(kind, c1, c2, p, x, y) for x in range(4)] * (WIDTH // 4)
        return out
    if kind == B_HGRADIENT:                          # depends on the column and on y & 3
        rows = [[back_at(kind, c1, c2, p, x, y) for x in range(WIDTH)] for y in range(4)]
        out = []
        for y in range(HEIGHT):
            out += rows[y & 3]
        return out
    return [back_at(kind, c1, c2, p, x, y) for y in range(HEIGHT) for x in range(WIDTH)]


def _content_raw(w, s, label):
    fg, bg, flags = w.fg, w.bg, w.flags
    if w.type == T_TEXT:
        return label, fg, bg
    if w.type == T_CONN:
        names = {5: "USB", 4: "2.4G", 1: "BT1", 2: "BT2", 3: "BT3"}
        if flags & F_WORDS:
            names = {5: "USB", 4: "2.4 G", 1: "BT 1", 2: "BT 2", 3: "BT 3"} if w.dec else \
                {5: "USB cable", 4: "2.4 GHz", 1: "Bluetooth 1", 2: "Bluetooth 2", 3: "Bluetooth 3"}
        if w.dec:                                # an indicator of one link: a box in alt while it is the active one, its text in alt2 while not
            text = (label + names.get(w.dec, "--"))[:TEXT_MAX]
            return (text, fg, w.alt) if s.conn == w.dec else (text, w.alt2, bg)
        return (label + names.get(s.conn, "--"))[:TEXT_MAX], fg, bg
    if w.type == T_BATTERY:
        text = "%d%%" % min(s.battery, 100) if s.battery else "--"
        if s.charge == 2:
            fg = w.alt
        elif s.battery and s.battery <= 15:
            fg = w.alt2
        return text, fg, bg
    if w.type == T_TIME:
        if s.sod < 0:
            return ("--:--:--" if flags & 1 else "--:--"), fg, bg
        t = (s.sod + w.warn * 60) % 86400      # a clock's warn field is its time zone offset in minutes
        hour = t // 3600
        shown = (hour % 12 or 12) if flags & 2 else hour
        text = ("%d" if flags & 2 else "%02d") % shown + ":%02d" % (t // 60 % 60)
        if flags & 1:
            text += ":%02d" % (t % 60)
        if flags & 6 == 6:
            text += " AM" if hour < 12 else " PM"
        return text, fg, bg
    if w.type == T_DATE:
        if not s.year or not 1 <= s.month <= 12:
            return "--", fg, bg
        if flags & 4:
            return "%d" % s.day, fg, bg
        if flags & 8 and flags & F_WORDS:
            return _MONTH_NAMES[s.month - 1], fg, bg
        if flags & 8:
            return _MONTHS[3 * (s.month - 1):3 * s.month], fg, bg
        if flags & 16:
            return "%04d" % s.year, fg, bg
        m = flags & 3
        if m == 0:
            return "%04d-%02d-%02d" % (s.year, s.month, s.day), fg, bg
        if m == 1:
            return "%02d.%02d.%04d" % (s.day, s.month, s.year), fg, bg
        if m == 2:
            return "%02d/%02d/%04d" % (s.month, s.day, s.year), fg, bg
        return "%d %s" % (s.day, _MONTHS[3 * (s.month - 1):3 * s.month]), fg, bg
    if w.type == T_WEEKDAY and flags & F_WORDS:
        return (_DAYS[3 * s.weekday:3 * s.weekday + 3].capitalize() if s.year and s.weekday < 7 else "---"), fg, bg
    if w.type == T_WEEKDAY:
        return (_DAYS[3 * s.weekday:3 * s.weekday + 3] if s.year and s.weekday < 7 else "---"), fg, bg
    if w.type == T_LAYER:
        if w.dec:                               # an indicator of layer dec - 1: a box in alt while it is the active one, its text in alt2 while not
            text = (label[:TEXT_MAX - 3] + "%d" % (w.dec - 1))
            return (text, fg, w.alt) if s.layer == w.dec else (text, w.alt2, bg)
        if w.flags & 1:                         # the text is a list of layer names: BASE|GAME|FN
            names = label.split("|")
            i = s.layer - 1 if s.layer else 0
            if i < len(names) and names[i]:
                return names[i][:TEXT_MAX], fg, bg
        return label[:TEXT_MAX - 3] + "%d" % (s.layer - 1 if s.layer else 0), fg, bg
    if w.type == T_LOCK:
        on = (s.flags & 1) if w.dec == 3 else (s.leds >> w.dec) & 1
        if not on:
            return None
        return (label if label else ("NUM", "CAPS", "SCR", "WIN")[w.dec & 3]), fg, w.alt
    if w.type == T_TIMER and flags & 4:          # what it counts from
        t = s.ttotal
        return ("Start it in the app" if not s.tmode else "" if s.tmode == 1 or not t else "of %d s" % t if t % 60 else "of %d min" % (t // 60)), fg, bg
    if w.type == T_TIMER and flags & F_WORDS:
        return ("Ready", "Stopwatch", "Countdown", "Focus", "Break")[s.tmode if s.tmode < 5 else 0], fg, bg
    if w.type == T_TIMER:
        if w.flags & 2:
            return ("READY", "STOPWATCH", "COUNTDOWN", "FOCUS", "BREAK")[s.tmode if s.tmode < 5 else 0], fg, bg
        t = s.tsecs
        text = "%d:%02d:%02d" % (t // 3600, t // 60 % 60, t % 60) if t >= 3600 else "%02d:%02d" % (t // 60, t % 60)
        return text, fg, bg
    if w.type == T_OS:
        return ("MAC" if s.os == 2 else "WIN"), fg, bg
    if w.type == T_CAPS:
        if not s.leds & 2:
            return None
        return (label if label else "CAPS"), fg, w.alt
    if w.type == T_VALUE and w.flags & 1:                # seconds as m:ss
        if w.slot not in s.values:
            return "--", fg, bg
        v = int(s.values[w.slot])
        return "%s%d:%02d" % ("-" if v < 0 else "", abs(v) // 60, abs(v) % 60), fg, bg
    if w.type == T_VALUE:
        text, v = _value_text(w, s, label)
        if v is not None:
            if w.crit and v >= w.crit:
                fg = w.alt2
            elif w.warn and v >= w.warn:
                fg = w.alt
        return text, fg, bg
    if w.type == T_STRING:
        text = s.strings[w.slot % STRINGS].encode("latin-1", "replace").decode("latin-1")[:TEXT_MAX]
        maxc = w.dec if 0 < w.dec <= TEXT_MAX else TEXT_MAX
        if len(text) > maxc:
            steps = len(text) - maxc
            phase = (s.ms // 300) % (steps + 8)
            off = 0 if phase < 4 else (phase - 4 if phase < 4 + steps else steps)
            text = text[off:off + maxc]
        return text, fg, bg
    if w.type == T_WEEK:
        if not s.year or not 1 <= s.month <= 12 or s.day < 1:
            return (label[:TEXT_MAX - 2] + "--"), fg, bg
        return label[:TEXT_MAX - 2] + "%02d" % iso_week(s.year, s.month, s.day, s.weekday), fg, bg
    return "", fg, bg


class _Canvas:
    def __init__(self, bg, back=None):
        """back = (kind, c1, c2, period) paints the page background instead of the plain colour bg."""
        self.back = back
        if back and back[0] != B_SOLID:
            self.px = background(*back)
        else:
            self.px = [back[1] if back else bg] * (WIDTH * HEIGHT)
        self.lay = None                      # on a page with moving pictures: the picture before the live parts, which see-through text lies over

    def under(self, x, y):
        """What lies beneath see-through text at a pixel."""
        return self.lay[y * WIDTH + x] if self.lay else back_at(*self.back, x, y) if self.back else self.px[y * WIDTH + x]

    def back_fill(self, x, y, w, h):
        """Repaint a rectangle with the page background."""
        for j in range(max(0, y), min(HEIGHT, y + h)):
            for i in range(max(0, x), min(WIDTH, x + w)):
                self.px[j * WIDTH + i] = back_at(*self.back, i, j) if self.back else 0

    def fill(self, x, y, w, h, c):
        for j in range(y, y + h):
            row = j * WIDTH
            self.px[row + x:row + x + w] = [c] * w


def _glyph_width(font, scale, ch):
    if font is None:
        return 6 * scale
    code = ord(ch)
    if font.first <= code < font.first + len(font.glyphs):
        return (font.glyphs[code - font.first][0] + font.spacing) * scale
    if font.first <= 32 < font.first + len(font.glyphs):
        return (font.glyphs[32 - font.first][0] + font.spacing) * scale
    return 0


def _entry(font, ch):
    code = ord(ch)
    if font.first <= code < font.first + len(font.glyphs):
        return font.glyphs[code - font.first]
    if font.first <= 32 < font.first + len(font.glyphs):
        return font.glyphs[32 - font.first]
    return None


def padded(font, n=EDGE):
    """The same font with n free pixels round each letter, for the dark edge of F_OUTLINE: n * 2 higher, no extra spacing."""
    bpp, top = font.bpp, (1 << font.bpp) - 1
    glyphs = []
    for w, bits in font.glyphs:
        if not w:
            glyphs.append((w, bits))
            continue
        old, new = (w * bpp + 7) // 8, ((w + 2 * n) * bpp + 7) // 8
        out = bytearray(new * n)
        for y in range(font.height):
            row = int.from_bytes(bits[y * old:(y + 1) * old], "big") >> (old * 8 - w * bpp)
            out += (row << (new * 8 - (w + n) * bpp)).to_bytes(new, "big")
        out += bytes(new * n)
        glyphs.append((w + 2 * n, bytes(out)))
    return Font(font.height + 2 * n, bpp, font.first, glyphs, spacing=0, name=font.name)


def _edge(data, rowbytes, bpp, gw, gh, px, py):
    """th_edge of the firmware: the most ink within two pixels (without the far corners)."""
    most, top = 0, (1 << bpp) - 1
    for y in range(max(0, py - 2), min(gh, py + 3)):
        reach = 1 if abs(y - py) == 2 else 2
        for x in range(max(0, px - reach), min(gw, px + reach + 1)):
            bit = x * bpp
            most = max(most, (data[y * rowbytes + (bit >> 3)] >> (8 - bpp - (bit & 7))) & top)
    return most


@functools.lru_cache(maxsize=1024)
def _levels(data, bpp, gw, gh, edge):
    """One letter, unpacked: (the ink, the dark edge) of every pixel, row by row. Kept, because a moving preview draws the same letters again and again."""
    top, rowbytes = (1 << bpp) - 1, (gw * bpp + 7) // 8
    ink = [(data[y * rowbytes + (x * bpp >> 3)] >> (8 - bpp - (x * bpp & 7))) & top for y in range(gh) for x in range(gw)]
    return ink, [0 if ink[y * gw + x] == top else _edge(data, rowbytes, bpp, gw, gh, x, y) for y in range(gh) for x in range(gw)] if edge else None


def _draw_char(cv, font, scale, x, y, ch, fg, bg, trans=False, edge=False):
    cw = _glyph_width(font, scale, ch)
    chh = (8 if font is None else font.height) * scale
    if not cw or x >= WIDTH or y >= HEIGHT or x + cw > WIDTH or y + chh > HEIGHT:
        return
    if font is None:
        up = ch.upper() if "a" <= ch <= "z" else ch
        g = _GLYPHS.get(up, _GLYPHS[" "])
        for row in range(8 * scale):
            bits = g[row // scale] if row // scale < 7 else 0
            for col in range(6 * scale):
                ink = col // scale < 5 and bits & (0x10 >> (col // scale))
                cv.px[(y + row) * WIDTH + x + col] = fg if ink else (cv.under(x + col, y + row) if trans else bg)
        return
    gw, data = _entry(font, ch)
    bpp = font.bpp
    top = (1 << bpp) - 1
    shade = [_blend(bg, fg, v, top) for v in range(top + 1)]
    ink, dark = _levels(bytes(data), bpp, gw, font.height, bool(edge)) if gw else ((), None)
    px, lay = cv.px, cv.lay
    for row in range(chh):
        line, to = (row // scale) * gw, (y + row) * WIDTH + x
        for col in range(cw):
            sx = col // scale
            v = ink[line + sx] if sx < gw else 0
            if v == top or not (trans or edge):
                px[to + col] = shade[v]
                continue
            bk = (lay[to + col] if lay else cv.under(x + col, y + row)) if trans else bg
            if edge:
                e = dark[line + sx] if sx < gw else _edge(data, (gw * bpp + 7) // 8, bpp, gw, font.height, sx, row // scale)
                if e:
                    bk = _blend(bk, EDGE_COLOUR, e, top)
            px[to + col] = _blend(bk, fg, v, top) if v else bk


# The pet: rectangles (x, y, w, h, colour 0 body / 1 eyes / 2 accent) in units of `scale` pixels; theme.h has the same table.
_PET_COMMON = ((1, 0, 2, 2, 0), (13, 0, 2, 2, 0), (1, 2, 14, 8, 0), (7, 7, 2, 1, 2), (3, 10, 10, 2, 0))
_PET_OPEN, _PET_BLINK = ((4, 4, 2, 3, 1), (10, 4, 2, 3, 1)), ((4, 6, 2, 1, 1), (10, 6, 2, 1, 1))
_PET_DOWN, _PET_LUP, _PET_RUP = ((2, 12, 4, 2, 2), (10, 12, 4, 2, 2)), ((2, 10, 4, 2, 2), (10, 12, 4, 2, 2)), ((2, 12, 4, 2, 2), (10, 10, 4, 2, 2))


def pet_frame(w, s):
    """0 resting, 1 blinking, 2 / 3 typing (the paws alternate faster with more words per minute)."""
    wpm = s.values.get(w.slot, 0)
    if wpm <= 0:
        return 1 if s.ms % 3200 < 160 else 0
    return 2 + ((s.ms // (500 - min(wpm, 100) * 4)) & 1)


def _pet(cv, w, s):
    f, k = pet_frame(w, s), w.scale
    if w.font == 6:                                      # the calm cat: the tail tells the typing
        from . import looks
        return looks.signs(cv, w.x, w.y, 1 + max(0, f - 1), w.fg, 0 if f == 1 else 4, w.bg)
    if w.x + 16 * k > WIDTH or w.y + 14 * k > HEIGHT:
        return
    cv.back_fill(w.x, w.y, 16 * k, 14 * k)
    col = (w.fg, w.bg, w.alt)
    for r in _PET_COMMON + (_PET_BLINK if f == 1 else _PET_OPEN) + (_PET_LUP if f == 2 else _PET_RUP if f == 3 else _PET_DOWN):
        cv.fill(w.x + r[0] * k, w.y + r[1] * k, r[2] * k, r[3] * k, col[r[4]])


# Weather icons, 96 x 96 on black (assets/weather, CC BY 4.0, see THIRD_PARTY.md). The value of slot wx_code is the place
# in this list, counted from 1; the screen firmware holds the same pictures (gen_sysimg.py writes wxicons.h).
WX_ICONS = ("clear", "clear_night", "mostly_clear", "partly", "partly_night", "overcast", "fog", "rain", "showers",
            "showers_night", "snow", "thunder")
ICON_SIZE = 96
_icon_cache = {}


def weather_icon(wmo: int, day: bool = True) -> int:
    """WMO weather code -> the slot value (place in WX_ICONS, from 1); 0 = no icon for this code."""
    name = ("clear" if day else "clear_night") if wmo == 0 else ("mostly_clear" if day else "partly_night") if wmo == 1 else \
        ("partly" if day else "partly_night") if wmo == 2 else "overcast" if wmo == 3 else "fog" if wmo in (45, 48) else \
        "rain" if 51 <= wmo <= 67 else "snow" if 71 <= wmo <= 77 or wmo in (85, 86) else \
        ("showers" if day else "showers_night") if 80 <= wmo <= 82 else "thunder" if 95 <= wmo <= 99 else ""
    return WX_ICONS.index(name) + 1 if name else 0


def icon_pixels(n: int) -> list:
    """Icon n (1 ..) -> 96 * 96 RGB565 values, 0 = background."""
    if n not in _icon_cache:
        from PIL import Image
        with Image.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "weather", WX_ICONS[n - 1] + ".png")) as im:
            raw = im.convert("RGB").tobytes()
        _icon_cache[n] = [rgb565(*raw[i:i + 3]) for i in range(0, len(raw), 3)]
    return _icon_cache[n]


def _icon(cv, w, s):
    n = s.values.get(w.slot, 0)
    if w.x + ICON_SIZE > WIDTH or w.y + ICON_SIZE > HEIGHT:
        return
    if w.font == 6:
        from . import looks
        return looks.signs(cv, w.x, w.y, 4 + n, w.fg) if 1 <= n <= len(WX_ICONS) else None
    cv.fill(w.x, w.y, ICON_SIZE, ICON_SIZE, w.bg)
    if 1 <= n <= len(WX_ICONS):
        px = icon_pixels(n)
        for i, c in enumerate(px):
            if c:
                cv.px[(w.y + i // ICON_SIZE) * WIDTH + w.x + i % ICON_SIZE] = c


def _battery_icon(cv, w, s):
    level = min(s.battery, 100)
    col = w.alt if s.charge == 2 else (w.alt2 if s.battery and level <= 15 else w.fg)
    bg = w.bg
    k, x, y = w.scale, w.x, w.y
    if w.flags & 1:                                      # the slim one
        fill = (23 * level + 99) // 100
        if x + 29 > WIDTH or y + 14 > HEIGHT:
            return
        for r in range(14):
            for c in range(29):
                ends, sides = r in (0, 13), c in (0, 26)
                v = (6 if 4 <= r < 10 else 0) if c > 26 else (2 if ends and sides else 8) if ends or sides else 8 if 2 <= r < 12 and 2 <= c < 2 + fill else 0
                cv.px[(y + r) * WIDTH + x + c] = _blend(back_at(*cv.back, x + c, y + r), col, v, 8)
        return
    fill = 31 * level // 100
    if x + 44 * k > WIDTH or y + 24 * k > HEIGHT:
        return
    cv.fill(x, y, 40 * k, 3 * k, col)
    cv.fill(x, y + 21 * k, 40 * k, 3 * k, col)
    cv.fill(x, y + 3 * k, 3 * k, 18 * k, col)
    cv.fill(x + 37 * k, y + 3 * k, 3 * k, 18 * k, col)
    cv.fill(x + 40 * k, y + 7 * k, 4 * k, 10 * k, col)
    cv.fill(x + 3 * k, y + 3 * k, 34 * k, 2 * k, bg)
    cv.fill(x + 3 * k, y + 19 * k, 34 * k, 2 * k, bg)
    cv.fill(x + 3 * k, y + 5 * k, 2 * k, 14 * k, bg)
    cv.fill(x + 36 * k, y + 5 * k, 1 * k, 14 * k, bg)
    if fill:
        cv.fill(x + 5 * k, y + 5 * k, fill * k, 14 * k, col)
    if fill < 31:
        cv.fill(x + (5 + fill) * k, y + 5 * k, (31 - fill) * k, 14 * k, bg)


def _bar(cv, w, s):
    from . import looks
    v = s.values.get(w.slot)
    pct = 0 if v is None or v < 0 else min(int(v), 100)
    col, track = w.fg, w.bg
    if v is not None and w.crit and v >= w.crit:
        col = w.alt2
    elif v is not None and w.warn and v >= w.warn:
        col = w.alt
    if not w.w or not w.h or w.x + w.w > WIDTH or w.y + w.h > HEIGHT:
        return
    if w.flags & F_WORDS:
        return looks.bar(cv, w, pct, col)
    fill = w.w * pct // 100
    if fill:
        cv.fill(w.x, w.y, fill, w.h, col)
    if fill < w.w:
        cv.fill(w.x + fill, w.y, w.w - fill, w.h, track)


def _spectrum(cv, w, bands):
    """Spectrum bars as the screen firmware draws them fresh (th_spectrum): `dec` bars of equal width with `scale` pixels
    between, centred in the w x h box, the bar of level v (0-255) v * h // 255 pixels high, coloured by height zone
    (fg below warn per cent of the height, alt from warn, alt2 from crit; 0 = zone unused)."""
    n, gap = w.dec, w.scale
    if not 1 <= n <= BANDS_MAX or not w.h or w.x + w.w > WIDTH or w.y + w.h > HEIGHT or w.w < gap * (n - 1) + n:
        return
    if w.flags & F_WORDS:
        from . import looks
        return looks.spectrum(cv, w, bands)
    bw = (w.w - gap * (n - 1)) // n
    off = (w.w - (bw * n + gap * (n - 1))) // 2
    cv.fill(w.x, w.y, w.w, w.h, w.bg)
    inf = 1 << 32
    s2 = w.h * w.crit // 100 if w.crit > 0 else inf
    t1 = w.h * w.warn // 100 if w.warn > 0 else inf
    s1 = min(t1, s2) if w.warn > 0 else s2
    zones = ((0, s1, w.fg), (s1, s2, w.alt), (s2, inf, w.alt2))
    for k in range(n):
        px = (bands[k] if k < len(bands) else 0) * w.h // 255
        bx = w.x + off + k * (bw + gap)
        for lo, hi, col in zones:
            a, b = lo, min(px, hi)
            if a < b:
                cv.fill(bx, w.y + w.h - b, bw, b - a, col)


class BandState:
    """The screen's band levels over time (theme.h th_bands_feed and the idle fall in th_spectrum), for tests and previews:
    a frame raises a bar at once and lowers it by a quarter of the gap; 200 ms without a frame, the bars sink one step
    (an eighth plus 1) at every redraw that is at least 50 ms after the last step."""

    def __init__(self, n=BANDS_MAX):
        self.band = [0] * n
        self.at = 0                       # ms of the last frame (the firmware keeps the low 16 bits)
        self.last = 0                     # ms | 1 of the last idle step (0 = none since the page was drawn in full)

    def feed(self, values, ms):
        for i, nv in enumerate(values[:len(self.band)]):
            cur = self.band[i]
            self.band[i] = nv if nv >= cur else cur - ((cur - nv + 3) >> 2)
        self.at = ms & 0xFFFF

    def advance(self, ms):
        """What a redraw at time ms does to the levels before drawing."""
        if ((ms - self.at) & 0xFFFF) > 200 and (self.last == 0 or ((ms - self.last) & 0xFFFFFFFF) >= 50):
            self.band = [v - ((v >> 3) + 1) if v else 0 for v in self.band]
            self.last = ms | 1


PC_PAGE_MAX = 448                       # bytes the screen keeps for each page the PC designs (screen.c PC_PAGE_MAX)


def wrap(text: str, width: int, wide=len, chars=10 ** 6):
    """-> (rows at most `width` wide, measured by wide(text), and at most `chars` letters long; True if a word had to be cut)."""
    rows, cut = [], False
    fits = lambda t: wide(t) <= width and len(t) <= chars
    for word in text.split():
        if rows and fits(rows[-1] + " " + word):
            rows[-1] += " " + word
            continue
        while not fits(word) and len(word) > 1:
            n = 1
            while n < len(word) - 1 and fits(word[:n + 1]):
                n += 1
            rows.append(word[:n])
            word, cut = word[n:], True
        rows.append(word)
    return rows, cut


def _one(text, width, wide=len, chars=10 ** 6, more=False):
    """The text, or its beginning and "..." if it is wider (or more: if something follows)."""
    if not more and wide(text) <= width and len(text) <= chars:
        return text
    while text and (wide(text.rstrip() + "...") > width or len(text.rstrip()) + 3 > chars):
        text = text[:-1]
    return text.rstrip() + "..."


def _cut(rows, n, width, wide=len, chars=10 ** 6):
    """At most n rows; what does not fit ends in "..."."""
    return rows if len(rows) <= n else rows[:n - 1] + [_one(rows[n - 1], width, wide, chars, True)]


def now_playing_widgets(o, artist="", title="", title_rows=4) -> list:
    """The now-playing page for the np_ options and this track. The song name is static text in rows that the PC breaks,
    in large letters when it fits two rows, else in small ones."""
    o = {**DEFAULT_OPTIONS, **o}
    c_artist, c_title, c_time, c_line, c_left, c_track = (hex565(o["np_c%d" % i]) for i in (1, 2, 3, 4, 5, 6))
    back = hex565(o["np_bg"])
    x, width = 6, (COVER_X - 12 if o["np_cover"] else WIDTH - 12)
    fit = lambda sc: min(TEXT_MAX, (width + sc) // (6 * sc))        # letters of a scrolling row
    letters = system_font(o)
    wide = lambda sc: lambda t: letters.width(t, 0, sc)
    ws = []
    nothing = not (artist or title)
    bottom = HEIGHT - 8
    if o["np_bar"] and not nothing:
        ws.append(Widget(T_BAR, x, bottom - 18, w=width, h=18, fg=c_line, bg=c_track, alt=c_line, alt2=c_line, slot=SLOTS["media_progress"]))
        bottom -= 18 + 8
    sc = max(2, min(4, int(o["np_time_size"])))
    times = [s for s, k in (("media_pos", "np_elapsed"), ("media_left", "np_left")) if o[k] and not nothing]
    side = len(times) == 2 and 12 * 6 * sc <= width + sc        # "12:34 -12:34" in one row
    for i, s in enumerate(times if side else reversed(times)):
        right = side and i == 1
        ws.append(Widget(T_VALUE, x + width if right else x, bottom - 7 * sc, 0, sc, RIGHT if right else LEFT, fg=c_left if s == "media_left" else c_time, bg=back,
                         slot=SLOTS[s], flags=1))
        if not side or right:
            bottom -= 7 * sc + 6
    y = 10
    if nothing:
        title = "Nothing playing"
    scroll = not o["np_rows"] and not nothing
    if o["np_artist"] and artist:
        if scroll:
            ws.append(Widget(T_STRING, x, y, 0, 2, LEFT, fg=c_artist, bg=back, slot=STR_ARTIST, dec=fit(2)))
            y += 18
        else:
            for r in _cut(wrap(artist, width, wide(2), TEXT_MAX)[0], 2, width, wide(2), TEXT_MAX):
                ws.append(Widget(T_TEXT, x, y, 0, 2, LEFT, fg=c_artist, bg=back, text=r))
                y += 18
        y += 6
    if scroll:
        ws.append(Widget(T_STRING, x, y, 0, 3, LEFT, fg=c_title, bg=back, slot=STR_TITLE, dec=fit(3)))
        return ws
    for sc in (3, 2):
        n = min(title_rows, 2 if sc == 3 else 4, max(1, (bottom - y + 2 * sc) // (9 * sc)))
        rows, cut = wrap(title, width, wide(sc), TEXT_MAX)
        if sc == 2 or (len(rows) <= n and not cut):
            break
    for r in _cut(rows, n, width, wide(sc), TEXT_MAX):
        ws.append(Widget(T_TEXT, x, y, 0, sc, LEFT, fg=c_title, bg=back, text=r))
        y += 9 * sc
    return ws


def now_playing_page(o, artist="", title="") -> bytes:
    """The page as the image command 0x7A carries; a very long name loses a row rather than not fitting."""
    from . import looks
    look = int(o.get("bp_look", 0))
    for rows in (4, 3, 2, 1):
        img = looks.theme(look, looks.now_playing({**DEFAULT_OPTIONS, **o}, artist, title, rows)).build() if look else Theme(hex565({**DEFAULT_OPTIONS, **o}["np_bg"]), 0, now_playing_widgets(o, artist, title, rows)).build()
        if len(img) <= PC_PAGE_MAX:
            break
    return img


NOTIF_APP, NOTIF_SENDER, NOTIF_MESSAGE = 0, 1, 2      # option nt_show: how much of a notification the screen shows


NOTIF_KEYS = ("nt_show", "bp_look", "bg", "accent", "text", "dim", "back_kind", "back_c1", "back_c2", "screen_font")       # the options these pages use
NOTIF_PAGES = 18                        # pages the screen keeps for browsing (screen.c NT_MAX)
_LEFT, _RIGHT, _LINE = 10, WIDTH - 10, 22
_ROW_MAX = 47                           # letters the firmware draws in a row of a paragraph (theme.h th_para)


class _NotifPage:
    """A notifications page in the colours and letters of the main page."""

    def __init__(self, o):
        o = {**DEFAULT_OPTIONS, **o}
        self.bg = hex565(o["bg"])
        self.accent, self.text, self.dim = (hex565(o[k]) for k in ("accent", "text", "dim"))
        self.letters, self.ws = system_font(o), []
        kind = int(o["back_kind"])
        self.flags = F_TRANS if kind in (B_VGRADIENT, B_HGRADIENT) else 0        # patterns would make small text hard to read
        if self.flags:
            self.ws.append(Widget(T_BACKDROP, w=8, fg=hex565(o["back_c1"]), bg=hex565(o["back_c2"]), flags=kind))

    def wide(self, t):
        return self.letters.width(t)

    def put(self, x, y, t, fg, align=LEFT, scale=0):
        """One row: body text, or system letters of this scale."""
        if t:
            self.ws.append(Widget(T_TEXT, x, y, 0 if scale else sysfont.BODY, scale or 1, align, fg=fg, bg=self.bg, text=t, flags=self.flags))

    def line(self, y):
        self.ws.append(Widget(T_RECT, _LEFT, y, w=_RIGHT - _LEFT, h=1, fg=self.dim))

    def rows(self, y, rows, fg, scale=0, pitch=_LINE):
        if rows:
            self.ws.append(Widget(T_PARA, _LEFT, y, 0 if scale else sysfont.BODY, scale or 1, h=pitch, fg=fg, bg=self.bg, text="\n".join(rows), flags=self.flags))

    def wrap(self, t):
        return wrap(t, _RIGHT - _LEFT, self.wide, _ROW_MAX)[0]

    def one(self, t, chars=TEXT_MAX):
        return _one(t, _RIGHT - _LEFT, self.wide, chars)

    def cut(self, rows, n):
        return _cut(rows, n, _RIGHT - _LEFT, self.wide, _ROW_MAX)

    def build(self):
        return Theme(self.bg, 0, self.ws).build()

    def fits(self):
        return all(len(w.text) <= 255 for w in self.ws) and len(self.build()) <= PC_PAGE_MAX


def notifications_page(o, items) -> bytes:
    """The notifications page as command 0x7B carries it. items: [(app, title, text)], newest first, already in the
    screen's letters. Nothing scrolls: what is too long goes on rows or ends in "..."."""
    if int(o.get("bp_look", 0)):
        from . import looks
        for n in (2, 1):
            img = looks.theme(int(o["bp_look"]), looks.notifications({**DEFAULT_OPTIONS, **o}, items, n)).build()
            if len(img) <= PC_PAGE_MAX:
                break
        return img
    show = {**DEFAULT_OPTIONS, **o}["nt_show"]
    counts = {}
    for app, _, _ in items:
        counts[app] = counts.get(app, 0) + 1
    by_app = sorted(counts.items(), key=lambda kv: -kv[1])

    def make(n, summary):
        p = _NotifPage(o)
        number = str(len(items))
        p.put(_LEFT, 4, number, p.accent if items else p.dim, scale=4)
        p.put(_LEFT + 10 + p.letters.width(number, 0, 4), 12, ("notification" + "s" * (len(items) > 1)) if items else "notifications", p.dim)
        if items and show != NOTIF_APP:
            p.put(_RIGHT, 12, "Fn+Enter", p.dim, RIGHT)
        p.line(41)
        if not items:
            return p
        app, title, body = items[0]
        if show == NOTIF_APP:
            p.rows(50, [_one("%d  %s" % (c, a), _RIGHT - _LEFT, lambda t: p.letters.width(t, 0, 3), _ROW_MAX) for a, c in by_app[:4]], p.text, 3, 30)
            return p
        names = ["%s: %s" % (a, t) if t else a for a, t, _ in items]
        p.put(_LEFT, 49, p.one(names[0]), p.accent)
        if show == NOTIF_SENDER:
            p.rows(73, [p.one(t, _ROW_MAX) for t in names[1:1 + n]], p.text)
        else:
            p.rows(73, p.cut(p.wrap(body), n), p.text)
            if summary and len(items) > 1:
                p.put(_LEFT, 148, p.one("  ".join("%d %s" % (c, a) for a, c in by_app)), p.dim)
        return p
    # a long message takes the place of the row with the other apps
    short = bool(items) and len(_NotifPage(o).wrap(items[0][2])) <= 3
    for n, summary in (((3, True),) if short and show == NOTIF_MESSAGE else ()) + tuple((n, False) for n in (4, 3, 2, 1)):
        p = make(n, summary)
        if p.fits():
            break
    return p.build()


def notification_pages(o, items) -> list:
    """One page per notification (two or three for a long message), newest first, for browsing on the screen: [(index in
    items, page image)]. Nothing if the option shows app names only: there is nothing to read then."""
    if {**DEFAULT_OPTIONS, **o}["nt_show"] == NOTIF_APP:
        return []

    look = int(o.get("bp_look", 0))

    def page(i, rows, more):
        app, title, _ = items[i]
        place = "%d/%d%s" % (i + 1, len(items), " >" if more else "")
        if look:
            return looks.Ready(look, looks.notification({**DEFAULT_OPTIONS, **o}, place, app, title, rows))
        p = _NotifPage(o)
        p.put(_LEFT, 6, _one(app, _RIGHT - _LEFT - 12 - p.wide(place), lambda t: p.letters.width(t, 0, 3), TEXT_MAX), p.accent, scale=3)
        p.put(_RIGHT, 9, place, p.dim, RIGHT)
        p.line(34)
        p.put(_LEFT, 38, p.one(title), p.dim)
        p.rows(60 if title else 40, rows, p.text)
        return p
    from . import looks
    out, metrics = [], looks.Ready(look, []) if look else _NotifPage(o)
    for i, (_, title, body) in enumerate(items):
        rows = metrics.wrap(body)
        while True:
            n = looks.READ_ROWS[not title] if look else 5 if title else 6
            while n > 1 and not page(i, rows[:n], True).fits():
                n -= 1
            if len(out) + 2 + len(items) - 1 - i > NOTIF_PAGES:   # keep room for the others
                rows = metrics.cut(rows, n)
            out.append((i, page(i, rows[:n], len(rows) > n).build()))
            rows = rows[n:]
            if not rows or len(out) >= NOTIF_PAGES:
                break
        if len(out) >= NOTIF_PAGES:
            break
    return out


def split_pages(widgets, bg):
    """-> [(background, [widgets])]: widgets before the first page marker are page 0."""
    pages = [(bg, [])]
    for w in widgets:
        if w.type == T_PAGE:
            pages.append((w.fg, []))
        else:
            pages[-1][1].append(w)
    return pages


def has_live_widgets(widgets) -> bool:
    """A page after the first shows live values: the theme has a system page of its own (the firmware's th_own_values)."""
    first = next((i for i, w in enumerate(widgets) if w.type == T_PAGE), len(widgets))
    return any(w.type in (T_VALUE, T_BAR) for w in widgets[first:])


BUILTIN_NAMES = ("System information", "Weather", "Notifications", "Now playing", "Timer", "Typing pet", "Audio spectrum", "Calendar", "Layers", "Connections")
BUILTIN_ALL = 0x3F                      # the built-in pages enabled by default (the firmware's default mask, command 0x74)
BUILTIN_SPECTRUM = 0x40                 # bit 6: the audio spectrum page, off until the PC asks for it (spectrum.py)
BUILTIN_EVERY = 0x7F
COVER, COVER_X, COVER_Y = 154, 160, 9    # album cover on the now-playing page, kept by the screen (screen.c, command 0x79)
_DIM, _TRACK = 0x8410, rgb565(32, 36, 40)


_LIT = rgb565(48, 209, 140)                 # the lit indicator on the layers and connections pages


def _builtin_widgets(k: int) -> list:
    """Widgets of built-in page k (0 system monitor, 1 weather, 2 notifications, 3 now playing, 4 timer): fixed colours,
    the screen's built-in font. firmware/screen/app/sysimg.h is generated from these."""
    S = SLOTS
    ws = []

    def body(x, y, t, fg=_DIM, align=LEFT):
        ws.append(Widget(T_TEXT, x, y, sysfont.BODY, 1, align, fg=fg, bg=BLACK, text=t))

    def val(x, y, sc, slot, unit="", dec=0, fg=WHITE, warn=0, crit=0, flags=0, align=LEFT):
        ws.append(Widget(T_VALUE, x, y, 0, sc, align, fg=fg, bg=BLACK, alt=YELLOW, alt2=RED, slot=S[slot], dec=dec,
                         warn=warn, crit=crit, text=unit, flags=flags))

    def string(x, y, sc, slot, chars, fg=WHITE):
        ws.append(Widget(T_STRING, x, y, 0 if sc else sysfont.BODY, sc or 1, LEFT, fg=fg, bg=BLACK, slot=slot, dec=chars))

    def bar(x, y, w, h, slot, warn=0, crit=0):
        ws.append(Widget(T_BAR, x, y, w=w, h=h, fg=GREEN, bg=_TRACK, alt=YELLOW, alt2=RED, slot=S[slot], warn=warn, crit=crit))
    if k == 0:
        return system_page(options(), BLACK)[1:]
    if k == 1:                                                              # weather
        string(6, 4, 0, STR_WEATHER, 19, CYAN)                              # the city; the icon says the rest
        val(8, 36, 8, "wx_temp", DEGREE + "C", fg=WHITE, warn=30, crit=38)
        ws.append(Widget(T_ICON, 218, 6, fg=WHITE, bg=BLACK, slot=S["wx_code"]))
        for x, y, label, slot, unit in ((6, 114, "High", "wx_hi", DEGREE + "C"), (156, 114, "Low", "wx_lo", DEGREE + "C"),
                                        (6, 144, "Humid", "wx_hum", "%"), (156, 144, "Wind", "wx_wind", " km/h")):
            body(x, y + 3, label)
            val(x + (74 if label == "Humid" else 62), y, 3, slot, unit)
    elif k == 2:                                                            # notifications
        body(6, 5, "Notifications")
        val(8, 32, 8, "notif_count", fg=GREEN, warn=1, crit=10)
        string(6, 108, 0, STR_NOTIF, 27, CYAN)
        string(6, 138, 0, STR_NOTIF_SUM, 27, _DIM)
    elif k == 3:                                                            # now playing
        string(6, 8, 0, STR_ARTIST, 12, CYAN)          # the cover takes COVER x COVER at COVER_X, COVER_Y
        string(6, 36, 3, STR_TITLE, 8, WHITE)
        val(6, 84, 3, "media_pos", flags=1, fg=WHITE)
        val(6, 112, 3, "media_left", flags=1, fg=_DIM)  # the time left, negative: -2:31
        bar(6, 146, 144, 18, "media_progress")
    elif k == 6:                                                            # audio spectrum (command 0x75)
        body(6, 4, "Spectrum")
        ws.append(Widget(T_SPECTRUM, 6, 28, 0, 2, LEFT, w=308, h=136, fg=GREEN, bg=BLACK, alt=YELLOW, alt2=RED, dec=SPECTRUM_BARS,
                         warn=60, crit=85))
    elif k == 5:                                                            # typing pet
        ws.append(Widget(T_PET, 16, 24, 0, 8, LEFT, fg=rgb565(255, 170, 60), bg=BLACK, alt=rgb565(255, 120, 140), slot=S["wpm"]))
        body(168, 22, "Words/min")
        val(168, 48, 6, "wpm")
        body(168, 102, "Keys")
        val(168, 128, 4, "keys")
    elif k == 7:                                                            # calendar: today's date (not a month grid)
        body(6, 5, "Calendar")
        ws.append(Widget(T_DATE, 10, 30, 0, 8, LEFT, fg=WHITE, bg=BLACK, flags=4))
        ws.append(Widget(T_DATE, 150, 30, 0, 4, LEFT, fg=CYAN, bg=BLACK, flags=8))
        ws.append(Widget(T_DATE, 150, 76, 0, 3, LEFT, fg=_DIM, bg=BLACK, flags=16))
        ws.append(Widget(T_WEEKDAY, 150, 110, 0, 4, LEFT, fg=WHITE, bg=BLACK))
        ws.append(Widget(T_WEEK, 10, 140, 0, 3, LEFT, fg=GREEN, bg=BLACK, text="Week "))
    elif k == 8:                                                            # layers: the active one is lit
        body(6, 5, "Layers")
        for n, (x, y) in enumerate(((16, 36), (170, 36), (16, 98), (170, 98))):
            ws.append(Widget(T_LAYER, x, y, 0, 4, LEFT, fg=BLACK, bg=BLACK, alt=_LIT, alt2=_DIM, dec=n + 1, text="Layer "))
    elif k == 9:                                                            # connections: the active one is lit
        body(6, 5, "Connections")
        for n, (x, y) in enumerate(((16, 36), (116, 36), (216, 36), (16, 98), (116, 98))):
            ws.append(Widget(T_CONN, x, y, 0, 4, LEFT, fg=BLACK, bg=BLACK, alt=_LIT, alt2=_DIM, dec=(1, 2, 3, 4, 5)[n]))
    else:                                                                   # timer
        ws.append(Widget(T_TIMER, 160, 10, 0, 3, CENTRE, fg=_DIM, bg=BLACK, flags=2))
        ws.append(Widget(T_TIMER, 160, 50, 0, 7, CENTRE, fg=WHITE, bg=BLACK))
        body(160, 138, "Start it from the app", align=CENTRE)
    return ws


SPECTRUM_BARS = 16                      # bars of the built-in page: one 0x75 frame (23 bytes) fits one keyboard report


def builtin_themes():
    return [Theme(BLACK, 0, _builtin_widgets(k)) for k in range(len(BUILTIN_NAMES))]


def builtin_system_theme() -> "Theme":
    return builtin_themes()[0]


def page_names(widgets, mask: int = BUILTIN_ALL) -> tuple:
    """-> (what the pages are called, in the order of the screen without the picture; how many of them are the theme's). The theme's page with live values
    is its system page; the others have no name of their own, only a number (the screen's page menu says the same: mn_item in menu.h)."""
    own = split_pages(widgets, 0)
    live = next((i for i, (_, ws) in enumerate(own) if i and any(w.type in (T_VALUE, T_BAR) for w in ws)), 0)
    names = ["Status page"] + [BUILTIN_NAMES[0] if i == live else "Theme page %d" % (i + 1) for i in range(1, len(own))]
    return names + [BUILTIN_NAMES[k] for k in builtin_indexes(widgets, mask)], len(own)


def builtin_indexes(widgets, mask: int = BUILTIN_ALL) -> list:
    """Which built-in pages follow a theme's own pages: the enabled ones, the system monitor only when the theme
    has no live-value page of its own (the firmware's th_builtin_rebuild)."""
    own = has_live_widgets(widgets)
    return [k for k in range(len(BUILTIN_NAMES)) if mask >> k & 1 and not (k == 0 and own)]


def page_count(theme, mask: int = BUILTIN_ALL) -> int:
    parsed = parse(theme.build() if isinstance(theme, Theme) else theme)
    return len(split_pages(parsed[2], parsed[0])) + len(builtin_indexes(parsed[2], mask))


def _dot(w, i, t):
    """-> (x, y, width, height, level 0-8) of dot i at step t (the firmware's th_dot_at)."""
    m = 0xFFFFFFFF
    r = (i + 1) * 2654435761 & m
    r ^= r >> 15
    q = r * 2246822507 & m
    q ^= q >> 13
    a, b, go, ph = r & 0xFFFF, r >> 16, t * ((8 + (q & 7)) * (w.aperiod or 1)) & m, (t + (q >> 8)) & 63
    tri = ph if ph < 32 else 64 - ph
    if w.flags == M_TWINKLE:
        return a % w.w, b % w.h, w.scale, w.scale, tri >> 2
    if w.flags == M_DRIFT:
        return (a + (go >> 10)) % w.w, (b + tri // 3) % w.h, w.scale, w.scale, tri >> 2
    dw, dh = (1, 5 * w.scale) if w.flags == M_RAIN else (w.scale, w.scale)
    if w.flags == M_RAIN:
        go = go * 6 & m
    p = (b + (go >> 8)) % (w.h + dh)
    return (a + (0 if w.flags == M_RAIN else tri >> 2)) % w.w, w.h - p if w.flags == M_RISE else p - dh, dw, dh, 4 + (q >> 4) % 5


def _sprite_at(w, i, t):
    """-> (x, y, frame) of copy i of a moving picture at step t, from the box's corner; x = -10000 while it is not there (the firmware's
    th_sprite_at)."""
    m = 0xFFFFFFFF
    r = (i + 1) * 2654435761 & m
    r ^= r >> 15
    q = r * 2246822507 & m
    q ^= q >> 13
    a, b = r & 0xFFFF, r >> 16
    bw, bh, sw, sh, kind = w.w, w.h, w.fg, w.bg, w.flags & 15
    tl = w.crit if w.flags & S_TRAIL else 0
    sp, frames = w.aperiod or 1, w.warn & 255
    ph = ((t >> 2 if kind == S_FLOAT else t) + (q >> 8)) & 63
    tri = ph if ph < 32 else 64 - ph
    sway = (tri * 3 >> 3) - 6
    frame = (t // (w.slot or 2) + (q & 7) + (0 if tl else w.warn >> 8 & 255)) % frames
    lane = a % (bh - sh + 1) if bh >= sh else 0
    col = a % (bw - sw + 1) if bw >= sw else 0

    def along(span):
        return ((((b % span) << 4) + t * sp & m) % (span << 4)) >> 4
    if kind == S_SPIN:
        return 0, 0, frame
    if kind == S_BLINK:
        ph = (t + (b >> 2)) % max(24, 4000 // sp)
        if ph >= 3 + 4 * (frames - 1):
            return -10000, 0, 0
        return 0, 0, 0 if ph < 3 else 1 + (ph - 3) // 4
    if kind == S_INFALL:
        period = max(8, 2400 // sp)
        p = (((t + (b >> 2)) % period) << 8) // period                  # how far into the fall, 0 to 255
        if p >= 250:
            return -10000, 0, 0
        r = 256 - (p * p >> 8)                                          # the radius shrinks faster and faster
        ang = (a & 255) + p + (p * p >> 8)                              # and the turning speeds up
        cx, cy = bw // 2, bh // 2
        x = cx + _tdiv(((bw // 2) * r >> 8) * sin256(ang + 64), 127) - sw // 2
        y = cy + _tdiv(((bh // 2) * r >> 8) * sin256(ang), 127) - sh // 2
        return x, y, p * frames >> 8
    if kind == S_PATROL:
        ang = (t * sp >> 5) + (b & 255)
        span = bw - sw if bw >= sw else 0
        return span * (127 + sin256(ang)) // 254, lane + _tdiv(sin256(ang * 3) * 5, 127), frame
    if kind in (S_RIGHT, S_LEFT, S_FLOAT):
        p = along(bw + sw + tl)
        return (bw - p if kind == S_LEFT else p - sw), lane + (sway if kind == S_FLOAT else 0), frame
    if kind in (S_FALL, S_RISE):
        p = along(bh + sh)
        return col + sway, (bh - p if kind == S_RISE else p - sh), frame
    if kind == S_STREAK:
        run = bw + sw
        p = along(run * 3)
        return (bw - p, p * bh // run - sh, frame) if p < run else (-10000, 0, frame)
    return col, lane + (tri >> 3) - 2, frame


@functools.lru_cache(maxsize=8)
def _hidden(boxes):
    """1 for every pixel of the screen that lies in one of the boxes (x, y, w, h)."""
    m = bytearray(WIDTH * HEIGHT)
    for x, y, w, h in boxes:
        x0, x1 = max(0, x), min(WIDTH, x + w)
        if x1 > x0:
            for r in range(max(0, y), min(HEIGHT, y + h)):
                m[r * WIDTH + x0:r * WIDTH + x1] = bytes([1]) * (x1 - x0)
    return bytes(m)


@functools.lru_cache(maxsize=128)
def _sprite_pixels(pic, f, sw, sh, kind, tl, row):
    """One frame of a moving picture: [(x, y, colour, level, its own pixel and not the light left behind)]."""
    pal = [struct.unpack_from("<HB", pic, 4 * i) for i in range(256)]
    pixels = {}
    for dy in range(sh):
        at = FINE_PAL + (f * sh + dy) * sw
        for dx, idx in enumerate(pic[at:at + sw]):
            if idx:
                pixels[sw - 1 - dx if kind == S_LEFT else dx, dy] = (*pal[idx], True)
    for d in range(1, tl + 1):                                           # the light left behind
        for r in (row, row + 1):
            pixels.setdefault((-d if kind == S_RIGHT else sw - 1 + d, r), (pal[255][0], 8 - (d - 1) * 8 // tl, False))
    return [(x, y, *v) for (x, y), v in pixels.items()]


def _sprite(cv, w, ms, boxes):
    """The moving pictures, behind the boxes (x, y, w, h) of the other widgets."""
    sw, sh, kind, frames = w.fg, w.bg, w.flags & 15, w.warn & 255
    tl, row = (w.crit if w.flags & S_TRAIL else 0), w.warn >> 8
    px, hidden, ww, wh = cv.px, _hidden(tuple(boxes)), w.w, w.h
    for k in range(w.dec):
        x, y, f = _sprite_at(w, k, ms // 50)
        if x == -10000:
            continue
        for dx, dy, col, lv, own in _sprite_pixels(w.pic, f, sw, sh, kind, tl, row):
            if 0 <= x + dx < ww and 0 <= y + dy < wh:
                at = (w.y + y + dy) * WIDTH + w.x + x + dx
                if not hidden[at]:
                    top = FINE_SOLID if own else 8
                    px[at] = col if own and lv >= top else _blend(px[at], col, lv, top)


def _motion(cv, w, ms, boxes):
    """The moving dots, behind the boxes (x, y, w, h) of the other widgets."""
    for k in range(w.dec):
        x, y, dw, dh, lvl = _dot(w, k, ms // 50)
        col = w.alt if k & 3 == 3 and w.alt else w.fg
        for py in range(max(0, y), min(w.h, y + dh)):
            for px in range(max(0, x), min(w.w, x + dw)):
                sx, sy = w.x + px, w.y + py
                lv = lvl >> 2 if dw > 2 and px - x in (0, dw - 1) and py - y in (0, dh - 1) else lvl
                if not any(bx <= sx < bx + bw and by <= sy < by + bh for bx, by, bw, bh in boxes):
                    cv.px[sy * WIDTH + sx] = _blend(back_at(*cv.back, sx, sy), col, lv, 8)


_NOT_TEXT = (T_RECT, T_BAR, T_BATTERY_ICON, T_ICON, T_PET, T_SPECTRUM, T_PARA, T_PAGE, T_BACKDROP, T_MOTION, T_SPRITE, T_CYCLE)


def _text_layout(w, s, fonts, system):
    """A text widget -> (text, fg, bg, font, scale, left edge, width), or None when it shows nothing."""
    c = _content(w, s, w.text)
    if c is None:
        return None
    text, fg, tbg = c
    font, scale = (fonts[w.font - 1], w.scale) if 0 < w.font <= MAX_FONTS else system.face(w.font, w.scale, text)
    tw = sum(_glyph_width(font, scale, ch) for ch in text)
    x = w.x
    if w.align == CENTRE:
        x = x - tw // 2 if x > tw // 2 else 0
    elif w.align == RIGHT:
        x = x - tw if x > tw else 0
    return text, fg, tbg, font, scale, x, tw


_last_parsed = (None, None)


def _parsed(img):
    """parse(), kept for the theme that is drawn again and again. For drawing only: nobody may change what it returns."""
    global _last_parsed
    kept = _last_parsed
    if kept[0] is not img:
        kept = _last_parsed = (img, (parse(img), system_of(img)))
    return kept[1]


@functools.lru_cache(4)
def _behind(img):
    """The status page out of focus, for the pages in the look Glass."""
    from . import looks
    return looks.blur(render(img, State()))


def render(theme, state=None, page=0, mask=BUILTIN_ALL, media=None, notif=None, look=0, canvas=False):
    """A Theme or an OZT1 image -> list of 320 x 172 RGB565 values, as the screen draws the whole page. media,
    notif: the pages from the PC (now_playing_page, notifications_page), instead of the built-in ones. look: of the built-in pages (looks.py)."""
    from . import looks
    theme = theme.build() if isinstance(theme, Theme) else theme
    (bg, _, all_widgets, fonts), system = _parsed(theme)
    s = state or State()
    pages = split_pages(all_widgets, bg)
    pc = {2: notif, 3: media}
    for k in builtin_indexes(all_widgets, mask):
        own = parse(pc[k]) if pc.get(k) else (hex565(looks.COLOURS[look]["back"]), 0, looks.builtin(k, look)) if look else (BLACK, 0, _builtin_widgets(k))
        pages.append((own[0], own[2]))                     # the firmware's own pages, last
    bg, widgets = pages[page if 0 <= page < len(pages) else 0]
    back = next(((w.flags, w.pic if w.flags in BACK_BYTES else w.fg, w.bg, w.w) for w in widgets if w.type == T_BACKDROP), (B_SOLID, bg, bg, 2))
    if back[0] == B_MADE and page < len(pages) - len(list(builtin_indexes(all_widgets, mask))):
        back = (B_SOLID, back[1], back[1], 2)              # in a theme it is a plain colour
    if back[0] == B_MADE:
        back = (B_MADE, looks.made(back[3], looks.panels_of(widgets, s), _behind(theme) if back[3] == looks.GLASS else None), 0, 2)
        system = looks.letters()
    global _CYCLE
    cyc = next((w for w in widgets if w.type == T_CYCLE), None)
    _CYCLE = (cyc.fg, cyc.bg, cyc.alt, ((s.ms // 50) * cyc.aperiod >> 5) % cyc.bg) if cyc else None
    cv = _Canvas(bg, back)
    layered = any(w.type in (T_MOTION, T_SPRITE, T_CYCLE) for w in widgets)   # anything moving: drawn first, see-through text over it
    boxes = [(w.x, w.y, w.w, w.h) for w in widgets if w.type in (T_RECT, T_BAR, T_SPECTRUM)]
    boxes += [(w.x, w.y, 29, 14) if w.flags & 1 else (w.x, w.y, 44 * w.scale, 24 * w.scale) for w in widgets if w.type == T_BATTERY_ICON]
    boxes += [(w.x, w.y, 16 * w.scale, 14 * w.scale) for w in widgets if w.type == T_PET]
    boxes += [(w.x, w.y, 96, 96) for w in widgets if w.type == T_ICON]
    if layered:
        for w in widgets:
            if w.type not in _NOT_TEXT and not w.flags & F_TRANS:      # text with a box of its own hides what moves behind it
                lay = _text_layout(w, s, fonts, system)
                if lay:
                    boxes.append((lay[5], w.y, lay[6], (lay[3].height if lay[3] else 8) * lay[4]))
        for w in widgets:
            if w.type == T_MOTION:
                _motion(cv, w, s.ms, boxes)
            elif w.type == T_SPRITE:
                _sprite(cv, w, s.ms, boxes)
        cv.lay = list(cv.px)
        boxes = [(w.x, w.y, w.w, w.h) for w in widgets if w.type in (T_RECT, T_BAR, T_SPECTRUM)] + \
                [(w.x, w.y, 29, 14) if w.flags & 1 else (w.x, w.y, 44 * w.scale, 24 * w.scale) for w in widgets if w.type == T_BATTERY_ICON] + \
                [(w.x, w.y, 16 * w.scale, 14 * w.scale) for w in widgets if w.type == T_PET] + [(w.x, w.y, 96, 96) for w in widgets if w.type == T_ICON]
    for w in widgets:
        if w.type in (T_BACKDROP, T_MOTION, T_SPRITE, T_CYCLE, T_PANEL):
            continue
        if w.type == T_RING:
            looks.ring(cv, w, s)
            continue
        if w.type == T_BAR:
            _bar(cv, w, s)
            continue
        if w.type == T_PARA:
            for i, row in enumerate(w.text.split("\n")):
                x, (font, scale) = w.x, system.face(w.font, w.scale, row)
                for ch in row:
                    _draw_char(cv, font, scale, x, w.y + i * w.h, ch, w.fg, w.bg, bool(w.flags & F_TRANS))
                    x += _glyph_width(font, scale, ch)
            continue
        if w.type == T_SPECTRUM:
            _spectrum(cv, w, s.bands)
            continue
        if w.type == T_RECT:
            vis, col = _animate(w, s.ms, w.fg)
            if w.x < WIDTH and w.y < HEIGHT:
                if vis:
                    cv.fill(w.x, w.y, min(w.w, WIDTH - w.x), min(w.h, HEIGHT - w.y), col)
                else:
                    cv.back_fill(w.x, w.y, w.w, w.h)
            continue
        if w.type == T_BATTERY_ICON:
            _battery_icon(cv, w, s)
            continue
        if w.type == T_PET:
            _pet(cv, w, s)
            continue
        if w.type == T_ICON:
            _icon(cv, w, s)
            continue
        lay = _text_layout(w, s, fonts, system)
        if lay is None:
            continue
        text, fg, tbg, font, scale, x, tw = lay
        for ch in text:
            _draw_char(cv, font, scale, x, w.y, ch, fg, tbg, bool(w.flags & F_TRANS), bool(w.flags & F_OUTLINE))
            x += _glyph_width(font, scale, ch)
        boxes.append((x - tw, w.y, tw, (font.height if font else 8) * scale))
    if not layered:
        for w in widgets:
            if w.type == T_MOTION:
                _motion(cv, w, s.ms, boxes)
    _CYCLE = None
    return cv if canvas else cv.px


def scene(theme, keep=lambda w: True):
    """Only the picture of the status page: background, colour cycling and the moving dots and pictures that keep(widget) wants, without clock and
    text. -> a function ms -> 320 x 172 RGB565 values."""
    theme = theme.build() if isinstance(theme, Theme) else theme
    bg, _, widgets, _f = parse(theme)
    bg, widgets = split_pages(widgets, bg)[0]
    back = next(((w.flags, w.pic if w.flags in BACK_BYTES else w.fg, w.bg, w.w) for w in widgets if w.type == T_BACKDROP), (B_SOLID, bg, bg, 2))
    cyc = next((w for w in widgets if w.type == T_CYCLE), None)

    def at(ms):
        global _CYCLE
        _CYCLE = (cyc.fg, cyc.bg, cyc.alt, ((ms // 50) * cyc.aperiod >> 5) % cyc.bg) if cyc else None
        try:
            cv = _Canvas(bg, back)
            for w in widgets:
                if w.type in (T_MOTION, T_SPRITE) and keep(w):
                    (_motion if w.type == T_MOTION else _sprite)(cv, w, ms, [])
            return cv.px
        finally:
            _CYCLE = None
    return at


# RGB565 -> RGB888 as byte tables, so to_image works on whole rows of bytes (about 10 times faster than a loop per pixel). Each
# value is the same as (v >> 11) << 3 | v >> 14, ((v >> 5) & 63) << 2 | ((v >> 5) & 63) >> 4, (v & 31) << 3 | (v & 31) >> 2.
_TO_R = bytes((h >> 3) << 3 | h >> 6 for h in range(256))                # from the high byte
_TO_B = bytes((lo & 31) << 3 | (lo & 31) >> 2 for lo in range(256))      # from the low byte
_G_HI = bytes((h & 7) << 3 for h in range(256))                           # green: 3 bits of the high byte ...
_G_LO = bytes(lo >> 5 for lo in range(256))                               # ... and 3 of the low byte
_TO_G = bytes((g & 63) << 2 | (g & 63) >> 4 for g in range(256))


def to_image(px):
    import array
    import sys
    from PIL import Image
    raw = array.array("H", px)
    if sys.byteorder != "little":
        raw.byteswap()
    raw = raw.tobytes()
    lo, hi = raw[0::2], raw[1::2]
    n = len(lo)
    # the two green parts never overlap (at most 56 + 7), so adding them as one big number adds them byte by byte
    g = (int.from_bytes(hi.translate(_G_HI), "big") + int.from_bytes(lo.translate(_G_LO), "big")).to_bytes(n, "big").translate(_TO_G)
    out = bytearray(3 * n)
    out[0::3], out[1::3], out[2::3] = hi.translate(_TO_R), g, lo.translate(_TO_B)
    return Image.frombytes("RGB", (WIDTH, HEIGHT), bytes(out))


# ---------------------------------------------------------------- options, presets and layout

DEFAULT_OPTIONS = {
    "layout": {},                                    # edits of single widgets (apply_layout); always replaced, never changed in place
    "x_items": {},   # "Show items" switches the user has set: they hold for every theme (x_: kept when a preset is chosen); replaced, never changed in place
    "x_theme": "",   # the "My: ..." theme file in use, "" = none
    "x_look": {},    # per "My: ..." theme, the look controls the user has changed; replaced, never changed in place
    "bg": "#000000", "clock": "#ffff00", "accent": "#00ffff", "text": "#ffffff", "dim": "#808080",
    "caps": "#ffff00", "charging": "#00ff00", "low": "#ff0000",
    "hour12": False, "seconds": True, "ampm": False,
    "clock_scale": 6, "show_conn": True, "show_battery_text": True, "show_battery_icon": True,
    "show_layer": True, "show_os": True, "show_caps": True, "show_date": False, "show_weekday": False,
    "date_format": 0, "start_page": 0, "label": "", "page_system": False, "live_feed": True, "feed_host": "1.1.1.1",
    "bp_system": True, "bp_weather": True, "bp_notif": True, "bp_media": True, "bp_timer": True, "bp_pet": True, "bp_spectrum": False, "bp_calendar": False, "bp_layers": False, "bp_links": False,     # built-in screen pages (the spectrum only when asked for)
    "bp_look": 1,            # the look of the screen's own pages: 0 classic, 1 glass, 2 calm (looks.py)
    "x_sys_look": 1,         # settings that know the looks (own_page_to_look has run once for the older ones)
    "bp_menu": 0,            # the look of the page menu on the screen: 0 list, 1 knob (screenextras.pages_frame)
    "bp_icons": 0,           # its signs: 0 lines, 1 lines in colour, 2 lines on glass, 3 none, 4 coloured tiles
    "x_weather": True, "x_notif": True, "x_notif_banner": False, "x_media": True, "x_city": "", "toast_layer": False, "toast_battery": True,
    "sys_bg": "#000000", "sys_label": "#808080", "sys_text": "#ffffff", "sys_good": "#00ff00", "sys_warn": "#ffff00", "sys_bad": "#ff0000",
    "sys_track": "#202428",      # system monitor page: background, row names, numbers, normal / warning / critical, empty part of the bars
    "sp_c1": "#00ff00", "sp_c2": "#ffff00", "sp_c3": "#ff0000",      # spectrum page: low, middle and top of the bars
    "np_artist": True, "np_rows": True, "np_elapsed": True, "np_left": False, "np_time_size": 2, "np_bar": True, "np_cover": True,
    "np_c1": "#00ffff", "np_c2": "#ffffff", "np_c3": "#ffffff", "np_c4": "#00ff00",     # now playing: artist, song, time, line
    "np_c5": "#ffffff", "np_c6": "#202428", "np_bg": "#000000",     # time left, empty part of the line, background
    "design": "", "motion": True, "text_size": 1, "big_clock": True,    # a picture design (designs.py) for the status page, "" = none; its moving dots
    "spot_top": "", "spot_mid": "", "spot_low": "",     # extra values on the status page (SPOTS), "" = nothing
    "nt_show": 2, "nt_hide": "",     # notifications: 0 app only, 1 and sender, 2 and message (the default); apps to leave out, comma separated
    "opt_ver": 2,            # set by versions whose options column scrolls (theme_tab)
    "clock_font": "", "clock_font_px": 56, "text_font": "", "text_font_px": 22, "font_bpp": 4,
    # background of every page: kind (B_*), its two colours and period in pixels; "" = the plain bg colour
    "back_kind": 0, "back_c1": "#000000", "back_c2": "#101828", "back_period": 8,
    # animations: kind (A_*) and cycle length in tenths of a second; the clock pulses towards "clock_alt"
    "clock_anim": 0, "clock_anim_t": 20, "clock_alt": "#ffffff",
    "text_anim": 0, "text_anim_t": 10,
    "bars": False, "bars_anim": 0, "bars_anim_t": 30, "bars_c1": "#00ffff", "bars_c2": "#ff00ff",
    # fonts a preset likes, tried in order (file names in the usual font folders); none found = built-in font
    "clock_font_try": "", "text_font_try": "",
    "screen_font": "",       # the letters of the whole screen: "" = Ubuntu, "own" = each look its own, "pixel", or a font file
    "font_soft": 0,          # 0 as the font is drawn, 1 to 3 rounder and softer
}

PRESETS = {
    "Classic": {},
    "Minimal": {"clock": "#ffffff", "seconds": False, "clock_scale": 8, "show_conn": False, "show_battery_icon": False,
                "show_layer": False, "show_os": False, "dim": "#606060"},
    "Big clock": {"clock_scale": 8, "seconds": False, "clock": "#ffffff", "show_os": False},
    "Day planner": {"show_date": True, "show_weekday": True, "seconds": False, "clock_scale": 7, "date_format": 1,
                    "clock": "#ffffff", "accent": "#ffa500", "dim": "#9a9a9a"},
    "Night": {"clock": "#c06000", "accent": "#803000", "text": "#a05000", "dim": "#502800", "caps": "#c06000",
              "charging": "#408000", "low": "#a00000"},
    "Ocean": {"bg": "#001428", "clock": "#40d0ff", "accent": "#ffffff", "text": "#a0e0ff", "dim": "#80c0e0",
              "caps": "#ffd040", "back_kind": B_VGRADIENT, "back_c1": "#001428", "back_c2": "#0a5a78",
              "clock_font_try": "segoeuisl.ttf,segoeuil.ttf,segoeui.ttf,arial.ttf", "clock_font_px": 60,
              "text_font_try": "segoeui.ttf,arial.ttf", "text_font_px": 22, "seconds": False,
              "clock_anim": A_PULSE, "clock_anim_t": 60, "clock_alt": "#ffffff"},
    "Neon": {"bg": "#05000f", "clock": "#ff40ff", "accent": "#40ffff", "text": "#d0b0ff", "dim": "#9060d0",
             "caps": "#ffff40", "charging": "#40ff90", "back_kind": B_GRID, "back_c1": "#07001a", "back_c2": "#26085a",
             "back_period": 16, "clock_font_try": "bahnschrift.ttf,segoeuib.ttf,arialbd.ttf", "clock_font_px": 58,
             "text_font_try": "bahnschrift.ttf,segoeui.ttf,arial.ttf", "text_font_px": 22, "seconds": False,
             "clock_anim": A_PULSE, "clock_anim_t": 20, "clock_alt": "#40ffff",
             "bars": True, "bars_c1": "#ff00ff", "bars_c2": "#00ffff", "bars_anim": A_PULSE, "bars_anim_t": 20},
    "Sunset": {"bg": "#5b1e8c", "clock": "#ffffff", "accent": "#ffe0a0", "text": "#fff0d8", "dim": "#ffd0a0",
               "caps": "#ffffff", "back_kind": B_HGRADIENT, "back_c1": "#ff5e3a", "back_c2": "#5b1e8c",
               "clock_font_try": "ubuntu-m.ttf,gadugib.ttf,seguisb.ttf,arialbd.ttf", "clock_font_px": 58, "font_soft": 1,
               "text_font_try": "ubuntu-r.ttf,gadugi.ttf,segoeui.ttf,arial.ttf", "text_font_px": 22, "seconds": False,
               "hour12": True, "ampm": True, "show_date": True, "show_weekday": True, "date_format": 3},
    "Arcade": {"bg": "#100020", "clock": "#ffe000", "accent": "#ff4080", "text": "#ffffff", "dim": "#c080ff",
               "caps": "#ff4080", "back_kind": B_CHECKER, "back_c1": "#12002a", "back_c2": "#1c0040", "back_period": 12,
               "clock_font_try": "impact.ttf,ariblk.ttf,arialbd.ttf", "clock_font_px": 60,
               "text_font_try": "impact.ttf,ariblk.ttf,arialbd.ttf", "text_font_px": 20, "seconds": False,
               "clock_anim": A_RAINBOW, "clock_anim_t": 40,
               "bars": True, "bars_c1": "#ff4080", "bars_c2": "#ffe000", "bars_anim": A_RAINBOW, "bars_anim_t": 30},
    "Terminal": {"bg": "#000000", "clock": "#20ff20", "accent": "#20ff20", "text": "#20ff20", "dim": "#109010",
                 "caps": "#20ff20", "charging": "#a0ff20", "seconds": True, "back_kind": B_SCANLINES, "back_c1": "#000000",
                 "back_c2": "#001a00", "back_period": 2,
                 "clock_font_try": "consolab.ttf,lucon.ttf,cour.ttf", "clock_font_px": 54,
                 "text_font_try": "consola.ttf,lucon.ttf,cour.ttf", "text_font_px": 22,
                 "text_anim": A_TYPE, "text_anim_t": 40},
    "Blueprint": {"bg": "#0a2a5e", "clock": "#ffffff", "accent": "#a0d0ff", "text": "#d8ecff", "dim": "#80b0e8",
                  "caps": "#ffff80", "back_kind": B_GRID, "back_c1": "#0a2a5e", "back_c2": "#164a96", "back_period": 20,
                  "clock_font_try": "consolab.ttf,lucon.ttf,cour.ttf", "clock_font_px": 56,
                  "text_font_try": "consola.ttf,lucon.ttf,cour.ttf", "text_font_px": 22, "seconds": False,
                  "show_date": True, "date_format": 1},
    "Pop": {"bg": "#200040", "clock": "#ffffff", "accent": "#ffd000", "text": "#ffffff", "dim": "#e0b0ff",
            "caps": "#ffd000", "back_kind": B_DOTS, "back_c1": "#2a0058", "back_c2": "#6a22c0", "back_period": 10,
            "clock_font_try": "comicbd.ttf,comic.ttf,arialbd.ttf", "clock_font_px": 58,
            "text_font_try": "comicbd.ttf,comic.ttf,arialbd.ttf", "text_font_px": 22, "seconds": False,
            "clock_anim": A_BLINK, "clock_anim_t": 20, "show_date": True, "date_format": 3},
}


def options(preset="Classic", **over):
    o = dict(DEFAULT_OPTIONS)
    o.update(PRESETS.get(preset, {}))
    o.update(over)
    return o


_FONT_INDEX = {}


def find_font(names) -> str:
    """The first of the comma separated file names (e.g. "bahnschrift.ttf,segoeuib.ttf") found among the installed fonts,
    or "". Fonts are not shipped with OpenZoom: a preset that wants one only uses it if it is on this PC."""
    if not _FONT_INDEX:
        for name, path in installed_fonts().items():
            _FONT_INDEX.setdefault(os.path.basename(path).lower(), path)
        _FONT_INDEX["."] = ""
    for n in [x.strip().lower() for x in str(names).split(",") if x.strip()]:
        if n in _FONT_INDEX:
            return _FONT_INDEX[n]
    return ""


def look_font(o, names) -> str:
    """The font file for a look that would like one of `names`: by the option screen_font. "" = the system letters."""
    want = o.get("screen_font", "")
    if want == "own":
        return find_font(names)
    if want == "pixel":
        return ""
    return want if want and os.path.isfile(want) else sysfont.bundled(names)


def system_font(o) -> "sysfont.SystemFont":
    """The letters of everything without a font of its own, by the option screen_font."""
    want = o.get("screen_font", "")
    return sysfont.PIXELS if want == "pixel" else sysfont.from_file(want) if want not in ("", "own") and os.path.isfile(want) else sysfont.default()


def _face(o, which):
    """-> (Font or None, font id or 0) for 'clock' or 'text' from the options."""
    path, px = o[which + "_font"], int(o[which + "_font_px"])
    if not path and o.get(which + "_font_try"):
        path = look_font(o, o[which + "_font_try"])
    if not path:
        return None
    return font_from_file(path, px, int(o["font_bpp"]), soft=int(o.get("font_soft", 0)))


def system_page(o: dict, bg: int, font: int = 0, line: int = 24) -> list:
    """The widgets of a system monitor page (started by a page marker): CPU and GPU temperature and load, memory, fans
    and disk. font = the theme's text font id (0 = built-in at scale 3), line = its height in pixels."""
    o = {**DEFAULT_OPTIONS, **o}
    bg = hex565(o["sys_bg"])                                         # the page has its own colours (Screen Theme > System monitor page)
    dim, text = hex565(o["sys_label"]), hex565(o["sys_text"])
    good, warn, bad = hex565(o["sys_good"]), hex565(o["sys_warn"]), hex565(o["sys_bad"])
    track = hex565(o["sys_track"])
    sc = 1 if font else 3
    ws = [Widget(T_PAGE, fg=bg)]
    pitch = min(34, (HEIGHT - 8 - line) // 5)             # six rows: CPU, GPU, RAM, FAN, SSD and the download speed
    y0 = 6 + max(0, (24 - line) // 2)

    def label(row, name):
        ws.append(Widget(T_TEXT, 6, y0 + pitch * row, font, sc, LEFT, fg=dim, bg=bg, text=name))

    def val(x, row, slot, unit="", warn_at=0, crit_at=0, colour=None, dec=0):
        ws.append(Widget(T_VALUE, x, y0 + pitch * row, font, sc, LEFT, fg=colour or text, bg=bg, alt=warn, alt2=bad,
                         slot=SLOTS[slot], dec=dec, warn=warn_at, crit=crit_at, text=unit))

    def bar(x, row, slot, warn_at=0, crit_at=0):
        h = 14
        ws.append(Widget(T_BAR, x, y0 + pitch * row + max(0, (line - h) // 2), w=316 - x, h=h, fg=good, bg=track,
                         alt=warn, alt2=bad, slot=SLOTS[slot], warn=warn_at, crit=crit_at))
    label(0, "CPU")
    val(76, 0, "cpu_temp", "C", warn_at=65, crit_at=80, colour=good)
    val(156, 0, "cpu_load", "%")
    bar(236, 0, "cpu_load", 70, 90)
    label(1, "GPU")
    val(76, 1, "gpu_temp", "C", warn_at=65, crit_at=80, colour=good)
    val(156, 1, "gpu_load", "%")
    bar(236, 1, "gpu_load", 70, 90)
    label(2, "RAM")
    val(76, 2, "ram_pct", "%")
    bar(156, 2, "ram_pct", 75, 90)
    label(3, "FAN")
    val(76, 3, "cpu_fan")
    val(156, 3, "gpu_fan")
    label(4, "SSD")
    val(76, 4, "disk_pct", "%")
    bar(156, 4, "disk_pct", 85, 95)
    label(5, "NET")
    val(76, 5, "net_down", " MB/S", dec=1)                  # the internet download speed (0.1 MB/s units, one decimal)
    return ws


# What the free places of the status page can show: name -> (value slot, text after the number, a shorter one, widest number)
SPOTS = {"Weather temperature": ("wx_temp", DEGREE + "C", "", "-20"), "Weather, feels like": ("wx_feels", DEGREE + "C FEELS", DEGREE + "C", "-20"),
         "Weather, high today": ("wx_hi", DEGREE + "C HIGH", DEGREE + "C", "-20"), "Weather, low today": ("wx_lo", DEGREE + "C LOW", DEGREE + "C", "-20"),
         "Humidity outside": ("wx_hum", "% HUM", "%", "100"), "Notifications": ("notif_count", " Alerts", "", "99"),
         "CPU temperature": ("cpu_temp", DEGREE + "C CPU", DEGREE + "C", "100"), "GPU temperature": ("gpu_temp", DEGREE + "C GPU", DEGREE + "C", "100"),
         "CPU load": ("cpu_load", "% CPU", "%", "100"), "GPU load": ("gpu_load", "% GPU", "%", "100"), "Memory used": ("ram_pct", "% RAM", "%", "100"),
         "Download speed": ("net_down", " MB/S", "", "88.8"), "Typing speed": ("wpm", " WPM", "", "188")}
SPOT_KEYS = ("spot_top", "spot_mid", "spot_low")


def _spot(name, left, right, y, wide, fid, scale, fg, bg):
    """The widget for SPOTS[name] between the pixels left and right of a row: in the middle of the screen if it fits there,
    else in the middle of the gap; with the shorter text if the long one does not fit. None: no room."""
    name = "Download speed" if name == "Ping" else name           # the ping spot became the download speed
    if name not in SPOTS:
        return None
    slot, long, short, widest = SPOTS[name]
    for unit in (long, short):
        w = wide(widest + unit)(scale)
        if unit and w <= right - left:
            x = 160 if left <= 160 - w // 2 and 160 + w // 2 <= right else (left + right) // 2
            return Widget(T_VALUE, x, y, fid, scale, CENTRE, fg=fg, bg=bg, slot=SLOTS[slot], text=unit, dec=1 if slot == "net_down" else 0)
    return None


def _design(o):
    """-> designkit.build's (Theme, spots without room), or None: no design, or one this version does not know."""
    if not o.get("design"):
        return None
    from . import designkit, designs                        # noqa: F401  (designs fills DESIGNS)
    return designkit.build(o) if o["design"] in designkit.DESIGNS else None


def spots_without_room(o: dict) -> list:
    """The spot_ options that are set but do not fit beside what else is in their row."""
    made = _design(o)
    if made:
        return made[1]
    have = [w.slot for w in split_pages(theme_from_options(o).widgets, 0)[0][1] if w.type == T_VALUE]
    out = []
    for k in SPOT_KEYS:
        if o.get(k) in SPOTS:
            slot = SLOTS[SPOTS[o[k]][0]]
            if slot in have:
                have.remove(slot)
            else:
                out.append(k)
    return out


def theme_from_options(o: dict) -> Theme:
    """The options (see DEFAULT_OPTIONS) -> a Theme. With no custom font and the Classic options the result draws
    exactly what the screen shows without a theme. o["layout"] moves, resizes, recolours or hides single widgets (apply_layout)."""
    th = _from_options(o)
    system = system_font(o)
    th.system = sysfont.PIXEL if system is sysfont.PIXELS else None if system is sysfont.default() else system
    apply_layout(th, o.get("layout"))
    return th


# ---------------------------------------------------------------- the layout editor: single widgets of a finished theme
_FIXED = (T_PAGE, T_BACKDROP, T_MOTION, T_SPRITE, T_CYCLE)         # never listed or moved: page markers and backgrounds


def layout_items(theme: "Theme") -> list:
    """The movable widgets of a theme, in drawing order: [{"key", "page", "name", "text", "x", "y", "scale", "fg", "w", "h"}].
    key = "p<page>:<type>:<number among the widgets of that type on the page>", stable while the theme's options do not change."""
    out, page, seen = [], 0, {}
    for w in theme.widgets:
        if w.type == T_PAGE:
            page += 1
            seen = {}
            continue
        if w.type in _FIXED:
            continue
        n = seen[w.type] = seen.get(w.type, 0) + 1
        out.append({"key": "p%d:%d:%d" % (page, w.type, n), "page": page, "name": T_NAMES.get(w.type, "widget"), "text": w.text,
                    "x": w.x, "y": w.y, "scale": w.scale, "fg": to_hex(w.fg), "w": w.w, "h": w.h, "type": w.type})
    return out


def clean_layout(layout) -> dict:
    """Only well-formed entries survive: x 0..319, y 0..171, scale 1..8, fg '#rrggbb', hide a bool."""
    out = {}
    for key, v in (layout if isinstance(layout, dict) else {}).items():
        if not isinstance(key, str) or not isinstance(v, dict):
            continue
        e = {}
        for k, lo, hi in (("x", 0, WIDTH - 1), ("y", 0, HEIGHT - 1), ("scale", 1, 8)):
            try:
                if k in v:
                    e[k] = max(lo, min(hi, int(v[k])))
            except (TypeError, ValueError):
                pass
        if isinstance(v.get("fg"), str) and len(v["fg"].lstrip("#")) == 6:
            try:
                hex565(v["fg"])
                e["fg"] = v["fg"]
            except (ThemeError, ValueError):
                pass
        if v.get("hide") is True:
            e["hide"] = True
        if e:
            out[key] = e
    return out


def apply_layout(theme: "Theme", layout) -> None:
    """Applies the edits of `layout` (see layout_items) to the widgets of `theme` in place; unknown keys are ignored."""
    lay = clean_layout(layout)
    if not lay:
        return
    keep, page, seen = [], 0, {}
    for w in theme.widgets:
        if w.type == T_PAGE:
            page += 1
            seen = {}
            keep.append(w)
            continue
        if w.type in _FIXED:
            keep.append(w)
            continue
        n = seen[w.type] = seen.get(w.type, 0) + 1
        e = lay.get("p%d:%d:%d" % (page, w.type, n))
        if e:
            if e.get("hide"):
                continue
            w.x, w.y, w.scale = e.get("x", w.x), e.get("y", w.y), e.get("scale", w.scale)
            if "fg" in e:
                w.fg = hex565(e["fg"])
        keep.append(w)
    theme.widgets = keep


def own_system_page(o: dict) -> bool:
    """The theme needs a system monitor page of its own: asked for, or coloured (the screen's built-in one has fixed colours)."""
    return bool(o.get("page_system")) or bool(o.get("bp_system", True)) and any(
        str(o.get(k, v)).lower() != v for k, v in DEFAULT_OPTIONS.items() if k.startswith("sys_"))


def own_page_to_look(o: dict) -> bool:
    """A look is chosen, and the theme brings a system page in the usual colours: that page cannot follow the look, so the screen's own one takes its
    place. A page in the user's colours stays. -> True: changed, and the theme has to be sent again (the page is part of it)."""
    if not o.get("bp_look") or not o.get("page_system") or own_system_page({**o, "page_system": False, "bp_system": True}):
        return False
    o.update(page_system=False, bp_system=True)
    return True


def with_system_colours(img: bytes, o: dict) -> bytes:
    """A finished theme file with a system monitor page in the user's colours added. Unchanged if the colours are the usual
    ones, the file has such a page already, or there is no room for one."""
    if not own_system_page({**o, "page_system": False}):
        return img
    try:
        bg, start, widgets, fonts = parse(img)
        if has_live_widgets(widgets):
            return img
        while fonts and fonts[-1] is None:       # unused font slots
            fonts.pop()
        return Theme(bg, start, widgets + system_page(o, bg), fonts).build()
    except ThemeError:
        return img


def _from_options(o: dict) -> Theme:
    made = _design(o)
    if made:
        th = made[0]
        if own_system_page(o):
            f, fid = (_face(o, "text"), len(th.fonts) + 1) if len(th.fonts) < MAX_FONTS else (None, 0)
            th.fonts += [f] if f else []
            page = system_page(o, hex565(o["bg"]), fid if f else 0, f.height if f else 24)
            for w in page:
                if w.type in (T_TEXT, T_VALUE, T_STRING):
                    w.flags |= F_TRANS
            page.insert(1, Widget(T_BACKDROP, w=int(o["back_period"]), fg=hex565(o["back_c1"]), bg=hex565(o["back_c2"]), flags=int(o["back_kind"])))
            th.widgets += page
        return th
    fonts, ids, system = [], {}, system_font(o)
    for which in ("clock", "text"):
        f = _face(o, which)
        if f:
            fonts.append(f)
            ids[which] = len(fonts)
        else:
            ids[which] = 0
    bg, clock, accent, text, dim = (hex565(o[k]) for k in ("bg", "clock", "accent", "text", "dim"))
    caps, charging, low = hex565(o["caps"]), hex565(o["charging"]), hex565(o["low"])
    tf, cf = ids["text"], ids["clock"]
    tfont = fonts[tf - 1] if tf else None
    cfont = fonts[cf - 1] if cf else None
    # heights of what is drawn: built-in text is 8 px a row times its scale
    small_scale, conn_scale = 3, 4
    small_h = tfont.height if tfont else 8 * small_scale
    conn_h = tfont.height if tfont else 8 * conn_scale
    # the clock must fit the screen's width: characters in "13:07:09", "13:07", "1:07 PM" ...
    chars = 5 + (3 if o["seconds"] else 0) + (3 if o["hour12"] and o["ampm"] else 0)
    cs = 1 if cfont else max(1, min(int(o["clock_scale"]), 8, WIDTH // (6 * chars)))
    clock_h = (cfont.height if cfont else 8) * cs
    ss = 1 if tfont else small_scale
    cns = 1 if tfont else conn_scale
    ws = []
    top = 8
    back_kind = int(o["back_kind"])
    if back_kind:
        ws.append(Widget(T_BACKDROP, w=int(o["back_period"]), fg=hex565(o["back_c1"]), bg=hex565(o["back_c2"]), flags=back_kind))
    if o["bars"]:
        bc1, bc2 = hex565(o["bars_c1"]), hex565(o["bars_c2"])
        for by_ in (0, HEIGHT - 4):
            ws.append(Widget(T_RECT, 0, by_, w=WIDTH, h=4, fg=bc1, alt=bc2, anim=int(o["bars_anim"]), aperiod=int(o["bars_anim_t"])))
    if o["show_conn"]:
        ws.append(Widget(T_CONN, 8, top, tf, cns, LEFT, fg=accent, bg=bg))
    if o["show_battery_text"]:
        ws.append(Widget(T_BATTERY, 260 if o["show_battery_icon"] else 312, 12 if not tfont else top + max(0, (24 - small_h) // 2),
                         tf, ss, RIGHT, fg=text, bg=bg, alt=charging, alt2=low))
    if o["show_battery_icon"]:
        ws.append(Widget(T_BATTERY_ICON, 268, 12, 0, 1, LEFT, fg=text, bg=bg, alt=charging, alt2=low))
    def wide(*texts):                            # the widest of the texts a row's neighbour can show
        return lambda sc: max(sum(_glyph_width(tfont, sc, c) for c in t) if tfont else system.width(t, 0, sc) for t in texts)
    gap, vs = 8, 1 if tfont else 2               # free pixels around a value; its scale (the built-in font one size smaller)
    lift = 0 if tfont else 4
    months = [_MONTHS[i:i + 3] for i in range(0, 36, 3)]
    bat = (260 if o["show_battery_icon"] else 312) - wide("100%")(ss) if o["show_battery_text"] else 268 if o["show_battery_icon"] else 320
    spots = [_spot(o["spot_top"], (8 + wide("2.4G", "USB", "BT2")(cns) if o["show_conn"] else 0) + gap, bat - gap,
                   12 + lift if not tfont else top + max(0, (24 - small_h) // 2), wide, tf, vs, text, bg)]
    band_top, band_bottom = 44, 132
    if o["spot_mid"] in SPOTS:
        days = wide(*[_DAYS[i:i + 3] for i in range(0, 21, 3)])(ss) + 8 if o["show_weekday"] else 0
        date = wide(*(["28 " + m for m in months] if int(o["date_format"]) & 3 == 3 else ["2028-08-28"]))(ss) + 8 if o["show_date"] else 0
        spots.append(_spot(o["spot_mid"], days + gap, WIDTH - date - gap, 112 + lift, wide, tf, vs, text, bg))
    if o["show_date"] or o["show_weekday"] or spots[-1] is not None and len(spots) > 1:
        band_bottom = 110
        dy = 112
        if o["show_weekday"]:
            ws.append(Widget(T_WEEKDAY, 8, dy, tf, ss, LEFT, fg=dim, bg=bg))
        if o["show_date"]:
            ws.append(Widget(T_DATE, 312, dy, tf, ss, RIGHT, fg=dim, bg=bg, flags=int(o["date_format"]) & 3))
    flags = (TIME_SECONDS if o["seconds"] else 0) | (TIME_12H if o["hour12"] else 0) | (TIME_AMPM if o["hour12"] and o["ampm"] else 0)
    cy = band_top + max(0, (band_bottom - band_top - clock_h) // 2)
    ws.append(Widget(T_TIME, 160, cy, cf, cs, CENTRE, fg=clock, bg=bg, flags=flags, alt=hex565(o["clock_alt"]),
                     anim=int(o["clock_anim"]), aperiod=int(o["clock_anim_t"])))
    by = HEIGHT - 8 - small_h
    if o["label"]:
        ws.append(Widget(T_TEXT, 160, by, tf, ss, CENTRE, fg=dim, bg=bg, text=o["label"][:TEXT_MAX]))
    elif o["show_layer"]:
        ws.append(Widget(T_LAYER, 8, by, tf, ss, LEFT, fg=dim, bg=bg, text="LAYER "))
    if o["show_caps"]:
        ws.append(Widget(T_CAPS, 136 if not tfont else 150, by, tf, ss, LEFT, fg=BLACK, bg=bg, alt=caps))
    if o["spot_low"] in SPOTS and not o["label"]:
        low_left = 8 + wide("LAYER 8")(ss) if o["show_layer"] else 0
        if o["show_caps"]:                       # the badge moves beside the layer
            low_left = max(8, low_left + gap)
            caps_w = ws[-1]
            caps_x, low_left = low_left, low_left + wide("CAPS")(ss)
        spots.append(_spot(o["spot_low"], low_left + gap, (312 - wide("WIN", "MAC")(ss) if o["show_os"] else 320) - gap, by + lift, wide, tf, vs, text, bg))
        if o["show_caps"] and spots[-1]:
            caps_w.x = caps_x
    ws += [w for w in spots if w]
    if o["show_os"]:
        ws.append(Widget(T_OS, 312, by, tf, ss, RIGHT, fg=dim, bg=bg))
    if int(o["text_anim"]):                     # the text widgets that carry a name (connection, layer, label)
        for w in ws:
            if w.type in (T_CONN, T_LAYER, T_TEXT, T_OS):
                w.anim, w.aperiod = int(o["text_anim"]), int(o["text_anim_t"])
                w.alt = w.alt or accent
    if own_system_page(o):
        ws += system_page(o, bg, tf, small_h if tfont else 24)
    if back_kind:                                # text shows the background through instead of a box of its own
        for w in ws[1:] if ws and ws[0].type == T_BACKDROP else ws:
            if w.type in (T_TEXT, T_CONN, T_BATTERY, T_TIME, T_DATE, T_WEEKDAY, T_LAYER, T_OS, T_VALUE, T_STRING, T_WEEK):
                w.flags |= F_TRANS
            elif w.type == T_CAPS:
                w.flags |= F_BACKERASE
        # the system page repeats the background (a page of its own has none unless it says so)
        extra = []
        for i, w in enumerate(ws):
            if w.type == T_PAGE:
                extra.append((i + 1, Widget(T_BACKDROP, w=int(o["back_period"]), fg=hex565(o["back_c1"]), bg=hex565(o["back_c2"]), flags=back_kind)))
        for i, w in reversed(extra):
            ws.insert(i, w)
    return Theme(bg, int(o["start_page"]), ws, fonts)


# ---------------------------------------------------------------- fonts installed on this PC

def installed_fonts() -> dict:
    """{display name: path} of the TrueType/OpenType fonts found in the usual folders."""
    dirs = []
    if os.name == "nt":
        dirs += [os.path.join(os.path.expanduser("~"), "OpenZoom", "fonts"),          # fonts put here are found first
                 os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"),
                 os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts")]
    else:
        dirs += [os.path.join(os.path.expanduser("~"), "OpenZoom", "fonts"), "/usr/share/fonts", "/usr/local/share/fonts", os.path.expanduser("~/.fonts"),
                 os.path.expanduser("~/.local/share/fonts"), "/Library/Fonts", os.path.expanduser("~/Library/Fonts")]
    found = {}
    for d in dirs:
        for root, _, files in os.walk(d) if d and os.path.isdir(d) else ():
            for fn in files:
                if fn.lower().endswith((".ttf", ".otf")):
                    found.setdefault(os.path.splitext(fn)[0], os.path.join(root, fn))
    return dict(sorted(found.items(), key=lambda kv: kv[0].lower()))


def save_options(o: dict, path: str):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(o, f, indent=1)


def load_options(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    return options(**{k: v for k, v in d.items() if k in DEFAULT_OPTIONS})
