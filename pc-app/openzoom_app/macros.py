"""Keyboard macros: the text format used by the editor and the byte format of the firmware's macro buffer (QMK send_string).

Editor script, one step per line (blank lines and lines starting with # are ignored):
    type Hello world      types the text (letters, digits, punctuation; capitals use Shift by themselves)
    tap ENT               presses and releases a key
    down LSFT             holds a key
    up LSFT               lets a key go
    wait 100              waits 100 milliseconds (0 to 65535)
    blank                 stops here: you type, Tab goes on, Esc ends the macro
Key names are the QMK basic key names without the KC_ prefix (A, ENT, F5, LCTL, ...) or a number such as 0x28.

Buffer format (quantum/send_string): macros are separated by a zero byte. Plain bytes are typed as characters. 0x01 0x01 <key> taps,
0x01 0x02 <key> holds, 0x01 0x03 <key> releases, 0x01 0x04 <digits> '|' waits,
0x01 0x05 is a blank (OpenZoom, zd_retro.h). Only keys 4..255 are possible."""

from . import keycodes as K

MIN_KEY = 4
_NAMES = {n[3:]: v for n, v in K.BASIC.items() if MIN_KEY <= v <= 0xFF}
_BY_CODE = {v: n for n, v in _NAMES.items()}
_BY_CODE.update({0x28: "ENT"})  # prefer ENT


class MacroError(ValueError):
    pass


def key_code(text):
    t = text.strip()
    if not t:
        raise MacroError("A key name is missing.")
    if t.upper().startswith("KC_"):
        t = t[3:]
    if t.upper() in _NAMES:
        return _NAMES[t.upper()]
    try:
        v = int(t, 0)
    except ValueError:
        raise MacroError("Unknown key: %s" % text.strip())
    if not MIN_KEY <= v <= 0xFF:
        raise MacroError("Key number out of range (4 to 255): %s" % text.strip())
    return v


def key_name(code):
    return _BY_CODE.get(code, "0x%02X" % code)


def encode(script):
    """Script text to the bytes of one macro (no terminator)."""
    out = bytearray()
    for n, raw in enumerate(script.splitlines(), 1):
        line = raw.strip("\r\n")
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        cmd, _, arg = s.partition(" ")
        cmd = cmd.lower()
        try:
            if cmd == "type":
                text = line.lstrip()[5:]
                for ch in text:
                    if not (0x20 <= ord(ch) <= 0x7E):
                        raise MacroError("Only plain keyboard characters can be typed (found %r)." % ch)
                out += text.encode("ascii")
            elif cmd in ("tap", "down", "up"):
                out += bytes([1, {"tap": 1, "down": 2, "up": 3}[cmd], key_code(arg)])
            elif cmd == "wait":
                if not arg.strip().isdigit() or not 0 <= int(arg) <= 65535:
                    raise MacroError("wait needs milliseconds from 0 to 65535.")
                out += b"\x01\x04" + str(int(arg)).encode("ascii") + b"|"
            elif cmd == "blank":
                out += b"\x01\x05"
            else:
                raise MacroError("Unknown step '%s' (use type, tap, down, up, wait or blank)." % cmd)
        except MacroError as e:
            raise MacroError("Line %d: %s" % (n, e))
    return bytes(out)


def decode(data):
    """Bytes of one macro to script text."""
    lines, text, i = [], "", 0

    def flush():
        nonlocal text
        if text:
            lines.append("type " + text)
            text = ""
    while i < len(data):
        b = data[i]
        if b == 1 and i + 1 < len(data):
            flush()
            kind = data[i + 1]
            if kind in (1, 2, 3) and i + 2 < len(data):
                lines.append("%s %s" % ({1: "tap", 2: "down", 3: "up"}[kind], key_name(data[i + 2])))
                i += 3
            elif kind == 4:
                j = i + 2
                while j < len(data) and 0x30 <= data[j] <= 0x39:
                    j += 1
                lines.append("wait %d" % (int(data[i + 2:j]) if j > i + 2 else 0))
                i = j + 1  # skip the '|' that ends the number
            elif kind == 5:
                lines.append("blank")
                i += 2
            else:
                i += 2
        elif 0x20 <= b <= 0x7E:
            text += chr(b)
            i += 1
        else:
            i += 1  # control bytes we cannot show
    flush()
    return "\n".join(lines)


def pack(macros, size):
    """List of macro scripts (index = macro number) to the whole buffer image of `size` bytes."""
    img = bytearray()
    for i, m in enumerate(macros):
        if i:
            img += b"\x00"
        img += encode(m)
    if len(img) + 1 > size:
        raise MacroError("The macros need %d bytes but the keyboard has room for %d." % (len(img) + 1, size - 1))
    return bytes(img.ljust(size, b"\x00"))


def unpack(image, count):
    """Whole buffer image to a list of `count` macro scripts."""
    parts = bytes(image).split(b"\x00")
    parts += [b""] * count
    return [decode(p) for p in parts[:count]]


def used_bytes(macros):
    return sum(len(encode(m)) for m in macros) + max(0, len(macros) - 1)


