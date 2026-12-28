# SPDX-License-Identifier: GPL-3.0-or-later
"""The screen's start: the PSRAM's supply, and the flash reads after a crash.   python -m pytest firmware/screen/app/test/test_start.py
(needs a gcc for the PC)"""
import os
import re
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_speed import build  # noqa: E402


def body(src, name):
    """A function as it stands in the source; nothing if there is none."""
    m = re.search(r"^[^\n;]*\b%s\([^;\n]*\) \{.*?^\}\n" % name, src, re.M | re.S)
    return m[0] if m else ""


@pytest.fixture(scope="module")
def host(tmp_path_factory):
    folder = tmp_path_factory.mktemp("start")
    screen, radio = (open(os.path.join(HERE, "..", n), encoding="utf-8").read() for n in ("screen.c", "ble_radio.h"))
    parts = [re.search(r"^static const struct \{[^}]*\} br_q_setup\[\] = \{.*?^\};\n", radio, re.M | re.S)[0]]
    parts += [body(radio, n) for n in ("ble_psram_up", "ble_power_first", "ble_psram_start")]
    parts += ["static uint32_t fl_report, fl_rom[4];\n", body(screen, "fl_test")]
    parts += ["static void self_test(void) {\n", re.search(r"^    clk_test\(\);\n.*", body(screen, "self_test"), re.M | re.S)[0]]
    parts += ["static void start(void) {\n", re.search(r"^    lcd_at = ms_now;.*?(?=^#else)", body(screen, "app"), re.M | re.S)[0], "}\n"]
    (folder / "start_src.h").write_text("".join(parts), encoding="utf-8")
    return build("start_host", folder, "-I", str(folder))


def start(host, crashes=0, mode=1, delays=0x0C, *broken):
    out = subprocess.run([host, str(crashes), str(mode), str(delays), *broken], capture_output=True, text=True, check=True).stdout.split()
    return dict(zip(("supply_us", "power_first", "psram_ok", "tries", "report", "mode"), (int(x, 16 if i == 4 else 10) for i, x in enumerate(out))))


def test_supply_before_the_first_command(host):
    s = start(host)
    assert s["supply_us"] >= 2000, "psram_test and the others wait 2 ms"
    assert s["power_first"], "the whole power set-up comes first"
    assert s["psram_ok"] and s["tries"] == 1


def test_a_psram_that_gives_back_something_else_is_not_used(host):
    s = start(host, 0, 1, 0x0C, "broken")
    assert not s["psram_ok"] and s["tries"] == 3


@pytest.mark.parametrize("mode, delays, report", [(1, 0x0C, 0x0C21), (3, 0x06, 0x0613)])   # as two modules report them (0x78 00 F4 05)
def test_flash_reads_after_a_crash(host, mode, delays, report):
    s = start(host, 0, mode, delays)
    assert (s["report"], s["mode"]) == (report, mode)       # a normal start: fast, as before
    for crashes in (1, 2, 3, 255):
        s = start(host, crashes, mode, delays)
        assert (s["report"], s["mode"]) == (0, 0), "after a crash the ROM's set-up stays"
