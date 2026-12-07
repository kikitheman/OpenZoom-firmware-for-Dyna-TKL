# LCD subsystem

Status (2026-12-07): the screen is driven by the clean-room driver `zd_screen_clean.c` (UART5 link to the screen module; replaced the first-generation `zd_screen.c`). Owner-tested on hardware: boot, on/off, knob menu, status block, battery sleep with key wake, GIF upload over BLE. Not verified: long-term stability, custom drawing (not possible, the module renders its own UI). Wire-level summary: [protocol-specs.md](protocol-specs.md). The history below is kept as written.

**UART5 break flag fix:** a break/framing error on the screen line (the module drops its TX when it resets) used to hang the main loop in the interrupt. `BFIEN`, `ERRIEN`, `PERRIEN` are cleared right after `sdStart` (interrupts masked meanwhile) and re-checked each task pass. Details: [investigation-screen-off.md](investigation-screen-off.md).

## What the reference branch actually is

`ozboar/zoom-sync` @ `feat/zoom-tkl-dyna` (MIT, © Ossian Mapes and contributors)
is a **host-side Rust application**. It is not keyboard firmware. It talks to the
**stock** firmware over USB Raw HID (VID 0x5542, PID 0xC987, usage page 0xFF60,
usage 0x61). It contains no display driver, no panel init sequence, no pin map and
no SPI/I²C code. It cannot be "ported into" QMK as an LCD driver.

What it gives us, and what is worth keeping (with credit):

| Piece | File | Value to this project |
|---|---|---|
| Packet framing | `boards/zoom-tkl-dyna/src/abi.rs` | 32-byte frame: `[0]=0x1C [1]=subtype(2/3) [5]=len [6..7]=CRC16 LE [8]=0xA5 [9]=cmd [11]=payload len [12..]=payload, trailing (sum^0xFF)` |
| CRC | `crc.rs` | CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF) |
| Commands | `abi.rs` | 0x34 restart screen, 0x38 datetime, 0x39 nav (up/down/enter/return), 0xFB info (returns MAC), 0xFC media upload (16-byte pages + 452-byte header, end = page 0xFFFF), 0xFD theme, 0xFE weather, 0xFF sysinfo |
| Geometry | `lib.rs` | 320×172, little-endian RGB565 frames |

Its own docs and code flag some parts as guesses: weather icon indices 3/4,
"unknown" payload bytes, a static media header.

## What the original firmware does

- The LCD sits behind a serial link from the main MCU to a *screen module*.
- The main MCU issues *module-level* commands (on, off, wake, mode, deep off). These are not pixel or panel-controller commands.
- The screen draws its own clock, weather and sysinfo screens, menus and themes, keeps uploaded
  GIFs, can be restarted, and reports an identifier. **Inference:** the display is a
  self-contained screen module with its own MCU and proprietary firmware. The
  panel controller sits behind that MCU.

## Consequences

1. **Short term (achievable):** QMK talks to the screen module over the same UART
   protocol. We get on/off, wake, mode, time, theme and nav, and possibly custom
   images through the upload command. zoom-sync keeps working if QMK forwards its
   Raw-HID frames to the module. The MCU forwards frames unchanged (see below).
2. **"Full control" as CLAUDE.md §6 defines it** (our own text, layer, battery,
   connection widgets drawn by our code) needs one of these:
   - (a) the screen module accepts arbitrary bitmaps fast enough to act as a framebuffer
     (to be tested), or
   - (b) open firmware for the screen module's own MCU. That needs its chip identified,
     an open toolchain, and a recovery path for that MCU, or
   - (c) driving the panel directly from the main MCU. This is only possible if the panel's
     signals reach the main MCU, and the evidence says they don't.
3. The screen module's firmware is a proprietary dependency until (b) is done.

## Live observations (2026-12-06, original firmware, `tools/winhid.py`)
- Every command gets a short ACK frame (`1c 01 00 00 00 00 eb 24 …`) followed by the reply frame.
- Info query `0xFB [00]` → reply payload (10 bytes): `fe 07 01 7d 53 0e 1b 00 00 0e`.
  zoom-sync calls this "MAC". No 6-byte window, in either byte order, gives a valid
  globally-assigned OUI or a valid BLE random-static address. **Meaning unknown.**
  The value may be a version or ID field.
- The QMK console interface (MI_04, FF31/74) stayed silent for 15 s **while keys were being typed**. The original firmware's debug output is off.

