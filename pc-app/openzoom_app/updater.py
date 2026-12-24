"""Firmware update from the GitHub releases page: find the newest release, download the flasher zip, check its
SHA-256, then flash with the dfu-util inside it. No tkinter here (the GUI lives in keyboard_tab.py).

Only the flasher zip of a release is used. It holds the firmware image, its checksum and dfu-util with its DLLs."""
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
import zipfile
import zlib

from . import release_sig

REPO = "kikitheman/OpenZoom-firmware-for-Dyna-TKL"
API = "https://api.github.com/repos/%s/releases?per_page=10" % REPO
DFU_ID = "2e3c:df11"
FLASH_ADDR = "0x08000000"
BIN_NAME = "openzoom_tkl_dyna.bin"
BIN_MIN, BIN_MAX = 20_000, 200_000  # sanity limits for a firmware image (the real one is about 70 KB)
UA = {"User-Agent": "OpenZoomTKL-Toolbox", "Accept": "application/vnd.github+json"}


class UpdateError(Exception):
    pass


def _get(url, timeout=30):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def newest_release(releases):
    """First published release (pre-releases count; drafts never)."""
    for r in releases:
        if not r.get("draft"):
            return r
    return None


def latest_release():
    try:
        rel = newest_release(json.loads(_get(API).decode("utf-8")))
    except Exception as e:
        raise UpdateError("Could not reach GitHub: %s" % e)
    if not rel:
        raise UpdateError("No release found.")
    return rel


def find_assets(rel):
    """(zip asset, checksum asset) of the Windows flasher zip, or raise."""
    by_name = {a["name"]: a for a in rel.get("assets", [])}
    for name, a in by_name.items():
        if name.endswith("-windows-flasher.zip") and name + ".sha256" in by_name:
            return a, by_name[name + ".sha256"]
    raise UpdateError("This release has no Windows flasher zip with a checksum file.")


def parse_sha(text):
    m = re.match(r"\s*([0-9a-fA-F]{64})\b", text)
    if not m:
        raise UpdateError("Checksum file is not valid.")
    return m.group(1).lower()


def checksum(rel, asset, sasset):
    """The SHA-256 the release gives for `asset`, from its checksum file. With a release key in the app, that file must
    be signed with it and name this very asset."""
    try:
        data = _get(sasset["browser_download_url"])
        if release_sig.required():
            sig = next((a for a in rel.get("assets", []) if a["name"] == sasset["name"] + ".sig"), None)
            if sig is None:
                raise UpdateError("This release is not signed with the OpenZoom release key. Nothing was changed.")
            named = data.decode("utf-8", "replace").split()[1:2]
            if not release_sig.verify(data, _get(sig["browser_download_url"]), release_sig.release_key.MODULUS) \
                    or named not in ([asset["name"]], ["*" + asset["name"]]):
                raise UpdateError("The release's signature is wrong: it was not made by OpenZoom. Nothing was changed.")
        return parse_sha(data.decode("utf-8", "replace"))
    except UpdateError:
        raise
    except Exception as e:
        raise UpdateError("Could not download the checksum: %s" % e)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def download(url, dest, progress=None):
    req = urllib.request.Request(url, headers={"User-Agent": UA["User-Agent"]})
    try:
        with urllib.request.urlopen(req, timeout=60) as r, open(dest, "wb") as out:
            total = int(r.headers.get("Content-Length") or 0)
            got = 0
            while True:
                b = r.read(1 << 16)
                if not b:
                    break
                out.write(b)
                got += len(b)
                if progress and total:
                    progress(got, total)
    except Exception as e:
        raise UpdateError("Download failed: %s" % e)


def safe_extract(zpath, dest):
    """Extract a zip, refusing paths that would leave the destination folder."""
    root = os.path.realpath(dest)
    with zipfile.ZipFile(zpath) as z:
        for n in z.namelist():
            if not os.path.realpath(os.path.join(root, n)).startswith(root + os.sep):
                raise UpdateError("Unsafe path in the zip: %s" % n)
        z.extractall(root)
    return root


def prepare(rel, workdir, progress=None):
    """Download, verify and unpack. Returns (dfu_exe, bin_path, bin_sha256)."""
    zasset, sasset = find_assets(rel)
    os.makedirs(workdir, exist_ok=True)
    zpath = os.path.join(workdir, zasset["name"])
    want = checksum(rel, zasset, sasset)
    download(zasset["browser_download_url"], zpath, progress)
    if sha256_file(zpath) != want:
        raise UpdateError("The downloaded zip does not match its checksum. Nothing was flashed.")
    root = safe_extract(zpath, os.path.join(workdir, "unpacked"))
    found = {}
    for d, _, files in os.walk(root):
        for f in files:
            found[f.lower()] = os.path.join(d, f)
    for need in (BIN_NAME, BIN_NAME + ".sha256", "dfu-util.exe", "libusb-1.0.dll"):
        if need not in found:
            raise UpdateError("The flasher zip is missing %s." % need)
    binp = found[BIN_NAME]
    inner = parse_sha(open(found[BIN_NAME + ".sha256"], encoding="utf-8", errors="replace").read())
    got = sha256_file(binp)
    size = os.path.getsize(binp)
    if got != inner:
        raise UpdateError("The firmware image does not match its checksum. Nothing was flashed.")
    if not BIN_MIN <= size <= BIN_MAX:
        raise UpdateError("The firmware image has an odd size (%d bytes). Nothing was flashed." % size)
    return found["dfu-util.exe"], binp, got


def _run(args, timeout):
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    p = subprocess.run(args, capture_output=True, text=True, timeout=timeout, creationflags=flags)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def flash_content(image):
    """The bytes of a firmware file that end up in the flash. The build adds a 16-byte tag (the DFU suffix: ids, "UFD", length, checksum)
    that dfu-util checks and never writes, so a copy read back must be compared with this, not with the whole file."""
    tagged = len(image) >= 16 and image[-8:-5] == b"UFD" and image[-5] == 16
    if tagged and zlib.crc32(image[:-4]) ^ 0xFFFFFFFF == int.from_bytes(image[-4:], "little"):
        return image[:-16]
    return image


def dfu_present(dfu):
    try:
        return DFU_ID in _run([dfu, "-l"], 15)[1].lower()
    except Exception:
        return False


def wait_dfu(dfu, seconds=25):
    end = time.time() + seconds
    while time.time() < end:
        if dfu_present(dfu):
            return True
        time.sleep(1)
    return False


def flash(dfu, binp):
    """Flash at 0x08000000 and let the keyboard restart. Returns (ok, output)."""
    if sys.platform != "win32":
        raise UpdateError("Flashing from the app is only available on Windows.")
    code, out = _run([dfu, "-a", "0", "-d", DFU_ID, "-s", FLASH_ADDR + ":leave", "-D", binp], 120)
    ok = code == 0 and "download done" in out.lower()
    return ok, out
