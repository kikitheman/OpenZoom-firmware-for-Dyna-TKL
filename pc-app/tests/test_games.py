# SPDX-License-Identifier: GPL-3.0-or-later
"""Game mode by the program in front (openzoom_app/games.py) and its settings reports. Synthetic data only."""
import pytest

from fakevia import FakeVia
from openzoom_app import games as G, via as V


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))


class Rig:
    def __init__(self, listed=("c:\\stuff\\odd\\thing.exe",)):
        self.via, self.front = FakeVia(), "c:\\windows\\explorer.exe"
        self.e = G.Engine(lambda: self.via, foreground=lambda: self.front, finder=G.Finder(lambda: set(listed)))

    def sent(self, front=None):
        if front is not None:
            self.front = front
        n = len(self.via.log)
        self.e.tick()
        self.steer = [x for x in self.via.log[n:] if x[0].startswith("steer")]
        return [x[1:] for x in self.via.log[n:] if x[0] == "game"]


def test_finds_games():
    r = Rig()
    assert r.sent() == [G.OFF]                                   # the first poll clears what the keyboard may still hold
    assert r.sent() == []
    assert r.sent("d:\\steam\\steamapps\\common\\racer\\bin\\racer.exe") == [(True, 0, False)]
    assert r.e.found and r.e.current == "racer.exe" and r.sent() == []
    assert r.sent("c:\\stuff\\odd\\thing.exe") == []             # the next game wants the same
    assert r.sent("c:\\stuff\\odd\\other.exe") == [G.OFF]
    assert r.sent("d:\\steam\\steamapps\\common\\steamvr\\vrserver.exe") == []
    assert r.sent("d:\\steam\\steamapps\\common\\counter-strike global offensive\\game\\bin\\win64\\cs2.exe") == [(True, 2, False)]
    assert r.sent("") == []                                      # nothing readable in front: stays


def test_the_users_list_comes_first():
    r = Rig()
    r.e.cfg["list"] = [G.clean({"exe": "thing.exe", "game": False}), G.clean({"exe": "Notepad.EXE", "socd": "on", "steer": True}), G.new_entry("cs2.exe")]
    r.sent()
    assert r.sent("c:\\stuff\\odd\\thing.exe") == []
    assert r.sent("c:\\windows\\notepad.exe") == [(True, 1, True)]
    r.e.cfg["find"] = False
    assert r.sent("d:\\steam\\steamapps\\common\\racer\\racer.exe") == [G.OFF]
    assert r.sent("x:\\cs2.exe") == [(True, 2, False)]
    r.e.cfg["auto"] = False
    assert r.sent() == [G.OFF]
    r.e.testing = True
    assert r.sent() == [(False, 0, True)]


def test_reconnect_old_firmware_and_errors():
    r = Rig()
    r.sent()
    r.e.reset()
    assert r.sent() == [G.OFF]
    r.via.new = False
    r.e.reset()
    assert r.sent() == [] and r.e.supported is False
    r.via, keep = None, r.via
    assert r.e.tick() is False and r.e.supported is None         # gone; asked anew when it is back
    r.via, keep.new = keep, True
    keep.game_set = lambda *a: (_ for _ in ()).throw(V.TransportError("x"))
    assert r.e.tick() is False and r.e.applied is None
    del keep.game_set
    assert r.sent() == [G.OFF]


def test_a_games_own_steering_settings():
    r = Rig()
    mine = G.clean_steer({"turn": 40, "speed": True, "fast": 30})
    r.e.cfg["list"] = [G.clean({"exe": "a.exe", "steer": True, "set": mine}), G.clean({"exe": "b.exe", "steer": True})]
    r.sent()
    assert r.steer == [("steerown",)] and r.e.speed() is None    # the keyboard may still hold another game's
    assert r.sent("c:\\a.exe") == [(True, 0, True)] and r.steer == [("steergame", mine)] and r.e.speed() == 30
    assert r.sent() == [] and r.steer == []
    r.e.cfg["list"] = [{**r.e.cfg["list"][0], "set": {**mine, "turn": 50}}, r.e.cfg["list"][1]]      # edited while playing
    assert r.sent() == [] and r.steer[0][1]["turn"] == 50
    assert r.sent("c:\\b.exe") == [] and r.steer == [("steerown",)] and r.e.speed() is None
    r.e.cfg["speed"] = True
    assert r.e.speed() == 40
    r.e.testing, r.e.test_set = True, mine
    r.sent()
    assert r.steer == [("steergame", mine)] and r.e.speed() is None


