# SPDX-License-Identifier: GPL-3.0-or-later
"""Flash the keyboard (developer tool, Windows): back it up, write, read back, start it, compare its settings.

  kbflash.py flash IMAGE.bin BACKUP_FOLDER [--dfu PATH]   the backup is BACKUP_FOLDER/before_<image name>.bin and .json
  kbflash.py compare IMAGE.bin READBACK.bin               only compare two files

Close the PC app first: only one program can use the cable. Nothing is written unless the backup is complete."""
import argparse
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pc-app"))
from openzoom_app import backup, updater as U, via as V  # noqa: E402

BASE, FLASH, CODE_MAX = 0x08000000, 0x40000, 0x24000
DFU = "C:/QMK_MSYS/opt/qmk/bin/dfu-util.exe"
AREAS = {"word lists": (0x24000, 0x34000), "light picture": (0x34000, 0x39000), "battery log": (0x39000, 0x3B000), "switch health": (0x3B000, 0x3C000), "settings": (0x3C000, 0x3E000), "stock data": (0x3E000, 0x40000)}


class Stop(Exception):
    pass


def firmware(path):
    """What of this file goes into the flash; stops for a file that is not firmware for this chip."""
    with open(path, "rb") as f:
        image = U.flash_content(f.read())
    stack, start = int.from_bytes(image[:4], "little"), int.from_bytes(image[4:8], "little")
    if not (0x20000000 < stack <= 0x20020000 and BASE < start < BASE + CODE_MAX and len(image) <= CODE_MAX):
        raise Stop("%s is not firmware for this keyboard" % path)
    return image


def difference(image, flash):
    """'' when the flash holds the image, else where they differ."""
    if len(flash) < len(image):
        return "only %d of %d bytes were read back" % (len(flash), len(image))
    bad = [i for i, b in enumerate(image) if flash[i] != b]
    return "%d bytes differ, the first at 0x%08X" % (len(bad), BASE + bad[0]) if bad else ""


class Dfu:
    def __init__(self, exe):
        self.exe = exe

    def run(self, *a):
        r = subprocess.run([self.exe, "-a", "0", "-d", U.DFU_ID, *a], capture_output=True, text=True, timeout=150)
        return r.stdout + r.stderr

    def read(self, path):
        """The whole flash, also kept as `path`, which must not exist yet."""
        if os.path.exists(path):
            raise Stop("%s exists already" % path)
        out = self.run("-s", "0x%08X:%d" % (BASE, FLASH), "-U", path)
        data = open(path, "rb").read() if os.path.exists(path) else b""
        if len(data) != FLASH:
            raise Stop("reading the flash failed (%d of %d bytes)\n%s" % (len(data), FLASH, out[-500:]))
        return data

    def write(self, path, start=False):
        out = self.run("-s", "0x%08X%s" % (BASE, ":leave" if start else ""), "-D", path)
        if "download done" not in out.lower():
            raise Stop("writing failed, the keyboard is still in flash mode\n%s" % out[-500:])


def write_checked(dfu, path, image, old, scratch):
    """Write (twice at most) until the flash holds the image; nothing above the code may change."""
    for go in (1, 2):
        dfu.write(path)
        if os.path.exists(scratch):
            os.remove(scratch)
        now = dfu.read(scratch)
        os.remove(scratch)
        bad = difference(image, now)
        print("write %d: %s" % (go, bad or "read back identical"))
        if not bad:
            break
    else:
        raise Stop("the flash does not hold the firmware; the keyboard is still in flash mode")
    changed = [n for n, (a, b) in AREAS.items() if now[a:b] != old[a:b]]
    if changed:
        raise Stop("changed although it should not: %s. The keyboard is still in flash mode" % ", ".join(changed))
    print("unchanged: " + ", ".join(AREAS))


def snapshot(open_via):
    t, v = open_via()
    try:
        return json.loads(json.dumps(backup.read(v)))
    finally:
        t.close()


def changes(a, b):
    out = ["%s: %s -> %s" % (k, *(x if len(x) < 400 else x[:400] + "..." for x in (str(a[k]), str(b.get(k))))) for k in a if k != "keymap" and a[k] != b.get(k)]
    for l, layer in enumerate(a["keymap"]):
        for r, row in enumerate(layer):
            out += ["layer %d key %d,%d: %s -> %s" % (l, r, c, V.keycode_name(x), V.keycode_name(b["keymap"][l][r][c])) for c, x in enumerate(row) if x != b["keymap"][l][r][c]]
    return out


def flash(image_path, folder, exe):
    from openzoom_app import hid_win as H
    if "OpenZoomTKLToolbox.exe" in subprocess.run(["tasklist"], capture_output=True, text=True).stdout:
        raise Stop("close the OpenZoom app first")

    def open_via():
        path = H.find_raw_path()
        if not path:
            raise Stop("keyboard not found on the cable")
        t = H.Transport(path)
        return t, V.Via(t)
    image, dfu = firmware(image_path), Dfu(exe)
    name = os.path.join(folder, "before_" + os.path.splitext(os.path.basename(image_path))[0])
    for f in (name + ".bin", name + ".json"):
        if os.path.exists(f):
            raise Stop("%s exists already: an earlier backup is never overwritten" % f)
    before = None
    if not U.dfu_present(exe):
        before = snapshot(open_via)
        with open(name + ".json", "w", encoding="utf-8") as f:
            json.dump(before, f, indent=1)
        t, v = open_via()
        v.enter_dfu()
        t.close()
        if not U.wait_dfu(exe, 25):
            raise Stop("the keyboard did not enter flash mode, nothing was written")
    old = dfu.read(name + ".bin")
    print("backup: %s.bin" % name)
    write_checked(dfu, image_path, image, old, name + "_check.tmp")
    dfu.write(image_path, start=True)
    for _ in range(30):
        time.sleep(1)
        if H.find_raw_path():
            break
    else:
        raise Stop("written correctly, but the keyboard did not come back: re-plug the cable")
    time.sleep(2)
    print("the keyboard is back")
    if before:
        print("\n".join(["settings compared with before:"] + (changes(before, snapshot(open_via)) or ["all the same"])))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    f = s.add_parser("flash")
    f.add_argument("image")
    f.add_argument("folder")
    f.add_argument("--dfu", default=DFU)
    c = s.add_parser("compare")
    c.add_argument("image")
    c.add_argument("readback")
    a = p.parse_args()
    try:
        if a.cmd == "flash":
            flash(a.image, a.folder, a.dfu)
        else:
            with open(a.readback, "rb") as fh:
                bad = difference(firmware(a.image), fh.read())
            print(bad or "identical")
            return 1 if bad else 0
    except (Stop, U.UpdateError, V.ViaError, V.TransportError, OSError) as e:
        print("STOPPED: %s" % e)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