## Main MCU ↔ screen module link (2026-12-06)
- Port: **UART5** (TX PB6, RX PB4). Baud: 115200 8N1, measured later (see "Screen link working"). The 230400 in older notes and in a comment in `zd_screen.h` is wrong.
- Frame (MCU → screen): `A5 | cmd | len_hi | len_lo | payload[len] | ~sum(cmd..payload)`, payload ≤ 506 bytes.
- **The USB Raw-HID packet that zoom-sync sends carries this same frame at bytes 8 onward.**
  zoom-sync's "reserved" byte 10 is really `len_hi`. So the original firmware unwraps the 32-byte USB report
  and forwards the inner `A5…` frame to the screen. Our QMK firmware can do the same: a Raw-HID → USART5
  passthrough would keep zoom-sync and Meletrix's app working, plus the module commands below.
- Module commands the MCU issues itself (inferred, not captured on the wire unless marked):

| Cmd | Payload | Meaning |
|---|---|---|
| 0x31 | `00` | poll / ready check (retried twice, 200 ms) |
| 0x32 | `00 01` | screen on; also used for wake-up |
| 0x32 | `00 02` | screen off |
| 0x32 | `00 04` | deep off |
| 0x35 | 22 bytes | status block, sent when it changes and periodically (below) |
| 0x39 | prefix byte, value 1–4 | navigation keys (Fn key combinations, see keymap) |
| 0x3A | prefix byte, 16-bit BE | not understood |

Status block (cmd 0x35), payload offsets:

| Offset | Content | Confidence |
|---|---|---|
| 9–10, 11–12 | two 16-bit BE values | meaning unknown |
| 13 | charge state: 0 on battery, 1 full, 2 charging | inferred |
| 14 | battery percent (100 when state is 1) | inferred |
| 15 | 1 or 2, probably Windows/Mac mode | inferred |
| 16 | connection: 1–3 = BT profile, 4 = 2.4 GHz, 5 = USB | inferred |
| 17 | a mode index + 1 | meaning unknown |
| 20, 21 | flags, probably lock indicators | inferred |

So the screen draws battery and connection icons from data the keyboard pushes. A QMK
firmware can feed the same block to keep them working.
- **The screen module has its own BLE radio (owner-confirmed).** The vendor phone app connects to it
  directly to upload GIFs. The MCU also sends it `AT+DISCONN` / `AT+DEEPSLEEP` on the same style of command as for the radio module.

## Vendor phone app (BLE upload path)
Observed behaviour only; no app code is in this repository. **Tested against hardware by our own tool** (see "Bluetooth image upload tool").
- It connects **directly to the screen module over BLE**, not through the keyboard MCU.
- GATT service `1f40eaf8-aab4-14a3-f1ba-f61f35cddbaa`; characteristics `1f400001` (write), `1f400002` (read/notify), `1f400003` (GIF/dial data write).
- Outer packet: `88 00 00 | length | XOR of payload | payload`. This differs from the UART/USB `A5 … ~sum` frame.
- GIF frames are RGB565, 320x172, in 4 KB blocks of small BLE writes (agrees with zoom-sync).
- **Consequence:** phone uploads need nothing from our firmware.

## Unknowns to resolve
Screen-module MCU, panel controller IC, UART number, pins and baud rate, wire protocol
(MCU↔module), knob wiring, backlight control.

## Screen link test on hardware (2026-12-06, OpenZoom build, `tools/winhid.py screen`)
- PB6 is the UART5 transmit pin with AF8 (verified: 80 edges seen on the pad while sending 8 bytes of 0x55);
  with the swap bit set, PB4 transmits instead. So the pin assignment is right and the UART drives the line.
- (Superseded by the next sections: the answer needed PA4/PA11/PC15 high and 115200 baud.) Both lines idle high. The screen module returned **no bytes at all** to polls at 230400, 115200, 460800, 921600
  and 9600 baud, in both directions. Status updates are therefore not reaching it.
- Open: the screen may need something else before it answers (a power or reset line, other GPIO), or the real
  baud/framing differs. Next step: look at the two lines on a logic analyser or USB-serial adapter while the
  **stock** firmware runs. The search code stops after 30 tries.

## Screen link working (2026-12-06, owner-confirmed screen responds)
- **115200 baud, 8N1**, UART5: PB6 = TX (AF8), PB4 = RX (AF10), no swap. The earlier 230400 figure was wrong.
- On **USB power** the screen answers while **PA4, PA11 and PC15 are all driven high** (the original firmware also drives them
  as plain outputs). On **battery only PC15** may be high (next section): PA4 or PA11 high on battery resets the keyboard.
  PA4 is an SPI1 select and PA11/PC15 are SPI2 selects, so these look like chip selects, not power
  switches. Roles unconfirmed.
- With this, the screen sends frames steadily (about 1 every 2 s) and answers polls. Open: what the status
  bytes do on screen, and whether Fn+knob menu and Fn+Del now work.
- An earlier test build that changed baud and swap every second froze the keyboard once frames were flowing;
  the fixed-setting build ran stable for at least 30 s. Stability over hours is not verified.
