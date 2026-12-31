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
Page **Updates**, part **Screen firmware**, **Check for a new version**:

1. Looks up the newest release on GitHub (pre-releases only with *Get beta releases* on, drafts never) and finds `openzoom_screen_<tag>.bin` (`beta_openzoom_screen_<tag>.bin` in a pre-release) with its
   `.sha256`. Nothing else is downloaded.
2. Downloads both and checks: SHA-256, size (whole 4 KB blocks from 0x30000 on; 0x9F000 = 651,264 bytes since v1.1.0, 0x30000 in v1.0.0, 0x26000 before) and that the file holds our tag
   `OpenZoom screen firmware v5` exactly once. Anything else is never written.
3. Explains what is about to happen and asks for a yes.
4. Asks the screen to restart (command 0x7E, only when our own firmware answers) and arms the keyboard (HID command 0x2C): the module's boot ROM greets only
   for a moment after it starts, and the keyboard answers it. **[tested on hardware 2026-12-24: 7 of 7 restarts, reading only; album covers still work after them; one module]**
   If no greeting comes within 4 seconds, or the screen does not know the command, **the app asks you to take the top half of the keyboard off and put it back on
   within 2 minutes**. That is needed for the original firmware, for our firmware up to v1.0.0, when the screen hangs, and after a write that broke off.
5. Reads the module's firmware area. If it is not ours (the original firmware, or a blank module) it is **saved first** in
   `OpenZoom\backups` in your user folder. If it is already identical to the new file nothing is written.
   The radio data of the screen's Bluetooth is put into the new image from what was read, or from a backup in that folder when the module
   does not have it any more ([screen-bluetooth.md](screen-bluetooth.md) 8.10).
   Only blocks that differ from the new file are written; if none differ nothing is written.
6. Unlocks the flash chip (volatile, a power loss locks it again), erases and writes the area block by block, reads every block
   back and writes it again once if it differs. The image header (block 0) goes last, so a half written image never starts.
   Locks the chip again and starts the screen.

The app keeps the live feed and the spectrum quiet while this runs (they hold the screen link otherwise).

## From v1.0.0 to v1.1.0
The new image is more than three times as big. The keyboard firmware and the app of v1.0.0 already take it, so any order of updating works. The first time goes
through the boot ROM: top half off and on once, a bit over 2 minutes [calculated] with a dark screen (about 5 before), and from then on with the progress below. The radio words move with it from the
module itself; the app first saves that part (192 KB) in the backup folder when no backup there has them. Theme, GIF and pairing key stay.
Tested against the model of the module, also with the app code of v1.0.0 and broken off at ten places (`tests/test_update_from_1_0.py`); **not yet on a keyboard from v1.0.0 itself**.

## With the progress on the screen (fwup.h, since v1.1.0)
Status: **[HW]**, twice, on one module (2026-12-24, there and back): a version of 651,264 bytes in which 46 of 159 pieces differed, the first 4 KB among them. Sending took 63 seconds,
putting it into place and restarting 6. The checksum was right, the radio words were kept, two restarts after it were fine. The power cuts were only tried on the PC, with
the firmware's own code against a simulated flash.

Pieces that the running version has already are not sent: the app asks for their CRC-32 sums (0x63 n = 13) and the screen copies them itself (n = 14). Then the whole new
version is checked as before; if the sum is wrong, everything is sent. **[tested in simulation]**

A screen whose firmware knows it gets the new one while the old one runs. The app tries this first (`fwup.py`, also used by `tools/screenwrite.py`) and
takes the way above for every other screen, for the first installation, and as the repair.

1. The new version goes over the cable into a free part of the firmware area (0x200000 to 0x400000; firmware before 2026-12-24: 0x5A0000 to 0xA00000), like a theme: command 0x60 with target 2. The screen
   shows *Uploading firmware* with a percentage and a bar. Cancel, a pulled cable or a power cut change nothing: the old version stays. Not over Bluetooth.
2. The screen compares the checksum. On the order "install" (0x63 n = 8) it looks at the header, puts this module's own radio words into the new version
   (the PC never sees them) and shows *Installing firmware*.
3. A small piece of code in RAM copies it into place, 4 KB at a time from the end to the start, reads every piece back, moves the bar, and restarts.
4. The app waits for the screen and compares the checksum of what runs now (0x63 n = 9; the radio words count as empty).

If the power goes during step 3, the old first 4 KB still start and carry the copy on, with a dark screen. Only while those last 4 KB themselves are written
is there nothing to start; then the update has to be started again and goes the older way. The PC test cuts the power at each of the 902 steps of a
copy: 886 end with the new version by themselves, 16 need that repair.

## What it needs
- A keyboard firmware with the screen update in it. Every build has it by default now (`ZD_SCREEN_ROM` and `ZD_SCREEN_ROM_RESTORE` default to yes in `rules.mk`; pass `=no` to leave it out). Older custom builds made with only `ZD_RELEASE=yes` do not have it. The
  keyboard refuses to write the module unless the app arms it with the restore request, and it only talks to the module in the
  few minutes after that, so nothing writes to the screen in the background. If your keyboard firmware cannot do it, the app
  says so before you open the keyboard; update the keyboard first (Updates page).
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
`fwup.py` and `firmware/screen/app/fwup.h` (the update while the screen runs), `tests/test_fwup.py`, `firmware/screen/app/test/test_fwup.py`,
`tests/test_screenflash.py` (the model of the keyboard, the retry and failure paths, the file checks),
`.github/workflows/release.yml` (builds and attaches the screen firmware).

## Full backup and going back to the original firmware (not yet tried on hardware)

The first time the app replaces firmware that is not OpenZoom, it saves the module's whole 16 MB flash to `OpenZoom\backups` in your
user folder before it writes anything (about an hour; an interrupted backup continues the next time). The 8 KB at 0xFFB000, where
OpenZoom keeps the Bluetooth pairing key, cannot be read through the keyboard and is left out.

**Restore the original...** (page Recovery) writes back every block below 0xB40000 that differs from the backup.
The animation and theme areas above are left as they are.

## Storage map (16 MB) [built 2026-12-24]

| From | To | Size | What |
|---|---|---|---|
| 0x000000 | 0x200000 | 2 MB | the screen firmware (0.65 MB now) |
| 0x200000 | 0x400000 | 2 MB | a new firmware on its way |
| 0x400000 | 0x6B0000 | 2.69 MB | the animation (GIF) |
| 0x6B0000 | 0xFF0000 | 9.25 MB | one theme |
| 0xFF0000 | 0x1000000 | 64 KB | the maker's settings and the pairing key: never touched by uploads |

The addresses are in `firmware/screen/app/oza_upload.h`. The maker's own pictures lie between 0x80000 and 0xB40000 and are overwritten by all this; the full backup keeps them. Our firmware no longer shows them.
Images bigger than 0x30000 keep the radio-words block at 0x2FF00 and need the keyboard firmware of the same change.

