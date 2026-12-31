#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Assembles the Windows flasher package: build/release/OpenZoom-TKL-Dyna-<version>-windows-flasher.zip
# Usage (Git Bash, after tools/build_release.sh):  bash tools/make_release_package.sh v1.0.0-rc.1
set -e
VER="${1:?usage: make_release_package.sh <version tag, e.g. v1.0.0-rc.1>}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/build/release"
BIN="$OUT/openzoom_tkl_dyna.bin"
DFU="${DFU:-/c/QMK_MSYS/opt/qmk/bin/dfu-util.exe}"
LIBUSB="${LIBUSB:-/c/QMK_MSYS/mingw64/bin/libusb-1.0.dll}"
for f in "$BIN" "$OUT/openzoom_tkl_dyna.bin.sha256" "$DFU" "$LIBUSB"; do [ -f "$f" ] || { echo "missing $f"; exit 1; }; done
NAME="OpenZoom-TKL-Dyna-$VER-windows-flasher"
# A pre-release (a tag with "-") gets a name that apps up to 1.1.1 do not find: they offer the newest release to everybody, betas too
case "$VER" in *-*) NAME="$NAME-beta";; esac
STAGE="$OUT/$NAME"
rm -rf "$STAGE" "$OUT/$NAME.zip"
mkdir -p "$STAGE"
cp "$ROOT/flasher/Flash_OpenZoom.bat" "$ROOT/flasher/README.txt" "$ROOT/flasher/THIRD-PARTY-DFU.txt" "$STAGE/"
cp "$BIN" "$OUT/openzoom_tkl_dyna.bin.sha256" "$DFU" "$LIBUSB" "$STAGE/"
cp "$ROOT/LICENSE" "$STAGE/LICENSE-OpenZoom-GPL-3.0.txt"
cp "$ROOT/DISCLAIMER.md" "$STAGE/DISCLAIMER.txt"
mkdir -p "$STAGE/licenses"
cp "$ROOT/licenses/GPL-2.0.txt" "$ROOT/licenses/LGPL-2.1-libusb.txt" "$STAGE/licenses/"
# CI: extra runtime DLLs next to dfu-util (EXTRA_DLLS) and their licence texts (EXTRA_LICENSES), space separated paths
for f in $EXTRA_DLLS; do cp "$f" "$STAGE/"; done
for f in $EXTRA_LICENSES; do cp "$f" "$STAGE/licenses/"; done
( cd "$STAGE" && sha256sum -c openzoom_tkl_dyna.bin.sha256 )
( cd "$OUT" && powershell -NoProfile -Command "Compress-Archive -Path '$NAME' -DestinationPath '$NAME.zip' -Force" )
( cd "$OUT" && sha256sum "$NAME.zip" | tee "$NAME.zip.sha256" )
ls -l "$OUT/$NAME.zip"
