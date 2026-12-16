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

## Over Bluetooth and 2.4 GHz

Over the air the keyboard has no data channel to the app (its wireless HID carries keys only; configuration works over USB only), so the profile cannot be handed to the keyboard. Instead, when the keyboard is not connected to the app by USB and the option *Also work over Bluetooth and 2.4 GHz* is ticked, the app does the replacing on the PC itself (`hostremap.py`):

- A low-level Windows keyboard hook runs only while the program in front has a profile with rules. It swallows the replaced key and types the replacement (the typed keys are marked, so the app never handles its own output).
- It sees every keyboard on the PC, not only the Zoom, so the replacement also applies to a laptop keyboard.
- Programs that read the keyboard in a special way (some games, anti-cheat) may ignore the typed keys or the swallowed ones.
- It works with the key names of the rules, so no keyboard connection is needed. Keys it cannot type (macros, tap dances) are reported in the status line.
- On the USB cable the keyboard does the replacing itself and the PC hook is off.
- Status: **tested on this PC with injected keys only (F13 became Shift+A); not tested with the keyboard over Bluetooth or 2.4 GHz.**

## Lighting per program

A program can also set the keyboard lighting while it is in front (Settings > Program profiles, tick *Also change the lighting while this program is in front*: effect, hue, saturation, brightness).

- The app saves the keyboard's own lighting first and puts it back when the program leaves, the profile is switched off or the app quits.
- Nothing is written to the keyboard's memory (no save command is sent); a reset or unplugging also brings the own lighting back.
- USB only: over Bluetooth and 2.4 GHz the app has no data channel to the keyboard.
- Status: **built, tested with a fake keyboard only, not on hardware.**

## Limits

- 24 replaced key positions at once.
- The result can be a key or a modifier combination, not a macro, tap dance or other special key.
- Needs the app running (it can sit in the tray). The keyboard itself does the work on the USB cable; over Bluetooth or 2.4 GHz the app does it on the PC (see above).
- Detection reads the program's file name, not the window title. Some protected windows (admin prompts, the lock screen) cannot be read; the keyboard then keeps the last profile.
- To change a key everywhere, use the normal Keymap tab instead.

## Firmware interface

VIA custom value id 7 on channel 0: sub 0 get = count, set = clear all; sub 1..24 = `[row, col, keycode low, keycode high]` (row 0xFF = unused).
