# Licence texts

OpenZoom itself is GPL-3.0-or-later (see `LICENSE` in the repository root). This folder holds the licence texts of the
third-party components that are used or shipped with OpenZoom releases. What each component is and where it is used is
listed in `THIRD_PARTY.md`.

| File | For |
|---|---|
| `GPL-2.0.txt` | dfu-util (in the flasher zip); QMK Firmware (GPL-2.0-or-later) |
| `LGPL-2.1-libusb.txt` | libusb (`libusb-1.0.dll` in the flasher zip) |
| `LGPL-3.0.txt` | Qt 6 and PySide6 / shiboken6 (the PC app's interface). The LGPL adds to the GPL-3.0, which is `LICENSE` in the repository root |
| `Apache-2.0.txt` | ChibiOS and ChibiOS-Contrib AT32 files (notices are kept in the files) |
| `MPL-2.0.txt` | LibreHardwareMonitor (sensor helper of the PC app) |
| `LibreHardwareMonitor-THIRD-PARTY-NOTICES.txt` | Upstream notices of LibreHardwareMonitor v0.9.6, including the embedded PawnIO.Modules (LGPL-2.1) |
| `tkdnd-license.terms` | tkdnd (Tcl extension inside tkinterdnd2) |
| `zoom-sync-LICENSE.txt` | zoom-sync (credit for the screen frame format; no source included) |
| `Unified-Daughterboard-LICENSE.txt` | Unified Daughterboard C5 (protection circuit of the USB-C board in `hardware/he-pcb`) |
| `Ubuntu-Font-Licence-1.0.txt` | Ubuntu Font Family (the screen's letters, in the app and, as a bitmap version, in the screen firmware) |
| `Barlow-OFL.txt` | Barlow (the letters of the PC app's new window and of the screen's page menu) |
| `python-packages/` | Pillow, darkdetect, psutil, tkinterdnd2, bleak, winrt, PyInstaller, Python (PSF), Tcl and Tk: texts bundled in the PC app exe |

Release rules:
- The **flasher zip** contains `licenses/GPL-2.0.txt` and `licenses/LGPL-2.1-libusb.txt`, added by `tools/make_release_package.sh`.
- A **PC app exe** release must ship this whole folder next to the exe.
