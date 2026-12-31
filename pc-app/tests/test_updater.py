import hashlib
import io
import json
import os
import re
import zipfile

import pytest

from openzoom_app import screenflash as F, settings, updater as U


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


def rel(tag, pre=False, names=(), **kv):
    return {"tag_name": tag, "prerelease": pre, "assets": [{"name": n, "browser_download_url": "u:" + n} for n in names], **kv}


def test_versions_in_order():
    order = ["nightly", "v1.0.0-rc.9", "v1.0.0-rc.10", "v1.0.0", "v1.1.1", "v1.1.2-beta.1", "1.1.2-beta.2", "v1.1.2-beta.10", "v1.1.2-rc.1", "v1.1.2", "v1.10"]
    assert sorted(reversed(order), key=U.version_key) == order
    assert U.version_key("v1.1") == U.version_key("1.1.0")
    assert U.version_key(U.__version__) > U.version_key("v1.1.1")


def test_beta_releases_only_for_those_who_want_them(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "path", lambda: str(tmp_path / "settings.json"))
    releases = [rel("v1.1.3", draft=True), rel("v1.1.2-beta.1", True), rel("v1.1.2-beta.2", True), rel("v1.1.3-beta.1"), rel("v1.1.1"), rel("v1.1.0")]
    monkeypatch.setattr(U, "_get", lambda url, timeout=30: json.dumps(releases).encode())
    assert settings.get("beta_releases") is False
    assert U.latest_release()["tag_name"] == "v1.1.1"                   # one that only its name calls a beta is left out too
    settings.update(beta_releases=True)
    assert U.latest_release()["tag_name"] == "v1.1.3-beta.1"
    releases.append(rel("v1.1.3"))
    assert U.latest_release()["tag_name"] == "v1.1.3"                    # finished: before its betas, wherever it is in the list
    assert U.newest_release([rel("v2", True)], beta=False) is None
    assert "beta" in U.beta_mark(rel("v2", True)) and U.beta_mark(rel("v2")) == ""
    assert "restore" in U.older_note(rel("v1.1.1")) and U.older_note(rel("v99")) == ""


BETA = ["OpenZoom-TKL-Dyna-v1.1.2-beta.1-windows-flasher-beta.zip", "beta_openzoom_screen_v1.1.2-beta.1.bin", "OpenZoomTKLToolbox-v1.1.2-beta.1-windows.zip"]


def test_apps_up_to_1_1_1_find_nothing_to_flash_in_a_beta():
    """Their rules, as in updater.find_assets and screenflash.ASSET of v1.1.1: they take pre-releases without asking."""
    names = BETA + [n + ".sha256" for n in BETA] + ["openzoom_tkl_dyna.bin", "openzoom_tkl_dyna.bin.sha256"]
    assert not [n for n in names if n.endswith("-windows-flasher.zip")]
    assert not [n for n in names if re.match(r"^openzoom_screen_[\w.\-]+\.bin$", n)]
    r = rel("v1.1.2-beta.1", True, names)
    assert U.find_assets(r)[0]["name"] == BETA[0] and F.find_screen_assets(r)[0]["name"] == BETA[1] and U.find_app(r)[0]["name"] == BETA[2]
    root = os.path.join(os.path.dirname(__file__), "..", "..")
    script = open(os.path.join(root, "tools", "make_release_package.sh"), encoding="utf-8").read()
    flow = open(os.path.join(root, ".github", "workflows", "release.yml"), encoding="utf-8").read()
    assert '*-*) NAME="$NAME-beta"' in script and '*-*) SCREEN="beta_openzoom_screen_$TAG.bin"' in flow and "--prerelease" in flow


def test_the_app_goes_into_the_downloads_folder_checked(tmp_path, monkeypatch):
    data, name = b"zip" * 1000, BETA[2]
    sha = [hashlib.sha256(data).hexdigest()]
    monkeypatch.setattr(U, "_get", lambda url, timeout=30: (sha[0] + "  " + name).encode())
    got = []

    def download(url, dest, progress=None):
        got.append(url)
        open(dest, "wb").write(data)
    monkeypatch.setattr(U, "download", download)
    r, d = rel("v1.1.2-beta.1", True, BETA + [n + ".sha256" for n in BETA]), tmp_path / "Downloads"
    path = U.fetch_app(r, str(d))
    assert os.path.basename(path) == name and open(path, "rb").read() == data
    assert U.fetch_app(r, str(d)) == path and len(got) == 1              # there already
    open(path, "wb").write(b"something else")
    second = U.fetch_app(r, str(d))
    assert os.path.basename(second) == name[:-4] + " (2).zip" and open(path, "rb").read() == b"something else"
    sha[0] = "0" * 64
    with pytest.raises(U.UpdateError, match="checksum"):
        U.fetch_app(r, str(d))
    assert len(os.listdir(d)) == 2                                        # nothing unchecked stays
    monkeypatch.setattr(U.release_sig, "required", lambda: True)
    with pytest.raises(U.UpdateError, match="signed"):
        U.fetch_app(r, str(d))
    with pytest.raises(U.UpdateError):
        U.find_app(rel("v1", names=["OpenZoomTKLToolbox-..%2f-windows.zip"]))
    assert [U.app_state(rel(t)) for t in ("v99", "v" + U.__version__, "v1.0.0")] == ["newer", "same", "older"]
