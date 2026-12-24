# SPDX-License-Identifier: GPL-3.0-or-later
"""Earlier versions of the keymap, kept on this PC next to the settings: one per change, each can be put back."""
import json
import os
import time

from . import settings, via as V

KEEP = 60


def path():
    return os.path.join(os.path.dirname(settings.path()), "keymap-history.json")


def _good(v):
    km = v.get("keymap") if isinstance(v, dict) else None
    return (isinstance(v.get("time"), (int, float)) and isinstance(v.get("knob"), dict) and isinstance(km, list) and km
            and all(isinstance(l, list) and l and all(isinstance(r, list) and all(isinstance(c, int) and 0 <= c <= 0xFFFF for c in r) for r in l) for l in km)
            and all(isinstance(c, int) and 0 <= c <= 0xFFFF for c in v["knob"].values())) if km else False


class History:
    """versions: newest first, {"time", "board", "keymap": [layer][row][col], "knob": {"layer,clockwise": code}}"""

    def __init__(self, file=None):
        self.file = file or path()
        try:
            with open(self.file, encoding="utf-8") as f:
                self.versions = [v for v in json.load(f)["versions"] if _good(v)]
        except (OSError, ValueError, KeyError, TypeError):
            self.versions = []

    def of(self, board):
        return [v for v in self.versions if v.get("board") == board]

    def add(self, keymap, enc, board="", now=None):
        """Remember this keymap if it differs from the newest one of the same board. -> True when it was new."""
        v = {"time": now or time.time(), "board": board, "keymap": [[list(r) for r in l] for l in keymap], "knob": {"%d,%d" % (l, int(c)): code for (l, c), code in enc.items()}}
        old = self.of(board)
        if old and old[0]["keymap"] == v["keymap"] and old[0]["knob"] == v["knob"]:
            return False
        self.versions.insert(0, v)
        for x in self.of(board)[KEEP:]:
            self.versions.remove(x)
        self.save()
        return True

    def save(self):
        os.makedirs(os.path.dirname(self.file), exist_ok=True)
        tmp = self.file + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"versions": self.versions}, f, separators=(",", ":"))
        os.replace(tmp, self.file)


def diff(old, new, names):
    """What changes from version `old` to `new`: [text]. names(row, col) -> the name of that key, None = not a drawn key."""
    out = []
    for l in range(min(len(old["keymap"]), len(new["keymap"]))):
        for r, row in enumerate(old["keymap"][l]):
            for c, a in enumerate(row):
                b = new["keymap"][l][r][c] if r < len(new["keymap"][l]) and c < len(new["keymap"][l][r]) else a
                where = names(r, c) if a != b else None
                if where:
                    out.append("Layer %d, %s: %s → %s" % (l, where, V.keycode_name(a), V.keycode_name(b)))
    for k in old["knob"]:
        a, b = old["knob"][k], new["knob"].get(k, old["knob"][k])
        if a != b:
            l, cw = k.split(",")
            out.append("Layer %s, knob %s: %s → %s" % (l, "right" if cw == "1" else "left", V.keycode_name(a), V.keycode_name(b)))
    return out


def restore(via, version, layers):
    """Write the version's keys and knob where the keyboard has something else. -> number of changes"""
    now, n = via.read_keymap(layers), 0
    for l in range(min(layers, len(version["keymap"]))):
        for r in range(min(len(now[l]), len(version["keymap"][l]))):
            for c in range(min(len(now[l][r]), len(version["keymap"][l][r]))):
                code = version["keymap"][l][r][c]
                if now[l][r][c] != code:
                    via.set_keycode(l, r, c, code)
                    n += 1
    for k, code in version["knob"].items():
        l, cw = (int(x) for x in k.split(","))
        if l < layers and via.get_encoder(l, 0, bool(cw)) != code:
            via.set_encoder(l, 0, bool(cw), code)
            n += 1
    return n
