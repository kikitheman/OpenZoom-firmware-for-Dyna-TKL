"""Tests never reach the network on their own and never touch the user's real settings."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))


@pytest.fixture(autouse=True)
def _no_background_checks(monkeypatch, tmp_path):
    from openzoom_app import ble_feed, settings, theme_tab
    monkeypatch.setattr(ble_feed, "fallback", lambda: False)     # a test never opens the real radio
    monkeypatch.setattr(theme_tab.ThemeTab, "check_fw", lambda self, force=False: None)     # the daily look at GitHub
    monkeypatch.setattr(settings, "path", lambda: str(tmp_path / "settings.json"))
    yield
