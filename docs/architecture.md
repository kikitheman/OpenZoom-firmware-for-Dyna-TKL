# Architecture (2026-12-07)

The AT32F405 runs QMK. Wireless and the screen are separate modules driven over UART; the main MCU never runs a
Bluetooth, 2.4 GHz or panel driver. Code: `firmware/qmk/keyboards/meletrix/zoom_dyna/`.

```
 keys, knob --> matrix scan + zd_debounce.c --> QMK core --> keymap (VIA copy in flash)
                                                  |  \-> raw HID / VIA, zd_tune.c, zd_screen_hid.c
                    host report  <----------------+----------------------+
                       |                                                 |
        wireless.c (connection management)                   zoom_dyna.c (lights, Caps LED, board hooks)
          |  USB / BT1-3 / 2.4 GHz, cable detect, idle stages          |
          v                                                            v
 wireless_radio.c --USART2 230400 AT--> radio module     zd_screen_clean.c --UART5 115200--> screen module
 (clean-room; reset PC14)               (BLE + 2.4 GHz)  (clean-room; status block, nav, on/off)
                                                         WS2812 PB8 (TMR10 + DMA), supply PA1
 zd_sleep.c: MCU deep sleep (wake: key, knob, USB power)      zd_trace.c: reset log, fault -> reset
 PC (USB Raw HID, tools/winhid.py) <-> trace/flog/rlog/pcs/pcx   PC app (BLE upload to screen, VIA)
```

| Module | Role | Level |
|---|---|---|
| `zd_debounce.c` | Per-key debounce (none / eager / deferred), mode and time set from the web configurator Tool page (`zd_tune.c`). Logic unit-tested on PC (`tests/debounce`) | Tested on hardware (basic) |
| `wireless.c` | Connection management: mode keys (Fn+Z/X/C/V/Space), cable plug/unplug switching, link lights, idle stages (lights 1 min, radio/MCU deep sleep 10 min on battery), idle yield, keys held back until the link is up | Tested on hardware (basic) |
| `wireless_radio.c/.h` | Clean-room driver for the radio module (AT commands, report frames, events). Written from `docs/protocol-specs.md` | Tested on hardware (basic) |
| `zd_screen_clean.c/.h` | Clean-room driver for the screen module (framed UART protocol, boot sequence, status block, late wake). Replaced the first-generation driver | Tested on hardware |
| `zd_screen_hid.c` | Forwards screen frames between Raw HID and the screen module | Implemented |
| `zd_sleep.c` | Processor deep sleep on battery; pins and wake events | Tested on hardware (1-minute timers; release timers not re-run) |
| `zd_trace.c` | Reset log in RAM (survives resets), screen/radio logs, PC samples; a fault resets the keyboard instead of hanging | Tested on hardware |
| Raw HID / VIA | VIA keymap and settings in flash (wear levelling); custom commands 0x20 to 0x24 for diagnostics | Tested on hardware (basic) |
| PC app (`pc-app/`) | BLE image/GIF upload to the screen, Keyboard tab over VIA. Not part of the firmware | See pc-app/README.md |

The screen and radio drivers are written from the protocol descriptions in [protocol-specs.md](protocol-specs.md).

Decisions: the main MCU talks to modules, not chips (hardware.md); a hang resets instead of freezing (trace);
UART break/error interrupts are disabled on both module UARTs (see [wireless.md](wireless.md), [lcd.md](lcd.md)).
