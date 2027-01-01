# SPDX-License-Identifier: GPL-3.0-or-later
# Sets up a Windows PC for OpenZoom: Git, Python, GitHub CLI, the app's Python packages, and (unless -AppOnly)
# the firmware build tools: QMK MSYS and the pinned QMK tree at C:\qmk_work\qmk_firmware (what tools/build_release.sh expects).
# Run in PowerShell:   powershell -ExecutionPolicy Bypass -File tools\setup_windows.ps1 [-AppOnly]
# Status: written on the owner's main PC from its working setup; NOT yet run on a clean PC. Read the output of each step.
param([switch]$AppOnly)
$ErrorActionPreference = "Continue"

$QmkRepo   = "https://github.com/qmk-arterytek/qmk_firmware.git"   # same pin as .github/workflows/firmware-build.yml
$QmkCommit = "12c465554b23b20440a55d2932abe67720e6f4fc"
$QmkDir    = "C:\qmk_work\qmk_firmware"
$Packages  = "bleak psutil pillow darkdetect tkinterdnd2 pytest sounddevice pyinstaller reportlab pymupdf"

function Have($cmd) { [bool](Get-Command $cmd -ErrorAction SilentlyContinue) }
function Step($t) { Write-Host "`n== $t" -ForegroundColor Cyan }

Step "Checking winget"
if (-not (Have winget)) {
    Write-Host "winget is missing. Install 'App Installer' from the Microsoft Store, then run this script again." -ForegroundColor Yellow
    exit 1
}

Step "Git, Python, GitHub CLI"
if (-not (Have git))    { winget install --id Git.Git -e --accept-package-agreements --accept-source-agreements }
if (-not (Have python)) { winget install --id Python.Python.3.12 -e --accept-package-agreements --accept-source-agreements }
if (-not (Have gh))     { winget install --id GitHub.cli -e --accept-package-agreements --accept-source-agreements }
# New installs are not on this window's PATH yet.
$env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
if (-not (Have python) -or -not (Have git)) {
    Write-Host "Git or Python is installed but not visible yet. Close this window, open a new PowerShell and run the script again." -ForegroundColor Yellow
    exit 1
}

Step "Python packages for the app and tools"
python -m pip install --upgrade pip
python -m pip install $Packages.Split(" ")
python -m pip install -r "$PSScriptRoot\..\pc-app\requirements-qt.txt"

if ($AppOnly) {
    Write-Host "`nDone (app only). Run the app tests:  cd pc-app; python -m pytest -q" -ForegroundColor Green
    exit 0
}

Step "QMK MSYS (firmware toolchain: arm-none-eabi-gcc, make, dfu-util)"
if (Test-Path "C:\QMK_MSYS\opt\qmk\bin\arm-none-eabi-gcc.exe") {
    Write-Host "Already installed in C:\QMK_MSYS."
} else {
    winget install --id QMK.QMKMSYS -e --accept-package-agreements --accept-source-agreements
    if (-not (Test-Path "C:\QMK_MSYS\opt\qmk\bin\arm-none-eabi-gcc.exe")) {
        Write-Host "QMK MSYS was not found in C:\QMK_MSYS. Download the installer from https://msys.qmk.fm and install it to C:\QMK_MSYS, then run this script again." -ForegroundColor Yellow
    }
}

Step "QMK tree with AT32F405 support (pinned commit)"
if (Test-Path "$QmkDir\.git") {
    Write-Host "Already cloned in $QmkDir."
} else {
    New-Item -ItemType Directory -Force (Split-Path $QmkDir) | Out-Null
    git clone $QmkRepo $QmkDir
    git -C $QmkDir checkout $QmkCommit
    git -C $QmkDir submodule update --init --recursive --depth 1
}

Write-Host "`nDone. To build the firmware, in Git Bash from the repo folder:" -ForegroundColor Green
Write-Host "  HOME=/c/Users/$env:USERNAME bash tools/build_release.sh"
Write-Host "Output: build/release/openzoom_tkl_dyna.bin. Flash with the app's Settings > Update firmware, or see docs/flashing.md."
