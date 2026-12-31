# SPDX-License-Identifier: GPL-3.0-or-later
"""Switch health, cat mode, macros after the fact, Mod-Tap and the keymap history (services.smart). Device calls run on the
keyboard bridge's worker thread."""
import time

from PySide6.QtCore import QObject, Property, QTimer, Signal, Slot

from openzoom_app import health as H, kbd_layout, keymaphistory as KH, settings
from openzoom_app import via as V
from . import keynames

EVERY_MS = 10 * 60 * 1000


class Smart(QObject):
    changed = Signal()              # settings
    healthChanged = Signal()
    lockChanged = Signal()
    tapChanged = Signal()
    historyChanged = Signal()

    def __init__(self, kbd, parent=None):
        super().__init__(parent)
        self.kbd = kbd
        self.cfg, self.supported = None, None
        self.raw, self.taps = {}, []
        self._locked = self._reading = False
        self.history = KH.History()
        self._timer = self._single(self.refresh)
        self._save_timer = self._single(self._save)
        self._history_timer = self._single(self._remember)
        kbd.dataChanged.connect(lambda: self._history_timer.start(3000))        # after a row of changes, not in the middle of it

    def _single(self, fn):
        t = QTimer(self)
        t.setSingleShot(True)
        t.timeout.connect(fn)
        return t

    hold = staticmethod(lambda: False)           # set by Services: True while an upload owns the keyboard

    # ---- called by Services
    def connection(self):
        for t in (self._timer, self._save_timer, self._history_timer):
            t.stop()
        self.cfg, self.supported, self.raw, self.taps = None, None, {}, []
        self._locked = self._reading = False
        for s in (self.changed, self.healthChanged, self.lockChanged, self.tapChanged):
            s.emit()
        via = self.kbd.via
        if self.kbd.connected and via is not None:
            self._history_timer.start(3000)

            self._read()

    def _read(self):
        def done(c):
            self.cfg, self.supported = c, c is not None
            self.changed.emit()
            if self.supported:
                self._timer.start(4000)
        if self.kbd.via is not None:
            self.kbd.read_again(self.kbd.via.smart_get, done, "Reading the smart keys")

    # ---- settings
    _pause = 5

    @Slot(result="QVariant")
    def state(self):
        c = self.cfg or dict.fromkeys(V.SMART_FIELDS, 0)
        if self.supported is False:
            note = "This keyboard firmware does not have this yet. Update it on the Updates page."
        elif not self.kbd.connected:
            note = "Connect the keyboard first."
        else:
            note = ""
        return {**c, "ok": self.cfg is not None, "note": note, "cable": self.kbd.connected and not self.kbd.overRadio,
                "count": bool(c["health"] & 1), "filter": bool(c["health"] & 2), "retro": c["retro_s"] > 0}

    @Slot(str, int)
    def set(self, key, value):
        """count / filter (switch health), retro (on / off), retro_s, retro_slot, cat, tap: used at once, saved a moment later."""
        if self.cfg is None:
            return
        c = dict(self.cfg)
        if key in ("count", "filter"):
            bit = 1 if key == "count" else 2
            c["health"] = c["health"] | bit if value else c["health"] & ~bit
        elif key == "retro":                       # off = a pause of 0 on the keyboard; the pause chosen before comes back with on
            if c["retro_s"]:
                self._pause = c["retro_s"]
            c["retro_s"] = self._pause if value else 0
        else:
            c[key] = value
        if c != self.cfg:
            self.cfg = c
            self.changed.emit()
            self._save_timer.start(400)

    def _save(self):
        via, c = self.kbd.via, self.cfg
        if via is None or c is None:
            return

        def work():
            via.smart_set(c)
            via.tool_save()
        self.kbd._run(work, None, "Saving the setting", failed=lambda: self._read() if self.cfg is c else None)      # not taken: show what the keyboard has

    # ---- switch health
    @Slot()
    def refresh(self):
        """The counts (and what Mod-Tap learned). The keyboard renews the counts once a minute."""
        via = self.kbd.via
        if via is None or not self.supported or self._reading:
            return
        self._timer.start(30000 if self.hold() else EVERY_MS)
        if self.hold() or self.kbd.overRadio:
            return
        self._reading = True

        def work():
            try:
                return via.health_read(), via.taphold_read()
            except (V.TransportError, V.ViaError):
                return None

        def done(r):
            self._reading = False
            if r is None or self.kbd.via is not via:
                return
            self.raw, self.taps = r
            self.healthChanged.emit()
            self.tapChanged.emit()
        self.kbd._run(work, done, "Reading the switch health", quiet=True)

    def _drawn(self):
        """[(drawn key, its name)] with the name it has on the lowest layer."""
        return [(k, V.keycode_name(self.kbd.code(0, *k.cells[0])) if self.kbd.keymap else "") for k in kbd_layout.build(options=self.kbd.opts, encoders=False)]

    @Slot(result="QVariantList")
    def keys(self):
        ks = [(k, n, H.key(k.cells, self.raw)) for k, n in self._drawn()]
        top = max([h["presses"] for _, _, h in ks] + [1])
        return [{"x": k.x, "y": k.y, "w": k.w, "h": k.h, "knob": k.kind == "knob", "label": n, "cap": keynames.shown(n) if n else keynames.printed(k.cells[0]), "cells": [list(c) for c in k.cells],
                 "state": h["state"], "presses": h["presses"], "part": (h["presses"] / top) ** 0.5, "text": H.describe(n, h)} for k, n, h in ks]

    @Slot(result="QVariant")
    def overview(self):
        ks = [(n, H.key(k.cells, self.raw)) for k, n in self._drawn()]
        used = sorted((x for x in ks if x[1]["presses"]), key=lambda x: -x[1]["presses"])
        pick = lambda s: [keynames.full(n) for n, h in ks if h["state"] == s]
        return {"read": bool(self.raw), "total": H.count(sum(h["presses"] for _, h in ks)), "worn": pick(H.WORN), "watch": pick(H.WATCH), "unused": pick(H.UNUSED),
                "top": [{"name": keynames.full(n), "count": H.count(h["presses"]), "part": h["presses"] / used[0][1]["presses"]} for n, h in used[:8]]}

    @Property(str, notify=healthChanged)
    def warning(self):
        """The keys that wore out since the owner last said OK."""
        seen = settings.load().get("health_seen", [])
        new = [keynames.full(n) for k, n in self._drawn() if H.key(k.cells, self.raw)["state"] == H.WORN and list(k.cells[0]) not in seen]
        if not new:
            return ""
        return "The contact of %s breaks while the key is down. The keyboard filters it now, but clean or replace the switch soon." % " and ".join(filter(None, [", ".join(new[:-1]), new[-1]]))

    @Slot()
    def warningSeen(self):
        settings.update(health_seen=[list(k.cells[0]) for k, _ in self._drawn() if H.key(k.cells, self.raw)["state"] == H.WORN])
        self.healthChanged.emit()

    @Slot("QVariantList")
    def newSwitch(self, cells):
        """A new switch in this key: its counts start again. An empty list = all keys."""
        via = self.kbd.via
        if via is None or not self.supported:
            return
        cells = [(int(r), int(c)) for r, c in cells]

        def work():
            for rc in cells or [(None, None)]:
                via.health_reset(*rc)

        def done(_):
            self.raw = {k: v for k, v in self.raw.items() if cells and k not in cells}
            seen = settings.load().get("health_seen", [])
            settings.update(health_seen=[s for s in seen if cells and tuple(s) not in cells])
            self.healthChanged.emit()
        self.kbd._run(work, done, "Clearing the counts")

    # ---- cat mode
    @Property(bool, notify=lockChanged)
    def locked(self):
        return self._locked

    @Slot()
    def readLock(self):
        via = self.kbd.via
        if via is None or not self.supported or self.hold() or self.kbd.overRadio:
            return
        self.kbd._run(lambda: via.cat_state()[0], self._set_locked, "Reading the lock", quiet=True)

    def _set_locked(self, on):
        if on != self._locked:
            self._locked = on
            self.lockChanged.emit()

    @Slot(bool)
    def lock(self, on):
        via = self.kbd.via
        if via is not None and self.supported:
            self.kbd._run(lambda: via.cat_lock(on), lambda _: self._set_locked(on), "Locking the keyboard")

    # ---- Mod-Tap
    @Property("QStringList", constant=True)
    def holds(self):
        return V.HOLDS

    @Slot(str, str, result=int)
    def twoJobs(self, tap, hold):
        """The code for a key that types `tap` and is `hold` while held, or -1."""
        from openzoom_app import macros as M
        try:
            return V.two_job_code(M.key_code(tap), hold)
        except (M.MacroError, ValueError, KeyError):
            return -1

    @Slot(result="QVariantList")
    def tapKeys(self):
        out = []
        for t in self.taps:
            n = t["taps"] + t["holds"]
            out.append({"name": keynames.full(V.keycode_name(t["code"])), "tap": t["tap"], "hold": t["hold"], "wait": t["wait"], "withKey": t["with_key"], "count": H.count(n),
                        "wrong": "–" if n < 50 else "%.0f" % (t["misses"] * 1000 / n)})
        return out

    @Slot()
    def forgetTaps(self):
        via = self.kbd.via
        if via is not None and self.supported:
            def done(_):
                self.taps = []
                self.tapChanged.emit()
            self.kbd._run(via.taphold_forget, done, "Resetting Mod-Tap")

    # ---- keymap history
    @property
    def _board(self):
        return "he" if getattr(self.kbd, "he_board", False) else ""

    def _remember(self):
        k = self.kbd
        if k.connected and k.keymap and self.history.add(k.keymap, k.enc, self._board):
            self.historyChanged.emit()

    def _names(self):
        at = {tuple(c): n or "key %d,%d" % tuple(k.cells[0]) for k, n in self._drawn() for c in k.cells[:1]}
        return lambda r, c: at.get((r, c))

    @Slot(result="QVariantList")
    def versions(self):
        """[{i, when, what}], newest (the present keymap) first; what = the changes that made this version."""
        vs, out = self.history.of(self._board), []
        names = self._names()
        for i, v in enumerate(vs):
            ch = KH.diff(vs[i + 1], v, names) if i + 1 < len(vs) else None
            what = "The first one this PC saw" if ch is None else "; ".join(ch[:2]) + ("; and %d more" % (len(ch) - 2) if len(ch) > 2 else "") if ch else "Small changes"
            out.append({"i": i, "when": time.strftime("%d %b %Y, %H:%M", time.localtime(v["time"])), "what": what})
        return out

    @Slot(int, result="QStringList")
    def changesBack(self, i):
        """What putting version i back would change."""
        vs = self.history.of(self._board)
        if not 0 < i < len(vs):
            return []
        ch = KH.diff(vs[0], vs[i], self._names())
        return ch[:12] + (["and %d more" % (len(ch) - 12)] if len(ch) > 12 else [])

    @Slot(int)
    def restoreVersion(self, i):
        k, vs = self.kbd, self.history.of(self._board)
        via = k.via
        if via is None or not 0 <= i < len(vs):
            return
        self._remember()                             # what is on the keyboard now stays in the list
        v, layers = vs[i], k.layers

        def done(n):
            k.message.emit("Keymap put back: %d change%s." % (n, "" if n == 1 else "s"), True)
            k.connect()
        k._run(lambda: KH.restore(via, v, layers), done, "Putting the keymap back")
