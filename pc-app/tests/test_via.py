import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pytest
from openzoom_app import via as V


class FakeKbd:
    """Behaves like QMK quantum/via.c + zd_tune.c, per reading the source."""

    def __init__(self, layers=3):
        self.layers = layers
        self.km = bytearray(layers * V.ROWS * V.COLS * 2)
        self.rgb = {1: [128], 2: [1], 3: [100], 4: [10, 255]}
        self.tool = {0: 1, 1: 5, 2: 2, 5: 0, 6: 0, 7: 0, 8: 0}
        self.saved = []
        self.lopts = 0
        self.enc = {(0, 0, 0): 0x81, (0, 0, 1): 0x80}
        self.sent = []

    def exchange(self, d):
        self.sent.append(bytes(d))
        r = bytearray(d)
        c = d[0]
        if c == V.GET_PROTOCOL:
            r[1:3] = (0x000D).to_bytes(2, "big")
        elif c == V.GET_KB_VALUE:
            r[2:6] = (0x1234 if d[1] == V.KB_FIRMWARE_VERSION else self.lopts if d[1] == V.KB_LAYOUT_OPTIONS else 8).to_bytes(4, "big")
        elif c == V.GET_ENCODER:
            v = self.enc.get((d[1], d[2], d[3]), 0)
            r[4], r[5] = v >> 8, v & 255
        elif c == V.SET_ENCODER:
            self.enc[(d[1], d[2], d[3])] = (d[4] << 8) | d[5]
        elif c == V.SET_KB_VALUE and d[1] == V.KB_LAYOUT_OPTIONS:
            self.lopts = int.from_bytes(d[2:6], "big")
        elif c == V.GET_LAYER_COUNT:
            r[1] = self.layers
        elif c == V.GET_KEYCODE:
            o = ((d[1] * V.ROWS + d[2]) * V.COLS + d[3]) * 2
            r[4], r[5] = self.km[o], self.km[o + 1]
        elif c == V.SET_KEYCODE:
            o = ((d[1] * V.ROWS + d[2]) * V.COLS + d[3]) * 2
            self.km[o], self.km[o + 1] = d[4], d[5]
        elif c == V.GET_BUFFER:
            off, n = (d[1] << 8) | d[2], d[3]
            r[4:4 + n] = self.km[off:off + n]
        elif c == V.KEYMAP_RESET:
            self.km = bytearray(len(self.km))
        elif c == V.CUSTOM_GET and d[1] == V.CH_RGB:
            v = self.rgb[d[2]]
            r[3:3 + len(v)] = bytes(v)
        elif c == V.CUSTOM_SET and d[1] == V.CH_RGB:
            self.rgb[d[2]] = list(d[3:3 + len(self.rgb[d[2]])])
        elif c == V.CUSTOM_GET and d[1] == V.CH_TOOL and d[2] == V.TOOL_VALUE_ID and d[3] in self.tool:  # others: unhandled, as in zd_tune.c
            r[4] = self.tool[d[3]]
        elif c == V.CUSTOM_SET and d[1] == V.CH_TOOL and d[2] == V.TOOL_VALUE_ID:
            self.tool[d[3]] = d[4]
        elif c == V.CUSTOM_SAVE:
            self.saved.append(d[1])
        else:
            r[0] = V.UNHANDLED
        return bytes(r)


def test_info():
    v = V.Via(FakeKbd())
    assert v.protocol_version() == 0x000D
    assert v.firmware_version() == 0x1234
    assert v.layer_count() == 3


def test_keycode_roundtrip_and_buffer():
    k = FakeKbd()
    v = V.Via(k)
    v.set_keycode(1, 2, 3, 0x7E10)
    assert v.get_keycode(1, 2, 3) == 0x7E10
    km = v.read_keymap(3)
    assert km[1][2][3] == 0x7E10 and km[0][0][0] == 0
    assert len(km) == 3 and len(km[0]) == 6 and len(km[0][0]) == 16
    assert k.sent[-1][0] == V.GET_BUFFER
    v.reset_keymap()
    assert v.get_keycode(1, 2, 3) == 0


def test_set_keycode_encoding():
    k = FakeKbd()
    V.Via(k).set_keycode(2, 5, 12, 0x5221)
    assert k.sent[-1][:6] == bytes([5, 2, 5, 12, 0x52, 0x21]) and len(k.sent[-1]) == 32


