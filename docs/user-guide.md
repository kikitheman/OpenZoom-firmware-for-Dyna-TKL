# OpenZoom user guide (Meletrix Zoom TKL Dyna)

OpenZoom is an open-source firmware for the Meletrix Zoom TKL Dyna keyboard, built on QMK. It replaces the
original firmware with code anyone can read and change. It is **experimental and unofficial**. Only this one
keyboard is supported. Licence: GPL-3.0-or-later.

Every setting and key, page by page: **[feature guide](feature-guide.md)** ([to print](OpenZoom_Feature_Guide.pdf)).

**Flashing can leave the keyboard unusable until you recover it.** Read the flashing section before you start.

## What it does

| Feature | Status |
|---|---|
| Wired USB typing, N-key rollover, layers, knob | Works on the owner's keyboard (basic use) |
| Bluetooth, three host profiles (BT1 to BT3) | Works (basic use). Reconnect after long sleep not yet verified |
| 2.4 GHz with the original receiver | Works (basic use). Latency about the same as the original; long-run stability not yet measured |
| Screen: on / off, menu by knob, status, GIF upload | Works (basic use) |
| RGB lighting, Caps Lock LED | Works (basic use) |
| Battery: lights off after 1 minute, deep sleep after 15 minutes | Works with 1-minute test timers; the release timers still need a test |
| Deep sleep time set in the PC app, and the screen clock catching up after deep sleep | Works (owner 2026-12-08); long-sleep accuracy not measured |
| More timers (lights off, screen off, Bluetooth dim), settings backup and restore, Enter DFU button in the PC app | Built, not yet tested on hardware |
| Cable plug and unplug switches USB and wireless | Works |
| PC app: GIF upload, keyboard keymap, lighting, weather, system monitor | GIF, weather and key rebinding work; the rest is not yet recorded as tested |

