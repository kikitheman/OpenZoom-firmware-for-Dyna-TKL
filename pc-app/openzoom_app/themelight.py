"""The keyboard lighting effect "Theme picture": the theme's picture with every LED as one pixel. The app works out a short loop of LED frames
from the theme's own background and motion and sends it with the theme; the keyboard stores and plays it (zd_themelight.c), without the PC."""
import zlib

from . import screentheme as T

LOOP_MS = 16000
FRAMES, FRAMES_RADIO = 64, 32   # frames in the loop; fewer over Bluetooth, where each report takes much longer. The keyboard fades between them
JOIN = 4                        # frames that blend the end of the loop into its start
FLAKES, STARS = 12, 6           # falling dots and twinkling or drifting ones shown at most: 42 snowflakes would light half of the keys at once
KEY_W, KEY_H = T.WIDTH / 18, T.HEIGHT / 6   # what one key covers of the screen's picture
LINEAR = [round(255 * (v / 255) ** 2.2) for v in range(256)]    # LEDs are linear: without this the dark parts of a picture glow grey
# The place of each LED (0..99, keyboard.json): keys row by row, then the light strip on the left.
_ROWS = [(12, (0, 16, 29, 42, 55, 71, 84, 97, 110, 126, 139, 152, 165, 181, 198, 211, 224)),
         (25, (0, 12, 25, 38, 51, 64, 77, 90, 103, 116, 129, 142, 155, 168, 181, 198, 211, 224)),
         (38, (6, 19, 32, 45, 58, 71, 84, 97, 110, 123, 136, 149, 162, 175, 198, 211, 224)),
         (51, (9, 22, 35, 48, 61, 74, 87, 100, 113, 126, 139, 152, 165)),
         (64, (16, 22, 29, 42, 55, 68, 81, 94, 107, 120, 133, 146, 165, 185, 211)),
         (76, (3, 16, 32, 48, 87, 107, 142, 155, 168, 198, 211, 224))]
LEDS = [(x, y) for y, xs in _ROWS for x in xs] + [(3, 73), (16, 57), (9, 64), (19, 54), (12, 60), (6, 67), (6, 70), (0, 76)]


def _box(x, y):
    """The part of the screen's picture that one LED shows: the keyboard's area laid over the whole picture. It looks at the middle of
    the key only, so that small shapes keep their edges."""
    w, h = KEY_W, KEY_H
    cx, cy = (x + 6.5) / 237 * T.WIDTH, (y - 5.6) / 76.8 * T.HEIGHT
    cx, cy = min(max(cx, w / 2), T.WIDTH - w / 2), min(max(cy, h / 2), T.HEIGHT - h / 2)
    return cx - w / 4, cy - h / 4, cx + w / 4, cy + h / 4


_BOXES = [_box(x, y) for x, y in LEDS]
_KEYS = [((a + c) / 2, (b + d) / 2) for a, b, c, d in _BOXES[:92]]


def _sample(px):
    from PIL import Image
    pic = T.to_image(px).convert("RGB").point(LINEAR * 3)
    out = []
    for b in _BOXES:
        out += pic.resize((1, 1), Image.Resampling.BOX, box=b).getpixel((0, 0))
    return out


