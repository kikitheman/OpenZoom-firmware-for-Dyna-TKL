# Updating the screen firmware from the PC app

Status: **tested on physical hardware (one keyboard, one screen module, Windows), 2026-12-16**, with the files of the
GitHub release v1.0.0-rc.7: download and checksum check; a real update from the older design3 image (38 blocks differed, the
module's own firmware was saved first, every block read back identical); the skip when the module already holds the file
("already has this firmware"); the keyboard firmware of the release flashed through the app. Reading the 152 KB takes 30 to 40
seconds (the first build needed several minutes, fixed in rc.8). Not tested: other units, Linux, a module with the vendor's
original firmware, a write that fails halfway (repair by repeating it is tested only by the model and by the manual tool).
The method itself (keyboard command 0x2C, block by block, read back) was also run many times with `tools/winhid.py screen romrestore`, see
[investigation-screen-firmware.md](investigation-screen-firmware.md).

Old status line: the write itself (keyboard command 0x2C, block by block, read
back) was run on the owner's module many times with `tools/winhid.py screen romrestore`, see
[investigation-screen-firmware.md](investigation-screen-firmware.md).

## What the button does
Theme tab, card "Keyboard screen", **Update screen firmware...**:

1. Looks up the newest release on GitHub (pre-releases count, drafts never) and finds `openzoom_screen_<tag>.bin` with its
   `.sha256`. Nothing else is downloaded.
2. Downloads both and checks: SHA-256, size (0x30000 = 196,608 bytes since v1.0.0, 0x26000 = 155,648 before) and that the file holds our tag
   `OpenZoom screen firmware v5` exactly once. Anything else is never written.
3. Explains what is about to happen and asks for a yes.
4. Arms the keyboard (HID command 0x2C). **You remove the top half of the keyboard so the screen is disconnected, then put it back on within 2 minutes**: the
   module's boot ROM greets only for a moment after it starts, and the keyboard answers it.
5. Reads the module's firmware area. If it is not ours (the original firmware, or a blank module) it is **saved first** in
   `OpenZoom\backups` in your user folder. If it is already identical to the new file nothing is written.
   The radio data of the screen's Bluetooth is put into the new image from what was read, or from a backup in that folder when the module
   does not have it any more ([screen-bluetooth.md](screen-bluetooth.md) 8.10).
   Only blocks that differ from the new file are written; if none differ nothing is written.
6. Unlocks the flash chip (volatile, a power loss locks it again), erases and writes the area block by block, reads every block
   back and writes it again once if it differs. The image header (block 0) goes last, so a half written image never starts.
   Locks the chip again and starts the screen.

The app keeps the live feed and the spectrum quiet while this runs (they hold the screen link otherwise).

## What it needs
- A keyboard firmware with the screen update in it. Every build has it by default now (`ZD_SCREEN_ROM` and `ZD_SCREEN_ROM_RESTORE` default to yes in `rules.mk`; pass `=no` to leave it out). Older custom builds made with only `ZD_RELEASE=yes` do not have it. The
  keyboard refuses to write the module unless the app arms it with the restore request, and it only talks to the module in the
  few minutes after that, so nothing writes to the screen in the background. If your keyboard firmware cannot do it, the app
  says so before you open the keyboard; update the keyboard first (Settings > Update firmware).
- The keyboard on its USB cable. Windows or Linux (any system with the app's raw HID access).

## Risks, honestly
- The module's boot ROM cannot be overwritten, so a failed write is repaired by running the update again (top half off, start,
  top half on). That is the design and it was tried on the owner's module, but it has not been tried on every unit.
- If the module is running the original (vendor) firmware, this replaces it. The backup file is the only copy: keep it, never
  publish it (it is proprietary). Writing it back needs `tools/winhid.py screen romrestore --image <backup> --force`.
- Do not unplug the keyboard's USB cable during the write.

## Safeguards against an interrupted write
- Whatever ends a write (error, Cancel, Ctrl+C, closing the window, SIGTERM), the app asks the keyboard to leave its screen session and closes the keyboard handle; a new write first clears a session an earlier run left open. A stuck session (module state unknown) is never cleared for you: unplug and re-plug the USB cable.
- Run the write as ONE long-lived process (the app, or `python tools/screenwrite.py <image>` in a window that stays open); never start it with `&` in a shell that exits and never kill it. A killed write leaves the session open and, on Windows, may leave a dead keyboard handle that only a restart clears. `screenwrite.py` refuses to run twice at once (lock file in the temp folder).

## Files
`pc-app/openzoom_app/screenflash.py` (the protocol and the checks), `screenflash_dialog.py` (the window),
`tests/test_screenflash.py` (the model of the keyboard, the retry and failure paths, the file checks),
`.github/workflows/release.yml` (builds and attaches the screen firmware).

## Full backup and going back to the original firmware (not yet tried on hardware)

The first time the app replaces firmware that is not OpenZoom, it saves the module's whole 16 MB flash to `OpenZoom\backups` in your
user folder before it writes anything (about an hour; an interrupted backup continues the next time). The 8 KB at 0xFFB000, where
OpenZoom keeps the Bluetooth pairing key, cannot be read through the keyboard and is left out.

**Restore original screen firmware...** (Settings, Firmware update) writes back every block below 0xB40000 that differs from the backup.
The animation and theme areas above are left as they are.

The firmware area may be up to 0xB40000 (11.25 MB). Not 16 MB: the animations, themes, pairing key and the maker's settings are above.
Images bigger than 0x30000 keep the radio-words block at 0x2FF00 and need the keyboard firmware of the same change.

