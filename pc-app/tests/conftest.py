"""Tests never reach the network or the plugged-in keyboard on their own and never touch the user's real settings."""
import gc
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))


def _no_keyboard(*a, **k):
    return None


# The plugged-in keyboard is never found (and the radio never used), for the whole session: a test that wants one sets its own fake. Not per test,
# as a thread a test leaves behind (a live feed, the brightness retries of 15 s) would find the real one again after it.
from openzoom_app import hid  # noqa: E402
hid.find_raw_path = _no_keyboard
if sys.platform == "win32":
    from openzoom_app import hid_win  # noqa: E402
    hid_win.find_raw_path = _no_keyboard
from openzoom_app import ble_feed  # noqa: E402
ble_feed.fallback = lambda: False       # nor the screen radio (each test also sets this below)


def pytest_unconfigure(config):
    """After the last test: the interpreter's final collection is left out. It takes the Qt objects the tests made apart in an order of its own,
    and PySide then disconnects signals of objects that are gone: the run ended in a segmentation fault (exit 139) with every test passed."""
    gc.freeze()


def end_window(engine):
    """Takes a test's window apart now. deleteLater() alone waits for an event loop, which the tests never run: every window of the run stayed,
    drew and moved on, and the late tests ran out of time."""
    from PySide6.QtCore import QCoreApplication, QEvent
    for w in engine.rootObjects():
        w.close()
    engine.warnings.disconnect()                                # what the pages say while they are taken apart is no news
    engine.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    QCoreApplication.processEvents()


@pytest.fixture(autouse=True)
def _no_background_checks(monkeypatch, tmp_path):
    from openzoom_app import ble_feed, screenflash, settings, theme_tab
    monkeypatch.setattr(screenflash, "backup_dir", lambda: str(tmp_path / "backups"))     # never the user's own backups
    monkeypatch.setattr(ble_feed, "fallback", lambda: False)     # a test never opens the real radio
    monkeypatch.setattr(theme_tab.ThemeTab, "check_fw", lambda self, force=False: None)     # the daily look at GitHub
    monkeypatch.setattr(settings, "path", lambda: str(tmp_path / "settings.json"))
    yield
    from openzoom_app import screenbright
    if screenbright._sync is not None:                          # a brightness retry still waiting would push into a later test
        screenbright._sync._gen += 1
        screenbright._sync = None
