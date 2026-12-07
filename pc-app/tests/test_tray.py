import os
import sys

import pytest

from openzoom_app import tray


def test_icon_assets_exist_and_are_multi_size():
    ico = tray.asset("openzoom.ico")
    assert os.path.isfile(ico) and os.path.isfile(tray.asset("openzoom.png"))
    from PIL import Image
    sizes = Image.open(ico).info.get("sizes") or set()
    assert (16, 16) in sizes and (256, 256) in sizes


def test_startup_command_is_hidden_and_quoted(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["C:/Some Dir/run_openzoom.pyw"])
    cmd = tray.startup_command()
    assert cmd.endswith(" --minimized") and cmd.count('"') >= 2
    assert tray.startup_command(False).endswith('.pyw"')


@pytest.mark.skipif(sys.platform != "win32", reason="Windows registry")
def test_startup_entry_roundtrip():
    before = tray.startup_enabled()
    try:
        assert tray.set_startup(True) and tray.startup_enabled()
        assert tray.set_startup(False) and not tray.startup_enabled()
    finally:
        tray.set_startup(before)
