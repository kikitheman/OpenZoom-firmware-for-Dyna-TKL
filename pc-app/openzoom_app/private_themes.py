"""Theme files of the user's own, kept outside the program and the repository: every *.ozt file (a built theme) in the
folder "OpenZoom themes" in the user's home folder appears in the app's list of presets as "My: <file name>". Only
data is read from there, never code. Such a file is also what people share: import copies one into the folder."""
import struct
from pathlib import Path

from . import screentheme as T

PREFIX = "My: "
EXTRA = "Included: "                  # the themes made by OpenZoom, downloaded from the Theme page (themepack.py)
PREFIXES = (PREFIX, EXTRA)            # a preset name that starts with one of these is a finished theme file


def folder() -> Path:
    return Path.home() / "OpenZoom themes"


def included() -> Path:
    return folder() / "downloaded"


def names() -> list:
    out = []
    for prefix, d in ((PREFIX, folder()), (EXTRA, included())):
        try:
            out += [prefix + p.stem for p in sorted(d.glob("*.ozt"))]
        except OSError:
            pass
    return out


def path_of(name: str) -> Path:
    """The file of a name from names()."""
    d, prefix = (included(), EXTRA) if name.startswith(EXTRA) else (folder(), PREFIX)
    return d / (name[len(prefix):] + ".ozt")


def load(name: str) -> bytes:
    """The theme file of a name from names(), checked. Raises T.ThemeError."""
    if name not in names():
        raise T.ThemeError("The theme file is not there any more.")
    return read(path_of(name))


def read(path) -> bytes:
    """A theme file from anywhere, checked: a shared file is someone else's data. Raises T.ThemeError."""
    try:
        with open(path, "rb") as f:
            data = f.read(T.MAX_IMAGE + 1)
    except OSError as e:
        raise T.ThemeError("Cannot read that file: %s" % e)
    if len(data) > T.MAX_IMAGE:
        raise T.ThemeError("The theme file is too large.")
    try:
        T.parse(data)
    except T.ThemeError:
        raise
    except Exception:
        raise T.ThemeError("This is not a theme file.")
    return data


def add(path) -> str:
    """Copy a theme file into the folder, after checking it. -> its name in the preset list. An existing theme of the
    same name with other contents is kept: the new one gets a number."""
    data = read(path)
    stem = "".join(c for c in Path(path).stem if c.isprintable() and c not in '<>:"/\\|?*').strip(" .")[:60] or "Theme"
    try:
        folder().mkdir(exist_ok=True)
        name, n = stem, 1
        while (folder() / (name + ".ozt")).exists() and (folder() / (name + ".ozt")).read_bytes() != data:
            n += 1
            name = "%s (%d)" % (stem, n)
        (folder() / (name + ".ozt")).write_bytes(data)
    except OSError as e:
        raise T.ThemeError("Cannot save the theme: %s" % e)
    return PREFIX + name


# the "Show items" switches and the widgets each one stands for
ITEMS = {"show_conn": (T.T_CONN,), "show_battery_text": (T.T_BATTERY,), "show_battery_icon": (T.T_BATTERY_ICON,), "show_layer": (T.T_LAYER,),
         "show_os": (T.T_OS,), "show_caps": (T.T_CAPS,), "show_date": (T.T_DATE,), "show_weekday": (T.T_WEEKDAY, T.T_WEEK)}

CLOCK = {"seconds": T.TIME_SECONDS, "hour12": T.TIME_12H, "ampm": T.TIME_AMPM}       # switches that are flags of the clock
SWITCHES = tuple(ITEMS) + tuple(CLOCK)                                                # what can be changed in a finished theme


def _letters(img, font):
    """Whether the clock's font (0 = the screen's own) can write AM and PM."""
    if not font:
        return True
    glyphs = T.parse(img)[3][font - 1]
    return glyphs.first <= ord("A") and glyphs.first + len(glyphs.glyphs) > ord("P")


def _table(img):
    """(offset, record size, count, records of the status page) of a checked image's widget table."""
    version, count = img[8], img[9]
    woff, size = struct.unpack_from("<I", img, 16)[0], 24 if version == 1 else 32
    types = [img[woff + size * i] for i in range(count)]
    return woff, size, count, types.index(T.T_PAGE) if T.T_PAGE in types else count


def has(img: bytes, key: str) -> bool:
    woff, size, count, first = _table(img)
    if key in CLOCK:
        return any(img[woff + size * i] == T.T_TIME and img[woff + size * i + 20] & CLOCK[key] for i in range(count))
    return any(img[woff + size * i] in ITEMS[key] for i in range(first))


