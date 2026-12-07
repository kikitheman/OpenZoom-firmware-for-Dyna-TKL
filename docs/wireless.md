# Wireless subsystem (Bluetooth + 2.4 GHz)

Status (2026-12-07): the clean-room radio driver `wireless_radio.c` plus `wireless.c` (connection management) drive the module. Owner-tested, basic: Bluetooth, 2.4 GHz with the original receiver, cable switching, battery sleep and wake. Not verified: latency, long-term stability, reconnect after long sleep, host battery reporting.
Bluetooth, 2.4 GHz with the original receiver, battery sleep (README). Link lights and long-term stability are not verified.
Protocol facts below describe how the original firmware drives the module (inferred, not captured on the wire) unless marked otherwise.
Wire-level summary for a driver rewrite: [protocol-specs.md](protocol-specs.md).

## Current OpenZoom behaviour (firmware source, 2026-12-06)
- Bluetooth names: **OpenZoom TKL BT1, BT2, BT3** (2.4 GHz channel sends the BT1 name, as the original firmware does). The old
  `ZOOM TKL DYNA ...` names below are the original ones.
- Mode keys (Fn layer): Z / X / C = BT1 / BT2 / BT3, V = 2.4 GHz, Space = USB only. Tap = switch, hold 3 s = pair.
- **Link lights:** the key of the selected host (Z, X, C, V) blinks green until the module reports a connection, then stays green
  (owner saw green and blue pairing flashes; not fully confirmed).
- **Cable handling (owner-tested):** unplug while on USB switches to the last wireless host (auto-wireless). Plugging in switches
  to USB, also at start-up with the cable in. The wireless choice stays saved.
- Battery stages (`config.h`): lights off after 1 min (`ZW_LIGHTS_MS`); after 10 min (`ZW_SLEEP_MS`, `ZW_DEEP_MS`) the screen is off and the processor deep-sleeps (`ZD_MCU_SLEEP 1`, `zd_sleep.c`). The radio stays connected and idles itself (`ZW_RADIO_DEEPSLEEP 0`, instant wake). Fn+Caps sleeps now. Owner-tested with 1-minute test timers; release timers not re-run.
- The set-up script follows the current original-firmware version: no baud probing, no `AT+UART=`; baud is fixed at 230400.

## Known from the original firmware
- The main MCU controls **external radio module(s) over UART with ASCII AT commands**
  at 230400 baud. The full list of strings seen is in [hardware.md §4](hardware.md).
- Three BT host profiles (BT1–BT3). The module is given the keyboard's VID/PID (`AT+VIDPID=5542C987`).
- The MCU reports battery level and charge state to the module (`AT+BATCHARGE=`, `AT+BATSTATE?`).

## Live Bluetooth observations (2026-12-06, paired as "ZOOM TKL DYNA BT1", read-only)
Tool: [tools/ble_dis.ps1](../tools/ble_dis.ps1) (WinRT GATT reads).

| Item | Value |
|---|---|
| Address | `(redacted)`, type **Public**. OUI `40:FD:CE` is **not** in the IEEE registry (maclookup.app: not found) |
| GATT services | GAP 1800, GATT 1801, DIS 180A, Battery 180F, Scan Parameters 1813, HID 1812 (HID-over-GATT) |
| HID collections | Keyboard ×2, consumer, system control, mouse |
| PnP ID (2A50) | `01 4255 87C9 1302` → source = Bluetooth SIG (it should be USB), VID 0x5542, PID 0xC987, version **0x0213** (likely the module firmware version) |
| DIS strings | Untouched SDK placeholders: "Model Number", "Serial Number", "Firmware Revision", "Hardware Revision", "Software Revision", "Manufacturer Name". IEEE 11073 = `fe 00 "experimental"`. System ID = all zeros |

**Fingerprint.** These are exactly the defaults in TI's `devinfoservice.c` (the CC254x/CC26xx
BLE stack examples). TI-derived "OSAL" BLE stacks are also what WCH ships for the
CH57x/CH58x/CH59x family, a common choice for tri-mode keyboard modules.
**INF:** the radio is a TI or WCH BLE SoC, with WCH CH58x/CH59x the more likely. TI
factory addresses use TI-registered OUIs. This one is unregistered, which fits a vendor-programmed
address. Not confirmed. The marking or a debug-probe ID read would settle it.

Implication if it is WCH CH58x/CH59x: WCH publishes an SDK (the BLE stack is a closed library) and
uses a 2-wire debug interface. The 4 round pads above the module are plausibly that interface.
A **WCH-LinkE** probe speaks both ARM SWD (for the AT32 main MCU) and WCH 2-wire debug.

## Radio link summary (H)
- Radio link = **USART2** (PA2 TX / PA3 RX). All AT traffic uses 1000 ms timeouts.
- **PC14 = radio reset (active low)**: `AT+RESET`, then PC14 low for 10 ms, release, wait 120 ms.
- Sleep sequence: `AT+DISCONN
`, wait 100 ms, then `AT+DEEPSLEEP
`. The same pair also goes to the screen module.
- Commands are CR-LF terminated ASCII.

## Radio protocol (inferred, not captured on the wire)
Full wire details: [protocol-specs.md](protocol-specs.md).

