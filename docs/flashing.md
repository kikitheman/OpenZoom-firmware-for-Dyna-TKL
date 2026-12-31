# Flashing and recovery

**Flashing can leave the keyboard unusable until you recover it. You do this at your own risk.** There is no warranty, see [DISCLAIMER](../DISCLAIMER.md). If something goes wrong, use the recovery steps below ("Keyboard seems dead" and "Go back to the original firmware") and flash the stock firmware from the vendor. OpenZoom is not made or
supported by Meletrix. No stock (original) firmware is distributed here.

Tested on the owner's keyboard (2026-12-07): OpenZoom flashed many times with `dfu-util` and read back identical; the backup of
the original firmware was flashed back, read back identical (262,144 bytes), the original firmware ran, and OpenZoom was
flashed again and verified. VIA and Tool page settings reset to defaults after that round trip.

## Safety rules
- **Before the first flash, read out your keyboard's flash (256 KB) and keep two copies** (see "Back up" below). It is your
  only way back to the original firmware and it is specific to your unit. Never publish it or commit it: it is proprietary.
- Never touch the option bytes (User System Data at 0x1FFFF800, read protection).
- Never send `AT+OTA` or `AT+FTYRESET` to the radio module, and never experiment with unknown screen commands.
- Never flash an image built for another MCU or board. This one is the AT32F405, USB ID `5542:C987`.
- The ROM DFU bootloader (0x1FFFA400) is in ROM and cannot be overwritten. The application starts at 0x08000000, so a bad
  application can be replaced as long as you can enter DFU.

## Easy way on Windows: the flasher
Download `OpenZoom-TKL-Dyna-<version>-windows-flasher.zip` (`...-flasher-beta.zip` for a beta) from the project's GitHub Releases, unzip it and double-click
`Flash_OpenZoom.bat`. It checks the firmware checksum, waits for the keyboard in DFU mode, saves a backup of the current
firmware into a `backups` folder and then flashes OpenZoom with `dfu-util`. Keep the backup file. The manual steps below do
the same by hand.

## Enter DFU
The keyboard then shows up as USB `2E3C:DF11` (Artery ROM DFU; WinUSB, no driver needed on Windows 11).

| Way in | Status |
|---|---|
| Left Shift + Right Shift + B (QMK Command; both Shifts must be physically held) | tested on hardware |
| Hold Esc while plugging in the cable | built, not tested; **deletes the settings on the keyboard**. With a battery, unplugging may not restart the board |
| DFU button under the PCB: hold it, plug in USB | built (owner confirmed the button exists) |
| Original firmware | Left Shift + Right Shift + B (tested) |

Fn+RShift+R only **restarts** the keyboard now; it no longer enters DFU.

## Back up your flash (once, before flashing)
With the keyboard in DFU (`dfu-util -l` shows `2e3c:df11`):

    dfu-util -d 2e3c:df11 -a 0 -s 0x08000000:262144 -U my_flash_backup.bin

Check the file is 262,144 bytes, note its SHA-256 and keep two copies somewhere safe. Read it twice and compare the two
files; they must be identical.

## Flash OpenZoom
Use `dfu-util` (put it on PATH). The flash address is **0x08000000**.

    dfu-util -l
    dfu-util -d 2e3c:df11 -a 0 -s 0x08000000 -D zoom_dyna.bin

Add `:leave` to the address (`-s 0x08000000:leave`) to start the application afterwards. To verify, read the flash back
and compare it with the file:

    dfu-util -d 2e3c:df11 -a 0 -s 0x08000000:262144 -U readback.bin
    python tools/kbflash.py compare zoom_dyna.bin readback.bin

A plain file compare always reports a difference: the last 16 bytes of the `.bin` are a tag for `dfu-util` that is never written to
the keyboard. `python tools/kbflash.py flash zoom_dyna.bin <backup folder>` does everything in one go: backup, write, read back,
start, and a look at whether your settings are still the same (Windows, PC app closed).

Build the `.bin` as described in [development.md](development.md) (`tools/build_release.sh` writes
`build/release/openzoom_tkl_dyna.bin` and its SHA-256). If the flash is rejected, check that the device is `2E3C:DF11`
and not a normal keyboard. Do not use QMK Toolbox for this board; use `dfu-util`.

## Go back to the original firmware
Use **your own** copy of the original firmware, from your backup or from the vendor.
1. Enter DFU.
2. Check that your backup is 262,144 bytes and matches the hash you noted.
3. Flash it (round trip tested with a backup taken from the same keyboard):

       dfu-util -d 2e3c:df11 -a 0 -s 0x08000000:leave -D my_flash_backup.bin

4. Read back and compare, as above.

The backup is a full 256 KB image and also holds the original settings pages, which is why it is preferred. The vendor also
offers its own upgrade tool and firmware files on its website; use only files meant for this keyboard and board, and follow the
vendor's instructions. This repository does not link or redistribute them.

## Keyboard seems dead
1. Unplug the cable, wait, plug in again. Do it twice.
2. On battery: Fn + RShift + Esc restarts it (`QK_REBOOT`). Or plug in USB.
3. With the cable in, hold both Shift keys and press B (only while the firmware still runs; at plug-in this does nothing). Otherwise hold Esc while
   plugging in (deletes the settings), or use the DFU button. Then flash a known good image.
4. After a flash both Shifts can look held on the host; press them once.
5. Read the reset log: `python tools/winhid.py trace` ([development.md](development.md)).

## Open risks
- Flash read protection (FAP) is not set on the tested unit. If it ever is, clearing it mass-erases the chip. Ask before
  touching it.
- A hang before USB initialisation can only be recovered through the DFU button, BOOT0 (pin 60) or SWD (PA13/PA14).
- Keep a copy of the last build that worked for you, so you can flash it again from DFU if a new one misbehaves. Settings
  stored by VIA or the Tool page may reset after a flash.
