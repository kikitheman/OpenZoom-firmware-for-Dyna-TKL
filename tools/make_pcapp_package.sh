#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Builds the Windows PC app (Qt) with PyInstaller and packs it with the licence texts:
#   build/release/OpenZoomTKLToolbox-<version>-windows.zip   (OpenZoomTKLToolbox.exe, _internal/, licenses/, LICENSE, DISCLAIMER, README, THIRD_PARTY)
# Usage (Git Bash; PYTHON = a Windows Python with pc-app/requirements-qt.txt and PyInstaller installed):
#   bash tools/make_pcapp_package.sh v1.0.0
# Code signing (CI): BUILD_ONLY=1 stops after PyInstaller and leaves build/release/unsigned/OpenZoomTKLToolbox.exe for signing;
# SIGNED_EXE=<path> skips PyInstaller and packs the folder that build made, with that (signed) exe. See docs/code-signing.md.
# The sensor helper binaries must exist in pc-app/sensors_helper/bin (run pc-app/sensors_helper/build.sh first).
set -e
VER="${1:?usage: make_pcapp_package.sh <version tag>}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PYTHON="${PYTHON:-python}"
OUT="$ROOT/build/release"
WORK="$ROOT/build/pyinstaller"
DIST="$WORK/dist/OpenZoomTKLToolbox"
NAME="OpenZoomTKLToolbox-$VER-windows"
STAGE="$OUT/$NAME"
[ -f "$ROOT/pc-app/sensors_helper/bin/OpenZoomSensors.exe" ] || { echo "missing sensors_helper/bin (run build.sh there)"; exit 1; }
mkdir -p "$OUT"
rm -rf "$STAGE" "$OUT/$NAME.zip"
if [ -z "$SIGNED_EXE" ]; then
  rm -rf "$WORK"
  "$PYTHON" -m PyInstaller --noconfirm --distpath "$(cygpath -w "$WORK/dist")" --workpath "$(cygpath -w "$WORK/work")" \
    "$(cygpath -w "$ROOT/tools/OpenZoomToolbox.spec")"
fi
[ -f "$DIST/OpenZoomTKLToolbox.exe" ] && [ -d "$DIST/_internal" ] || { echo "no app folder in $DIST"; exit 1; }
"$PYTHON" "$(cygpath -w "$ROOT/tools/check_pcapp_folder.py")" "$(cygpath -w "$DIST")"
if [ -n "$BUILD_ONLY" ]; then
  mkdir -p "$OUT/unsigned" && cp "$DIST/OpenZoomTKLToolbox.exe" "$OUT/unsigned/"
  echo "unsigned exe: $OUT/unsigned/OpenZoomTKLToolbox.exe"; exit 0
fi
cp -r "$DIST" "$STAGE"
[ -z "$SIGNED_EXE" ] || cp "$SIGNED_EXE" "$STAGE/OpenZoomTKLToolbox.exe"
cp -r "$ROOT/licenses" "$STAGE/licenses"
# The themes that come with the app. They are not in git (tens of MB of films): taken from the themes zip of the release, if it is here.
THEMES="${THEMES:-$OUT/OpenZoom-themes-$VER.zip}"
if [ -f "$THEMES" ]; then
  "$PYTHON" - "$(cygpath -w "$THEMES")" "$(cygpath -w "$STAGE/_internal/themes")" <<'PY'
import os, sys, zipfile
os.makedirs(sys.argv[2], exist_ok=True)
with zipfile.ZipFile(sys.argv[1]) as z:
    n = [i for i in z.namelist() if i.endswith(".ozt")]
    for i in n:
        open(os.path.join(sys.argv[2], os.path.basename(i)), "wb").write(z.read(i))
print("themes in the app: %d" % len(n))
PY
else
  echo "note: no themes zip ($THEMES): the app is packed without themes"
fi
cp "$ROOT/LICENSE" "$STAGE/LICENSE-OpenZoom-GPL-3.0.txt"
cp "$ROOT/DISCLAIMER.md" "$STAGE/DISCLAIMER.txt"
cp "$ROOT/THIRD_PARTY.md" "$STAGE/THIRD_PARTY.txt"
cat > "$STAGE/README.txt" <<'TXT'
OpenZoomTKL Toolbox (the OpenZoom PC app) - companion for the OpenZoom firmware on the Meletrix Zoom TKL Dyna (Windows 10 / 11)

Unzip the whole folder, then double-click OpenZoomTKLToolbox.exe. No installation. Keep the _internal folder next to the exe.
Settings are saved in your user profile.
NO WARRANTY. Provided "as is", at your own risk. Not made or supported by Meletrix. See DISCLAIMER.txt.

The app talks to the keyboard over USB (Raw HID) and to its screen over USB or Bluetooth. On the internet it uses two services:
Open-Meteo.com for the weather (CC BY 4.0) and GitHub to look for firmware updates. Full CPU temperature and fan speeds need the
optional sensor helper (Settings, one Windows administrator prompt).

Licences: OpenZoom is GPL-3.0-or-later (LICENSE-OpenZoom-GPL-3.0.txt). The interface uses Qt 6 and PySide6 under the LGPL-3.0: they are
separate, unmodified DLLs in _internal/PySide6 that you may replace with your own build. All components and their licence texts are in
THIRD_PARTY.txt and the licenses folder (keep that folder with the exe). Source code: the project's GitHub repository.
TXT
( cd "$OUT" && "$PYTHON" -c "import shutil, sys; shutil.make_archive(sys.argv[1], 'zip', '.', sys.argv[1])" "$NAME" )
( cd "$OUT" && sha256sum "$NAME.zip" | tee "$NAME.zip.sha256" )
ls -l "$OUT/$NAME.zip"
