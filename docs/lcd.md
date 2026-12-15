# Screen (LCD) subsystem

Status 2026-12-07. The screen is driven by `zd_screen_clean.c`, an independently written driver for the UART link to the
screen module. Owner-tested on hardware (basic use): boot, on/off, knob menu, status block, battery sleep with key wake,
image and GIF upload over Bluetooth LE from the PC. Not verified: long-term stability, what each status field draws.
Custom drawing is not possible (see below). Wire protocol: [protocol-specs.md](protocol-specs.md) Part B.

## What the screen is

The 320 x 172 panel sits behind a **screen module with its own MCU and firmware**. The keyboard MCU does not drive the panel;
it sends short commands (on, off, wake, status, menu navigation) over a serial link. The module draws its own clock, weather,
system-info pages, menus and themes, stores uploaded images and GIFs, and has its own Bluetooth LE radio. Consequences:

1. We can switch the screen, move through its menu, feed it battery, connection and layer information, and send time, weather
   and system-info frames.
2. We cannot draw our own text or bitmaps pixel by pixel through the keyboard. Our own graphics would need open firmware for
   the module's own MCU (chip not identified, no recovery path known) or a way to reach the panel directly (the panel
   signals do not appear to reach the main MCU).
3. The module's firmware is a proprietary dependency.

## Reference project: zoom-sync

`github.com/ozboar/zoom-sync` (branch `feat/zoom-tkl-dyna`, MIT, Copyright (c) Ossian Mapes, 2024) is a **host-side Rust
application**, not keyboard firmware. It talks to the keyboard over USB Raw HID (VID 0x5542, PID 0xC987, usage page 0xFF60,
usage 0x61). It has no display driver or pin map, so it cannot be ported into QMK as an LCD driver. What it gave us, with credit:

| Piece | Value to this project |
|---|---|
| Raw HID packet framing | 32-byte frames, CRC-16/CCITT-FALSE, inner `A5` frame (protocol-specs B.6) |
| Command list | 0x34 restart, 0x38 date and time, 0x39 navigation, 0xFB info, 0xFC media upload, 0xFD theme, 0xFE weather, 0xFF system info |
| Geometry | 320 x 172, little-endian RGB565 |

Parts of its own docs and code are guesses (weather icon indices, some payload bytes, a static media header).

## Link to the keyboard MCU

UART5, PB6 TX / PB4 RX, 115200 8N1. The module answers only while the control pins PA4, PA11 and PC15 are high (their role
is unknown). Boot and wake timing are in protocol-specs B.4. After the cable is pulled the screen goes dark by itself; the
driver repeats the wake several times in the first 4 s, otherwise the module stays dark.

What the driver does (`zd_screen_clean.c`, `zd_screen_keep.c`, `zd_screen_hid.c`):
- boot sequence, poll, on, off, wake, user off (Fn+Del) that survives sleep;
- status block every 2 s or when it changes (charge state, battery percent, Win/Mac, connection, layer);
- menu navigation from the knob and the Fn keys ([keybindings.md](keybindings.md));
- Raw HID passthrough: PC apps can send screen frames through the keyboard (weather, time, system info);
- the last weather and the time are kept in the keyboard and sent again after a restart;
- the screen blanks on battery when idle and returns on a key press.

## Screen features driven from the PC app

- **Time and date:** sent from the PC; the keyboard keeps its own copy and re-sends it about every minute while the screen is
  on [built].
- **Weather:** the app looks up a city (Open-Meteo, no key) and sends the weather frame. Screen icons verified on the keyboard
  by the owner: 3 cloud, 4 cloud with rain, 5 cloud with snow, 6 crescent moon, 7 moon with cloud. Icons 1 (sunny) and 2
  (partly cloudy) are not individually verified. 8 draws an error symbol. Tested on hardware.
- **System info page** (CPU and GPU temperature, fan, network): frames are built by the app; see [pc-app/README.md](../pc-app/README.md).
- **Image and GIF upload:** over the module's own Bluetooth LE radio, not through the keyboard (below).

## Image and GIF upload (Bluetooth LE)

`tools/zoom_ble_upload.py` and the PC app upload a still image or GIF to the screen module directly over BLE. Tested on
hardware (the owner sees the image or GIF). Protocol summary:
- GATT service `1f40eaf8-aab4-14a3-f1ba-f61f35cddbaa`: commands on `1f400001` (write), replies on `1f400002` (notify), bulk
  data on `1f400003` (write without response, about 30 ms pacing).
- Packet: `88 00 00 | length (4 bytes, big endian) | XOR of payload | payload`.
- Steps: status query `00 13 00` (reply byte 13 equal to 3 means ready), dial mode `09 03 ...size`, erase `08 03 00FFFFFF 00FFFFFF`,
  poll status until 3, data in 4096-byte blocks written as 243-byte pieces plus an XOR byte (the first write carries a
  17-byte header), one acknowledgement per block (`08 06 st`).
- Image blob: 352-byte header, 4 offsets, 84-byte table, frame offsets, RGB565 big-endian frames (320 x 172, at most 9), and
  the trailer `FC FF 00 00`.
- **Never send OTA or reset commands.** The same service may carry module-update commands.

Only one GIF slot is used. An experiment with a second slot erased the first, so the UI offers one slot.

Uploading through the keyboard (zoom-sync style 0xFC pages over USB) does not work on the tested unit:
[investigation-usb-upload.md](investigation-usb-upload.md).

## Screen-off reset (solved)

Earlier builds reset when the screen stayed off for about 10 s. Cause: the screen module drives a break on its TX line about
9 s after it is switched off, and the serial driver's break interrupt never cleared, starving the main loop. The break, framing
and parity interrupts are now disabled right after the serial driver starts, and checked each pass. Details and what was
ruled out: [investigation-sleep-reset.md](investigation-sleep-reset.md). The keep-alive pulses used as a workaround are off
(`ZD_SCREEN_KEEPALIVE_MS 0`).

## Not available

- **Brightness / dimming:** no command in the stock firmware; the OpenZoom screen firmware dims the backlight with hardware PWM on PA4 (command 0x77), built and not yet tested on the module: [screen-brightness.md](screen-brightness.md).
- **Pixel-level drawing:** not possible through the module.
- **Per-key display (Fn+RShift+Del on the original keyboard):** not implemented, by decision.
- **Panel controller, module MCU, backlight control:** unknown.
