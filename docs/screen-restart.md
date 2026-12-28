# The screen restarts itself after a crash

Status: **runs on a module since 2026-12-27; no crash has happened there; on a second user's module it restarted after real crashes (2026-12-28).** Code: `firmware/screen/app/crash.h`, `fault_stop` in `screen.c` (builds with `BLE=1`).

Until 2026-12-26 every crash ended in an endless loop. The keyboard can neither reset the module nor cut its power
(`investigation-screen-firmware.md`), so the screen stayed frozen until somebody took its cable out.

What happens now:

1. Any processor fault leaves a note in the last 20 bytes of the RAM (0x1100DFEC): how many crashes in a row, where, why (CFSR), at which address (BFAR), a sum.
2. Clock and flash go back to what the boot ROM knows, and the module asks for the same restart as at the end of an update.
3. The next start reads the note, before its self-test writes over that RAM.
4. After three crashes in a row, each within ten minutes of its start, the stored theme is left out and the built-in clock is shown, until another theme
   is sent (or removed) or the power goes. The theme itself stays in the flash.
5. From the sixth on there is half a minute between two starts.
6. A start after a crash leaves the flash reads in the ROM's slow set-up (`screen-ram-clock.md`): the fast ones may be what crashed. Checked on the PC only.

If the flash is being written at that moment (or the interrupts are off), no code can be read from it: the module waits 2 seconds, leaves no note and restarts.

Ask for the last crash with command 0x78, `00 F2 E4` (how many in a row), `E5` (where), `E6` (why), `E7` (address). Zero: the last start was a normal one.

**Not covered:** an endless loop that is no fault. That needs the hardware watchdog, which is off because erasing the flash can take longer than it waits
(`screen-bluetooth.md`).

**The note outlives the restart** on a second user's module (2026-12-28, issue 1): it was read back after crashes, and counted up to three in a row.

Checks: `app/test/test_crash.py` (the counting), `app/test/test_start.py` (the flash reads after it) and `python firmware/screen/live3d/host/simulate_crash.py IMAGE.elf` (the finished firmware, crashed in eight ways).
