import os
import shutil
import subprocess
import sys

import pytest

from openzoom_app import release_key, release_sig, updater as U

TOOL = os.path.join(os.path.dirname(__file__), "..", "..", "tools", "sign_release.py")


@pytest.fixture(scope="module")
def signed(tmp_path_factory):
    """A throw-away key and a checksum file signed with it through the real tool."""
    openssl = shutil.which("openssl") or r"C:\Program Files\Git\usr\bin\openssl.exe"
    if not os.path.isfile(openssl):
        pytest.skip("openssl not available")
    d = tmp_path_factory.mktemp("sig")
    key = str(d / "k.pem")
    subprocess.run([openssl, "genpkey", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:2048", "-out", key], check=True, capture_output=True)
    out = subprocess.run([openssl, "rsa", "-in", key, "-noout", "-modulus"], check=True, capture_output=True, text=True).stdout
    sums = d / "a.bin.sha256"
    sums.write_bytes(("0" * 64 + "  a.bin\n").encode())
    subprocess.run([sys.executable, TOOL, "sign", "--key", key, str(sums)], check=True, capture_output=True)
    return out.strip().split("=")[1], sums.read_bytes(), (d / "a.bin.sha256.sig").read_bytes()


def test_only_the_signed_text_and_key_pass(signed):
    modulus, data, sig = signed
    assert release_sig.verify(data, sig, modulus)
    assert not release_sig.verify(data + b" ", sig, modulus)
    assert not release_sig.verify(data, sig[:-1] + bytes([sig[-1] ^ 1]), modulus)
    assert not release_sig.verify(data, sig[1:], modulus)
    assert not release_sig.verify(data, sig, "f" * len(modulus))


def test_a_release_must_be_signed_once_there_is_a_key(signed, monkeypatch):
    modulus, data, sig = signed
    files = {"sum": data, "sig": sig}
    monkeypatch.setattr(U, "_get", lambda url, *a: files[url])
    monkeypatch.setattr(release_key, "MODULUS", modulus)
    asset = {"name": "a.bin"}
    sums = {"name": "a.bin.sha256", "browser_download_url": "sum"}
    rel = {"assets": [{"name": "a.bin.sha256.sig", "browser_download_url": "sig"}]}
    assert U.checksum(rel, asset, sums) == "0" * 64
    with pytest.raises(U.UpdateError, match="not signed"):
        U.checksum({"assets": []}, asset, sums)
    with pytest.raises(U.UpdateError, match="signature is wrong"):
        U.checksum(rel, {"name": "other.bin"}, sums)
    files["sum"] = data.replace(b"0", b"1", 1)
    with pytest.raises(U.UpdateError, match="signature is wrong"):
        U.checksum(rel, asset, sums)
    monkeypatch.setattr(release_key, "MODULUS", "")
    assert U.checksum({"assets": []}, asset, sums) == "1" + "0" * 63
