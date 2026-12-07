# Zoom TKL Dyna — hardware notes

Status (2026-12-07): research notes, updated with measurements and owner tests. Every entry gives the kind of evidence behind it.
Evidence tags below that read "owner-tested", "measured" or V-HW come from hardware; ORIG / V-SRC / INF are not proof.

## Summary: verified vs not verified
| Component | Verified (hardware or measurement) | Not verified |
|---|---|---|
| MCU | Enumerates at USB High Speed; ROM DFU `2E3C:DF11`; flash readable and writable; runs QMK | Chip marking, silicon revision, crystal |
| Radio module (BLE + 2.4 GHz) | USART2 PA2/PA3 230400, reset PC14; AT commands answered; BT and 2.4 GHz work with original receiver | Chip type (TI/WCH-type is inference), number of modules |
| Screen module | UART5 PB6/PB4 115200; frames answered; status, nav, on/off, BLE image upload work | Panel controller IC, module MCU, its supply and reset path |
| RGB | WS2812 on PB8 (TMR10 + DMA), supply PA1; lights work | LED count per key map, current draw |
| Battery | Two Li-ion pouch cells, label 3.7 V, 4000 mAh each (photo); level read from the radio module (`+BATSTATE`) | Cells wired in parallel (8000 mAh total is assumed); **charger IC UNKNOWN**; charge-limit path not found ([investigation](investigation-charge-limit.md)) |
| Matrix / knob | Typing and knob work (owner) | Pins not metered |

Evidence tags used in the tables:

- **ORIG** — behaviour or identifier of the original firmware as observed. Not proof for our hardware, and no vendor code is used.
- **V-SRC** — verified from vendor headers or public source code.
- **V-PUB** — from the manufacturer's or a retailer's public listing.
- **INF** — inference from the evidence above. Plausible, not proven.
- **UNK** — unknown. Hardware inspection is needed.

## 1. Main MCU

| Item | Finding | Evidence |
|---|---|---|
| Part name reported by the original firmware | `UB32F402RCT7`, 256 KB | ORIG |
| Family | **Artery AT32F402/405 (Cortex-M4F)**, probably sold under U-BEST's "UB32" name | INF, strong (see below) |
| Package / flash | "R" = 64-pin, "C" = 256 KB, if Artery's naming is followed | INF |
| SRAM | The AT32F402/405 family has up to 102 KB | V-SRC |
| Flash | App starts at 0x08000000 (standard) | V-SRC |
| ROM bootloader | 0x1FFFA400, the AT32F402/405 ROM DFU address used by QMK PR #25215 (`AT32_BOOTLOADER_ADDRESS`). Entering DFU works (`2E3C:DF11`) | V-SRC + V-HW |
| Crystal present? | UNK | UNK |

Why the AT32F402/405 identification is strong: the USB High Speed link (below), the ROM DFU ID `2E3C:DF11` and the fact that a QMK AT32F405 build runs on the board.

### Resolved (2026-12-06): it behaves as an AT32F405
The keyboard **enumerates at USB High Speed** (measured, read-only). Only the
AT32F405 has an on-chip HS PHY. Conclusion: the silicon is AT32F405RCT7-equivalent,
whatever the `UB32F402` label says. **H, but the
chip marking is still to be photographed.** For QMK this means: `GENERIC_AT32_F405XX` and `USBD2` (OTGHS).

SYSCLK = 216 MHz in our build. SWD = PA13/PA14. Pin assignments used by our firmware are in `firmware/qmk/keyboards/meletrix/zoom_dyna/` (`keyboard.json`, `config.h`, `zoom_dyna.c`).

## 2. USB

| Item | Finding | Evidence |
|---|---|---|
| VID / PID | **0x5542 / 0xC987** ("UBEST" / "ZOOM TKL DYNA"), version 0x0001 | ORIG |
| Vendor HID interface | Usage page 0xFF60, usage 0x61, the same values as QMK's Raw HID default | V-SRC (zoom-sync) |
| Host polling | Advertised as 0.6 ms USB, 1.1 ms 2.4 GHz, 8 ms BLE | V-PUB |
| **Link speed** | **High Speed** (USB 2.0), bus powered, remote wakeup, 500 mA | **Measured 2026-12-06** |
| Interfaces | 5 HID: boot kbd · Raw HID FF60/61 · vendor FF59/60 · composite (mouse, system, consumer, NKRO, vendor, LampArray 0x59) · QMK console FF31/74. bInterval 5 (2 ms at HS) | **Measured** |

## 3. Wireless (Bluetooth and 2.4 GHz)