### Report frames (MCU → module)
Prefix, then binary `len | type|flags | data...`, then CR LF. The prefix is `HID=` on 2.4 GHz and `AT+HID=` on Bluetooth.
`len` counts the bytes after itself (type + data).
Type has bit 7 always set; **bit 6 = charging, bit 5 = USB power present** (the older wording "battery full / charging" was wrong).
Data is at most 16 bytes including `len`. The original firmware queues up to 10 reports.

| Report | len | type | data |
|---|---|---|---|
| Keyboard | 8 | 0x01 | modifiers, 6 key codes (len 8 = type + 7 data bytes) |
| Consumer / extra | 7 | 0x02 | usage (16-bit LE), 4 × 00 |
| Mouse | 8 | 0x05 | buttons, X (16-bit), Y (16-bit), wheel, pan |
| System control | 2 | 0x03 | usage low byte |
| NKRO | 15 | 0x06 | 14 bytes: modifiers + 13-byte bitmap (usages 0x00 to 0x67) |
| Vendor raw HID reply | n+1 | 0x14 | n bytes; sent in answer to `+DATA=n` from the module |

### Messages from the module
- `System is up`: the module (re)booted.
- `+EVENT:<hex bit>` (enabled with `AT+EVENT=00FF`, `AT+AUTOEVENT=ENABLE`). **Meanings are inferred:**
  `0x04` connected; `0x10` disconnected; `0x40`/`0x80` set a send-state flag that `0x100` clears;
  `0x200` pause sending briefly (flow control); `0x20` not understood.
- `+BATSTATE:a,b,c,d` (`b` = battery percent: the module does the measuring), `+LEDPAGE:<hex>` (probably host lock LEDs), `+DATA` with a length n (host raw HID; separator `=` or `:` not settled),
  `Connected` / `Disconnect` (answer to `AT+CONN?`), `OTA:02`, `ERROR<n>`.

### Command sequences
- **Select profile n:** `AT+KEYBOARD=n`, `AT+NAME=…`, then either
  `AT+DISCOVER=2` (pair, about 120 s window) or `AT+CONN=3` (reconnect).
- **Init script (what OpenZoom sends):** `AT`, `AT+VERSION?` (no reply: reset module, up to 3 times), `AT+NAME=`, `AT+AUTOIDLE=`,
  `AT+IDLETIMES=600`, `AT+VIDPID=5542C987`, `AT+EVENT=00FF`, `AT+MODULETYPE=09`, `AT+KEYBOARD?`, `AT+BATCHARGE=`, `AT+BATSTATE?`.
- **Other:** `AT+DISCONN`, `AT+DEEPSLEEP`, `AT+CONN?`, `AT+LEDPAGE?`, `AT+RSSI?`, `AT+BATCHARGE=…`.
  There are also `AT+OTA` and `AT+FTYRESET` commands (do not send them).

## What this means
- The BLE HID-over-GATT stack and the proprietary 2.4 GHz link both run **inside the
  module firmware**, not on the MCU. QMK does not need its own BLE stack. It needs a
  *transport driver*: send HID reports and control commands to the module, and parse
  its events (connection state, pairing).
- **Receiver compatibility is likely to be kept for free**: the dongle pairs with the
  module, and we don't touch the module's firmware.
- The cost is that the radio firmware stays a **proprietary hardware dependency**
  (CLAUDE.md §12 asks us to document such dependencies). Replacing it would require the radio
  chip to be identified, an open SDK/stack, and a working SWD/recovery path for the
  module. That is a later, optional research track.

## How we would build a driver (independently)
1. Identify the module(s) and UART pins (PCB inspection).
2. (Still not done.) Capture MCU↔module traffic with a logic analyser while using the original firmware:
   boot handshake, mode switches, pairing, report frames, events.
3. Write a protocol spec in this file from the captures (behaviour only, no vendor code).
4. Implement a QMK host driver in the style of QMK's `bluetooth` driver abstraction,
   and keep it in a separate directory.

## Hazards
**Never** send `AT+OTA` or `AT+FTYRESET` to the module. They may reflash the module or
reset it to factory state, which could break pairing with the dongle.

## 2.4 GHz pairing needs a receiver replug (2026-12-07)
After Fn+V held 3 s (AT+DISCOVER=2) the receiver only pairs after being unplugged and replugged. Measured with two different radio drivers, so it is module/receiver behaviour, not a driver bug. Open: whether the original firmware behaves the same.

Confirmed on the original firmware (owner, 2026-12-07): the receiver also needs an unplug/replug to pair after pairing mode starts. It is the receiver, not our firmware.

## Current driver notes (2026-12-07)
- **`AT+CONN?` reply format (measured on hardware):** `+CONN: Connected` or `+CONN: Disconnect`, followed by `OK`. The driver matches the words anywhere in the line. Matching only a bare `Connected` line left the receiver green but no keys reached the host.
- **Not polled while pairing:** `AT+CONN?` is skipped while a pairing window is open. If the link is lost while pairing, the driver asks for one reconnect.
- **Break flag fix:** USART2 break/error interrupts (`BFIEN`, `ERRIEN`, `PERRIEN`) are cleared right after `sdStart` so a line break cannot hang the interrupt loop.
- **Pairing 2.4 GHz:** hold Fn+V 3 s, then unplug and replug the receiver. Same on the original firmware (owner-confirmed).
- Keys pressed before the link is up are dropped (counter `dropped_keys` in the reset log).
- Radio command log: `python tools/winhid.py rlog` (last 120 AT exchanges).
