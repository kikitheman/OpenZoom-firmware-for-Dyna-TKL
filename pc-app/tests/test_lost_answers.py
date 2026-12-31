# SPDX-License-Identifier: GPL-3.0-or-later
"""One answer that gets lost, or a settings file that is held for a moment, must not leave the app with wrong or missing settings."""
import builtins
import json
import os
import time

import pytest

from openzoom_app import appprofiles, backup, settings, via as V


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "path", lambda: str(tmp_path / "settings.json"))
    monkeypatch.setattr(settings, "WAIT_S", 0.001)
    return tmp_path


def _held(monkeypatch, name, times):
    """The file cannot be opened `times` times, as on Windows while another program has it."""
    real, left = builtins.open, [times]

    def opened(p, *a, **k):
        if str(p).endswith(name) and left[0]:
            left[0] -= 1
            raise PermissionError(13, "held")
        return real(p, *a, **k)
    monkeypatch.setattr(builtins, "open", opened)


def test_settings_that_cannot_be_read_are_never_written_over(home, monkeypatch):
    settings.save({"a": 1, "games": {"x": 1}})
    _held(monkeypatch, "settings.json", 10 ** 6)
    settings.update(b=2)
    settings.reset_prefs()
    monkeypatch.undo()
    assert json.loads((home / "settings.json").read_text()) == {"a": 1, "games": {"x": 1}}


def test_a_file_held_for_a_moment(home, monkeypatch):
    settings.save({"a": 1})
    _held(monkeypatch, "settings.json", 3)
    assert settings.update(b=2) == {"a": 1, "b": 2}
    real, left = os.replace, [3]

    def replace(a, b):
        if left[0]:
            left[0] -= 1
            raise PermissionError(5, "held")
        real(a, b)
    monkeypatch.setattr(os, "replace", replace)
    settings.update(c=3)
    assert settings.load() == {"a": 1, "b": 2, "c": 3}


@pytest.fixture
def bridge(home, monkeypatch):
    pytest.importorskip("PySide6")
    from PySide6.QtGui import QGuiApplication
    app = QGuiApplication.instance() or QGuiApplication([])
    from openzoom_qt import kbdbridge
    monkeypatch.setattr(kbdbridge, "RETRY_MS", 20)
    k = kbdbridge.KeyboardBridge()
    k._connected = True

    def wait(ok, s=4):
        end = time.time() + s
        while not ok() and time.time() < end:
            app.processEvents()
            time.sleep(0.005)
        assert ok()
    yield k, wait
    k._ex.shutdown()
    app.processEvents()


class Shaky:
    """A keyboard whose next `lose` commands get no answer."""
    def __init__(self, lose=0):
        self.lose, self.opt, self.steer = lose, 1, dict({f: 1 for f in V.STEER_FIELDS}, pad=0, buttons=[0] * len(V.STEER_BUTTONS))
        self.smart = dict.fromkeys(V.SMART_FIELDS, 1)

    def _x(self):
        if self.lose:
            self.lose -= 1
            raise V.TransportError("no answer")

    def __getattr__(self, name):
        def f(*a):
            self._x()
            return {"game_get": {"options": self.opt}, "steer_get": self.steer, "smart_get": self.smart}.get(name)
        return f

    def game_options(self, m):
        self._x()
        self.opt = m

    def steer_set(self, s):
        self._x()
        self.steer = s


def test_game_settings_after_lost_answers(bridge):
    from openzoom_qt.gamebridge import Games
    k, wait = bridge
    k.via = v = Shaky(2)
    g = Games(k)
    g.connection()
    wait(lambda: g.game is not None)                       # asked again by itself
    v.lose = 1
    g.setOption(next(iter(V.GAME_OPTIONS)), False)
    wait(lambda: g.game["options"] == 1)                   # not taken: the page shows what the keyboard has
    v.lose = 1
    new = dict(g.steer, turn=9)
    g.steer = new
    g._write_steer()
    wait(lambda: g.steer["turn"] == 1)
    g.steer = new
    g._write_steer()                                       # the same again is not taken for written
    wait(lambda: v.steer["turn"] == 9)


def test_smart_settings_after_lost_answers(bridge):
    from openzoom_qt.smartbridge import Smart
    k, wait = bridge
    k.via = v = Shaky(1)
    s = Smart(k)
    s.connection()
    wait(lambda: s.cfg is not None)
    v.lose = 1
    f = V.SMART_FIELDS[0]
    s.cfg = dict(s.cfg, **{f: 7})
    s._save()
    wait(lambda: s.cfg[f] == 1)


def test_layer_lights_go_on_after_a_change_without_a_connection(bridge):
    k, wait = bridge
    ran = []
    k._run = lambda work, done=None, what="", quiet=False, failed=None: ran.append((done, failed))
    k.via = object()
    k.setLayerLight(1, "hue", 5)
    k.via = None
    k.setLayerLight(1, "hue", 6)
    ran[0][1]()                                            # the write that was under way failed
    k.via = object()
    k.setLayerLight(1, "hue", 7)
    assert len(ran) == 2


