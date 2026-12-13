# Investigation: can the PC reach the keyboard MCU through the screen module's Bluetooth?

Goal: native program profiles over Bluetooth and 2.4 GHz. The keyboard MCU must learn which program is in front. Over the air the radio module carries only HID keys to the PC, and the MCU talks to nothing else on the PC. The screen module has its own BLE link to the PC (the app already uploads images and syncs the time through it) and a UART link to the MCU (protocol-specs.md Part B). Date: 2026-12-14. Desk research only; nothing was run on hardware.

## What is known (tags: V verified, S stock firmware analysis, U unknown)

| Fact | Tag |
|---|---|
| The screen module sends the MCU a frame about every 2 s once running; the payload meaning is not known | V (frames seen), U (meaning) |
| The MCU forwards or stores frames from the screen: poll replies (0x31) are kept for the keyboard, the last frame is kept in diagnostics (`winhid.py screen last`), 0xFC replies go to the PC | V |
| Stock firmware reacts to only three frames from the screen: 0x31 poll reply, 0xFC upload reply, and **0x33 (value 1 or 2), which changes a setting stored in the MCU** | S |
| OpenZoom does not handle 0x33 | V |
| Whether anything sent over the screen's BLE link changes what the screen sends to the MCU | **U, the open question** |
| The screen module is a Freqchip FR8008HP (Cortex-M3, BLE); its firmware is closed, OTA exists but has no verified recovery path | INFERRED, see the private research notes |

## Assessment

- A relay would have to be a behaviour the stock screen firmware already has, for example a screen setting that changes over BLE and is then reported to the MCU. Only a few values could be carried (a page number, a theme number, 0x33 values 1 or 2), and changing them may visibly change the screen.
- Replacing the screen module's firmware with one that relays BLE data to the MCU would be a complete firmware project on an unrecovered chip. Not recommended.
- Because only a very small number of values could ever pass, this channel could at best select one of a few stored profiles, never carry the key rules themselves. Profiles would have to live in the keyboard's memory (written over USB).

## Experiment (needs the keyboard on USB and its screen Bluetooth free)

`python -I tools/screen_relay_probe.py` records a baseline of the frames the MCU receives, then sends status read, time sync and page select over BLE and reports whether the MCU received anything different. Status: written, **not yet run**.

Decision after the run: if no command changes what the MCU receives, the screen module cannot carry data to the MCU and the PC-side remapper stays the only option over the air. If something does, look at which frame field changed and whether it can be set freely.

## Update 2026-12-14

The Ghidra analysis of the screen module's own firmware (dump of 2026-12-07) shows that it sends the keyboard only acknowledgements and poll answers, and has no code that forwards data from its Bluetooth link to the keyboard. So the probe above is expected to find nothing; it is kept as a cheap hardware check. A relay needs a different firmware on the module: see [investigation-screen-firmware.md](investigation-screen-firmware.md).