def with_items(img: bytes, items: dict) -> bytes:
    """A finished theme with the switched-off items taken off its status page. What the file does not hold cannot be added."""
    off = {t for key, on in items.items() if key in ITEMS and not on for t in ITEMS[key]}
    clock = {CLOCK[key]: on for key, on in items.items() if key in CLOCK}
    if not off and not clock:
        return img
    woff, size, count, first = _table(img)
    keep = [img[woff + size * i:woff + size * (i + 1)] for i in range(count) if not (i < first and img[woff + size * i] in off)]
    for n, record in enumerate(keep):
        if clock and record[0] == T.T_TIME:
            record = bytearray(record)
            for bit, on in clock.items():
                if not on:
                    record[20] &= ~bit
                elif bit != T.TIME_AMPM or _letters(img, record[1]):      # a font with digits only cannot write AM / PM
                    record[20] |= bit
            keep[n] = bytes(record)
    out = bytearray(img)
    out[woff:woff + size * len(keep)] = b"".join(keep)
    out[9] = len(keep)
    return bytes(out)


# ------------------------------------------------------------------ the look of a finished theme
# A theme file holds its widgets (colours, places, animations) and its fonts as pictures of letters, so all of those can be
# changed in it. Only what the user has changed is touched; the file itself stays as it was.
TEXT_TYPES = (T.T_CONN, T.T_BATTERY, T.T_LAYER, T.T_OS, T.T_CAPS, T.T_DATE, T.T_WEEKDAY, T.T_WEEK, T.T_TEXT, T.T_VALUE, T.T_STRING)
COLOUR_ROLES = {"clock": (T.T_TIME,), "accent": (T.T_CONN,), "text": (T.T_BATTERY, T.T_TEXT, T.T_VALUE, T.T_STRING),
                "dim": (T.T_LAYER, T.T_OS, T.T_DATE, T.T_WEEKDAY, T.T_WEEK), "caps": (T.T_CAPS,)}
LOOK = ("bg", *COLOUR_ROLES, "charging", "low", "back_kind", "back_c1", "back_c2", "back_period", "clock_font", "clock_font_px",
        "text_font", "text_font_px", "font_soft", "font_bpp", "screen_font", "clock_scale", "big_clock", "text_size", "motion",
        "clock_anim", "clock_anim_t", "clock_alt", "text_anim", "text_anim_t", "date_format")
SIZE_FACTORS = (0.85, 1.0, 1.18)                                                     # Text size: Small, Medium, Large
CLOCK_STEP, SMALL_CLOCK = 6, 0.75        # "Clock size" 6 = as the file has it; "Large clock" off makes a drawn clock smaller


def _hex(c):
    r, g, b = c >> 11, c >> 5 & 63, c & 31
    return "#%02x%02x%02x" % (r << 3 | r >> 2, g << 2 | g >> 4, b << 3 | b >> 2)


def look_of(img: bytes, key: str):
    """What the file has for a look control, for showing it; None if it does not say."""
    bg, _, widgets, fonts = T.parse(img)
    first = T.split_pages(widgets, bg)[0][1]
    back = next((w for w in first if w.type == T.T_BACKDROP), None)
    of = lambda types: next((w for w in first if w.type in types), None)
    if key == "bg":
        return _hex(bg)
    if key in COLOUR_ROLES:
        w = of(COLOUR_ROLES[key])
        return None if w is None else _hex(w.bg if key == "caps" else w.fg)
    if key in ("charging", "low"):
        w = of((T.T_BATTERY, T.T_BATTERY_ICON))
        return None if w is None else _hex(w.alt if key == "charging" else w.alt2)
    if key == "back_kind":
        return 0 if back is None else min(back.flags, T.B_PICTURE)       # both kinds of picture are "picture" here
    if key == "motion":
        return any(w.type in (T.T_MOTION, T.T_SPRITE, T.T_CYCLE) for w in first)
    if key in ("clock_font_px", "text_font_px"):
        w = of((T.T_TIME,) if key == "clock_font_px" else TEXT_TYPES)
        return fonts[w.font - 1].height if w and 0 < w.font <= len(fonts) and fonts[w.font - 1] else None
    return None


