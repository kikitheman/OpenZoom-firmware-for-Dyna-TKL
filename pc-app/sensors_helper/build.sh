#!/usr/bin/env bash
# Builds sensors_helper/bin/OpenZoomSensors.exe with the C# compiler that ships with Windows (.NET Framework 4.x),
# against LibreHardwareMonitorLib v0.9.6 (official release zip, see vendor/README.md). No SDK needed.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
lhm="$here/../vendor/librehardwaremonitor/v0.9.6/extract"
out="$here/bin"
csc="/c/Windows/Microsoft.NET/Framework64/v4.0.30319/csc.exe"
mkdir -p "$out"
libs="LibreHardwareMonitorLib.dll HidSharp.dll DiskInfoToolkit.dll RAMSPDToolkit-NDD.dll BlackSharp.Core.dll System.Memory.dll System.Buffers.dll System.Numerics.Vectors.dll System.Runtime.CompilerServices.Unsafe.dll"
for l in $libs; do cp "$lhm/$l" "$out/"; done
cp "$here/THIRD-PARTY-NOTICES.txt" "$out/"
cd "$out"
"$csc" -nologo -optimize+ -platform:x64 -target:winexe -out:OpenZoomSensors.exe \
  -r:LibreHardwareMonitorLib.dll -r:System.dll -r:System.Core.dll \
  "$(cygpath -w "$here/OpenZoomSensors.cs")"
