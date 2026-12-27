# SPDX-License-Identifier: GPL-3.0-or-later
"""What the screen remembers of a crash (crash.h).   python -m pytest firmware/screen/app/test/test_crash.py   (needs a gcc for the PC)"""
import os
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_speed import build  # noqa: E402

SOON, LATE = 5000, 3600000


@pytest.fixture(scope="module")
def host(tmp_path_factory):
    return build("crash_host", tmp_path_factory.mktemp("crash"))


@pytest.mark.parametrize("ran, known", [
    ([], "0"),
    ([SOON] * 4, "0 1 2 3 4"),                       # from the third on without the theme
    ([SOON, SOON, LATE, SOON], "0 1 2 1 2"),         # a long good time in between: it counts anew
    ([SOON, SOON, SOON, LATE], "0 1 2 3 4"),         # but a theme that was left out stays out
    ([LATE] * 3, "0 1 1 1"),
    ([SOON] * 300, None)])
def test_in_a_row(host, ran, known):
    out = subprocess.run([host, *map(str, ran)], capture_output=True, text=True, check=True).stdout.split()
    assert out == known.split() if known else out[-1] == "255"
