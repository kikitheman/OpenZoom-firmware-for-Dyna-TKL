#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The built app folder, after the unused Qt parts were left out (tools/OpenZoomToolbox.spec): no DLL or extension that stayed may need a Qt
DLL that went. Windows would only say so when that part is first used.
Usage: python tools/check_pcapp_folder.py <folder with OpenZoomTKLToolbox.exe>   (needs pefile, which PyInstaller installs on Windows)"""
import os
import sys

import pefile


def missing(folder):
    files = [os.path.join(d, f) for d, _, names in os.walk(folder) for f in names]
    have = {os.path.basename(f).lower() for f in files}
    out = []
    for f in files:
        if not f.lower().endswith((".dll", ".pyd", ".exe")):
            continue
        pe = pefile.PE(f, fast_load=True)
        pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]])
        for e in getattr(pe, "DIRECTORY_ENTRY_IMPORT", []):
            need = e.dll.decode().lower()
            if need.startswith(("qt6", "pyside6", "shiboken6")) and need not in have:
                out.append("%s needs %s" % (os.path.relpath(f, folder), need))
    return out


if __name__ == "__main__":
    bad = missing(sys.argv[1])
    print("\n".join(bad) or "every Qt DLL that is needed is there")
    sys.exit(1 if bad else 0)
