"""Advanced keys: tap dance, combos, leader sequences and key overrides. Text the user types <-> the bytes of the firmware tables
(zd_extras.h). Keys can be written as a QMK name without KC_ (A, ENT, F5), with modifiers (Ctrl+Shift+A), as Macro 3, TD 0, or hex 0x1234."""

from . import keycodes as K
from . import macros as M

COUNT = 8  # entries per table
TAPDANCE, COMBO, LEADER, OVERRIDE = 0, 1, 2, 3
SIZES = {TAPDANCE: 8, COMBO: 4, LEADER: 5, OVERRIDE: 4}
MACRO_BASE, TD_BASE = 0x7700, 0x5700

_MODS = {"CTRL": 0x01, "CTL": 0x01, "SHIFT": 0x02, "SFT": 0x02, "ALT": 0x04, "GUI": 0x08, "WIN": 0x08}
_MODNAMES = [(0x01, "Ctrl"), (0x02, "Shift"), (0x04, "Alt"), (0x08, "GUI")]


class ExtrasError(ValueError):
    pass


def parse_mods(text):
    """'Ctrl+Shift' / 'RShift' to a QMK mod mask (bit 0 Ctrl, 1 Shift, 2 Alt, 3 GUI, +0x10 right side). Empty = 0."""
    mask = 0
    for part in [p.strip().upper() for p in text.replace(",", "+").split("+") if p.strip()]:
        right = part.startswith("R") and part[1:] in _MODS
        name = part[1:] if right else part[1:] if part.startswith("L") and part[1:] in _MODS else part
        if name not in _MODS:
            raise ExtrasError("Unknown modifier: %s (use Ctrl, Shift, Alt, GUI, optionally with an R in front)" % part.title())
        mask |= _MODS[name] << (4 if right else 0)
    return mask


def mods_name(mask):
    out = []
    for right in (0, 4):
        out += [("R" if right else "") + n for bit, n in _MODNAMES if mask & (bit << right)]
    return "+".join(out)


def parse_basic(text):
    """A basic key (4..231) or empty (0)."""
    t = text.strip()
    if not t:
        return 0
    v = M.key_code(t)
    if v > 231:
        raise ExtrasError("Only normal keys can be used here: %s" % t)
    return v


def basic_name(code):
    return "" if not code else M.key_name(code)


def parse_code(text):
    """Any result keycode: key, Mods+key, Macro n, TD n, Leader, or hex. Empty = 0."""
    t = text.strip()
    if not t:
        return 0
    up = t.upper()
    if up.startswith("MACRO"):
        n = int(up[5:].strip() or "x", 10) if up[5:].strip().isdigit() else -1
        if not 0 <= n < 16:
            raise ExtrasError("Macro number must be 0 to 15")
        return MACRO_BASE + n
    if up.startswith("TD"):
        n = int(up[2:].strip()) if up[2:].strip().isdigit() else -1
        if not 0 <= n < COUNT:
            raise ExtrasError("Tap dance number must be 0 to %d" % (COUNT - 1))
        return TD_BASE + n
    if up == "LEADER":
        return 0x7C58
    if up.startswith("0X"):
        try:
            v = int(t, 16)
        except ValueError:
            raise ExtrasError("Not a number: %s" % t)
        if not 0 <= v <= 0xFFFF:
            raise ExtrasError("Keycode out of range: %s" % t)
        return v
    parts = [p.strip() for p in t.split("+")]
    mask = parse_mods("+".join(parts[:-1])) if len(parts) > 1 else 0
    key = M.key_code(parts[-1])
    if key > 231:
        raise ExtrasError("Only normal keys can be combined with modifiers: %s" % parts[-1])
    if mask & 0x0F and mask & 0xF0:
        raise ExtrasError("Use left or right modifiers, not both")
    if mask == 0:
        return key
    right = 0x1000 if mask & 0xF0 else 0
    return right | ((mask | (mask >> 4)) & 0x0F) << 8 | key


def code_name(code):
    if code == 0:
        return ""
    if MACRO_BASE <= code < MACRO_BASE + 16:
        return "Macro %d" % (code - MACRO_BASE)
    if TD_BASE <= code < TD_BASE + COUNT:
        return "TD %d" % (code - TD_BASE)
    if code == 0x7C58:
        return "Leader"
    if code < 0x100:
        return M.key_name(code)
    if code < 0x2000 and (code & 0xFF) >= 4:
        mods = (code >> 8) & 0x0F
        mask = (mods << 4 if code & 0x1000 else mods)
        if mods:
            return mods_name(mask) + "+" + M.key_name(code & 0xFF)
    return "0x%04X" % code


def _le(*codes):
    out = bytearray()
    for c in codes:
        out += bytes((c & 255, c >> 8))
    return bytes(out)


def encode(table, fields):
    """fields: list of strings for that table, in the order the PC app shows them. Returns the firmware bytes (all zero = unused)."""
    f = [x.strip() for x in fields]
    if table == TAPDANCE:
        return _le(*[parse_code(x) for x in f[:4]])
    if table == COMBO:
        a, b = parse_basic(f[0]), parse_basic(f[1])
        r = parse_code(f[2])
        if not (a or b or r):
            return bytes(4)
        if not (a and b and r) or a == b:
            raise ExtrasError("A combo needs two different keys and a result.")
        return bytes((a, b)) + _le(r)
    if table == LEADER:
        ks = [parse_basic(x) for x in f[:3]]
        r = parse_code(f[3])
        if not (any(ks) or r):
            return bytes(5)
        if not ks[0] or not r or (ks[1] == 0 and ks[2] != 0):
            raise ExtrasError("A leader sequence needs its first key (then optionally a second and third) and a result.")
        return bytes(ks) + _le(r)
    if table == OVERRIDE:
        mods = parse_mods(f[0])
        key = parse_basic(f[1])
        r = parse_code(f[2])
        if not (mods or key or r):
            return bytes(4)
        if not key or not mods:
            raise ExtrasError("A key override needs a modifier and a key.")
        return bytes((mods, key)) + _le(r)
    raise ValueError(table)


def decode(table, data):
    """Firmware bytes to the field strings (see encode)."""
    d = bytes(data)
    w = lambda i: d[i] | d[i + 1] << 8
    if table == TAPDANCE:
        return [code_name(w(i)) for i in (0, 2, 4, 6)]
    if table == COMBO:
        return [basic_name(d[0]), basic_name(d[1]), code_name(w(2))]
    if table == LEADER:
        return [basic_name(d[0]), basic_name(d[1]), basic_name(d[2]), code_name(w(3))]
    if table == OVERRIDE:
        return [mods_name(d[0]) if d[1] else "", basic_name(d[1]), code_name(w(2))]
    raise ValueError(table)