def test_program_lighting_comes_back_after_a_reconnect():
    sent = []

    class Via:
        def rgb_get(self): return {"effect": 1, "hue": 2, "sat": 3, "brightness": 4}
        def rgb_set(self, *a): sent.append(a)
    e = appprofiles.Engine(lambda: (None, None))
    want = {"on": True, "effect": 5, "hue": 6, "sat": 7, "brightness": 8}
    e.sync_light(Via(), want)
    n = len(sent)
    e.sync_light(Via(), want)
    assert len(sent) == n
    e.reset()
    e.sync_light(Via(), want)
    assert len(sent) == 2 * n and e.light_saved["hue"] == 2


def test_a_file_with_impossible_lighting_is_refused_before_anything_is_written():
    b = {"format": backup.FORMAT, "version": 1, "keymap": [[[0] * V.COLS] * V.ROWS], "rgb": {"brightness": 300}, "tool": {}, "encoder": {}, "layout_options": 0}
    with pytest.raises(ValueError, match="lighting"):
        backup.loads(json.dumps(b), V.ROWS, V.COLS)
    b["rgb"]["brightness"] = 200
    backup.loads(json.dumps(b), V.ROWS, V.COLS)


def test_a_late_answer_is_not_taken_for_the_next_one():
    """Pair 2 of the key pairs must not become pair 1 because pair 1's answer came after the app had given up waiting for it."""
    def q(*b):
        return V.pad(bytes(b))
    pair1, pair2 = q(V.CUSTOM_GET, 0, 5, 1), q(V.CUSTOM_GET, 0, 5, 2)
    assert V.foreign(pair2, q(V.CUSTOM_GET, 0, 5, 1, 4, 7)) and not V.foreign(pair2, q(V.CUSTOM_GET, 0, 5, 2, 26, 22))
    assert not V.foreign(pair1, q(V.UNHANDLED, 0, 5, 1))                                # this keyboard has none
    assert V.foreign(q(V.CUSTOM_SAVE, 0), q(V.CUSTOM_SAVE, 3))
    assert V.foreign(q(V.CUSTOM_GET, 3, 1), q(V.CUSTOM_GET, 3, 2, 9)) and not V.foreign(q(V.CUSTOM_GET, 3, 4), q(V.CUSTOM_GET, 3, 4, 99, 200))
    assert V.foreign(q(V.GET_KEYCODE, 0, 1, 2), q(V.GET_KEYCODE, 0, 1, 1, 0, 4)) and not V.foreign(q(V.GET_KEYCODE, 0, 1, 2), q(V.GET_KEYCODE, 0, 1, 2, 0, 4))
    assert not V.foreign(q(V.GET_LAYER_COUNT), q(V.GET_LAYER_COUNT, 4)) and not V.foreign(q(V.GET_PROTOCOL), q(V.GET_PROTOCOL, 0, 13))
    assert not V.foreign(b"\x1c" + bytes(31), q(V.CUSTOM_GET))


class Keyboard(Shaky):
    """One with key pairs, macros and advanced keys."""
    def __init__(self):
        super().__init__()
        self.pairs, self.on, self.image = [(4, 7)] + [(0, 0)] * 3, False, V.MACRO_COUNT * b"\0" + bytes(200)

    def socd_get(self):
        self._x()
        return {"mode": 1, "enabled": self.on, "pairs": list(self.pairs)}

    def macro_read(self):
        self._x()
        return self.image

    def extras_get(self, t, i):
        from openzoom_app import extras as X
        self._x()
        return bytes(X.SIZES[t])


def test_edits_that_wait_survive_a_new_connection(bridge):
    k, wait = bridge
    k.perkeyAttach = lambda: None
    k.via = v = Keyboard()
    v.lose = 1
    k.afterConnect()
    wait(lambda: k.socdAvailable and k.macro_image and getattr(k, "extras_kept", None))    # one lost answer: asked again
    assert k.macroAvailable and k.extrasAvailable
    k.socdEdit(True, k.socdModes[0], [["A", "D"], ["W", "S"], ["(none)", "(none)"], ["(none)", "(none)"]])
    k.setMacroText(2, "abc")
    k.setExtra(1, 0, 0, "A")
    assert {n for n, _ in k.unsaved()} >= {"socd", "macros", "extras"}
    seen, before = [], k.extras_kept
    k.socdChanged.connect(lambda: seen.append(1))
    v.on = True                                                                            # its key was pressed meanwhile
    k.afterConnect()
    wait(lambda: seen and k.extras_kept is not before)
    assert k.socd["enabled"] and k.socdState()["pairs"][1] == ["W", "S"]
    assert k.macroText(2) == "abc" and k.extraRow(1, 0)[0] == "A"
    assert {n for n, _ in k.unsaved()} >= {"socd", "macros", "extras"}
    k.macroLoad(), k.extrasLoad()                                                          # "Read from the keyboard": as it has them
    wait(lambda: k.macroText(2) == "" and k.extraRow(1, 0)[0] == "")


def test_a_key_in_two_pairs_is_named(bridge):
    k, _ = bridge
    k.keymap, k.layers = [[[4] * V.COLS for _ in range(V.ROWS)]], 1
    k.socdEdit(True, k.socdModes[0], [["A", "D"], ["W", "A"], ["(none)", "(none)"], ["(none)", "(none)"]])
    assert [h for h in k.hints() if "two key pairs" in h] == ["A is in two key pairs for games: only the first of them works."]
