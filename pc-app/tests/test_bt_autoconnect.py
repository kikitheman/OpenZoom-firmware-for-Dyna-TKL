"""The keyboard over the screen's Bluetooth: the cable check must not close it, and it connects by itself without a cable."""
import time

import pytest

pytest.importorskip("PySide6")
from openzoom_app import ble_feed, hid                          # noqa: E402
from openzoom_qt.services import Services                       # noqa: E402


class Kbd:
    busy = False

    def __init__(self, connected, radio):
        self.connected, self.overRadio, self.log = connected, radio, []

    def _run(self, work, done=None, *a, **kw):
        r = work()
        if done:
            done(r)

    def _close(self):
        self.connected = False
        self.log.append("closed")

    def _set_state(self, ok, text):
        self.log.append(text)

    def connect(self):
        self.log.append("connect")


def tick(monkeypatch, connected, radio, cable, paired):
    monkeypatch.setattr(hid, "find_raw_path", lambda: "path" if cable else None)
    monkeypatch.setattr(ble_feed, "fallback", lambda: paired and not cable)
    s = type("S", (), {})()
    s.kbd, s._probe_skip, s._conn_time = Kbd(connected, radio), 0, time.monotonic() - 60
    s._hw_busy = lambda: False
    s._probe_found = lambda found: Services._probe_found(s, found)
    Services._probe_tick(s)
    return s.kbd.log


def test_bluetooth_stays_connected_without_a_cable(monkeypatch):
    assert tick(monkeypatch, True, True, cable=False, paired=True) == []


def test_bluetooth_gives_way_to_a_cable(monkeypatch):
    assert tick(monkeypatch, True, True, cable=True, paired=True)[0] == "closed"


def test_cable_unplugged_is_still_noticed(monkeypatch):
    assert tick(monkeypatch, True, False, cable=False, paired=False)[0] == "closed"


def test_connects_by_itself_over_bluetooth_when_paired(monkeypatch):
    monkeypatch.setattr("openzoom_app.settings.get", lambda key: True)
    assert tick(monkeypatch, False, False, cable=False, paired=True) == ["connect"]
    assert tick(monkeypatch, False, False, cable=False, paired=False) == []
