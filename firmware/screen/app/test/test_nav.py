"""Navigation keys (command 0x39) in the firmware's own code (notif_read.h, built for the PC): 5 = home at once, and select (3) and back (4) do nothing
where they did nothing before.

    python -m pytest firmware/screen/app/test/test_nav.py      (needs a gcc for the PC)"""
import os
import re
import struct
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_speed import build  # noqa: E402


@pytest.fixture(scope="module")
def exe(tmp_path_factory):
    return build("notif_host", tmp_path_factory.mktemp("nav"))


def run(exe, *lines):
    """-> for each 'h' line: (reading page, redraw, page, taken)."""
    r = subprocess.run([exe], input="\n".join(lines) + "\n", capture_output=True, text=True)
    assert r.returncode == 0
    rows = [tuple(map(int, x.split())) for x in r.stdout.splitlines()]
    return [(x[2], x[4], x[6], x[7]) for x in rows if len(x) == 8]


def with_set(exe, count=3):
    """The lines that bring a set in: the sum the firmware answers goes into the last one."""
    lines = ["c 00%02x%s" % (k, (b"OZ" + bytes(62)).hex()) for k in range(count)]
    r = subprocess.run([exe], input="\n".join(lines) + "\n", capture_output=True, text=True).stdout.splitlines()
    total = int(r[-1].split()[1])
    return lines + ["c 00FF%02X00%s" % (count, struct.pack(">I", total).hex())]


@pytest.mark.parametrize("page", [1, 2, 5, 9])
def test_home_from_any_page(exe, page):
    assert run(exe, "p %d 0 0" % page, "h 5") == [(0, 1, 0, 1)]


def test_home_at_home_draws_nothing(exe):
    assert run(exe, "p 0 0 0", "h 5") == [(0, 0, 0, 1)]


def test_home_ends_reading(exe):
    got = run(exe, *with_set(exe), "p 4 1 0", "h 3", "h 2", "h 5", "h 2")
    assert [g[0] for g in got] == [1, 2, 0, 0]              # reads 1, 2, then home: the page keys are page keys again
    assert got[2][1:] == (1, 0, 1) and got[3][3] == 0


def test_an_upload_keeps_the_screen(exe):
    assert run(exe, "p 7 0 1", "h 5") == [(0, 0, 7, 1)]


@pytest.mark.parametrize("key", [3, 4])
def test_select_and_back_do_nothing_elsewhere(exe, key):
    full = with_set(exe)
    assert run(exe, *full, "p 4 0 0", "h %d" % key) == [(0, 0, 4, 0)]   # notifications are there, another page shows
    assert run(exe, "p 4 1 0", "h %d" % key) == [(0, 0, 4, 0)]          # their page shows, there are none
    assert run(exe, "p 0 0 0", "h %d" % key) == [(0, 0, 0, 0)]


@pytest.mark.parametrize("key", [0, 6, 7, 255])
def test_other_values_are_ignored(exe, key):
    assert run(exe, *with_set(exe), "p 4 1 0", "h 3", "h %d" % key)[1] == (1, 0, 4, 0)


def test_the_firmware_asks_in_this_order():
    """screen.c: reading first, then home, then the page keys; nothing else answers 0x39 in the normal build."""
    src = open(os.path.join(HERE, "..", "screen.c"), encoding="utf-8").read()
    src = re.sub(r"#ifdef OZ_MENU\n.*?#endif\n", "", src, flags=re.S)
    assert re.findall(r"cmd == 0x39 && n >= 2 && (\S+)", src) == ["nt_nav(p[1]))", "nav_home(p[1]))", "(p[1]"]
