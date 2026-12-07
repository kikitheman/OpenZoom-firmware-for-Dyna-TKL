OpenZoom firmware flasher - Meletrix Zoom TKL Dyna (Windows 10 / 11)
=====================================================================

NO WARRANTY. This is provided "as is" and you use it at your own risk. Flashing can leave
the keyboard unusable until you recover it. OpenZoom is not made or supported by Meletrix.
If something goes wrong: follow docs/flashing.md (online: the project's GitHub page) and flash the stock
firmware from the vendor (your own backup, or the vendor's official download).

What is in this folder
  Flash_OpenZoom.bat            double-click this
  openzoom_tkl_dyna.bin         the OpenZoom firmware (built from the source in the project's repository)
  openzoom_tkl_dyna.bin.sha256  checksum of the firmware, checked by the script
  dfu-util.exe, libusb-1.0.dll  the flashing tool (open source, see THIRD-PARTY-DFU.txt)

How to use
  1. Close other programs that talk to the keyboard (the OpenZoom app, the vendor app).
  2. Plug the keyboard in with the USB cable.
  3. Double-click Flash_OpenZoom.bat and answer Y.
  4. When it says "Waiting for the keyboard in DFU mode", hold LEFT SHIFT + RIGHT SHIFT + B together
     until the window says the keyboard was found.
  5. The script saves a backup of the current firmware into the "backups" folder (KEEP IT), then flashes
     OpenZoom and the keyboard restarts.

If the keyboard is not found
  - Use a data USB cable and plug into the computer directly (not a hub), cable mode, not wireless.
  - Hold the DFU button on the underside of the keyboard PCB while plugging in the cable.
  - The DFU device shows up as USB ID 2E3C:DF11 ("Artery DFU"). Windows 11 needs no driver for it. If Windows
    does not recognise it, install the WinUSB driver for that device with a tool such as Zadig (select the
    DFU device only).
  - Keyboards made with other firmware versions may use another key combination for DFU; see the vendor's
    instructions, or the DFU button above.

Going back to the original firmware
  Flash the backup the script saved (or the vendor's official firmware for your keyboard):
    dfu-util.exe -d 2e3c:df11 -a 0 -s 0x08000000:leave -D backups\flash_backup_<date>.bin
  with the keyboard in DFU mode. Details: docs/flashing.md in the project repository.

Project, source code, licence (GPL-3.0-or-later) and issue tracker: the GitHub repository this download came from.
