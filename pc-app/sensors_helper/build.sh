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
# without the vendor folder (a fresh clone, CI) the libraries already in bin are used
[ ! -d "$lhm" ] || for l in $libs; do cp "$lhm/$l" "$out/"; done
cp "$here/THIRD-PARTY-NOTICES.txt" "$out/"
cd "$out"
# the hashes --install checks the libraries against
hashes="$here/LibraryHashes.cs"
{
  echo "// Written by build.sh: SHA-256 of the libraries this helper is built with."
  echo "internal static class LibraryHashes"
  echo "{"
  echo "    internal static readonly System.Collections.Generic.Dictionary<string, string> All = new System.Collections.Generic.Dictionary<string, string>"
  echo "    {"
  for l in $libs; do echo "        { \"$l\", \"$(sha256sum "$l" | cut -c1-64)\" },"; done
  echo "    };"
  echo "}"
} > "$hashes"
cat "$here/OpenZoomSensors.cs" "$hashes" | tr -d '\r' | sha256sum | cut -c1-64 > helper.ver
"$csc" -nologo -optimize+ -platform:x64 -target:winexe -out:OpenZoomSensors.exe \
  -r:LibreHardwareMonitorLib.dll -r:System.dll -r:System.Core.dll -r:Microsoft.CSharp.dll \
  "$(cygpath -w "$here/OpenZoomSensors.cs")" "$(cygpath -w "$hashes")"