def test_rgb():
    k = FakeKbd()
    v = V.Via(k)
    assert v.rgb_get() == {"brightness": 128, "effect": 1, "speed": 100, "hue": 10, "sat": 255}
    v.rgb_set("color", 50, 60)
    v.rgb_set("effect", 3)
    assert k.sent[-2][:5] == bytes([7, 3, 4, 50, 60])
    assert v.rgb_get()["hue"] == 50 and v.rgb_get()["effect"] == 3
    v.rgb_save()
    assert k.sent[-1][:2] == bytes([9, 3])


def test_tool():
    k = FakeKbd()
    v = V.Via(k)
    assert v.tool_get() == {"usb_rate": 1, "debounce_ms": 5, "debounce_mode": 2, "deep_sleep_min": 15,
                              "lights_s": 60, "screen_min": 0, "dim_s": 20, "charge_weak": None}
    v.tool_set(V.TOOL_LIGHTS, 12)  # 12 x 5 s
    v.tool_set(V.TOOL_SCREEN, 7)
    v.tool_set(V.TOOL_DIM, 45)
    t = v.tool_get()
    assert (t["lights_s"], t["screen_min"], t["dim_s"]) == (60, 7, 45)
    v.tool_set(V.TOOL_DEEP_SLEEP, 30)
    assert v.tool_get()["deep_sleep_min"] == 30
    v.tool_set(V.TOOL_USB_RATE, 4)
    assert k.sent[-1][:5] == bytes([7, 0, 4, 0, 4])
    v.tool_save()
    assert k.sent[-1][:2] == bytes([9, 0])
    assert v.tool_get()["usb_rate"] == 4


def test_unhandled_and_errors():
    class T:
        def exchange(self, d):
            return bytes([0xFF]) + bytes(31)
    with pytest.raises(V.ViaError):
        V.Via(T()).protocol_version()
    class S:
        def exchange(self, d):
            return b"\x01\x00"
    with pytest.raises(V.ViaError):
        V.Via(S()).protocol_version()


def test_names():
    assert V.keycode_name(0x04) == "A"
    assert V.keycode_name(0x5221) == "MO(1)"
    assert V.keycode_name(0x7E10) == "Screen up"
    assert V.keycode_name(0x7C00) == "Bootloader"
    assert V.keycode_name(0x1234) == "0x1234"
    labels = [n for n, c in V.picker_entries()]
    assert "Bootloader" not in labels and "Reboot" not in labels
    assert 0x7C00 not in [c for n, c in V.picker_entries()]


def test_no_dangerous_commands():
    for name in ("BOOTLOADER", "EEPROM_RESET", "JUMP"):
        assert not hasattr(V, name)
    assert not any(v in (0x0A, 0x0B) for k, v in vars(V).items() if k.isupper() and isinstance(v, int) and k not in ("ROWS", "COLS", "REPORT") and not k.endswith("_VALUE_ID"))


def test_layout_options_and_encoder():
    k = FakeKbd()
    v = V.Via(k)
    assert v.layout_options() == 0
    v.set_layout_options(0x00000101)
    assert k.sent[-1][:6] == bytes([3, 2, 0, 0, 1, 1])
    assert v.layout_options() == 0x101
    assert v.get_encoder(0, 0, True) == 0x80 and v.get_encoder(0, 0, False) == 0x81
    v.set_encoder(0, 0, True, 0x00AE)
    assert k.sent[-1][:6] == bytes([0x15, 0, 0, 1, 0, 0xAE])
    assert v.get_encoder(0, 0, True) == 0xAE


def test_stray_screen_report_is_skipped():
    """A 0x1C report from the keyboard in place of the reply must not fail the command."""
    class T:
        def __init__(self):
            self.n = 0

        def exchange(self, data):
            self.n += 1
            if self.n == 1:
                return bytes([0x1C, 0x03]) + bytes(30)
            return bytes(data)

    v = V.Via(T())
    v.set_keycode(0, 1, 13, 0x7E00)
    assert v.t.n == 2


def test_enter_dfu_sends_one_command():
    k = FakeKbd()
    V.Via(k).enter_dfu()
    assert k.sent[-1][:5] == bytes([7, 0, 4, 9, 0xD5])


def test_custom_keycode_parse():
    assert V.parse_custom_keycode("0x0004") == 4
    assert V.parse_custom_keycode(" 7c16 ") == 0x7C16
    assert V.parse_custom_keycode("FFFF") == 0xFFFF
    for bad in ("", "0x", "12345", "xyz", "-1", None):
        assert V.parse_custom_keycode(bad) is None
    assert V.is_risky_keycode(0x7C00) and V.is_risky_keycode(0x7C03) and not V.is_risky_keycode(0x0004)
