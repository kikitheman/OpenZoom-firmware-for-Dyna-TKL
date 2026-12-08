import io
import zipfile

import pytest

from openzoom_app import updater as U


def test_newest_release_skips_drafts():
    assert U.newest_release([{"draft": True, "tag_name": "a"}, {"draft": False, "tag_name": "b"}])["tag_name"] == "b"
    assert U.newest_release([]) is None


def test_find_assets():
    rel = {"assets": [{"name": "x-windows-flasher.zip"}, {"name": "x-windows-flasher.zip.sha256"}, {"name": "o.bin"}]}
    z, s = U.find_assets(rel)
    assert z["name"].endswith(".zip") and s["name"].endswith(".sha256")
    with pytest.raises(U.UpdateError):
        U.find_assets({"assets": [{"name": "x-windows-flasher.zip"}]})


def test_parse_sha():
    h = "ab" * 32
    assert U.parse_sha(h + " *file.bin\n") == h
    with pytest.raises(U.UpdateError):
        U.parse_sha("nothex")


def test_safe_extract_blocks_traversal(tmp_path):
    p = tmp_path / "bad.zip"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("../evil.txt", "x")
    with pytest.raises(U.UpdateError):
        U.safe_extract(str(p), str(tmp_path / "out"))


def test_no_flash_code_in_tests():
    # flashing is never exercised here: only the parsing and checking helpers are
    assert U.FLASH_ADDR == "0x08000000" and U.DFU_ID == "2e3c:df11"