def test_steering_settings_are_checked():
    assert G.clean_steer({}) == {**G.STEER_DEFAULT, **G.SPEED_DEFAULT, "pad": 1}
    d = G.clean_steer({"left": 4, "right": 4, "turn": 999, "curve": "x", "buttons": [4, 44, 44] + [0] * 11})
    assert (d["left"], d["right"], d["turn"], d["curve"]) == (4, 7, 200, 50) and d["buttons"][:3] == [0, 44, 0]
    assert G.clean_steer({"buttons": 5})["buttons"] == G.STEER_DEFAULT["buttons"]


def test_saved_list_is_checked():
    from openzoom_app import settings
    settings.save({"games": {"auto": False, "list": [{"exe": "A.exe", "socd": "bad"}, {"exe": "a.exe"}, 5, {"exe": ""}]}})
    assert G.load() == {"auto": False, "find": True, "list": [{"exe": "a.exe", "game": True, "socd": "own", "steer": False, "set": None}], "speed": False, "fast": 40}
    settings.save({"games": "x"})
    assert G.load()["list"] == []
    assert G.new_entry("C:\\x\\CS2.exe")["socd"] == "off"


class Wire:
    """Answers settings reports like zd_tune.c for ids 10, 11 and 12."""
    def __init__(self):
        self.sets, self.game, self.steer = [], [0] * 3, [G.STEER_DEFAULT[k] for k in V.STEER_FIELDS]

    def exchange(self, d):
        d, a = bytes(d), bytearray(d)
        cmd, ch, vid, sub = d[:4]
        assert ch == 0
        if cmd == V.CUSTOM_SET:
            self.sets.append((vid, sub, d[4:20]))
        elif vid == 10:
            a[4:10] = bytes([1, 1, 0, 2, 1, 0]) if sub == 0 else bytes([5, 0, 0, 0, 0, 0])
        elif vid == 11:
            a[4:20] = {0: bytes(self.steer), 1: (-32767).to_bytes(2, "little", signed=True) + b"\x00\xff\x08\x10\x01\x01" + bytes(8),
                       2: bytes(G.STEER_DEFAULT["buttons"]) + bytes(2)}[sub]
        elif sub == 0:
            a[4:21] = b"\x01" + (10).to_bytes(4, "little") + (17).to_bytes(4, "little") + (99).to_bytes(4, "little") + bytes([64]) + (3850).to_bytes(2, "little") + b"\x05"
        else:
            i = int.from_bytes(d[4:8], "little")
            for k in range(3):
                a[8 + 8 * k:16 + 8 * k] = bytes([i + k]) * 8 if i + k < 17 else b"\xff" * 8
        return bytes(a)

    def close(self):
        pass


def test_reports():
    w = Wire()
    v = V.Via(w)
    assert v.game_get() == {"on": True, "app": True, "user": 0, "socd": 2, "steer": True, "pad": False, "options": 5}
    v.game_set(True, 2, False)
    assert w.sets[-1][:2] == (10, 1) and w.sets[-1][2][:3] == b"\x01\x02\x00"
    s = v.steer_get()
    assert s == {**G.STEER_DEFAULT}
    v.steer_set({**s, "max": 80})
    assert w.sets[-2][:2] == (11, 2) and w.sets[-2][2][:14] == bytes(s["buttons"])
    assert w.sets[-1] == (11, 0, bytes({**s, "max": 80}[k] for k in V.STEER_FIELDS))
    v.steer_set(s, game=True)
    assert [x[1] for x in w.sets[-2:]] == [5, 4]
    v.steer_own(), v.steer_limit(70)
    assert w.sets[-2][:2] == (11, 6) and w.sets[-1][1] == 3 and w.sets[-1][2][0] == 70
    assert v.steer_live() == {"wheel": -1.0, "gas": 0.0, "brake": 1.0, "buttons": ["A", "D-pad right"], "on": True, "present": True}
    i = v.batlog_info()
    assert (i["first"], i["next"], i["now"], i["percent"], i["mv"], i["flags"]) == (10, 17, 99, 64, 3850, 5)
    assert v.batlog_read(10, 17) == [bytes([n]) * 8 for n in range(10, 17)]
