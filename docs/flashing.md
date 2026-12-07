# Flashing and recovery

Status 2026-12-06: our firmware was flashed several times with `dfu-util` and read back OK (owner-approved).
**Restoring the stock image was tested 2026-12-07:** the backup was flashed, read back identical (262,144 bytes), the original firmware ran, and OpenZoom was flashed again and verified. OpenZoom's VIA/Tool settings reset to defaults after this round trip.

**Never publish or commit the stock firmware image or your flash backup.** They are proprietary. This repository does not contain them.

## Safety rules
- Never touch User System Data at **0x1FFFF800** (option bytes, read protection).
- Never send `AT+OTA` or `AT+FTYRESET` to the radio module. Never experiment with unknown screen commands.
- Don't flash images built for another MCU or board. This one is **AT32F405**, USB ID `5542:C987` (ours and stock).
- **Before the first flash, read out your keyboard's flash (256 KB) with `dfu-util -U` and keep two copies** (see "Read back" below).
  It is your only way back to the original firmware. Do not share it.
- The ROM DFU bootloader (0x1FFFA400) is in ROM and cannot be overwritten. The app starts at 0x08000000.
  A bad app can always be replaced if you can enter DFU (see below).

## Enter DFU
The keyboard then shows up as USB `2E3C:DF11` (Artery ROM DFU, WinUSB, no driver needed on Windows 11).

| Firmware | Way in | Status |
|---|---|---|
| Stock | LShift + RShift + B | tested on hardware |
| OpenZoom | Fn + RShift + R (`QK_BOOT` on layer 2) | in keymap |
| OpenZoom | LShift + RShift + B (QMK Command; only while both Shifts are physically held) | tested on hardware |
| OpenZoom | Hold Esc while plugging in the cable | in readme; with a battery, unplugging may not restart the board |
| Any | DFU button under the PCB: hold it, plug in USB | owner-confirmed it exists |
| Test builds | Auto-jump to DFU if USB power is present but no host configures it within `DFU_FALLBACK_MS` (10 s) | removed before release |

## Flash our firmware
Use `dfu-util` (add it to PATH). Flash address is **0x08000000**.

    dfu-util -l
    dfu-util -d 2e3c:df11 -a 0 -s 0x08000000 -D zoom_dyna.bin

Add `:leave` to the address (`-s 0x08000000:leave`) to start the app afterwards.
Verify by reading back the same length and comparing with the file:

    dfu-util -d 2e3c:df11 -a 0 -s 0x08000000:<size-in-bytes> -U readback.bin

The build comes from [development.md](development.md) (`.build/*.bin`).
If the flash is rejected, check that the device is `2E3C:DF11` and not a normal keyboard.

## Restore the stock firmware
1. Enter DFU (stock-way or ours above).
2. Check that your backup file is 262,144 bytes and matches the hash you noted when you made it.
3. Flash your own backup (round trip tested 2026-12-07 with a backup taken from the same keyboard):

       dfu-util -d 2e3c:df11 -a 0 -s 0x08000000:leave -D my_flash_backup.bin

4. Read back and compare, as above.

The backup is 256 KB and also holds the original settings pages. Alternative: the vendor's own upgrade tool with the
firmware offered on meletrix.com/pages/firmwares; prefer your own backup, which matches your unit.
The vendor warns against QMK Toolbox for these boards.

## Keyboard seems dead
1. Unplug the cable, wait, plug in again. Do it twice.
2. On battery: Fn + RShift + Esc (layer 2) restarts it (`QK_REBOOT`). Or plug in USB.
3. Hold Esc while plugging in, or use the DFU button, then flash a known good image.
4. After a flash both Shifts can look held on the host. Press them once.
5. Read the reset log: `python tools/winhid.py trace` ([development.md](development.md)).

## Open risks
- Flash read protection (FAP): not set on this unit. If it ever is, clearing it mass-erases the chip. Ask first.
- A hang before USB init can only be recovered through the DFU button, BOOT0 (pin 60) or SWD (PA13/PA14).
- Screen module reset behaviour: see [lcd.md](lcd.md).

## Last known working build
`build/LAST_KNOWN_WORKING.bin` (not committed) = `radio_fix4`, 2026-12-07: clean-room screen and radio drivers, Caps LED, `+CONN: Connected` fix.
Git tag `last-known-working-2026-12-07b` (commit 51be590). Tested on hardware: wired, wireless on unplug, Caps LED, 2.4 GHz, BLE, screen, sleep.

Older tags:
| Tag | Commit | Meaning |
|---|---|---|
| `last-known-working-2026-12-07` | 008f31d | first-generation drivers, idle yield |
| `cleanroom-working-2026-12-07` | dd5fdf5 | first hardware-verified clean-room build |
| `working-2026-12-07`, `-b`, `-c` | bf5d766, 9c6c895, c532c0c | earlier working snapshots |

Restore the newest: `dfu-util -d 2e3c:df11 -a 0 -s 0x08000000:leave -D build/LAST_KNOWN_WORKING.bin`.
To rebuild a tag: check it out, copy the keyboard into the QMK tree and build ([development.md](development.md)).
Settings stored by VIA/Tool page may reset after a flash.


## Update 2026-12-07
`build/LAST_KNOWN_WORKING.bin` is now `standby1` (clean-room drivers + performance changes + hot standby), owner-tested. The previous one is `build/LAST_KNOWN_WORKING_radio_fix4.bin`.
