"""The Hall Effect board (firmware/qmk/keyboards/openzoom/zoom_dyna_he) at the level of its 32-byte messages: it refuses every Tool setting
except number 12, charging from weak USB ports."""
from openzoom_app import backup, via as V


class Board:
    def __init__(self, known):
        self.known = known                               # {setting: value}

    def exchange(self, d):
        d = bytearray(d)
        if d[0] in (V.CUSTOM_GET, V.CUSTOM_SET):
            if d[1:3] != bytes((V.CH_TOOL, V.TOOL_VALUE_ID)) or d[3] not in self.known:
                d[0] = V.UNHANDLED
            elif d[0] == V.CUSTOM_SET:
                self.known[d[3]] = d[4]
            else:
                d[4] = self.known[d[3]]
        return bytes(d)


def test_charging_setting_over_the_wire():
    b = Board({V.TOOL_CHARGE_WEAK: 1})
    via = V.Via(b)
    t = via.tool_get()
    assert t["charge_weak"] == 1 and t["usb_rate"] is None and t["deep_sleep_min"] is None
    via.tool_set(V.TOOL_CHARGE_WEAK, 0)
    assert via.tool_get()["charge_weak"] == 0


def test_the_stock_keyboard_has_no_charging_setting():
    t = V.Via(Board({0: 8, 1: 5, 2: 1, 5: 10, 6: 12, 7: 0, 8: 20})).tool_get()
    assert t["charge_weak"] is None and t["usb_rate"] == 8 and t["lights_s"] == 60


def test_a_backup_carries_the_setting_only_to_a_board_that_has_it():
    from fakevia import FakeHeVia, FakeVia
    he = FakeHeVia()
    b = backup.make_backup(he, 4, 0, {})
    he.tool_set(V.TOOL_CHARGE_WEAK, 0)
    assert any("weak" in c for c in backup.apply_backup(he, b, he.read_keymap(4), 4)) and he.tool_get()["charge_weak"] == 1
    stock = FakeVia()
    backup.apply_backup(stock, b, stock.read_keymap(4), 4)
    assert not [x for x in stock.log if x[0] == "tool"]
