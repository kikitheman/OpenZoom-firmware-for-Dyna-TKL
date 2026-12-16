import json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pytest
from openzoom_app import perkey as P, kbd_layout as L
from openzoom_app.layout_data import LEDS

KB = os.path.join(os.path.dirname(__file__), "..", "..", "firmware", "qmk", "keyboards", "meletrix", "zoom_dyna", "keyboard.json")


class FakeFw:
    """Mirror of zd_perkey.c as written (raw HID 0x2A)."""

    def __init__(self, supported=True):
        self.pk = [(255, 255, 255)] * 100
        self.eeprom, self.mode, self.supported, self.sent = None, 1, supported, []

    def exchange(self, d):
        d = bytes(d)
        self.sent.append(d)
        if not self.supported or d[0] != 0x2A:
            return bytes([0xFF]) + d[1:]
        r = bytearray(32)
        r[0], r[1] = 0x2A, d[1]
        s = d[1]
        if s == 0:
            r[3:9] = bytes([1, 100, 30, self.mode, self.eeprom == self.pk, 92])
        elif s == 1:
            if d[2] >= 100:
                r[2] = 1
            else:
                self.pk[d[2]] = tuple(d[3:6])
        elif s in (2, 3):
            st, n = d[2], d[3]
            if not 1 <= n <= 9 or st + n > 100:
                r[2] = 1
            elif s == 2:
                for i in range(n):
                    self.pk[st + i] = tuple(d[4 + 3 * i:7 + 3 * i])
            else:
                r[3], r[4] = st, n
                for i in range(n):
                    r[5 + 3 * i:8 + 3 * i] = bytes(self.pk[st + i])
        elif s == 4:
            self.eeprom = list(self.pk)
        elif s == 5:
            self.mode = 30 if d[2] else 1
        elif s == 6:
            self.pk = [tuple(d[2:5])] * 100
        else:
            r[2] = 1
        return bytes(r)


def test_encoding_bytes():
    assert P.enc_set_one(5, (1, 2, 3)) == bytes([0x2A, 1, 5, 1, 2, 3])
    assert P.enc_set_batch(10, [(1, 2, 3), (4, 5, 6)]) == bytes([0x2A, 2, 10, 2, 1, 2, 3, 4, 5, 6])
    assert P.enc_get(90, 9) == bytes([0x2A, 3, 90, 9])
    assert P.enc_mode(True) == bytes([0x2A, 5, 1]) and P.enc_fill((9, 8, 7)) == bytes([0x2A, 6, 9, 8, 7])
    for bad in (lambda: P.enc_set_one(100, (0, 0, 0)), lambda: P.enc_set_one(0, (256, 0, 0)),
                lambda: P.enc_set_batch(95, [(0, 0, 0)] * 6), lambda: P.enc_set_batch(0, [(0, 0, 0)] * 10),
                lambda: P.enc_get(0, 0)):
        with pytest.raises(ValueError):
            bad()


def test_runs():
    assert P.runs({1, 2, 3, 10}) == [(1, 3), (10, 1)]
    assert P.runs(set(range(0, 20))) == [(0, 9), (9, 9), (18, 2)]
    assert P.runs(set()) == []


def test_roundtrip_and_save():
    fw = FakeFw()
    c = P.PerKeyClient(fw)
    info = c.info()
    assert info["leds"] == 100 and info["underglow_first"] == 92 and info["saved"] is False
    cols = [(i, 255 - i, i // 2) for i in range(100)]
    c.write(cols, set(range(100)))
    assert c.read_all() == cols and fw.pk == cols
    c.save()
    assert c.info()["saved"] is True
    c.mode(True)
    assert c.info()["mode"] == 30
    c.fill((0, 0, 0))
    assert c.read_all() == [(0, 0, 0)] * 100
    assert all(len(d) == 32 for d in fw.sent)


def test_unsupported_firmware_and_rejection():
    with pytest.raises(P.PerKeyError, match="no per-key"):
        P.PerKeyClient(FakeFw(False)).info()
    with pytest.raises(P.PerKeyError):
        P.PerKeyClient(FakeFw())._x(bytes([0x2A, 9]))


def test_led_matches_keyboard_json():
    if not os.path.exists(KB):
        pytest.skip("firmware not present")
    lay = json.load(open(KB))["rgb_matrix"]["layout"]
    assert len(lay) == P.LED_COUNT
    for i in range(P.KEY_LEDS):
        assert lay[i]["flags"] == 4
        if "matrix" in lay[i]:  # left shift has a 2nd LED (66) with no matrix cell of its own
            assert P.CELL_TO_LED[tuple(lay[i]["matrix"])] == i
    assert all(lay[i]["flags"] == 2 and "matrix" not in lay[i] for i in P.UNDERGLOW)


def test_every_led_reachable_from_a_drawn_key():
    opts = [{}, {"split_space": True, "split_lshift": True, "split_rshift": True, "split_bspace": True},
            {"iso_enter": True}]
    for o in opts:
        keys = [k for k in L.build(options=o, encoders=False) if k.kind == "key"]
        leds = sorted(l for k in keys for l in P.key_leds(k.cells))
        assert sorted(set(leds)) == list(range(P.KEY_LEDS)), o  # every key LED is reachable (split right shift cells share LED 78)
    knob = [k for k in L.build(encoders=False) if k.kind == "knob"][0]
    assert P.key_leds(knob.cells) == ()
    assert len(P.UNDERGLOW) == 8  # underglow LEDs are drawn as a separate strip


tk = pytest.importorskip("tkinter")


def test_panel_writes_to_keyboard(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no display")
    from openzoom_app import theme
    from openzoom_app.perkey_tab import PerKeyPanel
    theme.apply(root, "dark")
    fw = FakeFw()
    p = PerKeyPanel(root, lambda cell: "x", lambda *a: None)
    p.pack(fill="both", expand=True)
    root.geometry("1000x600")
    root.update()
    p.attach(P.PerKeyClient(fw))
    from openzoom_app import bgio
    bgio.settle(root)
    p.view.select([3, 4, 5, 95])
    p.assign(p.view.selected, (10, 20, 30))
    end = time.time() + 3
    while time.time() < end and fw.pk[95] != (10, 20, 30):
        root.update()
        time.sleep(0.01)
    assert fw.mode == 30  # another effect was active (mode 1): writing colours switched the keyboard to the per-key effect
    assert [fw.pk[i] for i in (3, 4, 5, 95)] == [(10, 20, 30)] * 4 and fw.pk[6] == (255, 255, 255)
    p.save()
    assert fw.eeprom == fw.pk
    assert sorted(l for it in p.view.layout_items() for l in it[0]) == list(range(100))
    root.destroy()
