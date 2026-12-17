"""The firmware's parser of the radio-words block (firmware/screen/ble_beacon/oz_radioblock.h) agrees with radiowords.py.
Synthetic words only (made-up numbers, never the maker's)."""
import os
import shutil
import subprocess

import pytest

from openzoom_app import radiowords as R

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "..", "firmware", "screen", "ble_beacon", "test", "oz_radioblock_host.c")
CC = shutil.which("gcc")


@pytest.fixture(scope="module")
def parser(tmp_path_factory):
    if not CC:
        pytest.skip("no C compiler")
    exe = str(tmp_path_factory.mktemp("rb") / "oz_radioblock_host")
    subprocess.run([CC, "-Wall", "-Wextra", "-Werror", "-o", exe, SRC], check=True)
    d = tmp_path_factory.mktemp("rbdata")

    def run(block):
        p = str(d / "b.bin")
        with open(p, "wb") as f:
            f.write(block)
        return subprocess.run([exe, p], capture_output=True, text=True, check=True).stdout.split()
    return run


def test_firmware_reads_what_python_writes(parser):
    words = [(0x9E3779B1 * (i + 1)) & 0xFFFFFFFF for i in range(len(R.RADIO_INDICES))]
    out = parser(R.block_from_words(words))
    assert out[0] == "OK" and [int(x, 16) for x in out[1:]] == words


def test_firmware_refuses_what_python_refuses(parser):
    words = list(range(1, 16))
    good = R.block_from_words(words)
    assert parser(b"\xff" * R.BLOCK_SIZE) == ["INVALID"]                # the empty block of every public image
    assert parser(bytes(R.BLOCK_SIZE)) == ["INVALID"]
    for pos in (0, 4, 5, 8, 40, 67, 68):                                # magic, version, count, words, CRC
        bad = bytearray(good)
        bad[pos] ^= 0x01
        assert parser(bytes(bad)) == ["INVALID"] and R.words_from_block(bytes(bad)) is None
    assert parser(good)[0] == "OK"


def test_indices_match_the_firmware_header():
    src = open(os.path.join(HERE, "..", "..", "firmware", "screen", "ble_beacon", "oz_radioblock.h"), encoding="utf-8").read()
    assert "{0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 25, 26, 27, 28, 29}" in src
    assert R.RADIO_INDICES == (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 25, 26, 27, 28, 29)
    assert "0x10025F00UL" in src and R.BLOCK_OFFSET == 0x25F00