def _resized(font, height):
    """The same letters at another line height, made from their pictures (the font file is not in a theme)."""
    from PIL import Image
    k, bpp = height / font.height, font.bpp
    top = (1 << bpp) - 1
    glyphs = []
    for width, bits in font.glyphs:
        rowbytes = (width * bpp + 7) // 8
        im = Image.new("L", (width, font.height), 0)
        im.putdata([(bits[y * rowbytes + x * bpp // 8] >> (8 - bpp - x * bpp % 8) & top) * 255 // top
                    for y in range(font.height) for x in range(width)])
        w = max(1, min(T.FONT_MAX, round(width * k)))
        pix = im.resize((w, height), Image.LANCZOS).tobytes()
        out = bytearray()
        for y in range(height):
            acc, n = 0, 0
            for x in range(w):
                acc, n = acc << bpp | (pix[y * w + x] * top + 127) // 255, n + bpp
                if n == 8:
                    out.append(acc)
                    acc, n = 0, 0
            if n:
                out.append(acc << (8 - n))
        glyphs.append((w, bytes(out)))
    return T.Font(height, bpp, font.first, glyphs, font.spacing)


def _room(widgets, fonts, clock):
    """The top and bottom the clock may use: between the rows of text above and below it."""
    old = fonts[clock.font - 1].height if 0 < clock.font <= len(fonts) else 8 * clock.scale
    top, bottom = 0, T.HEIGHT
    for t in widgets:
        if t.type in TEXT_TYPES:
            h = fonts[t.font - 1].height if 0 < t.font <= len(fonts) else 8 * t.scale
            if t.y + h / 2 < clock.y + old / 2:
                top = max(top, t.y + h - 4)                      # a letter's box has some air round it
            else:
                bottom = min(bottom, t.y + 4)
    return top, bottom


WIDEST = {T.T_CONN: "2.4G", T.T_BATTERY: "100%", T.T_OS: "MAC", T.T_CAPS: "CAPS", T.T_DATE: "2026-12-30", T.T_WEEKDAY: "WED", T.T_WEEK: "W52"}


def _spread(texts, fonts):
    """Texts of one row that grew into each other are moved along to the right (x of a right-aligned one is its end)."""
    def wide(w):
        font = fonts[w.font - 1] if 0 < w.font <= len(fonts) else None
        sample = w.text + "0" if w.type == T.T_LAYER else WIDEST.get(w.type, w.text)
        return sum(T._glyph_width(font, w.scale, c) for c in sample)

    def left(w):
        return w.x - (wide(w) if w.align == T.RIGHT else 0)

    rows = {}
    for w in texts:
        if w.align in (T.LEFT, T.RIGHT):
            rows.setdefault(w.y, []).append(w)
    for row in rows.values():
        end = 0
        for w in sorted(row, key=left):
            n = wide(w)
            x = max(0, min(max(left(w), end), T.WIDTH - n))
            w.x = x + n if w.align == T.RIGHT else x
            end = x + n + 6


def _refont(widgets, fonts, users, which, changes, options):
    """New letters for `users` (the clock, or all other texts): a chosen font, another height, or both."""
    path = changes.get(which + "_font")
    px = changes.get(which + "_font_px")
    factor = SIZE_FACTORS[min(max(int(changes.get("text_size", 1)), 0), 2)] if which == "text" else 1.0
    if path == "":                                               # the screen's own pixel letters
        for w in users:
            w.font, w.scale = 0, max(1, min(8, int(options.get("clock_scale", 6)) if which == "clock" else 2))
        return
    if which == "clock":
        factor = int(changes.get("clock_scale", CLOCK_STEP)) / CLOCK_STEP * (1.0 if changes.get("big_clock", True) else SMALL_CLOCK)
    if path is None and px is None and factor == 1.0:
        return
    made, before = {}, list(fonts)                 # sizes come from the letters as they were, not from ones made a moment ago
    for w in users:
        old = before[w.font - 1] if 0 < w.font <= len(before) else None
        if old is None and path is None:
            continue
        height = max(8, min(T.FONT_MAX, round((px or (old.height if old else options[which + "_font_px"])) * factor)))
        if which == "clock":
            top, bottom = _room(widgets, fonts, w)
            height = max(8, min(height, bottom - top, max(old.height if old else 0, bottom - top)))
        key = (w.font, height)
        if key not in made:
            if path:
                extra = {}
                if which == "clock":
                    extra["last"] = ord("P") if w.flags & T.TIME_AMPM else ord(":")
                edged = any(o.flags & T.F_OUTLINE for o in users)          # a dark edge needs room round the letters
                new = T.font_from_file(path, height - 2 * T.EDGE if edged else height, int(changes.get("font_bpp", options["font_bpp"])),
                                       soft=int(changes.get("font_soft", options.get("font_soft", 0))), **extra)
                new = T.padded(new) if edged else new
            else:
                new = _resized(old, height)
            shared = any(o.font == w.font for o in widgets if o not in users and o.type in (T.T_TIME, *TEXT_TYPES))
            if old is not None and not shared:
                fonts[w.font - 1], slot = new, w.font
            elif len(fonts) < T.MAX_FONTS:
                fonts.append(new)
                slot = len(fonts)
            else:
                raise T.ThemeError("This theme has no room for another font.")
            made[key] = (slot, old.height if old else new.height, new.height)
        w.font, was, now = made[key]
        w.y = max(0, w.y + (was - now) // 2)                     # stays centred where it was
        if which == "clock":
            w.y = max(0, min(max(w.y, top), bottom - now))


def restyle(img: bytes, changes: dict, options: dict) -> bytes:
    """A finished theme with the user's look changes (keys of LOOK) on its status page. `options`: the current settings,
    for what a change needs besides itself."""
    changes = {k: v for k, v in changes.items() if k in LOOK}
    if not changes:
        return img
    bg, start, widgets, fonts = T.parse(img)
    while fonts and fonts[-1] is None:
        fonts.pop()
    fonts = [f or T.Font(8, 1, 32, [(1, bytes(8))]) for f in fonts]                  # an unused slot between used ones
    cut = next((i for i, w in enumerate(widgets) if w.type == T.T_PAGE), len(widgets))
    page, rest = widgets[:cut], widgets[cut:]
    system = int.from_bytes(img[36:40], "little")
    if "bg" in changes:
        new = T.hex565(changes["bg"])
        for w in page:
            if w.type != T.T_BACKDROP and w.bg == bg and w.type != T.T_CAPS:
                w.bg = new
        bg = new
    for key, types in COLOUR_ROLES.items():
        if key in changes:
            for w in page:
                if w.type in types:
                    setattr(w, "bg" if key == "caps" else "fg", T.hex565(changes[key]))
    for key, field in (("charging", "alt"), ("low", "alt2")):
        if key in changes:
            for w in page:
                if w.type in (T.T_BATTERY, T.T_BATTERY_ICON):
                    setattr(w, field, T.hex565(changes[key]))
    back = next((w for w in page if w.type == T.T_BACKDROP), None)
    if any(k in changes for k in ("back_kind", "back_c1", "back_c2", "back_period")):
        kind = int(changes.get("back_kind", back.flags if back else 0))
        if "back_kind" in changes and (back is None or kind != min(back.flags, T.B_PICTURE)):
            page = [w for w in page if w.type != T.T_BACKDROP]
            back = None
            if kind and kind < T.B_PICTURE:
                back = T.Widget(T.T_BACKDROP, w=int(changes.get("back_period", options["back_period"])),
                                fg=T.hex565(changes.get("back_c1", options["back_c1"])),
                                bg=T.hex565(changes.get("back_c2", options["back_c2"])), flags=kind)
                page.insert(0, back)
        elif back is not None and back.flags < T.B_PICTURE:
            for key, field in (("back_c1", "fg"), ("back_c2", "bg")):
                if key in changes:
                    setattr(back, field, T.hex565(changes[key]))
            back.w = int(changes.get("back_period", back.w))
    if changes.get("motion") is False:
        page = [w for w in page if w.type not in (T.T_MOTION, T.T_SPRITE, T.T_CYCLE)]
    clocks = [w for w in page if w.type == T.T_TIME]
    texts = [w for w in page if w.type in TEXT_TYPES]
    if "clock_scale" in changes:
        for w in clocks:
            if not w.font:
                w.scale = max(1, min(8, int(changes["clock_scale"])))
    for w in clocks:
        if "clock_anim" in changes or "clock_alt" in changes or "clock_anim_t" in changes:
            w.anim = int(changes.get("clock_anim", w.anim))
            w.aperiod = int(changes.get("clock_anim_t", w.aperiod or options["clock_anim_t"]))
            w.alt = T.hex565(changes.get("clock_alt", options["clock_alt"]))
    for w in texts:
        if "text_anim" in changes or "text_anim_t" in changes:
            w.anim = int(changes.get("text_anim", w.anim))
            w.aperiod = int(changes.get("text_anim_t", w.aperiod or options["text_anim_t"]))
        if "date_format" in changes and w.type == T.T_DATE:
            w.flags = w.flags & ~3 | int(changes["date_format"]) & 3
    everything = page + rest
    _refont(everything, fonts, texts, "text", changes, options)            # first: the clock takes the room left
    _refont(everything, fonts, clocks, "clock", changes, options)
    if any(k in changes for k in ("text_font", "text_font_px", "text_size")):
        _spread(texts, fonts)
    theme = T.Theme(bg, start, page + rest, fonts)
    if "screen_font" in changes:
        chosen = T.system_font({**options, "screen_font": changes["screen_font"]})
        theme.system = None if chosen is T.sysfont.default() else T.sysfont.PIXEL if chosen is T.sysfont.PIXELS else chosen
    else:
        theme.system = None if system == 0 else T.sysfont.PIXEL if system == T.sysfont.PIXEL else T.system_of(img)
    return theme.build()
