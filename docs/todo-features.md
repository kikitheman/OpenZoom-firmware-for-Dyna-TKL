# Open work: what is known, what is not

Tags: **VERIFIED** (measured or owner-tested), **INFERRED**, **UNKNOWN**. Per-feature test levels: [testing.md](testing.md).

## Release checklist
- [ ] Get an own USB vendor/product ID ([usb-id.md](usb-id.md)) and update the PC app, `tools/winhid.py` and the radio `AT+VIDPID=`.
- [ ] Re-test the 10-minute release timers (lights 1 min, screen and deep sleep 10 min); only 1-minute test timers were run.
- [ ] Fix the Space+Z / Space+X sleep-time detection: `zd_keys.c` reads matrix cells (5,3), (5,4), (5,5) but the Space switches
      are (5,3), (5,6), (5,7).
- [ ] Hardware-test the built-only keys: bottom light, Win/Mac layout, factory reset, sleep-time keys, restart keys
      ([keybindings.md](keybindings.md)).
- [ ] Decide what to do with the debug options (`ZD_WDT`, the PC sampler, the radio AT log): keep behind `ZD_DIAG` or remove.
- [ ] Re-run the restore-from-backup test with the release image ([flashing.md](flashing.md)).
- [ ] Check licence headers and credits (THIRD_PARTY.md lists the files without a notice).

## Deep sleep
- VERIFIED: processor deep sleep on battery works with 1-minute timers; wake by key, knob and cable; wake feels similar to the
  original firmware (owner).
- UNKNOWN: current in deep sleep and in each awake phase (not measured); reconnect after a long sleep on all three wireless
  modes (B3, G3 in testing.md).
- Risks: a bad sleep state may not be noticed for hours; measure with a meter, not by feel. Recover with unplug, reset or the DFU
  button.

## Screen
- Done: on/off, menu navigation (knob and keys), status block, time and weather, image and GIF upload over BLE.
- **Screen dimming:** no brightness command is known. Plan if one is found: dim after idle on battery plus a key or Tool-page
  option; otherwise screen off after idle (already done). Do not probe unknown commands.
- **Fn+RShift+Del per-key display:** not implemented, by decision.
- **Upload through the keyboard (USB):** parked ([investigation-usb-upload.md](investigation-usb-upload.md)).
- Open: what each status field draws; which direction is "next page"; long-term stability.

## Charging
- **80 % charge limit:** not possible with what is known ([investigation-charge-limit.md](investigation-charge-limit.md)). Needs the
  charger IC identified and an MCU-controlled enable pin. If one exists: a setting (default off, stop at 80 %, resume at 75 %).
  Fallback: a screen or number-row notice at 80 %.
- **Charging indicator and low-battery warning:** not done; PA0 polarity is not measured.

## Lighting
- Settings persistence across power cycles (R5) and power consumption (R6): untested.

## Wireless
- Test: reconnect after sleep and out of range, Bluetooth battery reporting to the host, more than 6 keys over the air, long
  stability, host switching under load (I4).
- Identify the radio chip; capture the module UART with a logic analyser to confirm [protocol-specs.md](protocol-specs.md).

## PC app
- Linux backend never run on real Linux ([linux.md](linux.md)).
- Keymap writes for layout options other than Split Space are kept in the app only.
- System monitor values: the screen's scale for fan and network values is unverified.
