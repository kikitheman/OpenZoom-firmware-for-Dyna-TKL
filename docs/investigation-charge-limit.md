# Investigation: 80 % charge limit (2026-12-07)

Question: can the firmware stop charging at about 80 %? Tags: **VERIFIED** (seen on hardware or in the original firmware's behaviour), **INFERRED** (reasoned from evidence), **UNKNOWN**.

## Verdict
**Not feasible with what is known. No firmware path to the charger was found, and no patch was written.**
The firmware only *reads* a charger status line. Nothing in the repo shows a pin or command that enables or disables charging.

## Findings

| # | Statement | Tag | Evidence |
|---|---|---|---|
| 1 | Charger IC is not identified. A SOP-8 left of the MCU could be it (or SPI flash). | UNKNOWN | hardware.md sections 6 and 7b |
| 2 | Battery is 2 x 4000 mAh Li-ion pouch, 4.2 V limit, each with its own protection board. Parallel wiring not seen. | VERIFIED (label photo) / UNKNOWN (wiring) | battery-optimizations.md |
| 3 | The MCU has one charge-related pin, **PA0**, used as an input with pull-up. Low is read as "charging" (debounced). | INFERRED (polarity not measured) | wireless.c `CHARGE_PIN`; polarity is an open question |
| 4 | **PA9** is VBUS detect (input, pull-down). | INFERRED | wireless.c |
| 5 | No GPIO output with a charge role is known. Known outputs: PA1 (LED power), PC14 (radio reset), PA4 (high, with SPI1), PC2/PC3 (matrix), SPI2 selects PA11 and PC15 (devices unknown). | UNKNOWN what PA4, PA11, PC15 and SPI2 devices do | none |
| 6 | The MCU does not measure the battery. The radio module measures the battery and reports `+BATSTATE:a,b,c,d` (b = percent, d = mV). | VERIFIED (percent field read on hardware), INFERRED (module measures) | protocol-specs.md |
| 7 | `AT+BATCHARGE=n` (n = charging*2 + usb) **tells the module** the charger state. It is an input to the module, not a charger switch. No other known AT command mentions charging. | VERIFIED (command exists and is accepted) / INFERRED (that it does not control charging) | protocol-specs.md |
| 8 | The screen module only receives a charge state byte (0 battery, 1 full, 2 charging) for display. | INFERRED | lcd.md, protocol-specs.md |
| 9 | The original firmware has no known charge-limit setting. The web configurator was not checked for a charge option. | UNKNOWN | development.md |
| 10 | Whether the system runs from USB while charging is held off (power path) | UNKNOWN | no schematic, charger unidentified. The original firmware shows 100 % on USB when not charging, which only shows the gauge is overridden |
| 11 | Charging is done by hardware autonomously (charger IC with its own CV/CC and termination). | INFERRED | no charger control found |

## Why it fails
A limit needs an output the MCU (or a module that obeys it) can use to cut charging: charger CE/EN, an ISET switch or a load-switch.
None is known. Radio and screen commands carry state *to* the modules. Guessing at PA4, PA11 or PC15 and driving them could damage the
board or the battery path, which breaks the project rule against invented pin mappings.

## What would make it possible (needs the owner and a meter)
1. Open the case, read the marking on the SOP-8 and any SOT-23 parts near the battery connector. Find the charger datasheet.
2. If the part has an EN/CE pin, trace it with a meter (continuity) to an MCU pin or confirm none exists. If it is hard-wired, stop here.
3. Measure PA0 with a meter while plugging and unplugging to settle the polarity, and check whether PA0 is the charger STAT line.
4. If a driven pin exists, test with the keyboard on a current-limited bench supply and a battery disconnected first.

Software alone cannot do this. Even with a pin, the charger might not keep the system powered from USB while holding the battery.

## Closest alternative (software only, safe)
A **notice at 80 %**: while charging (PA0 low) and `+BATSTATE` percent >= `ZD_CHARGE_NOTICE_PERCENT` (default off), show a banner on the
screen and/or turn the number-row battery bar a colour, so the user unplugs by hand. Hysteresis: show at 80, clear at 75 or on unplug. Cost: small, no hardware risk. Not
written yet; ask the owner if wanted. Note the percent comes from the module and the original firmware overrides it to 100 % on USB when not charging.

## Not done
No command was sent to any module, no flash, no firmware/qmk edits, no build.