def frames(theme, count=FRAMES):
    """A built theme -> its LED frames (bytes, 100 x RGB each), LOOP_MS long together; one frame when nothing moves.
    Background, colour cycling and large moving pictures are averaged per key. Small things (snowflakes, bats, ships) would vanish in that average,
    so they are drawn on the keys one by one (_things)."""
    step = LOOP_MS // count
    bg, _, widgets, _f = T.parse(theme)
    widgets = T.split_pages(widgets, bg)[0][1]
    moving = any(w.type == T.T_CYCLE or w.type == T.T_SPRITE and _large(w) for w in widgets)
    small = [w for w in widgets if w.type == T.T_MOTION or w.type == T.T_SPRITE and not _large(w)]
    at = T.scene(theme, lambda w: w.type == T.T_SPRITE and _large(w))
    raw = [_sample(at(0))]
    if max(raw[0]) < 10 and not moving and not small:       # letters on black: the page itself, so that the keys are not simply off
        raw = [_sample(T.render(theme, T.State(battery=80, conn=5), 0))]
    n = count + JOIN if moving or small else 1
    raw = [_sample(at(i * step)) for i in range(n)] if moving else raw * n
    top = max(max(f) for f in raw)
    gain = min(4.0, 255 / top) if top else 1.0              # the brightest spot of the loop gets the full brightness of the keys
    raw = _livelier([[min(255.0, v * gain) for v in f] for f in raw])
    if small:
        things = _things(small)
        raw = [things(i * step // 50, f) for i, f in enumerate(raw)]
    if n > 1:
        for i in range(JOIN):
            k = (i + 1) / (JOIN + 1)
            raw[i] = [a * k + b * (1 - k) for a, b in zip(raw[i], raw[count + i])]
        raw = raw[:count]
    return [bytes(min(255, max(0, round(v))) for v in f) for f in raw]


def _large(w):
    """Large enough to be seen in the average of a key, or turning on the spot (the disk of a black hole)."""
    return w.flags & 15 == T.S_SPIN or w.fg * w.bg > 900


def _livelier(raw):
    """Slow glows change a key by a few percent only, which nobody sees on an LED: their swing is enlarged, up to 4 times."""
    if len(raw) < 2:
        return raw
    leds = range(0, len(raw[0]), 3)
    light = [[f[i] + f[i + 1] + f[i + 2] for i in leds] for f in raw]
    span = sorted(((max(v) - min(v)) / 3 for v in zip(*light)), reverse=True)[4]     # of the fifth most lively key
    k = min(4.0, 80 / span) if span > 0.5 else 1.0
    if k <= 1:
        return raw
    mean = [sum(v) / len(raw) for v in zip(*light)]
    out = []
    for f, now in zip(raw, light):
        g = list(f)
        for n, i in enumerate(leds):
            if now[n] > 1:                                  # the whole key brighter or darker: its colour stays
                much = max(0.1, (mean[n] + (now[n] - mean[n]) * k) / now[n])
                much = min(much, 255 / max(f[i:i + 3]))
                g[i:i + 3] = [v * much for v in f[i:i + 3]]
        out.append(g)
    return out


def _things(widgets):
    """-> a function (step of 50 ms, LED values) -> LED values with the dots and small pictures on them."""
    falling = (T.M_FALL, T.M_RISE, T.M_RAIN)
    dots = [(w, i) for w in widgets if w.type == T.T_MOTION for i in range(w.dec)]
    dots.sort(key=lambda d: (-d[0].scale, d[1]))            # the large ones first, evenly from each group
    dots = [d for d in dots if d[0].flags not in falling][:STARS] + [d for d in dots if d[0].flags in falling][:FLAKES]
    looks = {id(w): _looks(w) for w in widgets if w.type == T.T_SPRITE}

    def at(t, f):
        f = list(f)
        for w, i in dots:
            x, y, dw, dh, level = T._dot(w, i, t // 2 if w.flags == T.M_RAIN else t)    # rain at its own pace skips whole rows of keys
            strength = 0.6 + level / 20 if w.flags in falling else level / 8 * 0.2      # stars: a hint, they are a pixel or two on the screen
            _put(f, w.x + x, w.y + y, dw, dh, _bright(w.alt if i & 3 == 3 and w.alt else w.fg), strength)
        for w in widgets:
            if w.type != T.T_SPRITE:
                continue
            colours, tail = looks[id(w)]
            for i in range(w.dec):
                x, y, n = T._sprite_at(w, i, t)
                if x == -10000 or x + w.fg <= 0 or x >= w.w or y + w.bg <= 0 or y >= w.h:
                    continue
                if tail:
                    _put(f, w.x + (x - w.crit if w.flags & 15 == T.S_RIGHT else x + w.fg), w.y + y, w.crit, w.bg, tail, 0.35)
                _put(f, w.x + x, w.y + y, w.fg, w.bg, colours[n], 1.0)
        return f
    return at


def _rgb(c):
    return tuple(LINEAR[v] for v in ((c >> 11) * 255 // 31, (c >> 5 & 63) * 255 // 63, (c & 31) * 255 // 31))


def _lift(c):
    """Something that shines, at the full brightness of an LED; something dark (a bat in front of the sky) stays dark and dims the key."""
    top = max(c)
    return tuple(v * 255 / top for v in c) if top > 40 else c


def _bright(c):
    return _lift(_rgb(c))


def _looks(w):
    """The colour of each frame of a small moving picture, and of the light it trails (None: none)."""
    import struct
    pal = [struct.unpack_from("<HB", w.pic, 4 * i) for i in range(256)]
    out, size = [], w.fg * w.bg
    for n in range(w.warn & 255):
        sums, total = [0.0, 0.0, 0.0], 0
        for idx in w.pic[T.FINE_PAL + n * size:T.FINE_PAL + (n + 1) * size]:
            if idx:
                col, lv = pal[idx]
                total += lv
                for k, v in enumerate(_rgb(col)):
                    sums[k] += v * lv
        out.append(_lift(tuple(v / total for v in sums)) if total else (0, 0, 0))
    return out, (_bright(pal[255][0]) if w.flags & T.S_TRAIL and w.crit else None)


def _put(f, x, y, w, h, colour, strength):
    """Lays a thing at x, y (w x h pixels of the screen) over the keys it touches. It counts as at least half a key large: it fills one key and goes
    over softly to the next. Not on the light strip."""
    w2, h2 = max(w, KEY_W * 0.5), max(h, KEY_H * 0.5)
    x0, y0 = x + (w - w2) / 2, y + (h - h2) / 2
    full = min(w2, KEY_W) * min(h2, KEY_H)                  # a key that holds all of it, or is all covered, takes the whole colour
    for n, (cx, cy) in enumerate(_KEYS):
        ox = min(x0 + w2, cx + KEY_W / 2) - max(x0, cx - KEY_W / 2)
        oy = min(y0 + h2, cy + KEY_H / 2) - max(y0, cy - KEY_H / 2)
        if ox > 0 and oy > 0:
            a = strength * ox * oy / full
            for k in range(3):
                f[n * 3 + k] += (colour[k] - f[n * 3 + k]) * a


def checksum(fr):
    return zlib.crc32(b"".join(fr), zlib.crc32(bytes([len(fr)]) + step_of(fr).to_bytes(2, "little")))


def step_of(fr):
    return LOOP_MS // len(fr)


def load(via, fr):
    """Puts the frames into the keyboard without showing them yet. -> True: show() is due; False: nothing to do (it has them already, or its
    firmware has no such effect)."""
    have = via.themelight_get()
    if have is None or have == (len(fr), checksum(fr)):
        return False
    via.themelight_load(b"".join(fr), len(fr), step_of(fr), checksum(fr))
    return True


def show(via, fr):
    try:
        via.themelight_show()
    except Exception:
        if via.themelight_get() != (len(fr), checksum(fr)):  # else it did arrive and only the answer was lost
            raise


def push(via, fr):
    if load(via, fr):
        show(via, fr)


def _file():
    import os
    from . import settings
    return os.path.join(os.path.dirname(settings.path()), "theme_light.bin")


def remember(fr):
    """The frames of the last theme that reached the screen: a keyboard that missed them gets them at the next connection."""
    try:
        with open(_file(), "wb") as f:
            f.write(b"".join(fr))
    except OSError:
        pass


def remembered():
    try:
        with open(_file(), "rb") as f:
            d = f.read()
    except OSError:
        return None
    n = len(LEDS) * 3
    return [d[i:i + n] for i in range(0, len(d), n)] if d and len(d) % n == 0 and len(d) // n <= FRAMES else None

