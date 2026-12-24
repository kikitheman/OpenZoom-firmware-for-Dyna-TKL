# SPDX-License-Identifier: GPL-3.0-or-later
"""The Smart keys and Switch health tabs, the earlier keymaps and macros with a stand-in keyboard. OZ_SHOTS=<folder> saves pictures."""
import random

import pytest

pytest.importorskip("PySide6")
from test_qt_preview import app, window                            # noqa: E402,F401
from test_qt_games import shot, wait                               # noqa: E402
from test_smart import raw                                         # noqa: E402
from fakevia import FakeVia                                        # noqa: E402
from openzoom_app import macros as M, via as V                     # noqa: E402

KEYS = """ESC F1 F2 F3 F4 F5 F6 F7 F8 F9 F10 F11 F12 F13 PSCR SCRL
GRV 1 2 3 4 5 6 7 8 9 0 MINS EQL BSPC INS HOME
TAB Q W E R T Y U I O P LBRC RBRC BSLS DEL END
CAPS A S D F G H J K L SCLN QUOT BSPC ENT PAUS PGUP
LSFT LSFT Z X C V B N M COMM DOT SLSH RSFT RSFT UP PGDN
LCTL LGUI LALT SPC NO NO SPC SPC NO RALT MPLY RGUI RCTL LEFT DOWN RGHT""".split()
OFTEN = dict(zip("SPC E T A O I N S H R D L BSPC W ENT LSFT C U M F".split(), range(52000, 0, -2600)))


def keyboard():
    v = FakeVia()
    code = lambda n: V.K.BASIC.get("KC_" + n, 0)
    v.km[0] = [[code(KEYS[r * 16 + c]) for c in range(16)] for r in range(6)]
    for l in (1, 2, 3):
        v.km[l] = [[1] * 16 for _ in range(6)]
    v.enc = {(l, cw): 0xAA - cw for l in range(4) for cw in (0, 1)}
    random.seed(2)
    unused = "SCRL PAUS F13 INS RGUI F9 F10".split()
    v.health = {(r, c): raw(0 if KEYS[r * 16 + c] in unused or (r, c) in ((4, 1), (3, 12), (5, 3), (5, 7)) else OFTEN.get(KEYS[r * 16 + c], random.randrange(40, 2500)), 3, 0, 4) for r in range(6) for c in range(16)}
    v.health[(2, 3)] = raw(49400, 2100, 3, 150, 14)
    v.health[(4, 4)] = raw(10400, 700, 0, 96)
    v.taps = [dict(code=V.two_job_code(0x39, "Ctrl"), tap=82, hold=214, taps=3120, holds=1410, misses=12, wait=156, with_key=121),
              dict(code=V.two_job_code(0x2C, "Layer 1"), tap=70, hold=190, taps=9400, holds=310, misses=20, wait=134, with_key=104)]
    return v


