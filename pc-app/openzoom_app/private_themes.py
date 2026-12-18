"""Theme files of the user's own, kept outside the program and the repository: every *.ozt file (a built theme) in the
folder "OpenZoom themes" in the user's home folder appears in the app's list of presets as "My: <file name>". Only
data is read from there, never code. Such a file is also what people share: import copies one into the folder."""
import struct
from pathlib import Path

from . import screentheme as T

PREFIX = "My: "


def folder() -> Path:
    return Path.home() / "OpenZoom themes"


def names() -> list:
    try:
        return [PREFIX + p.stem for p in sorted(folder().glob("*.ozt"))]
    except OSError:
        return []


def load(name: str) -> bytes:
    """The theme file of a name from names(), checked. Raises T.ThemeError."""
    if name not in names():
        raise T.ThemeError("The theme file is not there any more.")
    return read(folder() / (name[len(PREFIX):] + ".ozt"))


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


def _table(img):
    """(offset, record size, count, records of the status page) of a checked image's widget table."""
    version, count = img[8], img[9]
    woff, size = struct.unpack_from("<I", img, 16)[0], 24 if version == 1 else 32
    types = [img[woff + size * i] for i in range(count)]
    return woff, size, count, types.index(T.T_PAGE) if T.T_PAGE in types else count


def has(img: bytes, key: str) -> bool:
    woff, size, _, first = _table(img)
    return any(img[woff + size * i] in ITEMS[key] for i in range(first))


def with_items(img: bytes, items: dict) -> bytes:
    """A finished theme with the switched-off items taken off its status page. What the file does not hold cannot be added."""
    off = {t for key, on in items.items() if key in ITEMS and not on for t in ITEMS[key]}
    if not off:
        return img
    woff, size, count, first = _table(img)
    keep = [img[woff + size * i:woff + size * (i + 1)] for i in range(count) if not (i < first and img[woff + size * i] in off)]
    out = bytearray(img)
    out[woff:woff + size * len(keep)] = b"".join(keep)
    out[9] = len(keep)
    return bytes(out)

