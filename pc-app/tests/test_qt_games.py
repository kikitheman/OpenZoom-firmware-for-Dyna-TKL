# SPDX-License-Identifier: GPL-3.0-or-later
"""The Games and Battery tabs with a stand-in keyboard. OZ_SHOTS=<folder> saves pictures of them."""
import os
import random
import time

import pytest

pytest.importorskip("PySide6")
from test_qt_preview import app, window                            # noqa: E402,F401
from fakevia import FakeVia                                        # noqa: E402
from openzoom_app import batlog as B, games as G                   # noqa: E402

T0 = 850_000_000


def wait(app, ok, s=6):
    end = time.time() + s
    while not ok() and time.time() < end:
        app.processEvents()
        time.sleep(0.01)
    assert ok()


def history():
    random.seed(4)
    out, t, p = [], T0, 100.0
    while t < T0 + 26 * 86400:
        cable = p < 22 or (out and out[-1][7] & B.CABLE and p < 99.5)
        p = min(100, p + 24) if cable else p - (0.16 if t < T0 + 13 * 86400 else 0.1) * random.uniform(0.6, 1.4)
        fl = B.CABLE | (B.CHARGING if p < 100 else 0) if cable else B.WIRELESS | B.G24
        out.append(int(t).to_bytes(4, "little") + (3900).to_bytes(2, "little") + bytes([round(p), fl]))
        t += 3600
    return out


def shot(win, app, name):
    d = os.environ.get("OZ_SHOTS")
    for _ in range(60):
        app.processEvents()
        time.sleep(0.01)
    if d:
        win.grabWindow().save(os.path.join(d, name + ".png"))


def test_games_and_battery_tabs(app, window):                      # noqa: F811
    win, backend, warnings = window
    sv, kb = backend.services, backend.kbdb
    via = FakeVia()
    via.batlog = history()
    kb.open_fn = lambda: (via.t, via)
    kb.connect()
    wait(app, lambda: kb.connected and sv.games.game is not None)
    g = sv.games
    win.resize(1240, 2440)

    # a game comes to the front: the keyboard is told once, and the page says so
    g.engine.foreground = lambda: "d:\\steam\\steamapps\\common\\racer\\racer.exe"
    assert g.state()["auto"] is False                                # never by itself until the user switches it on
    g.setSwitches(True, True)
    sv._profile_tick()
    wait(app, lambda: ("game", True, 0, False) in via.log and "racer.exe" in g.status)
    assert g.state()["recent"] == ["racer.exe"] and "Game mode on" in g.status
    g.add("racer.exe")
    g.add("cs2.exe")
    g.add("CS2.exe")
    g.setEntry(0, "steer", True)
    assert [(x["exe"], x["socd"], x["steer"]) for x in g.state()["list"]] == [("racer.exe", "own", True), ("cs2.exe", "off", False)]
    assert G.load()["list"] == g.engine.cfg["list"] and g.state()["recent"] == []
    sv._busy_tick = False
    sv._profile_tick()
    wait(app, lambda: ("game", True, 0, True) in via.log and "steering on" in g.status)

    g.setOption("plain", False)
    wait(app, lambda: ("gameopt", 5) in via.log and "tool" in via.saved)
    # the keyboard's own steering settings
    assert g.setSteer("gas", "A") and g.setSteer("left", "(none)")     # it steers already, needed
    assert g.setSteer("turn", 404) == "" and g.setSteer("full", "SPC") == ""      # the space bar leaves button A
    st = g.steering()
    assert st["turn"] == 400 and st["full"] == "SPC" and st["buttons"][0] == ["A", "(none)"]
    wait(app, lambda: any(x[0] == "steer" and x[1]["turn"] == 40 and x[1]["full"] == 44 and x[1]["buttons"][0] == 0 for x in via.log))

    # the racing game gets its own: the common ones stay, the keyboard hears of it at once
    g.setTarget("racer.exe")
    g.setOwnSettings(True)
    g.setSteer("turn", 600)
    g.setSteer("button:0", "SPC")
    g.setSteer("speed", True)
    assert g.steering()["turn"] == 600 and not g.steering()["own"] and g.steer["turn"] == 40
    sv._busy_tick = False
    sv._profile_tick()
    wait(app, lambda: any(x[0] == "steergame" and x[1]["turn"] == 60 and x[1]["buttons"][0] == 44 for x in via.log) and "its own settings" in g.status)
    g.speed.memory = lambda name: None
    g.speed.read = lambda: 200.0
    wait(app, lambda: ("limit", 40) in via.log and "200 km/h" in g.speedText)
    wait(app, lambda: any(e["set"] and e["set"]["turn"] == 60 for e in G.load()["list"]))
    g.setTesting(True)
    wait(app, lambda: g.live["wheel"] < -0.4 and g.live["gas"] == 1 and g.live["buttons"] == ["A"])

    backend.nav.go("Games")
    backend.nav.go("Games")
    shot(win, app, "games")
    g.setTesting(False)
    win.resize(1240, 1000)

    sv.battery.refresh()
    wait(app, lambda: sv.battery.info is not None)
    s = sv.battery.summary()
    assert s["left"] and s["runs"] and len(sv.battery.points(7)) > 50 and s["note"] == ""
    backend.nav.go("Battery")
    shot(win, app, "battery")
    backend.set("theme", "light")
    shot(win, app, "battery_light")

    # quitting gives the keyboard back its own settings
    sv.stop()
    assert via.log[-2:] == [("game", False, 0, False), ("steerown",)]
    assert not warnings


def test_old_firmware(app, window):                                # noqa: F811
    win, backend, warnings = window
    sv, kb = backend.services, backend.kbdb
    via = FakeVia()
    via.new = False
    kb.open_fn = lambda: (via.t, via)
    kb.connect()
    wait(app, lambda: kb.connected)
    sv._profile_tick()
    wait(app, lambda: "no game mode" in sv.games.status)
    sv.battery.refresh()
    wait(app, lambda: sv.battery.supported is False)
    assert "no battery log" in sv.battery.summary()["note"] and not sv.games.options()["ok"] and not sv.games.steering()["ok"]
    assert not [x for x in via.log if x[0] in ("game", "steer", "bat")]
