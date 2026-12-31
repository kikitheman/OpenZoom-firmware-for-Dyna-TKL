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
