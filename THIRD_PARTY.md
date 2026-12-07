# Third-party notices

OpenZoom is built on, and interoperates with, the following work. Full licence texts must be included or linked in a release
(see the end of this file).

| Component | Author / source | Licence | Used for |
|---|---|---|---|
| QMK Firmware | QMK contributors, https://github.com/qmk/qmk_firmware | GPL-2.0-or-later | Keyboard framework. This repository is a keyboard folder built inside a QMK tree. Files derived from QMK keep their GPL-2.0-or-later headers |
| QMK AT32 support | QMK pull request #25215 (AT32F402/405 platform) and its authors, branch `at32f402_405_pr` of `qmk-arterytek/qmk_firmware`, commit `12c465554b23b20440a55d2932abe67720e6f4fc` | GPL-2.0-or-later (QMK); ChibiOS-Contrib parts Apache-2.0 | MCU support. A QMK tree containing this PR is needed to build. Not included here |
| ChibiOS | Giovanni Di Sirio | Apache-2.0 (v21 and later) | RTOS and HAL used by QMK. Not included here |
| ChibiOS-Contrib AT32 port | HorrorTroll, Zhaqian, Maxjta, Artery Technology | Apache-2.0 | Adapted files, with notices kept in the files: `boards/GENERIC_AT32_F405XX/board.h` (copyright lines of Giovanni Di Sirio, HorrorTroll, Zhaqian and Maxjta) and `ld/zoom_dyna_AT32F405xC.ld` (copyright lines of Artery Technology, HorrorTroll, Zhaqian and Maxjta). `boards/GENERIC_AT32_F405XX/board.mk` is a small local override of QMK's board file and has no notice of its own |
| zoom-sync | Ossian Mapes, https://github.com/ozboar/zoom-sync (branch `feat/zoom-tkl-dyna`) | MIT | Credit for the Zoom TKL Dyna screen work: Raw HID frame format and command list that this project interoperates with (`zd_screen_hid.c`, `docs/protocol-specs.md` Part B, PC app weather and time frames). No zoom-sync source file is included in this repository; the upstream licence line reads "Copyright (c) Ossian Mapes, 2024". Include the upstream MIT text in a release |
| bleak | Henrik Blidh and contributors | MIT | PC app Bluetooth LE |
| Pillow | Secret Labs AB, Fredrik Lundh, Jeffrey A. Clark and contributors | MIT-CMU (HPND) | PC app image conversion |
| darkdetect | Alberto Sottile | BSD-3-Clause | PC app dark-mode detection |
| tkinterdnd2 (bundles the tkdnd Tcl extension, see below) | Philippe Gagné and contributors | MIT | PC app drag and drop (optional) |
| psutil | Jay Loden, Dave Daeschler, Giampaolo Rodola and contributors | BSD-3-Clause | PC app system monitor (network, sensors) |
| pytest | pytest-dev | MIT | Tests (development only) |
| PyInstaller | PyInstaller contributors | GPL-2.0-or-later with a bootloader exception | Build tool for the single-file Windows exe (not part of the source) |
| LibreHardwareMonitor (LibreHardwareMonitorLib 0.9.6 and bundled HidSharp, DiskInfoToolkit, RAMSPDToolkit-NDD, BlackSharp.Core) | LibreHardwareMonitor contributors, https://github.com/LibreHardwareMonitor/LibreHardwareMonitor | MPL-2.0 | `LibreHardwareMonitorLib.dll` and its libraries are bundled unmodified in the PC app sensor helper (`pc-app/sensors_helper`) for CPU temperature and fan speed. Source: https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/tree/v0.9.6. See `pc-app/sensors_helper/THIRD-PARTY-NOTICES.txt` |
| System.Memory, System.Buffers, System.Numerics.Vectors, System.Runtime.CompilerServices.Unsafe | Microsoft | MIT | Dependencies of the sensor helper |
| PawnIO driver | https://pawnio.eu | See its own licence | Used by LibreHardwareMonitor for CPU sensors. **Not included**; it is installed separately by the user |
| Open-Meteo | https://open-meteo.com | Data CC BY 4.0; free API for non-commercial use only (under 10,000 calls a day, no subscriptions or advertising in the app), checked 2026-12-07 on open-meteo.com/en/terms | Weather and geocoding web service called by the PC app. The app shows the attribution "Weather data by Open-Meteo.com" in Settings > About. A commercial build of this app would need their commercial plan |

Meletrix Zoom TKL Dyna original firmware: proprietary, **not included and not distributed**. It is used only as a
hardware reference through behaviour measured on the keyboard (pins, serial command behaviour, USB IDs). No vendor code or
binary is part of this repository.

Python files in `pc-app/` do not carry per-file licence headers; the project licence (GPL-3.0-or-later, see `LICENSE`) applies.
C files that lack an SPDX header or notice: `zd_screen.h` and the `rules.mk` / `board.mk` build files.

## To do before a release
- Add full licence texts (or a `licenses/` folder) for MIT, MIT-CMU, Apache-2.0, BSD-3-Clause, MPL-2.0 and GPL-2.0/3.0.
- Check the licence and copyright line of every Python package at the version used (the table above is from memory and not
  verified against each upstream).
- Add the exact QMK commit used for the release build.
- Project licence: GPL-3.0-or-later.

## Notes for binary releases (PC app exe)
The single-file exe bundles Python (PSF licence), Tcl/Tk (BSD-style), and the Python packages above. MIT, BSD and HPND
licences require their copyright notice and licence text to travel with binary copies, so a release must ship the
licence texts of the bundled packages. The licence files are in each installed package's `.dist-info/licenses`
folder (checked 2026-12-07 for Pillow, darkdetect, psutil, tkinterdnd2, bleak and PyInstaller).
tkdnd (Tcl extension bundled inside tkinterdnd2, https://github.com/petasis/tkdnd) uses its own `license.terms`
(copyright Georgios Petasis, parts Kevin Walzer / WordTech Communications LLC): permission to use, copy, modify and
distribute for any purpose provided the copyright notices are kept and the notice is included verbatim in
distributions. Its text is kept in `licenses/tkdnd-license.terms` (copied from the upstream repository, 2026-12-07) and must be included in any release that contains the PC app exe. No exe release exists yet; the firmware flasher zip does not contain tkdnd.
