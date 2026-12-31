# Third-party notices

OpenZoom is built on, and interoperates with, the following work. Full licence texts must be included or linked in a release
(see the end of this file).

| Component | Author / source | Licence | Used for |
|---|---|---|---|
| QMK Firmware | QMK contributors, https://github.com/qmk/qmk_firmware | GPL-2.0-or-later | Keyboard framework. This repository is a keyboard folder built inside a QMK tree. Files derived from QMK keep their GPL-2.0-or-later headers |
| QMK AT32 support | QMK pull request #25215 (AT32F402/405 platform) and its authors, branch `at32f402_405_pr` of `qmk-arterytek/qmk_firmware`, commit `12c465554b23b20440a55d2932abe67720e6f4fc` | GPL-2.0-or-later (QMK); ChibiOS-Contrib parts Apache-2.0 | MCU support. A QMK tree containing this PR is needed to build. Not included here |
| ChibiOS | Giovanni Di Sirio | Apache-2.0 (v21 and later) | RTOS and HAL used by QMK. Not included here |
| ChibiOS-Contrib AT32 port | HorrorTroll, Zhaqian, Maxjta, Artery Technology | Apache-2.0 | Adapted files, with notices kept in the files: `boards/GENERIC_AT32_F405XX/board.h` (copyright lines of Giovanni Di Sirio, HorrorTroll, Zhaqian and Maxjta) and `ld/zoom_dyna_AT32F405xC.ld` (copyright lines of Artery Technology, HorrorTroll, Zhaqian and Maxjta). `boards/GENERIC_AT32_F405XX/board.mk` is a small local override of QMK's board file and has no notice of its own |
| zoom-sync | Ossian Mapes, https://github.com/ozboar/zoom-sync (branch `feat/zoom-tkl-dyna`) | MIT | Credit for the Zoom TKL Dyna screen work: Raw HID frame format and command list that this project interoperates with (`zd_screen_hid.c`, `docs/protocol-specs.md` Part B, PC app weather and time frames). No zoom-sync source file is included in this repository; the upstream licence line reads "Copyright (c) Ossian Mapes, 2024". Upstream MIT text kept in `licenses/zoom-sync-LICENSE.txt` |
| Unified Daughterboard C5 (UDB-C-JSH) | Unified Daughterboard Project, https://github.com/Unified-Daughterboard/UDB-C-JSH | MIT (`licenses/Unified-Daughterboard-LICENSE.txt`) | Protection circuit and choice of parts of the USB-C board in `hardware/he-pcb`. Drawn again with our own scripts; battery sockets and the 14-wire cable are ours |
| Qt 6 and PySide6 / shiboken6 (PySide6-Essentials 6.12.1) | The Qt Company Ltd and contributors, https://www.qt.io, https://code.qt.io/cgit/pyside/pyside-setup.git | LGPL-3.0 (`licenses/LGPL-3.0.txt`) | PC app interface. Shipped unmodified as separate DLLs in `_internal/PySide6`, which can be replaced. Source: https://download.qt.io/official_releases/ |
| winrt (PyWinRT projections) | Microsoft Corporation, David Lechner | MIT | PC app Bluetooth on Windows (used by bleak) |
| bleak | Henrik Blidh and contributors | MIT | PC app Bluetooth LE |
| Pillow | Secret Labs AB, Fredrik Lundh, Jeffrey A. Clark and contributors | MIT-CMU (HPND) | PC app image conversion |
| darkdetect | Alberto Sottile | BSD-3-Clause | PC app dark-mode detection |
| tkinterdnd2 (bundles the tkdnd Tcl extension, see below) | Philippe Gagné and contributors | MIT | PC app drag and drop (optional) |
| LibreOffice autocorrect lists | LibreOffice contributors, https://github.com/LibreOffice/core | MPL-2.0 | Word lists for auto-correct. **Not included**; the PC app downloads one when the user adds it |
| codespell dictionary | codespell contributors, from English Wikipedia, https://github.com/codespell-project/codespell | CC BY-SA 3.0 | As above. **Not included** |
| QMK keyboard layout tables (`quantum/keymap_extras`) | QMK contributors | GPL-2.0-or-later | `pc-app/openzoom_app/aclayouts.py` is made from them by `tools/make_aclayouts.py` |
| psutil | Jay Loden, Dave Daeschler, Giampaolo Rodola and contributors | BSD-3-Clause | PC app system monitor (network, sensors) |
| pytest | pytest-dev | MIT | Tests (development only) |
| PyInstaller | PyInstaller contributors | GPL-2.0-or-later with a bootloader exception | Build tool for the Windows exe (not part of the source) |
| LibreHardwareMonitor (LibreHardwareMonitorLib 0.9.6 and bundled HidSharp, DiskInfoToolkit, RAMSPDToolkit-NDD, BlackSharp.Core) | LibreHardwareMonitor contributors, https://github.com/LibreHardwareMonitor/LibreHardwareMonitor | MPL-2.0; HidSharp Apache-2.0; embedded PawnIO.Modules LGPL-2.1; see upstream notices | The unmodified DLLs from the official v0.9.6 release zip are tracked in this repository in `pc-app/sensors_helper/bin/` for the PC app sensor helper (CPU temperature and fan speed). Source: https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/tree/v0.9.6. Texts: `licenses/MPL-2.0.txt`, `licenses/Apache-2.0.txt`, `licenses/LibreHardwareMonitor-THIRD-PARTY-NOTICES.txt`; per-DLL list in `pc-app/sensors_helper/THIRD-PARTY-NOTICES.txt` |
| System.Memory, System.Buffers, System.Numerics.Vectors, System.Runtime.CompilerServices.Unsafe | Microsoft | MIT | Dependencies of the sensor helper |
| PawnIO driver | https://pawnio.eu | See its own licence | Used by LibreHardwareMonitor for CPU sensors. **Not included**; it is installed separately by the user |
| Weather icons | Faraz Ahmad, "Weather icons", https://www.figma.com/community/file/1181824324072862065/weather-icons | CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/), checked 2026-12-15 | Weather page of the screen firmware (`firmware/screen/app/wxicons.h`) and its preview in the PC app (`pc-app/openzoom_app/assets/weather/`). Changed: taken from the published preview, background made black, scaled to 96 x 96, colours reduced; `overcast`, `fog` and `snow` were made for this project from the pack's cloud |
| Ubuntu Font Family 0.83 (Ubuntu Regular, Light, Medium, Bold) | Canonical Ltd, https://design.ubuntu.com/font | Ubuntu Font Licence 1.0 (`licenses/Ubuntu-Font-Licence-1.0.txt`, `pc-app/openzoom_app/assets/fonts/LICENCE.txt`) | The screen's letters: the TTF files are in the app (`pc-app/openzoom_app/assets/fonts/`) and a bitmap version, named **"Ubuntu derivative OpenZoom"** as the licence asks, is in the screen firmware (`firmware/screen/app/sysfont.h`, made by `gen_sysimg.py`; the file carries the licence text). The font data stays under the Ubuntu Font Licence, not the GPL; the rest of the code is GPL-3.0-or-later. Canonical and Ubuntu are registered trademarks of Canonical Ltd; the name is not used to promote this project. Whether a firmware image that embeds the font may be distributed under the GPL is read here like a document that embeds a font (the licence allows it); this is not legal advice |
| Barlow and Barlow Semi Condensed (Regular, Medium, SemiBold) | The Barlow Project Authors, https://github.com/jpt/barlow | SIL Open Font License 1.1 (`licenses/Barlow-OFL.txt`, `pc-app/openzoom_qt/qml/bench/fonts/OFL.txt`) | The letters of the PC app's new window, and as small pictures in the screen firmware's page menu and pages (`firmware/screen/app/menu_art.h`, `lookfont.h`, test build) and in the app's preview of them (`pc-app/openzoom_app/assets/fonts/barlow-look.ozf`). Unmodified TTF files in `pc-app/openzoom_qt/qml/bench/fonts/` |
| Open-Meteo | https://open-meteo.com | Data CC BY 4.0; free API for non-commercial use only (under 10,000 calls a day, no subscriptions or advertising in the app), checked 2026-12-07 on open-meteo.com/en/terms | Weather and geocoding web service called by the PC app. The app shows the attribution "Weather data by Open-Meteo.com" in Settings > About. A commercial build of this app would need their commercial plan |

