"""SOCD: an unfinished pair must not stop the user from switching the cleaning off."""
import pytest

pytest.importorskip("PySide6")
from openzoom_qt.kbdbridge import KeyboardBridge                     # noqa: E402


class Signal:
    def __init__(self):
        self.sent = []

    def emit(self, *a):
        self.sent.append(a)


class Bridge:
    via, SOCD_KEYS = object(), [(4, "A"), (7, "D"), (8, "P4")]

    def __init__(self):
        self.message, self.saved = Signal(), []

    def _socd_init(self):
        pass

    def _run(self, work, done, what):
        self.saved.append(self.socd)


PAIRS = [["A", "D"], ["(none)", "P4"]]


def test_off_saves_and_clears_the_unfinished_pair():
    b = Bridge()
    KeyboardBridge.socdApply(b, False, "Last key wins", PAIRS)
    assert b.saved[0]["pairs"] == [(4, 7), (0, 0)] and not b.saved[0]["enabled"] and not b.message.sent


def test_on_names_the_unfinished_pair():
    b = Bridge()
    KeyboardBridge.socdApply(b, True, "Last key wins", PAIRS)
    assert not b.saved and b.message.sent[0][0].startswith("Pair 2 ")
