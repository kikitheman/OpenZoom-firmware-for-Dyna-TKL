import os, sys, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pytest
from openzoom_app import via as V, backup
from test_via import FakeKbd


def test_roundtrip():
    k = FakeKbd()
    v = V.Via(k)
    v.set_keycode(0, 1, 2, 0x0004)
    v.tool_set(V.TOOL_SCREEN, 5)
    b = backup.make_backup(v, k.layers, 0x101, {(0, 1): 0x80})
    text = backup.dumps(b)
    k2 = FakeKbd()
    v2 = V.Via(k2)
    b2 = backup.loads(text, V.ROWS, V.COLS)
    k2.rgb[1] = [200]  # brightness differs on this keyboard
    changes = backup.apply_backup(v2, b2, v2.read_keymap(k2.layers), k2.layers)
    assert "1 key" in changes and "brightness 200 -> 128" in changes and "screen off (min) 0 -> 5" in changes
    assert v2.get_keycode(0, 1, 2) == 4
    again = backup.apply_backup(v2, b2, v2.read_keymap(k2.layers), k2.layers)
    assert again == [] or all("layout" in c for c in again)
    assert v2.tool_get()["screen_min"] == 5
    assert v2.layout_options() == 0x101
    assert k2.saved.count(3) == 2 and k2.saved.count(0) == 2  # one save each per restore, lighting and tool


def test_rejects_bad_files():
    for bad in ("nope", "{}", json.dumps({"format": "openzoom-settings", "version": 9})):
        with pytest.raises(ValueError):
            backup.loads(bad, V.ROWS, V.COLS)
    k = FakeKbd()
    b = backup.make_backup(V.Via(k), k.layers, 0, {})
    b["keymap"][0][0][0] = 70000
    with pytest.raises(ValueError):
        backup.loads(json.dumps(b), V.ROWS, V.COLS)


def owner():
    """A stand-in keyboard with something in every part."""
    from test_qt_smart import keyboard
    from openzoom_app import macros as M
    v = keyboard()
    v.macro = bytearray(M.pack(["type hello", "", "type bye"], 1024))
    v.socd_set(2, True, [(4, 7), (26, 22), (0, 0), (0, 0)])
    v.extras_set(0, 1, bytes(range(1, 9)))
    v.extras_set(3, 7, bytes((1, 4, 5, 0)))
    v.layerlight_set(2, dict(on=True, effect=3, hue=9, sat=8, brightness=7))
    v.t.leds[30:33] = b"\x01\x02\x03"
    v.game_options(5)
    v.smart_set({"health": 1, "retro_s": 5, "retro_slot": 14, "cat": 2, "tap": 0})
    v.steer_set({**v.steer_get(), "pad": 0, "turn": 33})
    v.autocorrect_set(True, True)
    return v


def parts(v):
    b = backup.read(v)
    return {k: b[k] for k in backup.PARTS}


def test_every_part_comes_back():
    a = owner()
    text = backup.dumps(backup.read(a))
    b = backup.loads(text, V.ROWS, V.COLS)
    assert b["version"] == 2 and backup.missing(b) == []
    from test_qt_smart import keyboard
    n, no = keyboard(), []
    assert parts(n) != parts(a)
    changes = backup.apply_backup(n, b, n.read_keymap(4), 4, skipped=no)
    assert parts(n) == parts(a) and no == [] and n.t.pk_saved == 1
    assert set(backup.PARTS.values()) <= set(changes) and backup.RECONNECT == changes[-1]
    assert n.log[-1][0] == "steer" and n.saved[-1] == "tool"        # the keyboard may reconnect after steering: nothing but the save comes later
    n.log.clear()
    assert backup.apply_backup(n, b, n.read_keymap(4), 4) == [] and n.t.pk_saved == 1
    assert not {x[0] for x in n.log} & {"macro", "socd", "extras", "ll", "gameopt", "smart", "steer", "ac"}


def test_parts_the_keyboard_does_not_give_are_named(monkeypatch):
    a, n = owner(), owner()
    full = backup.read(a)

    def refuse(*_):
        raise V.ViaError("refused")                                  # macros over Bluetooth
    n.macro_read, n.new = refuse, False                              # and a firmware without the newer settings
    assert backup.missing(backup.read(n)) == ["macros", "game mode", "smart keys", "auto-correct switches", "steering"]
    no = []
    backup.apply_backup(n, full, n.read_keymap(4), 4, skipped=no)
    assert no == ["macros", "game mode", "smart keys", "auto-correct switches", "steering"]

    def lost(*_):
        raise V.TransportError("unplugged")
    a.macro_read = lost
    with pytest.raises(V.TransportError):                            # a lost connection is no backup without macros, it is no backup
        backup.read(a)


def test_macros_that_do_not_fit_change_nothing():
    b, n, no = backup.read(owner()), owner(), []
    b["macros"] = "41" * 1024
    before = bytes(n.macro)
    backup.apply_backup(n, b, n.read_keymap(4), 4, skipped=no)
    assert no == ["macros"] and bytes(n.macro) == before


def test_version_1_files_and_damaged_parts():
    good = backup.read(owner())
    old = json.loads(backup.dumps({**good, "version": 1, "socd": "text of an early tool"}))
    assert not set(backup.loads(json.dumps(old), V.ROWS, V.COLS)) & set(backup.PARTS)
    for key, bad in (("macros", "xyz"), ("socd", {"mode": 9, "enabled": True, "pairs": []}), ("advanced", {"2,0": "00"}), ("layer_lights", [1]), ("perkey", ["ffffff"]),
                     ("game", {"options": 300}), ("smart", {}), ("steering", {"pad": 1}), ("macros", None)):
        with pytest.raises(ValueError):
            backup.loads(json.dumps({**good, key: bad}), V.ROWS, V.COLS)


def test_automatic_files_never_replace_each_other(tmp_path):
    a = owner()
    files = {backup.save_auto(a, str(tmp_path / "bk"))[0] for _ in range(3)}
    assert len(files) == 3 and all(backup.loads(open(f, encoding="utf-8").read(), V.ROWS, V.COLS) for f in files)
