# Investigation: 80 % charge limit (2026-12-07)

Question: can the firmware stop charging at about 80 %? Tags: **VERIFIED** (seen on hardware), **INFERRED**, **UNKNOWN**.

## Verdict
**Not feasible with what is known.** The firmware only reads a charger status line. No pin or command that enables or
disables charging is known, and no patch was written.

## Findings
| # | Statement | Tag |
|---|---|---|
| 1 | The charger IC is not identified. A SOP-8 left of the MCU could be it (or an SPI flash) | UNKNOWN |
| 2 | Battery: two 4000 mAh Li-ion pouch cells, 4.2 V limit, each with a protection board; wiring not seen | VERIFIED (label photo) / UNKNOWN (wiring) |
| 3 | The MCU has one charge-related input, **PA0** (pull-up). Low is read as "charging" | INFERRED (polarity not measured) |
| 4 | **PA9** is USB power detect | VERIFIED in use |
| 5 | No GPIO output with a charge role is known. Known outputs: PA1 (LED supply), PC14 (radio reset), PA4, PA11 and PC15 (screen control pins, role unknown) | UNKNOWN |
| 6 | The MCU does not measure the battery; the radio module does and reports it (`+BATSTATE`) | VERIFIED (percent field) |
| 7 | `AT+BATCHARGE=n` tells the module the charger state. It is an input to the module, not a charger switch | INFERRED |
| 8 | The screen module only receives a charge state byte for display | INFERRED |
| 9 | Charging is done autonomously by hardware (charger IC with its own termination) | INFERRED |

## Why it fails
A limit needs an output that can cut charging: charger enable, a set-current switch or a load switch. None is known. Guessing at
PA4, PA11 or PC15 could damage the board or the battery path, which breaks the project rule against invented pin mappings.

## What would make it possible (needs a meter and the case open)
1. Read the marking on the SOP-8 and nearby parts; find the charger datasheet.
2. If it has an enable pin, trace it to an MCU pin, or confirm there is none.
3. Measure PA0 while plugging and unplugging to settle the polarity.
4. If a driven pin exists, test on a current-limited bench supply with the battery disconnected first.

## Software-only alternative (not written)
A notice at 80 %: while charging and the reported percent is at or above a threshold, show a banner on the screen or colour the
battery bar so the user unplugs by hand.
