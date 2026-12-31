# SPDX-License-Identifier: GPL-3.0-or-later
"""Make pc-app/openzoom_app/aclayouts.py: which key gives which character on each keyboard layout, for auto-correct.

  make_aclayouts.py QMK_FOLDER      reads quantum/keymap_extras/keymap_*.h of QMK (GPL-2.0-or-later)"""
import os
import re
import sys

LAYOUTS = [  # number in the word lists, so only add at the end: id, file, name
    ("us", "us", "English (US)"), ("us_intl", "us_international", "US International (dead keys)"), ("uk", "uk", "English (UK)"),
    ("de", "german", "German"), ("ch_de", "swiss_de", "Swiss German"), ("ch_fr", "swiss_fr", "Swiss French"), ("fr", "french", "French (AZERTY)"),
    ("be", "belgian", "Belgian"), ("ca_fr", "canadian_french", "Canadian French"), ("es", "spanish", "Spanish"),
    ("latam", "spanish_latin_america", "Spanish (Latin America)"), ("pt", "portuguese", "Portuguese"), ("br", "brazilian_abnt2", "Portuguese (Brazil, ABNT2)"),
    ("it", "italian", "Italian"), ("da", "danish", "Danish"), ("no", "norwegian", "Norwegian"), ("sv", "swedish", "Swedish / Finnish"),
    ("is", "icelandic", "Icelandic"), ("pl", "polish", "Polish (programmers)"), ("cs", "czech", "Czech"), ("sk", "slovak", "Slovak"),
    ("hu", "hungarian", "Hungarian"), ("ro", "romanian", "Romanian"), ("hr", "croatian", "Croatian / Slovenian"), ("tr", "turkish_q", "Turkish Q"),
    ("tr_f", "turkish_f", "Turkish F"), ("et", "estonian", "Estonian"), ("ru", "russian", "Russian"), ("uk_ua", "ukrainian", "Ukrainian"),
    ("el", "greek", "Greek"), ("dvorak", "dvorak", "US Dvorak"), ("colemak", "colemak", "US Colemak"),
]
KEYS = {"KC_" + c: 4 + i for i, c in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ")}
KEYS.update({"KC_" + c: 30 + i for i, c in enumerate("1234567890")})
KEYS.update(KC_SPC=0x2C, KC_MINS=0x2D, KC_EQL=0x2E, KC_LBRC=0x2F, KC_RBRC=0x30, KC_BSLS=0x31, KC_NUHS=0x31, KC_SCLN=0x33, KC_QUOT=0x34,
            KC_GRV=0x35, KC_COMM=0x36, KC_DOT=0x37, KC_SLSH=0x38, KC_NUBS=0x39, KC_INT1=0x3A)  # the PC sees BSLS and NUHS as one key
SHIFT, ALTGR = 0x40, 0x80
US = {"-": 0x2D, "=": 0x2E, "[": 0x2F, "]": 0x30, "\\": 0x31, ";": 0x33, "'": 0x34, "`": 0x35, ",": 0x36, ".": 0x37, "/": 0x38}
US.update(zip("1234567890", range(30, 40)))
US.update({c: 4 + i for i, c in enumerate("abcdefghijklmnopqrstuvwxyz")})
US.update({b: US[a] | SHIFT for a, b in zip("1234567890-=[]\\;'`,./", "!@#$%^&*()_+{}|:\"~<>?")})
US.update({c.upper(): s | SHIFT for c, s in list(US.items()) if c.isalpha()})


def read(path):
    names, found = dict(KEYS), {}
    for line in open(path, encoding="utf-8"):
        m = re.match(r"#define (\w+)\s+(\S+)\s+//\s*(.*)$", line.rstrip())
        if not m:
            continue
        name, expr, what = m.groups()
        flags = (SHIFT if re.search(r"\bS\(", expr) else 0) | (ALTGR if "ALGR(" in expr else 0)
        base = re.sub(r"\w+\(|\)", "", expr)
        if base not in names:
            continue
        stroke = names[name] = names[base] | flags
        what = "\\" if what.startswith("(backslash)") else what
        c, dead = what[0], "(dead)" in what
        found.setdefault(stroke, (c, dead))
    out = {}
    listed = {c for c, dead in found.values() if not dead}
    for s, (c, dead) in found.items():
        low = {"İ": "i", "I": "ı"}.get(c, c.lower()) if "İ" in listed else c.lower()
        if not dead and c != low and not s & SHIFT and low not in listed:  # the comment names the capital
            out[s] = (low, False)
            if s | SHIFT not in found:
                out[s | SHIFT] = (c, False)
        else:
            out[s] = (c, dead)
    return out


def main(qmk):
    out = ['# SPDX-License-Identifier: GPL-3.0-or-later', '"""Which key gives which character, for auto-correct. Made by tools/make_aclayouts.py from the layout files of QMK Firmware',
           '(quantum/keymap_extras, Copyright QMK, GPL-2.0-or-later); do not edit. Each layout: number, name, characters, their strokes (hex, one byte each), {dead key: stroke}.',
           'A stroke is a key with Shift and AltGr in one byte, see zd_autocorrect_core.h in the keyboard firmware."""', '', 'LAYOUTS = {']
    for number, (key, file, name) in enumerate(LAYOUTS):
        table = {s: (c, False) for c, s in US.items()} if key == "us" else read(os.path.join(qmk, "quantum", "keymap_extras", "keymap_%s.h" % file))
        chars, dead = {}, {}
        for s, (c, d) in sorted(table.items(), key=lambda x: (bin(x[0] >> 6).count("1"), x[0])):
            (dead if d else chars).setdefault(c, []).append(s)
        assert set("abcdefghijklmnopqrstuvwxyz") <= set(chars) or key in ("ru", "uk_ua", "el"), (key, set("abcdefghijklmnopqrstuvwxyz") - set(chars))
        text = "".join(c for c in chars for _ in chars[c])
        strokes = [s for c in chars for s in chars[c]]
        out.append("    %r: (%d, %r,\n        %s,\n        %r,\n        %r)," % (key, number, name, repr(text), bytes(strokes).hex(), {c: s[0] for c, s in dead.items()}))
    out += ["}", ""]
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pc-app", "openzoom_app", "aclayouts.py"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out))


if __name__ == "__main__":
    main(sys.argv[1])
