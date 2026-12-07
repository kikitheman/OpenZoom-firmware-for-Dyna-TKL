#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# One-command release build: copies the keyboard into the QMK tree, builds with ZD_RELEASE=yes
# (debug logs off, 10 min deep-sleep timers) and writes build/release/openzoom_tkl_dyna.bin + SHA-256.
# Run from Git Bash:  bash tools/build_release.sh   (QMK tree: C:/qmk_work/qmk_firmware, MSYS: C:/QMK_MSYS)
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
QMK=/c/qmk_work/qmk_firmware
mkdir -p "$QMK/keyboards/meletrix/zoom_dyna" "$ROOT/build/release"
cp -r "$ROOT/firmware/qmk/keyboards/meletrix/zoom_dyna/." "$QMK/keyboards/meletrix/zoom_dyna/"
MSYSTEM=MINGW64 CHERE_INVOKING=1 /c/QMK_MSYS/usr/bin/bash.exe -lc \
  "cd $QMK && make clean >/dev/null 2>&1; make meletrix/zoom_dyna:default ZD_RELEASE=yes 2>&1 | tail -6"
cp "$QMK/meletrix_zoom_dyna_default.bin" "$ROOT/build/release/openzoom_tkl_dyna.bin"
( cd "$ROOT/build/release" && sha256sum openzoom_tkl_dyna.bin | tee openzoom_tkl_dyna.bin.sha256 )
ls -l "$ROOT/build/release/openzoom_tkl_dyna.bin"
