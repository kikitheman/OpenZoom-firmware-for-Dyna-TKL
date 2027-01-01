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


def test_unsaved_drafts_survive_a_reconnect(app):
    from openzoom_qt.kbdbridge import KeyboardBridge

    def wait(cond):
        for _ in range(200):
            app.processEvents()
            if cond():
                return True
            time.sleep(0.02)
        return False

    kb = FakeVia()
    k = KeyboardBridge()
    k.open_fn = lambda: (kb.t, kb)

    def connect():
        k.connect()
        assert wait(lambda: k.connected and not k._busy and k.pk_ok and k.pk_kept is not None)
        for _ in range(20):
            app.processEvents()
            time.sleep(0.01)

    def names():
        return {n for n, _ in k.unsaved()}

    connect()
    k.setRgb("hue", 99)
    k.setLayerLight(1, "on", True)
    k.perkeyAssign([3], 1, 2, 3)
    k.toolEdit("ms", k.toolState()["ms"] + 3)
    wanted = k.toolState()["ms"]
    assert wait(lambda: kb.rgb["hue"] == 99 and kb.ll[0]["on"] and bytes(kb.t.leds[9:12]) == b"\x01\x02\x03")
    assert {"rgb", "layers", "perkey", "tool"} <= names()

    connect()                                    # only the link was lost: the keyboard still runs the edits
    assert {"rgb", "layers", "perkey", "tool"} <= names() and k.rgb_kept["hue"] == 10

    kb.rgb["hue"], kb.ll[0]["on"] = 10, False     # switched off and on: back to what it had saved
    kb.t.leds[9:12] = b"\xff\xff\xff"
    connect()
    assert wait(lambda: kb.rgb["hue"] == 99 and kb.ll[0]["on"] and bytes(kb.t.leds[9:12]) == b"\x01\x02\x03")
    assert {"rgb", "layers", "perkey", "tool"} <= names() and k.toolState()["ms"] == wanted

    kb.rgb["hue"] = 55                            # changed on the keyboard itself meanwhile: that counts
    connect()
    assert k.rgb["hue"] == 55 and "rgb" not in names()


def test_key_pair_mode_and_switch_are_saved_and_shown_again(app):
    from openzoom_qt.kbdbridge import KeyboardBridge

    def wait(cond):
        for _ in range(200):
            app.processEvents()
            if cond():
                return True
            time.sleep(0.02)
        return False

    kb = FakeVia()
    k = KeyboardBridge()
    k.open_fn = lambda: (kb.t, kb)

    def connect():
        k.connect()
        assert wait(lambda: k.connected and not k._busy and k.socd_ok)

    connect()
    pairs = [["A", "D"], ["W", "S"], ["(none)", "(none)"], ["(none)", "(none)"]]
    for number, mode in enumerate(k.socdModes, 1):
        for on in (True, False):
            k.socdEdit(on, mode, pairs)
            assert "socd" in {n for n, _ in k.unsaved()}
            k.keep()
            assert wait(lambda: k.socd_draft is None)
            assert (kb.socd_get()["mode"], kb.socd_get()["enabled"]) == (number, on) and kb.saved[-1] == "tool"
            connect()
            assert k.socdState() == {"enabled": on, "mode": mode, "pairs": pairs} and not k.unsaved()


def test_lighting_key_during_a_programs_lighting_works_on_your_own():
    kb, front = Kb(), ["game.exe"]
    profiles(kb)
    engine = AP.Engine(lambda: (kb, kb.km), foreground=lambda: front[0])
    engine.tick()
    assert kb.rgb["hue"] == 200 and kb.lent["hue"] == 10
    engine.own_light_changed("sat", 99)                 # a slider in the app meanwhile
    engine.tick()
    assert kb.lent["sat"] == 99
    kb.press_light_key(8)
    assert kb.stored_rgb["hue"] == 18                    # not the program's 200 + 8
    engine.tick()
    assert kb.rgb["hue"] == 18 and engine.light_saved is None and settings.load().get("app_light_saved") is None
    front[0] = "explorer.exe"
    engine.tick()
    assert kb.rgb["hue"] == 18                           # the old value does not come back over it
    front[0] = "game.exe"
    engine.tick()
    assert kb.rgb["hue"] == 200 and kb.lent["hue"] == 18
    front[0] = "explorer.exe"
    engine.tick()
    assert kb.rgb["hue"] == 18 and kb.lent is None


def test_an_edit_made_while_the_last_one_is_saved_waits(app):
    from openzoom_qt.kbdbridge import KeyboardBridge

    def wait(cond):
        for _ in range(200):
            app.processEvents()
            if cond():
                return True
            time.sleep(0.02)
        return False
    kb = FakeVia()
    k = KeyboardBridge()
    k.open_fn = lambda: (kb.t, kb)
    k.connect()
    assert wait(lambda: k.connected and not k._busy and k.socd_ok)
    pairs = [["A", "D"], ["(none)", "(none)"], ["(none)", "(none)"], ["(none)", "(none)"]]
    k.toolEdit("dim", 31)
    k.socdEdit(True, k.socdModes[0], pairs)
    k.keep()
    k.toolEdit("dim", 47)                         # the slider moves on before the keyboard has answered
    k.socdEdit(True, k.socdModes[1], pairs)
    assert wait(lambda: k.socd["enabled"] and k.tool["dim_s"] == 31)
    assert k.toolState()["dim"] == 47 and k.socdState()["mode"] == k.socdModes[1]
    assert {"tool", "socd"} <= {n for n, _ in k.unsaved()}
    k.keep()
    assert wait(lambda: not k.unsaved() and kb.tool_get()["dim_s"] == 47 and kb.socd_get()["mode"] == 2)


def test_a_late_answer_for_the_city_typed_before_is_dropped(monkeypatch):
    pytest.importorskip("PySide6")
    import threading
    import types
    from openzoom_app import weather as W
    from openzoom_qt import backend as B
    first, shown = threading.Event(), []

    def lookup(city):
        if city == "Be":
            first.wait(5)
        return dict(name=city, icon=1)
    monkeypatch.setattr(W, "lookup", lookup)
    monkeypatch.setattr(B, "settings", types.SimpleNamespace(update=lambda **k: None, get=lambda k: "C"))
    me = types.SimpleNamespace(weatherResult=types.SimpleNamespace(emit=lambda *a: shown.append(a[1])), _summary=lambda d: d["name"])
    for city in ("Be", "Bern"):
        before = set(threading.enumerate())
        B.Backend.lookupWeather(me, city)
        if city == "Be":
            slow = (set(threading.enumerate()) - before).pop()
    for t in threading.enumerate():
        if t.name == "oz-qt-weather" and t is not slow:
            t.join(5)
    first.set()
    slow.join(5)
    assert shown == ["Bern"] and me._weather["name"] == "Bern"
