# Hardware notes: Meletrix Zoom TKL Dyna

Status 2026-12-07. Research notes from measurements on one keyboard (the owner's), owner tests and public datasheets.
Every row says how well it is known. Nothing here was taken from vendor source code.

Evidence tags:
- **HW**: measured or seen working on the keyboard (owner-tested, basic use).
- **DS**: from a public datasheet, reference manual or the QMK / ChibiOS sources.
- **PHOTO**: seen on a photo of the board.
- **INF**: inference. Plausible, not proven.
- **UNK**: unknown. Needs hardware inspection.

## Summary

| Component | Known | Not known |
|---|---|---|
| MCU | Behaves as Artery AT32F405 (USB High Speed, ROM DFU `2E3C:DF11`); flash readable and writable; runs QMK (HW) | Chip marking, silicon revision, crystal |
| Radio module (Bluetooth + 2.4 GHz) | USART2 PA2/PA3 at 230400 baud, reset PC14; AT commands answered; Bluetooth and the original 2.4 GHz receiver work (HW) | Chip type (TI- or WCH-style BLE SoC is an inference), whether it is one module or two |
| Screen module | UART5 PB6/PB4 at 115200 baud; frames answered; status, menu, on/off work; image upload over its own BLE radio works (HW) | Panel controller IC, module MCU, its supply and reset path |
| RGB | WS2812-type LEDs on PB8 (TMR10 + DMA), switched supply PA1 (HW) | Per-LED current, exact LED count per key |
| Battery | Two Li-ion pouch cells, label 3.7 V / 4000 mAh each (PHOTO); level reported by the radio module (HW) | Cell wiring (8000 mAh total assumes parallel), **charger IC**, any charge-control pin |
| Matrix and knob | Typing and knob work (HW) | Pins not metered with a multimeter |

## 1. Main MCU

| Item | Finding | Evidence |
|---|---|---|
| Family | **Artery AT32F405** (Cortex-M4F) | HW: enumerates at High Speed, which only the F405 supports among AT32F402/405 |
| USB | OTGHS (on-chip High Speed PHY) | HW |
| ROM bootloader | Artery DFU at 0x1FFFA400, enumerates as `2E3C:DF11`; in ROM, cannot be overwritten | DS + HW |
| Flash / SRAM | 256 KB flash (read back as 262,144 bytes), up to 102 KB SRAM for the family | HW + DS |
| Clock | 216 MHz in our build | our build |
| Debug | SWD on PA13/PA14; BOOT0 is pin 60 | DS |
| Chip marking, crystal | Not photographed / unknown | UNK |

QMK has no AT32 support in its main tree yet; the build needs pull request qmk/qmk_firmware#25215
([development.md](development.md)).

### Flash layout used by OpenZoom
2 KB sectors. Application 0x08000000 to 0x08023FFF (144 KB). Auto-correct (`zd_autocorrect.c`): word lists in sectors 72 to 99, own words in sectors 100 to 103, 0x08024000 to 0x08033FFF. Theme picture for the lights: sectors 104 to 113, 0x08034000 to 0x08038FFF (`zd_themelight.c`). Battery log: sectors 114 to 117 (`zd_batlog.c`). Switch health: sectors 118 and 119, 0x0803B000 to 0x0803BFFF (`zd_health.c`). Settings (QMK wear-levelling EEPROM, VIA keymap and
other settings): sectors 120 to 123, 0x0803C000 to 0x0803DFFF. Sectors 124 to 127 (0x0803E000 to 0x0803FFFF) are not
touched. A backup of the original flash is 256 KB and also holds the original settings pages.

## 2. USB

| Item | Finding | Evidence |
|---|---|---|
| VID / PID | **0x5542 / 0xC987** (same ID as the original firmware, see [usb-id.md](usb-id.md)) | HW |
| Speed | High Speed, bus powered, remote wakeup, 500 mA | HW (read-only descriptor check) |
| Raw HID | Usage page 0xFF60, usage 0x61 (QMK default); carries VIA and the OpenZoom commands. The QMK console interface is enabled | our firmware |

## 3. Wireless (Bluetooth and 2.4 GHz)

| Item | Finding | Evidence |
|---|---|---|
| Architecture | External radio module driven by the MCU over UART with ASCII AT commands; HID reports are sent as framed binary lines. The Bluetooth stack and the 2.4 GHz link run inside the module | HW (works with our driver) |
| UART | USART2, PA2 TX / PA3 RX (AF7), 230400 baud, 8N1 | HW |
| Reset | PC14, active low | HW |
| Host slots | 3 Bluetooth profiles plus the 2.4 GHz receiver | HW |
| Number of modules | One module is visible on the PCB photos; the firmware-facing interface looks like two logical channels | PHOTO + INF |
| Chip | One QFN SoC on a castellated module with a meander antenna on the main board. The BLE device-information defaults look like TI-derived stack examples, which points to a TI CC254x/CC26xx or a WCH CH58x/CH59x part. Public address OUI `40:FD:CE` is not in the IEEE registry. Not confirmed | PHOTO + INF |
| 2.4 GHz receiver | The original dongle pairs with the module; its protocol lives entirely in the module and dongle firmware, which OpenZoom does not touch | HW |

The main MCU never runs a Bluetooth or 2.4 GHz stack. See [wireless.md](wireless.md) and [protocol-specs.md](protocol-specs.md).

## 4. Screen

| Item | Finding | Evidence |
|---|---|---|
| Resolution / format | 320 x 172, RGB565 | zoom-sync (MIT) + HW (GIF upload works) |
| Panel controller | Not identified | UNK |
| Link to the keyboard MCU | Framed serial protocol on UART5, PB6 TX (AF8) / PB4 RX (AF10), 115200 8N1 | HW |
| Control pins | PA4, PA11, PC15 are driven high for the screen to answer (their role is unknown; they look like SPI chip selects) | HW |
| Screen module | Own MCU and firmware: draws its own clock, weather, system-info pages and menus, stores uploaded images and GIFs, and has its own BLE radio (the phone app and the OpenZoom PC app upload over it) | HW + INF |

The keyboard cannot draw pixels on the screen; it sends commands to the module. See [lcd.md](lcd.md).

## 5. RGB

| Item | Finding | Evidence |
|---|---|---|
| LED type | WS2812-family | HW |
| Data | **PB8** = TMR10_CH1 (AF3), timer PWM plus DMA1 stream 2 (TMR10 overflow request), 800 kHz bit rate | HW |
| Supply | PA1, high = on (switched). The data pin is parked low while the supply is off | HW |
| LEDs in firmware | 100: 0 to 91 are keys, 92 to 99 are the underglow (bottom light) | HW (per-key colour tests) |
| Chain order notes | Left Shift has two LEDs (65, 66), Z to slash are 67 to 76, Right Shift two (77, 78), Up 79, Left Ctrl 80, Right arrow 91. Underglow front (left to right): F1 = 98, F2 = 93, F3 = 94; case corner from the edge inwards: C1 = 99, C2 = 92, C3 = 97, C4 = 96, C5 = 95 | HW (owner-verified 2026-12-07) |

## 6. Battery and power

| Item | Finding | Evidence |
|---|---|---|
| Cells | Two identical pouch cells, label (partly hard to read): 3.7 V, 4000 mAh, 14.8 Wh, charge limit 4.2 V, own protection boards | PHOTO |
| Wiring | Parallel or series not visible; 8000 mAh total is an assumption | UNK |
| Level | Measured and reported by the radio module (`+BATSTATE`); reads 99 to 100 % on a charged battery | HW |
| Charge status | PA0 is read as "charging" when low; polarity not measured with a meter | INF |
| USB power sense | PA9, high = USB power present | HW |
| Charger IC | Marking `4056 NKG476000 2550` (owner reading 2026-12-08): a TP4056-class linear charger is assumed, not verified against a datasheet. Its end voltage is fixed in the chip (4.2 V); charge current is set by a resistor. Whether its enable pin reaches the MCU or radio module is UNKNOWN | INF + UNK |
| Cable plug-in | Resets the MCU once or twice (lights blink) in some builds | HW |

## 7. Matrix and knob

| Item | Finding | Evidence |
|---|---|---|
| Matrix | 6 rows x 16 columns, ROW2COL. Rows B12, D2, B1, B0, C5, C4. Columns C3, C2, C1, C0, C13, B7, B3, C12, C11, F7, F6, A8, C9, C8, C7, C6 | HW (typing works; not metered) |
| Knob | Encoder on C10 / A15; the knob press is matrix cell (5,10) | HW |
| Steps of the knob | Two signal steps for each click, at rest both pins high or both low (`ENCODER_RESOLUTION 2`, `ENCODER_DEFAULT_POS 0x3`) | The original firmware counts this way; with 4 the owner needed two clicks for one step |
| Bootmagic key | Esc (matrix 0,0) | our firmware |

## 8. PCB photos (2026-12-06)

7 phone photos of both sides. No chip marking is legible. The board silkscreen reads `WQ301A1UBTG2 V2.0 1725 KB87`.

| Observation | Evidence |
|---|---|
| One 64-pin QFP MCU on the bottom side, marking not legible | PHOTO |
| One castellated radio module, bottom-left, meander PCB antenna next to it; a row of 4 round pads above it (probably its debug or programming pads) | PHOTO + INF |
| SOP-8 IC left of the MCU in the power area (charger or SPI flash, unknown) | PHOTO + UNK |
| Three white board-to-board or FPC connectors (battery, screen module and daughterboard are candidates, which is which is unknown) | PHOTO + UNK |
| Rectangular cut-out top right for the screen and knob assembly | PHOTO |
| Per-key RGB LEDs on the bottom side, hot-swap sockets, extra LEDs in the four corner diffusers | PHOTO |

## 9. Still to find out

1. Photos of every IC marking (MCU, radio module, screen board, charger, flash).
2. Charger IC and any enable pin (needed for a charge limit, see [investigation-charge-limit.md](investigation-charge-limit.md)).
3. Logic-analyser captures of the two UARTs, to confirm the protocols independently.
4. Matrix, knob and LED pin mapping confirmed by continuity.

## VIA layout options
`via.json` defines five VIA layout options. VIA stores them as a 32-bit value; the last label is bit 0 (VIA convention,
recalled from VIA's source, not re-verified). Bits: 0 Split Space (owner-verified), 1 Split Left Shift, 2 ISO-Enter,
3 Split Right Shift, 4 Split Backspace. They only change the drawn layout; the firmware keymap already covers all 93
matrix cells. Cells: Space (5,3) (5,6) (5,7); Left Shift (4,0) (4,1); Right Shift (4,12) (4,13); Backspace (1,13) (3,12);
ISO assumes (2,13) is `#` and (3,13) the tall Enter (assumption). Generated by `pc-app/scripts/gen_via_json.py`.
