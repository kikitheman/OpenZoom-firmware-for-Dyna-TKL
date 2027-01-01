# SPDX-License-Identifier: GPL-3.0-or-later
"""The small tools and the flasher: answers are read where the firmware puts them, and no block of the batch file ends too early."""
import importlib.util
import os
import re
import shutil
import subprocess

import pytest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")


def test_batprobe_reads_the_state_where_the_firmware_puts_it():
    spec = importlib.util.spec_from_file_location("batprobe", os.path.join(ROOT, "tools", "batprobe.py"))
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)

    class Board:                            # as zd_tune.c: the state replaces byte 3, the rest of the question comes back as it was
        states, asked = [1, 1, 3], []

        def custom_set(self, channel, value, *data):
            self.asked.append((value, data))

        def custom_get(self, channel, value, *extra):
            return bytes((8, channel, value, self.states.pop(0))).ljust(32, b"\0")
    board = Board()
    assert tool.run(board, 1, 37, 0, wait=lambda s: None) == tool.STATES[3]
    assert board.asked == [(18, (1, 37))]


def test_flasher_has_no_bare_bracket_inside_a_block():
    """cmd ends a ( block ) at the first bare ")", also in the text of an echo."""
    with open(os.path.join(ROOT, "flasher", "Flash_OpenZoom.bat"), encoding="ascii") as f:
        lines = f.read().splitlines()
    inside, bad = False, []
    for n, line in enumerate(lines, 1):
        bare = re.sub(r'"[^"]*"|\^.', "", line).strip()
        if inside and bare == ")":
            inside = False
        elif inside and ")" in bare:
            bad.append((n, line))
        elif bare.endswith("("):
            inside = True
    assert not inside and bad == []


def test_a_film_of_flat_colour_can_be_packed(tmp_path):
    cc = shutil.which("gcc") or shutil.which("clang")
    if not cc:
        pytest.skip("no C compiler")
    exe, raw, out = tmp_path / "pack", tmp_path / "in.rgb", tmp_path / "out.ozf"
    subprocess.run([cc, "-O1", "-w", "-o", str(exe), os.path.join(ROOT, "tools", "film", "pack.c"), "-lm"], check=True)
    raw.write_bytes(bytes(320 * 172 * 3 * 3))
    subprocess.run([str(exe), str(raw), str(out), "30", "200"], check=True, capture_output=True)
    from openzoom_app import film
    clip = out.read_bytes()
    assert film.length(clip) == len(clip) and film.frames_rate(clip) == (3, 30)
