# SPDX-License-Identifier: GPL-3.0-or-later
"""Switch health, cat mode, macros after the fact and with blanks, Mod-Tap and the keymap history, without a window."""
import json

import pytest

from fakevia import FakeVia
from openzoom_app import health as H, keymaphistory as KH, macros as M, via as V


class Wire:
    """Answers value id 13 as zd_smart.c does; everything else is unhandled."""
    def __init__(self, on=True):
        self.on, self.cfg, self.locked, self.sets = on, [3, 5, 15, 0, 1], 0, []

    def exchange(self, d):
        d = bytearray(d)
        if not self.on or d[1] != V.CH_TOOL or d[2] != V.SMART_VALUE_ID:
            d[0] = V.UNHANDLED
        elif d[0] == V.CUSTOM_SET:
            self.sets.append(bytes(d[3:10]))
            if d[3] == 0:
                self.cfg = list(d[4:9])
        elif d[3] == 0:
            d[4:9] = bytes(self.cfg)
        elif d[3] == 1:
            assert d[4] < 96
            for k in range(3):
                n = d[4] + k
                d[8 + 8 * k:16 + 8 * k] = bytes([n, 1, 0, 0, 0, 0, 0, 0]) if n < 96 else bytes(8)
        elif d[3] == 3:
            d[4:6] = bytes([1, 0])
        elif d[3] == 4:
            d[8:24] = bytes(16) if d[4] else (0x2104).to_bytes(2, "little") + bytes([45, 10, 110, 30, 44, 1, 200, 0, 3, 0]) + (170).to_bytes(2, "little") + (120).to_bytes(2, "little")
        return bytes(d)


def test_protocol():
    w = Wire()
    v = V.Via(w)
    assert v.smart_get() == {"health": 3, "retro_s": 5, "retro_slot": 15, "cat": 0, "tap": 1}
    v.smart_set({**v.smart_get(), "cat": 2})
    assert v.smart_get()["cat"] == 2
    h = v.health_read()
    assert len(h) == 96 and h[(0, 0)][0] == 0 and h[(5, 15)][0] == 95 and h[(2, 3)][1] == 1
    assert v.taphold_read() == [{"code": 0x2104, "tap": 90, "hold": 220, "taps": 300, "holds": 200, "misses": 3, "wait": 170, "with_key": 120}]
    v.health_reset(2, 3)
    v.health_reset()
    v.cat_lock(True)
    v.taphold_forget()
    assert [s[:2] for s in w.sets[-4:]] == [bytes([2, 35]), bytes([2, 255]), bytes([3, 1]), bytes([5, 255])] and v.cat_state() == (True, False)
    assert V.Via(Wire(False)).smart_get() is None


def raw(presses, slow=0, doubles=0, recent=0, flt=0):
    return presses.to_bytes(3, "little") + slow.to_bytes(2, "little") + bytes([doubles, recent, flt])


def test_health_verdicts():
    s = lambda *a: H.key([(0, 0)], {(0, 0): raw(*a)})["state"]
    assert [s(0), s(5000, 10, 0, 5), s(5000, 900, 0, 120), s(20, 9, 0, 120), s(5000, 0, 1), s(5000, 0, 2), s(5000, 0, 2, 0, 9)] == [H.UNUSED, H.GOOD, H.WATCH, H.GOOD, H.WATCH, H.WORN, H.WORN]
    two = H.key([(1, 13), (3, 12)], {(1, 13): raw(10), (3, 12): raw(5, 0, 2, 0, 9)})       # Backspace has two places
    assert two["presses"] == 15 and two["state"] == H.WORN
    assert "12 345 presses" in H.describe("A", H.key([(0, 0)], {(0, 0): raw(12345)})) and "never" in H.describe("A", H.key([(9, 9)], {}))
    assert "9 ms" in H.describe("A", two)


def test_blank_step():
    s = "type Hi \nblank\ntype , thanks\ntap B"
    b = M.encode(s)
    assert b == b"Hi \x01\x05, thanks\x01\x01\x05" and M.decode(b) == s
    with pytest.raises(M.MacroError):
        M.encode("blnk")


def test_two_jobs():
    assert V.two_job_code(4, "Ctrl") == 0x2104 and V.two_job_code(0x2C, "Layer 1") == 0x412C and V.two_job_code(9, "RShift") == 0x3209
    assert V.keycode_name(0x2104) == "A / Ctrl" and V.keycode_name(0x412C).endswith("/ Layer 1") and V.keycode_name(0x3209) == "F / RShift"
    with pytest.raises(ValueError):
        V.two_job_code(0x7700, "Ctrl")


def test_history(tmp_path):
    f = str(tmp_path / "h.json")
    v, h = FakeVia(), KH.History(f)
    v.enc = {(0, 0): 1, (0, 1): 1}
    km = lambda: v.read_keymap(4)
    assert h.add(km(), v.enc, now=1) and not h.add(km(), v.enc, now=2)
    v.km[1][2][3] = 0x7E00
    v.enc[(0, 1)] = 5
    assert h.add(km(), v.enc, now=3)
    h = KH.History(f)
    assert [x["time"] for x in h.versions] == [3, 1] and h.of("he") == []
    assert KH.diff(h.versions[1], h.versions[0], lambda r, c: "E") == ["Layer 1, E: %s → Lock keyboard (cat mode)" % V.keycode_name(h.versions[1]["keymap"][1][2][3]), "Layer 0, knob right: Trans → B"]
    assert KH.restore(v, h.versions[1], 4) == 2 and km() == h.versions[1]["keymap"] and v.enc[(0, 1)] == 1
    assert KH.restore(v, h.versions[1], 4) == 0
    for i in range(KH.KEEP + 5):
        v.km[0][0][0] = 100 + i
        h.add(km(), v.enc, now=10 + i)
    assert len(h.versions) == KH.KEEP
    (tmp_path / "h.json").write_text(json.dumps({"versions": [{"time": 1, "knob": {}, "keymap": [[["x"]]]}, 7, {"time": 2, "knob": {"0,0": 1}, "keymap": [[[1]]]}]}))
    assert [x["time"] for x in KH.History(f).versions] == [2]
