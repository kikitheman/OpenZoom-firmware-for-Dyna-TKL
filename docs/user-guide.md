# OpenZoom user guide (Meletrix Zoom TKL Dyna)

OpenZoom is an open-source firmware for the Meletrix Zoom TKL Dyna keyboard, built on QMK. It replaces the
original firmware with code anyone can read and change. It is **experimental and unofficial**. Only this one
keyboard is supported. Licence: GPL-3.0-or-later.

**Flashing can leave the keyboard unusable until you recover it.** Read the flashing section before you start.

## What it does

| Feature | Status |
|---|---|
| Wired USB typing, N-key rollover, layers, knob | Works on the owner's keyboard (basic use) |
| Bluetooth, three host profiles (BT1 to BT3) | Works (basic use). Reconnect after long sleep not yet verified |
| 2.4 GHz with the original receiver | Works (basic use). Latency about the same as the original; long-run stability not yet measured |
| Screen: on / off, menu by knob, status, GIF upload | Works (basic use) |
| RGB lighting, Caps Lock LED | Works (basic use) |
| Battery: lights off after 1 minute, deep sleep after 10 minutes | Works with 1-minute test timers; the 10-minute release timers still need a test |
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
| Fn+Esc, Fn+Backspace, Fn+Enter | Screen menu back (Esc and Backspace do the same) / select |
| Fn+PgUp, Fn+PgDn | Screen menu down / up |
| Knob (turn, Ctrl held) | Screen menu up / down. Without Ctrl, the knob changes volume (Fn+knob no longer opens the menu) |
| Fn+Up / Fn+Down | RGB brightness up / down |
| Fn+Insert | Show battery level on the number row while held, even with the lights off |
| Fn+Shift + the light keys | Control the bottom light only (brightness, speed, on/off, mode, hue, saturation). Built, not tested |
| Fn+N | NKRO on/off, default on; the N key flashes green or red |
| Fn+Win | Windows key lock on/off |
| Fn+Q / Fn+W held 5 s | Windows / Mac layout (Alt and GUI swapped for Mac). Built, not tested |
| Fn+Left Shift+R held 5 s | Factory reset (built, not tested; see keybindings.md for what it clears) |
| Fn+Caps | Sleep now (on battery): lights and screen off at once, processor sleeps after a few seconds |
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

- **Layout:** the sidebar has GIF Upload, Keyboard, Screen (weather, time, system monitor) and Settings. Closing the window hides the app in the tray (Windows); right-click the tray icon for Quit.
- **Upload:** pick an image or GIF, choose Fill, Fit or Stretch, check the preview, then Upload to keyboard. Uploads go over Bluetooth to the screen. Close the phone app first.
- **Keyboard:** edit keys (click a key, then a code, or type your own hex code under the list), lighting and per-key colours. Needs the USB cable. The keyboard's own settings are on the Settings page (next bullet).
- **Settings page, Keyboard section** (formerly the Keyboard > Tool tab; needs the USB cable and a connected keyboard): USB rate, debounce, deep sleep, lights-off, screen-off and Bluetooth dim times; **Save settings to file / Restore settings from file** (keymap, knob, layout options, lighting, Tool settings); **Enter flash mode (DFU)** (asks first; the keyboard then shows as `2E3C:DF11`).
- **Update firmware** (Settings page, Keyboard section; also **How to flash**): finds the newest GitHub release (pre-releases included), downloads its flasher zip, checks the SHA-256, asks again, then enters flash mode and flashes with the bundled dfu-util. Needs internet and the USB cable. Windows only. Built, not yet tested on hardware.
- **Lighting:** effect, brightness, speed, saturation and a colour wheel. Save keeps the setting.
- **Weather:** look up a city and send the weather (and the PC time) to the screen over USB. Optional System monitor (Settings): CPU/GPU temperature, fan and network speed on the screen's system info page; CPU temperature and fans need the one-time sensor helper install (administrator prompt).
- **Macros** (Keyboard page, Macros tab): 16 slots of short key sequences stored in the keyboard. One step per line (`type Hello`, `tap ENT`, `down LSFT`, `up LSFT`, `wait 100`). Save macros to keyboard writes them; then put Macro 0 to 15 (Keymap list, category Macros) on a key. Syntax and examples: [macros.md](macros.md). Tested on hardware (basic use).
- **Advanced keys** (Keyboard page, Advanced keys tab): three tables stored in the keyboard, 8 rows each. *Tap dance*: one key sends different things for tap, hold, double tap, tap then hold; put Tap dance 0 to 7 (Keymap list, Extras) on a key. *Combos*: two keys pressed together (within 30 ms) send a result. *Key overrides*: while a modifier is held a key sends something else (Shift + Backspace = Delete). Keys are written as QMK names without KC_ (A, ENT, F5), with modifiers (Ctrl+Shift+A), Macro 3, or hex. Save to keyboard writes all three tables. Tested on hardware.
- **Save changes automatically** (Settings page, Defaults): when ticked, edits in Advanced keys, Macros and the SOCD panel are written to the keyboard about a second after you stop typing. A half-finished row is not saved; the page says what is missing. Off by default; the Save buttons always work.
- **SOCD cleaning** (Settings page, below the Keyboard section): for games, when both keys of a pair such as A and D are held, the keyboard decides what the PC sees. Modes: last key wins, first key wins, neutral (both held = nothing). Up to 4 pairs; the button Use A/D and W/S fills the usual pair. Apply and save writes it to the keyboard. A key in the Keymap list (OpenZoom > SOCD on/off) switches it on and off. Built, not yet tested on hardware.
- **New key codes** in the Keymap list (category Extras): Caps Word (capitals until a non-letter), and Repeat key and Alt repeat key (repeat the last key). Built, not yet tested on hardware.
- **Settings:** window and theme, auto-connect (connects when the cable is plugged in), default GIF speed, weather and screen-clock timers, system monitor, tray and Start with Windows.
- **Linux:** a hidraw backend exists but has not been tested on a real Linux machine ([linux.md](linux.md)).

## Troubleshooting

**2.4 GHz will not pair.** After Fn+V is held for 3 seconds, the receiver sometimes needs to be unplugged and
plugged in again. The original firmware does the same.

**The screen shows nothing.** Check the screen is on (Fn+Del), then press a key. After a long time with the
screen off, the keyboard has reset in earlier tests; see [lcd.md](lcd.md).

**Keys type twice (or are missed).** Change the debounce mode or time on the PC app's Keyboard tab (Tool page; a VIA-style web
configurator offers the same setting). The default is eager, 5 ms.

**Reading the counters.** Connect the keyboard, then run:

    python tools/winhid.py trace

It prints the reset log, boot count, scan rate and dropped-key counter. Use `python tools/winhid.py rlog` for the
last radio commands. Include these when you report a problem.

**The keyboard reset during use.** Note what you were doing (battery or cable, screen on or off, wireless or
USB) and send the `trace` output.

## Known limitations

- **Untested:** USB suspend and resume, host wake, reconnect after long sleep, Bluetooth battery reporting to the host, long-term stability (days), charging status and low-battery warning, battery life (not measured), and simultaneous use of all parts.
- **Not done:** 80% charge limit (no control path found yet), screen brightness or dimming (no command known), charging indicator, custom screen drawing (the screen module draws its own screens).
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
