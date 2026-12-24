# SPDX-License-Identifier: GPL-3.0-or-later
"""Short, readable names for the drawing of the keyboard. The app's own names (CAPS, SPC ...) stay the ones people type."""
import re

from openzoom_app import kbd_layout as L

_LINES = r"""Esc F1 F2 F3 F4 F5 F6 F7 F8 F9 F10 F11 F12 F13 PrtSc ScrLk
` 1 2 3 4 5 6 7 8 9 0 - = Backspace Ins Home
Tab Q W E R T Y U I O P [ ] \ Del End
Caps_Lock A S D F G H J K L ; ' Backspace Enter Pause PgUp
Shift Shift Z X C V B N M , . / Shift Shift Up PgDn
Ctrl Win Alt Space _ _ Space Space _ Alt Knob_press Win Ctrl Left Down Right"""
PRINTED = {(r, c): t.replace("_", " ") for r, line in enumerate(_LINES.split("\n")) for c, t in enumerate(line.split(" "))}      # what the key is, whatever it does now

SHOWN = dict(ENT="Enter", BSPC="Back\u00adspace", SPC="Space", PSCR="PrtSc", PAUS="Pause", INS="Ins", HOME="Home", PGUP="PgUp", PGDN="PgDn", DEL="Del", END="End", ESC="Esc", TAB="Tab",
             RGHT="→", LEFT="←", UP="↑", DOWN="↓", MINS="-", EQL="=", LBRC="[", RBRC="]", BSLS="\\", NUHS="#", SCLN=";", QUOT="'", GRV="`", COMM=",", DOT=".", SLSH="/",
             NUBS="\\", CAPS="Caps", NUM="Num", SCRL="ScrLk", LCTL="Ctrl", RCTL="Ctrl", LSFT="Shift", RSFT="Shift", LALT="Alt", RALT="Alt", LGUI="Win", RGUI="Win", MUTE="Mute",
             VOLU="Vol +", VOLD="Vol −", MNXT="Next", MPRV="Prev", MSTP="Stop", MPLY="Play", BRIU="Bright +", BRID="Bright −")
SHOWN.update({"MO(1)": "Fn", "None": "", "Lock keyboard (cat mode)": "Lock", "Save typed keys as macro": "Save typed", "2.4 GHz mode": "2.4 GHz", "USB mode": "Cable only",
              "Bluetooth 1": "BT 1", "Bluetooth 2": "BT 2", "Bluetooth 3": "BT 3", "Game mode on/off": "Game mode", "Steering on/off": "Steer\u00ading", "SOCD on/off": "SOCD",
              "Screen on/off": "Screen", "Battery level": "Battery", "Sleep now": "Sleep", "Screen dimmer": "Screen −", "Screen brighter": "Screen +", "Screen stopwatch": "Timer",
              "Screen Pomodoro": "Pomo\u00addoro", "Screen timer reset": "Timer off", "UG_TOGG": "Lights", "UG_NEXT": "Effect", "UG_PREV": "Effect −", "UG_HUEU": "Hue +", "UG_HUED": "Hue −",
              "UG_SATU": "Sat +", "UG_SATD": "Sat −", "UG_VALU": "Light +", "UG_VALD": "Light −", "UG_SPDU": "Speed +", "UG_SPDD": "Speed −"})

FULL = dict(LCTL="Left Ctrl", RCTL="Right Ctrl", LSFT="Left Shift", RSFT="Right Shift", LALT="Left Alt", RALT="Right Alt", LGUI="Left Win", RGUI="Right Win", NUHS="ISO #", NUBS="ISO \\", CAPS="Caps Lock",
            NUM="Num Lock", SCRL="Scroll Lock", PSCR="Print Screen", INS="Insert", DEL="Delete", PGUP="Page Up", PGDN="Page Down", BSPC="Backspace", ESC="Esc", APP="Menu", PSLS="Num /", PAST="Num *",
            PMNS="Num -", PPLS="Num +", PENT="Num Enter", PDOT="Num .", PEQL="Num =", CALC="Calculator", MYCM="This PC", WHOM="Browser home", WSCH="Browser search", WBAK="Browser back", WFWD="Browser next",
            WREF="Browser reload", MAIL="Mail", PWR="Power off", SLEP="PC sleep", WAKE="PC wake", VOLU="Volume +", VOLD="Volume −", MNXT="Next song", MPRV="Previous song", MSTP="Stop music", MPLY="Play / pause",
            BRIU="PC screen +", BRID="PC screen −", RGHT="Right arrow", LEFT="Left arrow", UP="Up arrow", DOWN="Down arrow", Trans="As on Base", **{"P%d" % n: "Num %d" % n for n in range(10)}, **{"None": "Nothing", "MO(1)": "Fn"})


def full(name):
    """For lists and sentences: never empty, and the left and the right key do not look the same."""
    if " / " in name:
        return " / ".join(full(n) for n in name.split(" / "))
    return FULL.get(name) or (shown(name) if len(name) <= 4 else name).replace("\u00ad", "") or name


def shown(name):
    """'CAPS / Ctrl' -> 'Caps / Ctrl', 'MO(2)' -> 'Layer 2'."""
    if name in SHOWN:
        return SHOWN[name]
    if " / " in name:
        return " / ".join(shown(n) or n for n in name.split(" / "))
    m = re.fullmatch(r"(TO|MO|DF|TG|TT)\((\d)\)", name)
    return "Layer " + m.group(2) if m else name


def printed(cell):
    """The name of the key itself, or of a knob movement."""
    if cell[0] == "enc":
        return "Knob right" if cell[1] else "Knob left"
    return "Knob press" if tuple(cell) == tuple(L.KNOB_CELL) else PRINTED.get(tuple(cell), "") or "Key %d,%d" % tuple(cell)
