# Program profiles

Change keys depending on the program in front, for example Caps Lock sending Ctrl+Z while a code editor is active.

**Status: built, not yet tested on hardware.**

## How it works

- The PC app watches which program owns the active window (Windows only) and, when it changes, sends that program's key replacements to the keyboard over the USB cable.
- The keyboard keeps them in RAM only (`zd_appmap.c`). Nothing is written to its memory, so switching windows causes no flash wear. They end when the app closes (the app clears them on exit), when the keyboard is unplugged or reset, or when the program in front has no profile.
- A replacement applies to a base-layer key everywhere that key is on the base layer (Space has three positions, so all three change). It works only on the base layer: while Fn (or a higher layer) is active the keys behave normally.

## Using it

1. Open **Settings > Program profiles** and tick *Change keys for the program in front*.
2. Add a program: type its file name (`code.exe`) or press **Detect (3 s)** and switch to that program.
3. Select it and add rules: the key as on the base layer (`CAPS`, `A`, `F5`) and what it should send (`Ctrl+Z`, `F13`, `Ctrl+Shift+T`, `MUTE`).
4. The line under the checkbox shows which program is in front and whether a profile applies.

## Limits

- 24 replaced key positions at once.
- The result can be a key or a modifier combination, not a macro, tap dance or other special key.
- Needs the USB cable and the app running (it can sit in the tray). Over Bluetooth or 2.4 GHz the keyboard cannot be configured, so profiles do not apply.
- Detection reads the program's file name, not the window title. Some protected windows (admin prompts, the lock screen) cannot be read; the keyboard then keeps the last profile.
- To change a key everywhere, use the normal Keymap tab instead.

## Firmware interface

VIA custom value id 7 on channel 0: sub 0 get = count, set = clear all; sub 1..24 = `[row, col, keycode low, keycode high]` (row 0xFF = unused).