| Item | Finding | Evidence |
|---|---|---|
| Architecture | **External radio module(s) driven by the MCU over UART with AT commands** | ORIG |
| UART speed | `AT+UART=230400` | ORIG |
| BT host slots | 3 (`AT+NAME=ZOOM TKL DYNA BT1/BT2/BT3`) | ORIG |
| Command set seen | `AT+MODULETYPE=09`, `AT+VIDPID=5542C987`, `AT+CONN=`/`AT+CONN?`, `AT+DISCOVER=2`, `AT+DISCONN`, `AT+HID=`, `AT+KEYBOARD=`, `AT+BATCHARGE=`, `AT+BATSTATE?`, `AT+RSSI?`, `AT+LEDPAGE?`, `AT+IDLETIMES=`, `AT+AUTOIDLE=`, `AT+AUTOEVENT=ENABLE`, `AT+EVENT=00FF`, `AT+DEEPSLEEP`, `AT+RESET`, `AT+VERSION?`, **`AT+OTA`, `AT+FTYRESET`** (dangerous) | ORIG |
| Number of modules | The original firmware treats the radio as two logical channels. There may be two radios (e.g. BLE + 2.4 GHz), or one module with two logical parts. The PCB photos show one module | UNK |
| Radio chip(s) | One module (photo). Its BLE stack has TI-derived `devinfoservice` defaults, which points to a TI CC254x/CC26xx or (more likely) a WCH CH58x/CH59x SoC. Public address `40:FD:CE:…` (unregistered OUI), PnP version 0x0213. See [wireless.md](wireless.md) | **Measured** + INF |
| Which UART / pins | **USART2, PA2 TX / PA3 RX (AF7), reset on PC14 (active low).** Works with the OpenZoom driver (owner-tested, basic) | ORIG + owner-tested |
| Receiver (dongle) | Paired with the module. Its protocol is handled entirely inside the module firmware | INF |
| BT version | Listed as Bluetooth 5.4 | V-PUB |

Consequence: the main MCU never runs a Bluetooth or 2.4 GHz stack. It sends
keyboard reports and control commands to the module. See [wireless.md](wireless.md).

## 4. LCD

| Item | Finding | Evidence |
|---|---|---|
| Resolution / format | 320 × 172, RGB565 | V-SRC (zoom-sync) |
| Panel controller IC | UNK. 320×172 is a common 1.47" panel size. The controller has **not** been identified | UNK |
| How the MCU talks to it | Through a serial link to a *screen module*. The MCU sends on / off / wake / mode / deep-off commands (see protocol-specs.md) | ORIG + owner-tested |
| Screen module has its own MCU/firmware? | Very likely. It renders its own UI (clock, weather, sysinfo, themes, menus), stores uploaded images/GIFs, can be "restarted", and answers an info query with a MAC address | INF, strong |
| Link to module | UART5, PB6 TX / PB4 RX, 115200 8N1 (owner-confirmed, the screen answers). See [protocol-specs.md](protocol-specs.md) | owner-tested |
| Host protocol | 32-byte Raw-HID frames: `0x1C`, sub-type, len, CRC-16/CCITT-FALSE, `0xA5`, cmd, … (documented by zoom-sync) | V-SRC |

See [lcd.md](lcd.md).

## 5. RGB

| Item | Finding | Evidence |
|---|---|---|
| LED type | WS2812-family | owner-tested |
| Drive method | **PB8 = TMR10_CH1 (AF3), timer PWM + DMA1 stream 2 (TMR10 overflow request), 800 kHz bit rate.** NOT SPI/PA7: the SPI1 pins belong to the screen start-up. The OpenZoom build drives the LEDs this way and the owner sees them light | ORIG + owner-tested (basic) |
| Data pin | **PB8** (earlier docs said PA7: wrong) | as above |
| LED supply | PA1, high = on (switched). Data pin is parked low while the supply is off | as in firmware `zoom_dyna.c` |
| LED power switch | The LED supply is switched (PA1, see above) | owner-tested |
| LED count / layout | 100 LEDs configured in our firmware. Per-key position map not documented here | ORIG |

## 6. Battery and power

| Item | Finding | Evidence |
|---|---|---|
| Battery sensing | The MCU reports the charge state to the module (`AT+BATCHARGE=`) | ORIG / INF |
| Battery cells | Label (owner photo 2026-12-07, partly hard to read): two identical pouch cells, 3.7 V, 4000 mAh, 14.8 Wh, charge limit 4.2 V, GB 31241-2022, own protection boards. See [battery-optimizations.md](battery-optimizations.md) | V-PHOTO |
| Charger IC, divider ratio | UNK | UNK |
| Cell wiring (parallel or series) | UNK; 8000 mAh total is an assumption | UNK |
| Sleep | Module deep sleep (`AT+DEEPSLEEP`); processor stop mode with wake pins | ORIG + owner-tested |
| Battery level | Radio module reports it (`+BATSTATE`), read 99–100 % on a charged battery | V-HW |
| Reset on battery | If the screen stays dark after unplug, an external reset (reset pin) is held ~10 s later until VBUS returns; supply not seen below 2.9 V. Screen pins and late wake: see lcd.md | V-HW |
| Cable plug-in | Resets the MCU once or twice (lights blink) | V-HW |

