"""Keyboard settings over the screen's Bluetooth: what the keyboard accepts (C, built on the PC) and the app's side."""
import shutil
import subprocess
from pathlib import Path

import pytest

from openzoom_app import ble_feed, via as V

CORE = Path(__file__).resolve().parents[2] / "firmware/qmk/keyboards/meletrix/zoom_dyna/zd_btvia_core.h"


def test_keyboard_refuses_what_types_wipes_or_reboots(tmp_path):
    gcc = shutil.which("gcc") or shutil.which("gcc", path=r"C:\QMK_MSYS\mingw64\bin")
    if not gcc:
        pytest.skip("no C compiler")
    (tmp_path / "t.c").write_text('#include <stdio.h>\n#include "%s"\nint main(void){uint8_t d[32]={0};int a,b,c,e;'
                                  'while(scanf("%%d %%d %%d %%d",&a,&b,&c,&e)==4){d[0]=a;d[1]=b;d[2]=c;d[3]=e;puts(zd_btvia_allowed(d)?"1":"0");}}\n'
                                  % CORE.as_posix())
    env = {**__import__("os").environ, "PATH": str(Path(gcc).parent) + ";" + __import__("os").environ["PATH"]}
    subprocess.run([gcc, "-Wall", "-Werror", "-o", str(tmp_path / "t.exe"), str(tmp_path / "t.c")], check=True, env=env)
    allowed = [(1, 0, 0, 0), (5, 0, 0, 0), (0x13, 0, 0, 0), (7, 3, 1, 0), (8, 0, 4, 9), (7, 0, 4, 1), (9, 0, 0, 0), (0x2A, 1, 0, 0), (3, 2, 0, 0), (8, 0, 15, 0), (7, 0, 15, 0), (7, 0, 15, 6)]
    refused = [(0x0A, 0, 0, 0), (0x0B, 0, 0, 0), (0x0F, 0, 0, 0), (0x10, 0, 0, 0), (7, 0, 4, 9), (7, 5, 0, 0), (3, 5, 0, 0), (0x1F, 0, 0, 0), (0x7D, 0, 0, 0)]
    refused += [(7, 0, 15, sub) for sub in range(256) if sub not in (0, 6)]     # auto-correct words are typed too
    out = subprocess.run([str(tmp_path / "t.exe")], input="".join("%d %d %d %d\n" % c for c in allowed + refused), capture_output=True, text=True, check=True, env=env)
    assert out.stdout.split() == ["1"] * len(allowed) + ["0"] * len(refused)


def test_via_over_the_radio(monkeypatch):
    sent = []

    def call(cmd, payload, timeout=3.0):
        sent.append((cmd, payload))
        return 0, bytes([payload[1], 0, 12]) + bytes(29)

    monkeypatch.setattr(ble_feed.radio, "call", call)
    assert V.Via(ble_feed.ViaOverRadio()).protocol_version() == 12
    assert sent[0][0] == 0x7D and len(sent[0][1]) == 33 and sent[0][1][:2] == b"\x00\x01"
    monkeypatch.setattr(ble_feed.radio, "call", lambda *a: (1, b""))
    with pytest.raises(V.TransportError):
        ble_feed.ViaOverRadio().exchange(bytes(32))


def test_cover_and_page_replies_read_like_the_cable(monkeypatch):
    monkeypatch.setattr(ble_feed.radio, "call", lambda *a: (0, bytes([0, 7, 0, 0, 0])))
    assert ble_feed.screen.request(0x7A, b"\0") == bytes([0xFE, 0, 7, 0, 0, 0])
    monkeypatch.setattr(ble_feed.radio, "call", lambda *a: (1, b""))
    assert ble_feed.screen.request(0x7A, b"\0") is None