Full list with test levels: [testing.md](testing.md). Limits: [section at the end](#known-limitations).

## Key combinations

The complete table, with hold times and test status, is in [keybindings.md](keybindings.md). The most used ones:

| Keys | What it does |
|---|---|
| Fn+Z / X / C | Switch to Bluetooth host 1 / 2 / 3. Hold 3 seconds to pair that host |
| Fn+V | Switch to 2.4 GHz receiver. Hold 3 seconds to pair (then unplug and replug the receiver) |
| Fn+Space | USB cable only |
| Fn+Del | Screen on / off |
| Fn+Esc, Fn+Backspace, Fn+Enter | Screen: back (Esc and Backspace do the same; hold for home) / select |
| Fn+PgUp, Fn+PgDn | Screen menu down / up; hold to scroll on, round and round |
| Fn + knob | The whole screen menu: turn = up / down, press = select, hold (0.3 s) = back, hold on (1.2 s) = home. Without Fn the knob is volume and play / pause |
| Fn+Up / Fn+Down | RGB brightness up / down |
| Fn+Insert | Show battery level on the number row while held, even with the lights off |
| Fn+Shift + the light keys | Control the bottom light only (brightness, speed, on/off, mode, hue, saturation). Built, not tested |
| Fn+N | NKRO on/off, default on; the N key flashes green or red |
| Fn+Win | Windows key lock on/off |
| Fn+Q / Fn+W held 5 s | Windows / Mac layout (Alt and GUI swapped for Mac). Built, not tested |
| Fn+Left Shift+R held 5 s | Factory reset (built, not tested; see keybindings.md for what it clears) |
| Fn+Caps | Sleep now (on battery): lights and screen off at once; radio and processor go to deep sleep 15 minutes later |
| Fn+RShift+R | Restart the keyboard (does not enter flash mode) |
| Fn+RShift+Esc | Restart the keyboard |

## Entering flash mode (DFU)

The keyboard then shows as USB `2E3C:DF11`.

- LShift+RShift+B (only while both Shift keys are held). This is the documented key combination.
- The DFU button under the PCB: hold it while you plug in USB.
- Hold Esc while plugging in the cable (QMK bootmagic, still enabled; not hardware-tested). With a battery, unplugging may not restart the board.

Fn+RShift+R does **not** enter flash mode any more.

## Flashing

Follow [flashing.md](flashing.md). In short:

1. **Back up your keyboard's own flash first** (see flashing.md). Build the firmware, or download a release image when one exists. Use the file for this keyboard only.
2. Enter DFU (above) and check the device shows as `2E3C:DF11`.
3. Flash at address `0x08000000` with `dfu-util`, then read it back and compare the size and content.
4. **Keep a backup** of your own original flash image, and a copy of the last image that worked for you. If a new image
   misbehaves, flash the last good image again from DFU.
5. Never flash an image built for another board or MCU. Never change the protected option bytes (see flashing.md).

If the keyboard seems dead: unplug and replug the cable twice, then try Fn+RShift+Esc on battery, then DFU. Flashing is at your own risk; OpenZoom is not affiliated with Meletrix.

## Using the PC app

The PC app (`pc-app/`) runs on Windows (Linux: untested) and does not replace the firmware. Building the exe: [pc-app/README.md](../pc-app/README.md).

- **The window:** your keyboard, drawn as it is, stays in the middle; what you choose lies below it. At the top: **Keys, Lights, Screen, Games**, how the app reaches the keyboard, and the battery. Everything rare is under **Preferences**: Connection, Battery, Switch health, Updates, Backup and history, Recovery, and the app's own Appearance, Startup, Logs and about. A page says so when something needs the USB cable. Closing the window hides the app in the tray (Windows); right-click the tray icon for Quit.
- **Saving:** a change works at once. What the keyboard would forget shows in a bar at the bottom with one **Save to keyboard** and one **Undo**. *Save changes by itself* (Preferences > Startup, off by default) saves about a second after you stop. A half-finished row is not saved; the app says what is missing.
- **Picture or GIF:** pick an image or GIF, choose Fill, Fit or Stretch, check the preview, then Upload to keyboard. It goes over the USB cable to the OpenZoom screen firmware, and over Bluetooth to the original one (close the phone app first).
- **Keymap:** click a key on the drawing (or walk with the arrow keys), then what it does. The panel beside it shows the present job, what it was before, and *While held* for a second job. **Changes since you opened the app** lists them all with *Put back*. *Custom code* takes a hex code.
- **Speed, Brightness and sleep, Battery:** USB polling rate and debounce; brightness of the screen and the lights, and when they go off; deep sleep, battery history.
- **Connection:** what you type over and what the app uses are two different links. Which keys switch the first one, and pairing the app with the screen's Bluetooth.
- **Updates:** finds the newest GitHub release (with *Get beta releases* on also those for testing, which can have faults), downloads it, checks the SHA-256, saves your keyboard settings to a file, and flashes when you hold the button. Needs internet and the USB cable. Windows only. The keyboard and the screen have been updated from 1.0 to 1.1 this way. *App* puts the newest app as a checked zip into your Downloads folder; unzip and start it yourself.
- **Backup and history:** everything you set on the keyboard in one file, restore it, and earlier keymaps. **Recovery:** what to do when the keyboard does not answer, flash mode, the original screen firmware.
- **Key lights:** *Whole keyboard* (effect, brightness, speed, hue, saturation), *Single keys* (click keys or drag a box over them), *Per layer*.
- **Screen, Theme and Pages:** how the status page looks (the first theme in the list, *Milled (built in)*, is the clock of the screen firmware, in silver or gunmetal), and which other pages the screen has: system monitor, weather, notifications, now playing, timer, typing pet, audio spectrum and more, each with its settings in the same row. CPU temperature and fans need the one-time sensor set-up (administrator prompt). From a standard Windows account, type an administrator's name and password in that prompt: the sensor helper then runs as the system and you can use it.
- **Macros** (Keys): 16 slots of short key sequences stored in the keyboard. One step per line (`type Hello`, `tap ENT`, `down LSFT`, `up LSFT`, `wait 100`). **Save to keyboard** writes them; then put Macro 0 to 15 (Keymap page, category Macros) on a key. Syntax and examples: [macros.md](macros.md). Tested on hardware (basic use).
- **Advanced keys** (Keys): three tables stored in the keyboard, 8 rows each. *Tap dance*: one key sends different things for tap, hold, double tap, tap then hold; put Tap dance 0 to 7 (Keymap page, category Extras) on a key. *Combos*: two keys pressed together (within 30 ms) send a result. *Key overrides*: while a modifier is held a key sends something else (Shift + Backspace = Delete). Keys are written as QMK names without KC_ (A, ENT, F5), with modifiers (Ctrl+Shift+A), Macro 3, or hex. Tested on hardware.
- **Key pairs, also called SOCD** (Games > Key pairs): for games, when both keys of a pair such as A and D are held, the keyboard decides what the PC sees. Modes: last key wins, first key wins, neutral (both held = nothing). Up to 4 pairs; switching them on for the first time fills in A/D and W/S. A key (Keymap page, category OpenZoom, SOCD on/off) switches it on and off. Built, not yet tested on hardware.
- **New key codes** on the Keymap page (category Extras): Caps Word (capitals until a non-letter), and Repeat key and Alt repeat key (repeat the last key). Built, not yet tested on hardware.
- **Appearance, Startup, Logs and about:** light or dark, colour, font and size; what the app does by itself (connect, tray, Start with Windows); logs and version.
- **Linux:** a hidraw backend exists but has not been tested on a real Linux machine ([linux.md](linux.md)).

## Troubleshooting

**2.4 GHz will not pair.** After Fn+V is held for 3 seconds, the receiver sometimes needs to be unplugged and
plugged in again. The original firmware does the same.

**The screen shows nothing.** Check the screen is on (Fn+Del), then press a key. After a long time with the
screen off, the keyboard has reset in earlier tests; see [lcd.md](lcd.md).

**Keys type twice (or are missed).** Change the debounce mode or time on the PC app's Speed page ( a VIA-style web
configurator offers the same setting). The default is eager, 5 ms.