## 7. Other inputs

| Item | Finding | Evidence |
|---|---|---|
| Rotary knob | Mentioned in Meletrix release notes ("knob failed after small screen turned off") | V-PUB |
| Knob wiring | UNK. It may be read by the screen module rather than by the MCU | UNK |
| Matrix | **6 rows × 16 cols**, likely ROW2COL. Pins in `keyboard.json` | ORIG (not yet metered) |
| Encoder | PC10 / PA15 | owner-tested (knob works) |
| Physical build | Main PCB + FPC/ribbon to a battery/daughterboard; tri-mode PCB | V-PUB |

## 7b. PCB inspection — first photo set (2026-12-06)

7 phone photos of the main PCB, both sides. **No chip marking is legible** at this
resolution, even after cropping and enhancing. What the photos do establish (tag **V-PHOTO**):

| Observation | Notes |
|---|---|
| Board silkscreen `WQ301A1UBTG2 V2.0 1725 KB87` | Matches the vendor firmware file name. This is the PCB the vendor image was built for |
| One 64-pin QFP MCU on the bottom (socket) side, right of centre | Fits the LQFP64 inference (`R` package). Marking not legible |
| **One** castellated radio module, bottom-left, with a **meander PCB antenna on the main board** next to it | Single QFN SoC (~5 mm, ~32–40 pins) plus passives. Silkscreen on the module reads roughly `8K` / `2H22`. A single module suggests one combo SoC handles both BLE and 2.4 GHz, and the firmware's "bt module 1/2" are logical channels. **INF** |
| Row of 4 round pads just above the radio module | Very likely the module's programming/debug pads (SWD or UART). **INF** |
| SOP-8 IC to the left of the MCU, among tantalum caps, SMA diodes and SOT-23 parts | Power-path area. The SOP-8 could be a charger IC or an SPI flash (SPI2 has two devices). **UNK** |
| White board-to-board/FPC connectors: one left of the SOP-8, one mid-right, one at the top-right next to the board cut-out | Candidates for battery, screen module and daughterboard. **UNK** which is which |
| Rectangular cut-out top-right | Passage for the screen/knob assembly's cable. **INF** |
| Per-key RGB LEDs (4-pad packages next to each switch on the bottom side, visible through windows on the top side), plus extra LEDs in the four corner diffusers | WS2812-type, as the firmware suggests. Count not yet taken |
| Hot-swap sockets on the bottom side | Standard |

## 8. What hardware inspection must provide (Phase 1b)

1. Photos of both PCB sides plus every IC marking (MCU, radio module(s), screen
   board, charger, LED driver if any, flash/EEPROM if any).
2. Location of SWD pads (SWDIO/SWCLK) and the **BOOT0** pin/pad.
3. USB descriptors in normal mode **and** in the vendor update mode (is it Artery
   ROM DFU, `2E3C:DF11`?). This is read-only and safe.
4. Matrix, encoder and LED pin mapping. Get it by continuity tracing.
5. Optional: logic-analyser captures of the MCU↔radio and MCU↔screen UARTs.

## VIA layout options (keyboard.json is the matrix, via.json the UI layout)
`firmware/.../zoom_dyna/via.json` defines five VIA layout options. VIA stores them in EEPROM as a 32-bit value
(keyboard value 0x02); the **last label is bit 0** (VIA convention, recalled from VIA's source, not re-verified;
the VIA docs page does not state it). Bits: 0 Split Space (unchanged, owner-verified), 1 Split Left Shift,
2 ISO-Enter, 3 Split right Shift, 4 Split BSpace. The options only change the drawn layout; the firmware keymap
already has all 93 matrix cells (split switches default to the same keycode as their neighbour, e.g. both LSFT).
Matrix cells: space (5,3)(5,6)(5,7); LShift (4,0)(4,1); RShift (4,12)(4,13); BSpace (1,13)(3,12); ISO assumes
cell (2,13) is `#` and (3,13) the tall Enter (assumption). Generated by `pc-app/scripts/gen_via_json.py`.
Not compiled into the firmware, so no reflash is needed. The PC app reads/writes the same bits.