def test_smart_tabs(app, window):                                  # noqa: F811
    win, backend, warnings = window
    sv, kb, via = backend.services, backend.kbdb, keyboard()
    sm = sv.smart
    kb.open_fn = lambda: (via.t, via)
    kb.connect()
    wait(app, lambda: kb.connected and sm.supported)
    sm.refresh()
    wait(app, lambda: sm.raw and sm.taps)
    win.resize(1240, 1500)

    # switch health
    o = sm.overview()
    assert o["worn"] == ["E"] and o["watch"] == ["C"] and "Scroll Lock" in o["unused"] and o["top"][0]["name"] == "Space"
    assert "E" in sm.warning
    backend.nav.go("Switch health")
    shot(win, app, "health")
    sm.warningSeen()
    assert sm.warning == ""
    e = next(k for k in sm.keys() if k["label"] == "E")
    sm.newSwitch(e["cells"])
    wait(app, lambda: ("healthreset", 2, 3) in via.log and sm.overview()["worn"] == [])
    sm.set("filter", 0)
    wait(app, lambda: ("smart", {"health": 1, "retro_s": 0, "retro_slot": 15, "cat": 0, "tap": 1}) in via.log and "tool" in via.saved)

    # saving what was typed: off at first; the pause comes back with the switch
    assert not sm.state()["retro"]
    for key, value, want in (("retro", 1, 5), ("retro_s", 9, 9), ("retro", 0, 0), ("retro", 1, 9)):
        sm.set(key, value)
        assert sm.state()["retro_s"] == want
    wait(app, lambda: via.smart_get()["retro_s"] == 9)

    # cat mode and Mod-Tap
    sm.set("cat", 2)
    wait(app, lambda: via.smart_get()["cat"] == 2)
    sm.lock(True)
    wait(app, lambda: via.cat and sm.locked)
    backend.nav.go("Smart keys")
    shot(win, app, "smart")
    sm.lock(False)
    wait(app, lambda: not via.cat and not sm.locked)
    assert sm.tapKeys()[0]["name"] == "Caps Lock / Ctrl" and sm.twoJobs("caps", "Ctrl") == 0x2139 and sm.twoJobs("zzz", "Ctrl") == -1

    # the keymap history: remembered by itself, compared, put back
    sm._remember()
    backend.nav.go("Keymap")
    caps = next(k["i"] for k in kb.keys(0) if k["label"] == "CAPS")
    kb.assign(0, caps, sm.twoJobs("caps", "Ctrl"))
    wait(app, lambda: kb.keymap[0][3][0] == 0x2139)
    sm._remember()
    assert len(sm.versions()) == 2 and "CAPS → CAPS / Ctrl" in sm.versions()[0]["what"]
    assert len(sm.changesBack(1)) == 1
    shot(win, app, "history")
    sm.restoreVersion(1)
    wait(app, lambda: via.km[0][3][0] == 0x39 and kb.connected and not kb.busy)

    # a macro made on the keyboard (Fn+M) survives a save from the app
    backend.nav.go("Macros")
    wait(app, lambda: kb.macro_image)
    via.macro = bytearray(M.pack([""] * 15 + ["type made on the keyboard"], 1024))
    kb.setMacroText(0, "type Dear \nblank\ntype , thanks")
    kb.macroSave()
    wait(app, lambda: M.unpack(via.macro, 16)[0].startswith("type Dear") and kb.macroText(15) == "type made on the keyboard")
    assert M.unpack(via.macro, 16)[15] == "type made on the keyboard"
    shot(win, app, "macros")
    assert not warnings


def test_old_firmware(app, window):                                # noqa: F811
    win, backend, warnings = window
    sv, kb, via = backend.services, backend.kbdb, keyboard()
    via.new = False
    kb.open_fn = lambda: (via.t, via)
    kb.connect()
    wait(app, lambda: kb.connected and sv.smart.supported is False)
    assert "Update" in sv.smart.state()["note"] and not sv.smart.state()["ok"] and sv.smart.warning == ""
    for t in ("Smart keys", "Switch health"):
        backend.nav.go(t)
        shot(win, app, "old")
    assert not warnings


def test_backup_restore_and_credit(app, window, tmp_path):          # noqa: F811
    import os
    from openzoom_app import backup, screenflash
    win, backend, warnings = window
    kb, via, said = backend.kbdb, keyboard(), []
    kb.open_fn = lambda: (via.t, via)
    kb.message.connect(lambda t, ok: said.append((t, ok)))
    kb.connect()
    wait(app, lambda: kb.connected)
    via.macro = bytearray(M.pack(["type one"], 1024))
    f = tmp_path / "mine.json"
    kb.backupExport(str(f))
    wait(app, lambda: said)
    assert said[-1][1] and "NOT" not in said[-1][0]
    via.macro = bytearray(M.pack(["type two"], 1024))
    said.clear()
    kb.backupRestore(str(f))
    wait(app, lambda: said)
    assert "macros" in said[-1][0] and said[-1][1] and via.macro == bytearray(M.pack(["type one"], 1024))
    d = screenflash.backup_dir()
    before = [x for x in os.listdir(d)]
    assert len(before) == 1 and before[0] in said[-1][0]             # what was on the keyboard before is kept
    assert bytes.fromhex(backup.loads((open(os.path.join(d, before[0])).read()), V.ROWS, V.COLS)["macros"]) == bytes(M.pack(["type two"], 1024)).rstrip(b"\0")
    wait(app, lambda: kb.connected and not kb.busy)
    win.resize(1240, 1100)
    backend.nav.go("Keyboard settings")
    shot(win, app, "backup")