**Reading the counters.** Connect the keyboard, then run:

    python tools/winhid.py trace

It prints the reset log, boot count, scan rate and dropped-key counter. Use `python tools/winhid.py rlog` for the
last radio commands. Include these when you report a problem.

**The keyboard reset during use.** Note what you were doing (battery or cable, screen on or off, wireless or
USB) and send the `trace` output.

## Known limitations

- **Untested:** USB suspend and resume, host wake, reconnect after long sleep, Bluetooth battery reporting to the host, long-term stability (days), charging status and low-battery warning, battery life (not measured), and simultaneous use of all parts.
- **Not done:** 80% charge limit (no control path found yet), charging indicator, custom screen drawing (the screen module draws its own screens).
- **Screen:** one user GIF slot. The screen module keeps its own firmware. The screen is not drawn pixel by pixel.
- **Keys:** Fn+RShift+Del (the original keyboard's per-key screen display) is permanently unmapped. The Win/Mac layout hold, bottom light keys, factory reset  are built but not tested on hardware (Fn+N and Fn+Win are tested).
- **Layout options:** other than Split Space they are kept in the app only.
- **USB ID:** the keyboard still uses the original USB ID (5542:C987). It will get its own before any public release.
- **Clock after total power loss:** if the screen is unplugged and the battery disconnected, the clock restarts from the time saved up to 3 minutes before, so it is behind until the PC app syncs. No hardware keeps time without power.
- **Settings reset:** settings saved by the web configurator or PC app may reset after a flash.
- **Key held while plugging in the cable (2.4 GHz):** if a key is held on 2.4 GHz at the moment the USB cable goes in, the 2.4 GHz receiver (dongle) can keep that key down and repeat it until the cable is unplugged. The stock firmware does the same. Seven firmware workarounds were tried (release frames before and after the plug, plain frames, link drop, wait for key-up, report-format guard) and none cleared it, so it looks like module behaviour with USB power present. Workaround: let go of keys before plugging in the cable, or unplug and re-plug it.

## Licence and credits

OpenZoom code is GPL-3.0-or-later. Screen protocol knowledge is credited in the README (zoom-sync, MIT). OpenZoom is not affiliated with or endorsed by Meletrix. Third-party
components are listed in THIRD_PARTY.md.
