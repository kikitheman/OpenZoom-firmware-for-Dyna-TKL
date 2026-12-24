# SPDX-License-Identifier: GPL-3.0-or-later
"""tools/kbflash.py against a stand-in for dfu-util: the 16-byte tag of the build is never mistaken for a damaged flash, real damage is."""
import importlib.util
import os
import zlib

import pytest

from openzoom_app import updater as U

spec = importlib.util.spec_from_file_location("kbflash", os.path.join(os.path.dirname(__file__), "..", "..", "tools", "kbflash.py"))
K = importlib.util.module_from_spec(spec)
spec.loader.exec_module(K)

CODE = (0x20001000).to_bytes(4, "little") + (0x08000201).to_bytes(4, "little") + bytes(range(256)) * 20


def tagged(code):
    t = code + bytes.fromhex("ffff11df3c2e0001") + b"UFD" + bytes([16])
    return t + (zlib.crc32(t) ^ 0xFFFFFFFF).to_bytes(4, "little")


class Chip(K.Dfu):
    """Writes as dfu-util does: without the tag. bad: that many writes come out wrong."""
    def __init__(self, bad=0, spill=False):
        self.flash, self.bad, self.spill = bytearray(b"\xff" * K.FLASH), bad, spill

    def run(self, *a):
        if a[2] == "-U":
            open(a[3], "wb").write(self.flash)
            return "Upload done."
        code = open(a[3], "rb").read()[:-16]
        self.flash[:len(code)] = code
        if self.bad:
            self.bad -= 1
            self.flash[100] ^= 1
        if self.spill:
            self.flash[0x3C000] = 0
        return "Download done."


def test_tag_is_not_part_of_the_flash():
    assert U.flash_content(tagged(CODE)) == CODE and U.flash_content(CODE) == CODE
    broken = bytearray(tagged(CODE))
    broken[50] ^= 1
    assert U.flash_content(bytes(broken)) == bytes(broken)            # the checksum is wrong: not a tag, compared in full


@pytest.mark.parametrize("bad, spill, ok", [(0, False, True), (1, False, True), (2, False, False), (0, True, False)])
def test_write_and_compare(tmp_path, bad, spill, ok):
    f = tmp_path / "new.bin"
    f.write_bytes(tagged(CODE))
    chip = Chip(bad, spill)
    args = (chip, str(f), K.firmware(str(f)), bytes(chip.flash), str(tmp_path / "check.tmp"))
    if ok:
        K.write_checked(*args)
        assert not (tmp_path / "check.tmp").exists()
    else:
        with pytest.raises(K.Stop):
            K.write_checked(*args)


def test_refuses(tmp_path):
    f = tmp_path / "other.bin"
    f.write_bytes(b"MZ" + bytes(5000))
    with pytest.raises(K.Stop):
        K.firmware(str(f))
    with pytest.raises(K.Stop):
        Chip().read(str(f))                                          # never over an existing backup
    assert "only 10" in K.difference(CODE, CODE[:10]) and "0x08000003" in K.difference(CODE, CODE[:3] + b"\x01" + CODE[4:])
