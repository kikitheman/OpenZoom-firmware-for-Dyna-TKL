# Wireless subsystem (Bluetooth and 2.4 GHz)

Status 2026-12-07. `wireless_radio.c` (an independently written driver for the radio module) and `wireless.c` (connection
management) drive the module. Owner-tested on hardware (basic use): Bluetooth, 2.4 GHz with the original receiver, cable
switching, battery sleep and wake. **Not verified:** latency measurements, long-term stability, reconnect after a long sleep,
Bluetooth battery reporting to the host, more than 6 keys at once over the air.
Wire details for a driver: [protocol-specs.md](protocol-specs.md) Part A.

## Architecture
- The keyboard MCU controls an **external radio module over UART with ASCII AT commands** (USART2, PA2/PA3, 230400 baud, reset
  on PC14). The module runs the Bluetooth HID-over-GATT stack and the proprietary 2.4 GHz link with the original receiver. QMK
  does not need its own radio stack; it needs a transport: send HID reports and control commands, parse events.
- Three Bluetooth host profiles (BT1 to BT3) and the 2.4 GHz receiver. The module is told the keyboard's USB VID/PID
  (`AT+VIDPID=5542C987`).
- The radio firmware stays a **proprietary hardware dependency**. Replacing it would need the chip identified, an open SDK and
  a recovery path for that chip: a later, optional research track.
- Because the receiver pairs with the module and we do not touch the module's firmware, receiver compatibility comes for free
  (tested: the original receiver works).

## Current behaviour
- Bluetooth names: **OpenZoom TKL BT1, BT2, BT3**. The 2.4 GHz channel sends the BT1 name.
- Mode keys (hold Fn): Z / X / C = Bluetooth 1 / 2 / 3, V = 2.4 GHz, Space = USB only. Tap = switch, hold 3 s = pair
  ([keybindings.md](keybindings.md)).
- Link lights: the selected host key flashes green while connecting, fast blue while pairing, and returns to its normal colour
  when connected.
- Cable: unplugging while on USB switches to the last wireless host; plugging in switches to USB, also at start-up with the
  cable in. The wireless choice stays saved. **Hot standby:** with the cable in, the last wireless host stays connected, so
  unplugging switches to wireless almost at once and the 2.4 GHz receiver does not need a replug (owner-tested).
- Keys pressed before the link is up are dropped, not typed later (counter `dropped_keys` in the reset log).
- Battery stages (`config.h`): lights off after 1 min on battery (`ZW_LIGHTS_MS`); after 10 min (`ZW_SLEEP_MS`) the
  screen is off; the radio stays connected, so the first key is sent at once. After 15 min (`ZW_DEEP_MS`, or the time set in the PC app)
  the radio disconnects and deep-sleeps, and so does the processor (`zd_sleep.c`); the next key then has to restart the radio and find
  the host again. Fn+Caps switches lights and screen off now; the 15 min count from there. See [battery-optimizations.md](battery-optimizations.md).
- NKRO: with NKRO on, the wireless path sends a 14-byte NKRO report plus a 6-key frame for usages above 0x67. Whether the module
  and hosts deliver more than 6 keys is untested. With NKRO off, every path sends the 6-key report.

## Live Bluetooth observations (2026-12-06, read-only, `tools/ble_dis.ps1`)
Original firmware, paired as "ZOOM TKL DYNA BT1":

| Item | Value |
|---|---|
| Address | (redacted), type Public. OUI `40:FD:CE` is not in the IEEE registry |
| GATT services | GAP 1800, GATT 1801, Device Information 180A, Battery 180F, Scan Parameters 1813, HID 1812 |
| HID collections | Keyboard x2, consumer, system control, mouse |
| PnP ID (2A50) | source = Bluetooth SIG, VID 0x5542, PID 0xC987, version 0x0213 (likely the module firmware version) |
| Device Information strings | Placeholder defaults ("Model Number", "Serial Number", ...), System ID all zeros |

Inference: placeholder device-information strings of this kind are typical of TI-derived BLE stack examples, which WCH's
CH57x/CH58x/CH59x BLE SDKs also resemble. The radio is therefore probably a TI or WCH BLE SoC (WCH more likely). Not
confirmed: a chip marking or a debug-probe ID read would settle it. If it is a WCH part, the four round pads above the module
may be its debug interface.

## Setting the reported battery level (open)
The module's battery service reports its own figure, and no command to change it is known. A test build (`make ... ZD_BATPROBE=yes`)
with `tools/batprobe.py` tries guessed command names (`AT+BATSTATE=`, `BATLEVEL=`, `BATTERY=`, `BATT=`, `BAT=`), one per run.
**Not run on hardware yet.** If one answers `OK` and the computer's figure changes, the keyboard can send its own level that way.

## Pairing the 2.4 GHz receiver
After Fn+V is held 3 s, the receiver only pairs after it is unplugged and replugged. Measured with two different drivers, and
the original firmware behaves the same (owner-confirmed 2026-12-07), so this is module and receiver behaviour.

## Driver notes
- `AT+CONN?` answers `+CONN: Connected` or `+CONN: Disconnect` followed by `OK`. The driver matches the words anywhere in the
  line. Matching only a bare `Connected` line left the receiver green but no keys reached the host (fixed).
- `AT+CONN?` is not polled while a pairing window is open; if the link is lost while pairing, one reconnect is requested.
- USART2 break and error interrupts are disabled right after the serial driver starts, so a line break cannot hang the main
  loop ([investigation-sleep-reset.md](investigation-sleep-reset.md)).
- Radio command log: `python tools/winhid.py rlog` (last 120 AT exchanges; not in `ZD_RELEASE` builds).

## Hazards
**Never** send `AT+OTA` or `AT+FTYRESET` to the module. They may reflash it or reset it to factory state, which could break
pairing with the receiver. The OpenZoom driver has no code path that sends them.

## Open items
- Identify the radio chip (marking, debug-probe ID).
- Capture the module UART with a logic analyser to confirm the protocol independently.
- Test reconnect after long sleep, out-of-range reconnect, Bluetooth battery reporting and long-term stability.
