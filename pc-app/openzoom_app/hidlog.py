# SPDX-License-Identifier: GPL-3.0-or-later
"""A command to the keyboard and its answer as one line for the log file. What may hold something private is left out: macro texts,
auto-correct (its words, and when it rests), everything on the screen's channels (notification texts, radio data), which keys are held down and the counts of single keys."""

NAMES = {0x01: "protocol", 0x02: "get info", 0x03: "set info", 0x04: "get key", 0x05: "set key", 0x06: "reset keymap", 0x07: "set", 0x08: "get",
         0x09: "save", 0x0D: "macro size", 0x0E: "read macros", 0x0F: "write macros", 0x11: "layer count", 0x12: "read keymap",
         0x13: "write keymap", 0x14: "get knob", 0x15: "set knob"}
TOOL = {4: "speed/sleep", 5: "key pairs", 6: "advanced keys", 7: "program keys", 8: "layer lights", 9: "theme lights", 10: "game mode",
        11: "steering", 12: "battery log", 13: "smart keys", 14: "app lamps", 15: "auto-correct"}
PERKEY = 0x2A


def _hex(b):
    b = bytes(b).rstrip(b"\0")
    return b.hex(" ") or "00"


def name(d):
    n = NAMES.get(d[0], "report 0x%02X" % d[0])
    if d[0] in (0x07, 0x08, 0x09):
        if d[1] == 3:
            n += " lighting"
        elif d[1] == 0 and d[0] != 0x09:
            n += " " + TOOL.get(d[2], "value %d" % d[2])
        else:
            n += " settings"
    return "lights per key" if d[0] == PERKEY else n


def _words(d):
    return d[0] in (0x07, 0x08) and d[1:3] == b"\x00\x0f"


def sent(d):
    if _words(d):
        return _hex(d[:3]) + " <data left out>"
    if d[0] in (0x0E, 0x0F):
        return _hex(d[:4]) + " <macro text left out>"
    if d[0] > 0x15 and d[0] != PERKEY:
        return "%02x <data left out>" % d[0]
    return _hex(d)


def answer(d, r):
    if _words(d) or d[0] in (0x0E, 0x0F) or d[0:2] == b"\x02\x03" or (d[0] > 0x15 and d[0] != PERKEY) or (d[0] == 0x08 and (d[1:3] == b"\x00\x0d" and d[3] in (1, 4) or d[1:4] == b"\x00\x0b\x01")):
        return "%02x <data left out>" % r[0]
    return _hex(r)


def line(d, r=None):
    d = bytes(d)
    return "%-18s sent %s" % (name(d), sent(d)) + ("" if r is None else " | got %s%s" % (answer(d, bytes(r)), "  (not supported)" if r[:1] == b"\xff" else ""))