Meletrix Zoom TKL Dyna original firmware: proprietary, **not included and not distributed**. It is used only as a
hardware reference through behaviour measured on the keyboard (pins, serial command behaviour, USB IDs). No vendor code or
binary is part of this repository.

Python files in `pc-app/` do not carry per-file licence headers; the project licence (GPL-3.0-or-later, see `LICENSE`) applies.
C files that lack an SPDX header or notice: `zd_screen.h` and the `rules.mk` / `board.mk` build files.

## Build inputs (v0.1.0-beta.2 firmware)
The firmware is built in the QMK fork with Artery AT32 support, https://github.com/qmk-arterytek/qmk_firmware, at commit
`12c465554b23b20440a55d2932abe67720e6f4fc` (2026-04-28, "Using board source from ChibiOS instead QMK"), with its submodules
`lib/chibios` `6170ddf92d55be54c89b708d1882eea229edeb2c` and `lib/chibios-contrib` `5a9ad82b6ba4f649cdb800e8c2bbc9be2d3ce767`.
Toolchain: arm-none-eabi-gcc 15.2.0 (QMK MSYS). OpenZoom's keyboard folder is copied into that tree by `tools/build_release.sh`.

## Licence texts
All texts are in `licenses/` (index: `licenses/README.md`). The flasher zip ships the GPL-2.0 and LGPL-2.1 texts; a PC app exe
release ships the whole folder.

## To do before a release
- Re-check the Python package licences when versions change (checked 2026-12-07 against the installed metadata).