- Fn+knob menu and Fn+Del on/off: owner-confirmed working (2026-12-06).

## Screen on battery (2026-12-06, owner-tested, OpenZoom build)
- **Pins on battery: only PC15 high** (firmware: pin mask 4 on battery, 7 on USB; USB power is read on PA9). With PA4 or PA11 high on battery the keyboard reset after 10–20 s
  (tested masks: PA4 only, PA11+PC15, all three: reset; PC15 only: works; none: survives but the screen
  gets no traffic). On USB all three stay high. PA4 is an SPI1 select and PA11/PC15
  are SPI2 selects, so these are probably chip selects, not power switches (roles unconfirmed).
- **Late wake needed.** Right after the cable is pulled the screen goes dark by itself, although it keeps
  answering frames. If it stays dark, the keyboard's reset line is pulled about 10 s later and held until the
  cable returns (reset log: external reset, no fault, supply never seen below 2.9 V). Fn+Del, or the
  firmware repeating the wake 1.5 s and 4 s after unplug (`zd_screen_task`), lights it again and the
  keyboard keeps running. Which part pulls the reset line is unknown (screen module or a power circuit).
  The status fields are not the trigger: telling the screen "USB power, 100 %" on battery changed nothing.
- **Still open:** plugging the cable in resets the keyboard once or twice (lights blink, it recovers).
  The owner thinks the original firmware may do the same.

## Reset after the screen stays off (SOLVED 2026-12-07)
Cause: the screen module sends a break on its TX line about 9 s after the screen is switched off, which looped the UART interrupt
and froze the main loop. Fixed by disabling the break/error interrupts. See [investigation-sleep-reset.md](investigation-sleep-reset.md).
The keep-alive pulse code (`ZD_SCREEN_KEEPALIVE_MS`) was a workaround for the symptom and is no longer needed. The notes below are history.

## Screen-off reset: test results (2026-12-07, owner-tested)
Screen kept off for more than ~10-15 s resets the keyboard from outside (NRST, held until the cable is replugged).
| Keep-alive while "off" | Keyboard survives | Screen stays dark |
|---|---|---|
| none | no | yes |
| deep off (00 04) | no | yes |
| status frames while off | no | yes |
| poll (0x31) only every 3 s | no | yes |
| repeat the off command every 3 s | no | yes |
| power-on then off, 60 ms / 15 ms / 0 ms pulse | yes | **no, lights briefly every pulse** |

Only a power-on command kept the keyboard alive (this was the symptom of the interrupt loop, not a power effect).
Current default: 0 ms pulse every 6 s (`ZD_SCREEN_KEEPALIVE_MS` in `config.h`), visible as a brief flash.

### Screen link log at the moment of the reset (2026-12-07, `winhid.py flog`, keep-alive off)
Last events before the keyboard died (about 19.9 s into the run, screen off): normal status exchange, then ~0.2 s before the reset a burst of
0x00 bytes from the screen (RX line held low, a break/framing error), then the reset (NRST). So the screen module's TX line drops before the
keyboard is reset: the screen module itself seems to lose power or restart first. Suggests a shared supply or reset line between the
screen module and the keyboard; the reset is not a reaction to a frame we ignore. Not confirmed with a meter.

### Control pins while off (2026-12-07, owner-tested on cable, keep-alive off)
PA4/PA11/PC15 driven to 000, 100, 011 or the default 111 while the screen was off: the keyboard died every time. The control pins do not stop the reset.

## Bluetooth image upload tool (tools/zoom_ble_upload.py)

PC tool that uploads a still image or GIF over the screen module's own BLE radio (same path as the phone app). Run with `python -I tools/zoom_ble_upload.py upload file.gif` (needs `bleak`, `pillow`; use `-I` to ignore the current directory). Also `scan`, `info`, `gui`.

Protocol (worked out for interoperability; status: upload ran to the end with all 27 block acks on 2026-12-06, display result to be confirmed by owner):
- Service 1f40eaf8-..., commands on 1f400001 (write), replies on 1f400002 (notify), bulk data on 1f400003 (write without response, ~30 ms pacing).
- Packet: `88 00 00 | len(4 BE) | xor(payload) | payload`.
- Steps: status `00 13 00` (reply byte 13 == 3 means ready) -> dial mode `09 03 ...size` (reply 08 09 04 st) -> erase `08 03 00FFFFFF 00FFFFFF` (reply 08 04 02) -> poll status until 3 -> data in 4096-byte blocks of 243-byte writes + xor byte (first write carries the 17-byte header) -> ack per block (`08 06 st`).
- Image blob: 352-byte header + 4 offsets + 84-byte table + frame offsets + RGB565 BE frames (320x172, max 9) + `FC FF 00 00`.
- Never send OTA or reset commands.
