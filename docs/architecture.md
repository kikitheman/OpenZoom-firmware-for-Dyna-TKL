# Architecture (2026-12-07)

The AT32F405 runs QMK. Wireless and the screen are separate modules driven over UART; the main MCU never runs a Bluetooth,
2.4 GHz or panel driver. Code: `firmware/qmk/keyboards/meletrix/zoom_dyna/`.

```
 keys, knob --> matrix scan (zd_matrix.c) + zd_debounce.c --> QMK core --> keymap (VIA copy in flash)
                                                  |  \-> raw HID / VIA, zd_tune.c, zd_screen_hid.c, zd_perkey.c
                    host report  <----------------+----------------------+
                       |                                                 |
        wireless.c (connection management)                   zoom_dyna.c (lights, Caps LED, battery keys, sleep)
          |  USB / BT1-3 / 2.4 GHz, cable detect, idle stages          |  zd_keys.c (bottom light, layout, reset)
          v                                                            v
 wireless_radio.c --USART2 230400 AT--> radio module     zd_screen_clean.c --UART5 115200--> screen module
 (reset PC14)                           (BLE + 2.4 GHz)  zd_screen_keep.c (saved time and weather)
                                                         WS2812 PB8 (TMR10 + DMA), supply PA1
 zd_sleep.c: MCU deep sleep (wake: key, knob, USB power)      zd_trace.c: reset log, fault -> reset
 PC (USB Raw HID, tools/winhid.py) <-> trace/flog/rlog          PC app (BLE upload to screen, VIA, per-key colours)
```

| Module | Role | Level |
|---|---|---|
| `zd_matrix.c` | Fast matrix reader: keeps QMK's 30 us wait only after a column with a pressed key and re-reads changed columns (about 8,000 scans/s instead of about 1,700) | Tested on hardware (basic) |
| `zd_debounce.c` | Per-key debounce (none / eager / deferred), mode and time set from the Tool page of a VIA-style configurator (`zd_tune.c`); default eager 5 ms. Logic unit-tested on PC (`tests/debounce`) | Tested on hardware (basic) |
| `zd_tune.c` | Tool page settings (USB polling rate 1 to 8 kHz, debounce) stored in the VIA custom area; keymap version check | Tested on hardware (basic: values read back, effect on rate not verified) |
| `wireless.c` | Connection management: mode keys, cable plug and unplug switching, hot standby, idle stages, idle yield, keys held back until the link is up | Tested on hardware (basic) |
| `wireless_radio.c/.h` | Driver for the radio module (AT commands, report frames, events), written from [protocol-specs.md](protocol-specs.md) | Tested on hardware (basic) |
| `zd_screen_clean.c/.h` | Driver for the screen module (framed UART protocol, boot sequence, status block, late wake) | Tested on hardware |
| `zd_screen_hid.c` | Forwards screen frames between Raw HID and the screen module | Tested on hardware for weather, time (PC app); zoom-sync itself not tested |
| `zd_screen_keep.c` | Keeps the last weather and the time in the keyboard and re-sends them after a restart | Weather tested on hardware; time and re-send built |
| `zd_keys.c` | Bottom light controls, Win/Mac layout, factory reset, NKRO feedback | Built, not tested on hardware |
| `zd_perkey.c`, `rgb_matrix_kb.inc` | Per-LED colours painted by a custom RGB Matrix effect, edited from the PC app (Raw HID report 0x2A), saved in EEPROM | Tested on hardware |
| `zd_audio.c`, `rgb_matrix_kb.inc` | Audio level from the PC app (Raw HID report 0x2B) for the Audio pulse and Audio bars effects; Snow is stateless. See [lighting.md](lighting.md) | Built, not hardware-tested |
| `zd_rgb_flush.c` | Skips the WS2812 frame conversion when no LED colour changed (shorter main-loop pass) | Tested on hardware (as part of RGB) |
| `zd_sleep.c` | Processor deep sleep on battery; pins and wake events | Tested on hardware (1-minute timers; release timers not re-run) |
| `zd_trace.c` | Reset log in RAM (survives resets), screen and radio logs; a fault resets the keyboard instead of hanging | Tested on hardware |
| Raw HID / VIA | VIA keymap and settings in flash (wear levelling); custom commands for diagnostics | Tested on hardware (basic) |
| PC app (`pc-app/`) | BLE image/GIF upload, keyboard tab over VIA, weather, time, system info, tray. Not part of the firmware | See [pc-app/README.md](../pc-app/README.md) |

Decisions:
- The main MCU talks to modules, not chips ([hardware.md](hardware.md)).
- A hang resets the keyboard instead of freezing it (reset log, `winhid.py trace`).
- UART break and error interrupts are disabled on both module UARTs ([investigation-sleep-reset.md](investigation-sleep-reset.md)).
- QMK's own USB startup check is off (`NO_USB_STARTUP_CHECK`) so the keyboard works on battery; `wireless.c` takes over USB
  remote wakeup.
- Settings live in wear-levelled flash EEPROM (4096 bytes): weather 16 bytes at the top, per-LED colours 304 bytes below, then
  16 bytes for the bottom light and sleep time, and the VIA macro buffer below that ([hardware.md](hardware.md) for flash layout).
