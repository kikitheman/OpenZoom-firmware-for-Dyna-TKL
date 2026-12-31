# SPDX-License-Identifier: GPL-3.0-or-later
"""The findings of BUGS.md in the PC app, each as it happened."""
import json
import time

import pytest

from openzoom_app import appprofiles as AP, backup, hostremap, macros as M, settings, via as V
from fakevia import FakeVia

pytest.importorskip("PySide6")
from test_qt_preview import app                                   # noqa: E402,F401  (the one Qt application of the tests)


class Kb(FakeVia):
    appmap = []

    def appmap_set(self, entries):
        self.appmap = list(entries)


@pytest.fixture(autouse=True)
def own_folder(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))


def profiles(kb):
    src = V.keycode_name(kb.km[0][0][0])
    AP.save({"enabled": True, "profiles": [{"name": "g", "exe": "game.exe", "rules": [{"src": src, "dst": "Z"}],
                                            "light": {"on": True, "effect": 1, "hue": 200, "sat": 255, "brightness": 255}}]})


def test_killed_app_leaves_nothing_behind():                              # B2, B3
    kb, front = Kb(), ["game.exe"]
    profiles(kb)
    AP.Engine(lambda: (kb, kb.km), foreground=lambda: front[0]).tick()
    assert kb.appmap and kb.rgb["hue"] == 200
    front[0] = "explorer.exe"
    AP.Engine(lambda: (kb, kb.km), foreground=lambda: front[0]).tick()    # started again
    assert kb.appmap == [] and kb.rgb["hue"] == 10
    assert settings.load().get("app_light_saved") is None


def test_half_written_macros_do_not_play():                               # B4
    buf, left = bytearray(1024), [2]

    def x(cmd, hi, lo, n, *blk):
        if not left[0]:
            raise V.TransportError("unplugged")
        left[0] -= 1
        buf[(hi << 8) | lo:((hi << 8) | lo) + n] = bytes(blk)
    via = V.Via.__new__(V.Via)
    via._x = x
    with pytest.raises(V.TransportError):
        via.macro_write(bytes(1024), M.pack(["type " + "b" * 40], 1024))
    assert buf[-1] != 0
    left[0] = 99
    via.macro_write(bytes(buf), M.pack(["type " + "c" * 40], 1024))
    assert buf[-1] == 0 and M.unpack(bytes(buf), 1) == ["type " + "c" * 40]


def test_damaged_settings_are_kept():                                     # B5
    settings.save({"theme": "dark"})
    with open(settings.path(), "w") as f:
        f.write('{"theme": "da')
    settings.update(last_page="keys")
    with open(settings.path().replace("settings.json", "settings.damaged.json")) as f:
        assert f.read() == '{"theme": "da'


def test_backup_with_a_wrong_value_is_refused_whole():                    # B9
    b = {"format": backup.FORMAT, "version": backup.VERSION, "keymap": [[[0] * 18 for _ in range(6)]], "rgb": {}, "encoder": {},
         "layout_options": 0, "tool": {"lights_s": "x"}}
    with pytest.raises(ValueError, match="keyboard settings"):
        backup.loads(json.dumps(b), 6, 18)


def test_release_windows_refused_is_tried_again():                        # B14
    sent, locked = [], [False]
    t = hostremap.Translator(lambda vk, down: not (locked[0] and not down) and (sent.append((vk, down)) or True))
    t.set_rules({1: ([0x11], 0x41)})
    t.event(1, True)
    locked[0] = True
    t.event(1, False)
    assert (0x11, False) not in sent
    locked[0] = False
    t.settle()
    assert (0x11, False) in sent and (0x41, False) in sent and not t.owed


def test_second_keyboard_is_not_taken_for_the_first():                    # B8
    assert V.same_path("a", ["b", "a"]) == "a"
    assert V.same_path("a", ["c"]) == "c"
    assert V.same_path("a", ["b", "c"]) is None


def test_save_takes_the_layer_light_that_still_waited(app):               # B6, B3 (Save), B12
    from openzoom_qt.kbdbridge import KeyboardBridge

    class Slow(Kb):
        kept = None

        def layerlight_set(self, n, d):
            time.sleep(0.05)
            super().layerlight_set(n, d)

        def tool_save(self):
            self.kept = [dict(x) for x in self.ll]

        def rgb_save(self):
            self.stored = dict(self.rgb)

    def wait(done):
        end = time.time() + 5
        while not done() and time.time() < end:
            app.processEvents()
            time.sleep(0.01)
        assert done()
    k, kb = KeyboardBridge(), Slow()
    k.via, k._connected, k.rgb = kb, True, kb.rgb_get()
    k.setLayerLight(1, "on", True)
    k.setLayerLight(2, "on", True)
    k.saveSettings()
    wait(lambda: kb.kept is not None)
    assert [d["on"] for d in kb.kept] == [True, True, False]
    e = AP.Engine(lambda: (None, None))
    k.profile_light = e
    e.sync_light(kb, {"effect": 1, "hue": 200, "sat": 255, "brightness": 255})
    k.saveLighting()
    wait(lambda: getattr(kb, "stored", None) is not None)
    assert kb.stored["hue"] == 10 and e.light_applied is None
    k._ex.shutdown()


def test_damaged_blocks_are_named():                                      # B10
    via = V.Via.__new__(V.Via)
    via._x = lambda *c: bytes((c[0], c[1], c[2], c[3], 2 | 64)) + bytes(27)
    assert via.damaged_blocks() == ["advanced keys", "key colours"]
