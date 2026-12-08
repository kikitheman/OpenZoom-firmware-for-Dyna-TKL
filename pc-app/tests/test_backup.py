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
