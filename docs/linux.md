# OpenZoom PC app on Linux

Status: **written, not yet run on a real Linux machine.** The sysfs lookup is unit-tested with fake data on Windows;
the hidraw read/write path, the screen uploader (Bluetooth) and the GUI still need a hardware test on Linux.

## What works differently
- USB control (lighting, keymap, weather, time, per-key colours) uses `/dev/hidraw*` (`openzoom_app/hid_linux.py`).
- Screen upload uses Bluetooth through `bleak` and BlueZ (same code as on Windows).
- Settings are stored in `~/.config/OpenZoom/settings.json`.
- Fonts: DejaVu Sans / DejaVu Sans Mono (install `fonts-dejavu` if missing).

## Install (Debian/Ubuntu example)
```sh
sudo apt install python3 python3-venv python3-tk bluez fonts-dejavu
python3 -m venv .venv
.venv/bin/pip install -r pc-app/requirements.txt
.venv/bin/python pc-app/run_openzoom.pyw
```
Fedora: `python3-tkinter`; Arch: `tk`.

## Permission to talk to the keyboard
Normal users cannot open `/dev/hidraw*`. Create `/etc/udev/rules.d/99-openzoom.rules`:
```
KERNEL=="hidraw*", SUBSYSTEM=="hidraw", ATTRS{idVendor}=="5542", ATTRS{idProduct}=="c987", TAG+="uaccess"
KERNEL=="hidraw*", SUBSYSTEM=="hidraw", ATTRS{idVendor}=="1209", ATTRS{idProduct}=="ca75", TAG+="uaccess"
```
then `sudo udevadm control --reload && sudo udevadm trigger` and replug the keyboard.
(The USB IDs are the current development IDs and will change if a pid.codes allocation is granted, see usb-id.md.)

## What is not available on Linux
- Tray icon, close-to-tray, single instance and Start with Windows are Windows-only (the Settings entries are hidden).
- The elevated sensor helper (LibreHardwareMonitor) is Windows-only; CPU temperature and fans come from kernel sensors through psutil (unverified on real hardware).

## Known gaps
- No packaged binary yet (PyInstaller on Linux is untested). Run from source.
- macOS is not supported (the USB backend returns "not supported").
- Drag and drop needs `tkinterdnd2`; if it fails to load, use the file button.
