"""The keyboard connects anew by itself (Xbox controller switched, PC woke up): the next setting is sent over a new connection, not lost."""
import threading

import pytest

from openzoom_app import via as V


class Link(V.Reconnects):
    def __init__(self, back_after=0):
        self._xlock, self.dead, self.opened, self.sent, self.missing = threading.RLock(), True, 0, [], back_after

    def _exchange(self, data):
        if self.dead:
            raise V.LostError("gone")
        self.sent.append(data)
        return data

    def _find(self):
        self.missing -= 1
        return None if self.missing >= 0 else "path"

    def _open_at(self, path):
        self.opened, self.dead = self.opened + 1, False

    def _release(self):
        self.dead = True


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    now = [0.0]
    monkeypatch.setattr(V.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(V.time, "sleep", lambda s: now.__setitem__(0, now[0] + s))


def test_a_save_after_the_keyboard_reconnected_goes_through():
    t = Link(back_after=5)                      # away for a second
    V.Via(t).tool_save()
    assert t.opened == 1 and [d[:2] for d in t.sent] == [bytes([V.CUSTOM_SAVE, V.CH_TOOL])]


def test_an_unplugged_keyboard_still_fails():
    t = Link(back_after=10 ** 6)
    with pytest.raises(V.TransportError):
        V.Via(t).rgb_save()
    assert t.opened == 0


def test_a_closed_connection_stays_closed_and_the_screen_channels_are_not_repeated():
    t = Link()
    with pytest.raises(V.LostError):
        t.exchange(V.pad(bytes([0x2C, 1])))
    t._shut = True
    with pytest.raises(V.LostError):
        V.Via(t).rgb_save()
    assert t.opened == 0
