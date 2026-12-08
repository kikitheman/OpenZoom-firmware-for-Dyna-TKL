#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Builds the Windows PC app exe with PyInstaller and packs it with the licence texts:
#   build/release/OpenZoomTKLToolbox-<version>-windows.zip   (OpenZoomTKLToolbox.exe, licenses/, LICENSE, DISCLAIMER, README, THIRD_PARTY)
# Usage (Git Bash, Windows Python with PyInstaller, Pillow, bleak, psutil, tkinterdnd2 installed):
#   bash tools/make_pcapp_package.sh v1.0.0-beta.3
# Code signing (CI): BUILD_ONLY=1 stops after PyInstaller and leaves build/release/unsigned/OpenZoomTKLToolbox.exe for signing;
# SIGNED_EXE=<path> skips PyInstaller and packs that (signed) exe instead. See docs/code-signing.md.
# The sensor helper binaries must exist in pc-app/sensors_helper/bin (run pc-app/sensors_helper/build.sh first).
set -e
VER="${1:?usage: make_pcapp_package.sh <version tag>}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/build/release"
WORK="$ROOT/build/pyinstaller"
NAME="OpenZoomTKLToolbox-$VER-windows"
STAGE="$OUT/$NAME"
[ -f "$ROOT/pc-app/sensors_helper/bin/OpenZoomSensors.exe" ] || { echo "missing sensors_helper/bin (run build.sh there)"; exit 1; }
mkdir -p "$OUT"
rm -rf "$STAGE" "$OUT/$NAME.zip"
[ -n "$SIGNED_EXE" ] || rm -rf "$WORK"
if [ -z "$SIGNED_EXE" ]; then
APP="$(cygpath -w "$ROOT/pc-app")"   # absolute: PyInstaller resolves relative paths against the spec folder
( cd "$ROOT/pc-app" && python -m PyInstaller --noconfirm --onefile --windowed --name OpenZoomTKLToolbox     --distpath "$(cygpath -w "$WORK/dist")" --workpath "$(cygpath -w "$WORK/work")" --specpath "$(cygpath -w "$WORK")"     --icon "$APP\openzoom_app\assets\openzoom.ico" --add-data "$APP\openzoom_app\assets;openzoom_app/assets"     --collect-submodules bleak --collect-all tkinterdnd2 --collect-submodules psutil     --add-data "$APP\sensors_helper\bin;sensors_helper" --paths "$APP" run_openzoom.pyw )
fi
if [ -n "$BUILD_ONLY" ]; then
  mkdir -p "$OUT/unsigned" && cp "$WORK/dist/OpenZoomTKLToolbox.exe" "$OUT/unsigned/"
  echo "unsigned exe: $OUT/unsigned/OpenZoomTKLToolbox.exe"; exit 0
fi
mkdir -p "$STAGE"
if [ -n "$SIGNED_EXE" ]; then cp "$SIGNED_EXE" "$STAGE/OpenZoomTKLToolbox.exe"; else cp "$WORK/dist/OpenZoomTKLToolbox.exe" "$STAGE/"; fi
cp -r "$ROOT/licenses" "$STAGE/licenses"
cp "$ROOT/LICENSE" "$STAGE/LICENSE-OpenZoom-GPL-3.0.txt"
cp "$ROOT/DISCLAIMER.md" "$STAGE/DISCLAIMER.txt"
cp "$ROOT/THIRD_PARTY.md" "$STAGE/THIRD_PARTY.txt"
cat > "$STAGE/README.txt" <<'TXT'
OpenZoomTKL Toolbox (the OpenZoom PC app) - companion for the OpenZoom firmware on the Meletrix Zoom TKL Dyna (Windows 10 / 11)

Double-click OpenZoomTKLToolbox.exe. No installation. Settings are saved in your user profile.
NO WARRANTY. Provided "as is", at your own risk. Not made or supported by Meletrix. See DISCLAIMER.txt.

The app talks to the keyboard over USB (Raw HID). It makes one network request type only: the weather lookup you start
(Open-Meteo.com, CC BY 4.0). Full CPU temperature and fan speeds need the optional sensor helper (Settings, one
Windows administrator prompt).

Licences: OpenZoom is GPL-3.0-or-later (LICENSE-OpenZoom-GPL-3.0.txt). Third-party components and their licence texts are
listed in THIRD_PARTY.txt and the licenses folder (keep that folder with the exe). Source code: the project's GitHub repository.
TXT
( cd "$OUT" && powershell -NoProfile -Command "Compress-Archive -Path '$NAME' -DestinationPath '$NAME.zip' -Force" )
( cd "$OUT" && sha256sum "$NAME.zip" | tee "$NAME.zip.sha256" )
ls -l "$OUT/$NAME.zip"
