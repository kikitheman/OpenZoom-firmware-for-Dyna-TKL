# Parts list

Made by `scripts/make_bom.py` from the four drawings and `scripts/parts.csv`. Do not edit by hand. Nothing has been ordered.

- Numbers are for one board. `*` = in the drawing, not fitted.
- "SHEET": pin numbers compared with the maker's datasheet. "Direction seen": looked right in JLCPCB's placement preview of the test board.
- **VERIFY**: open check. All of them must be closed before the order that uses the part.
- Prices are left out: they change, and only the quote for the finished files counts. Stock was read on 2026-12-22 where a number is given;
  for every other part it is unknown. **VERIFY** all stock on the day of the order.

## Parts with their own checks

| Part | JLCPCB | Main | USB-C | Test | Receiver | Places on the main board | Checks |
|---|---|---|---|---|---|---|---|
| 0402CG101J500NT | C1546 | 0 (+90*) | 0 | 1 | 0 | C201 to C290* | **VERIFY** value, or leave off: decided with the test board |
| CPG151101S11-16 hot-swap socket | C41430893 | 90 | 0 | 4 | 0 | SW101 to SW190 | Direction seen. **VERIFY** fit with the wanted magnetic switches and with 5-pin mechanical switches on the test board |
| SK6812MINI-E | C5149201 | 90 | 0 | 4 | 0 | D101 to D190 | Pads compared corner by corner with the maker's drawing: right. The maker numbers the pins the other way round than KiCad (1 = supply, not ground), so **VERIFY** the direction again in every preview. Needs JLCPCB's Standard assembly |
| TMAG5253BA2IQDMRR | C35414983 | 90 | 0 | 4 | 0 | U101 to U190 | Pins: SHEET, direction seen. **VERIFY** with the test board: output against switch travel. BA3 (C22401868) fits the same pads. Stock 254 seen: enough for 2 boards |
| TMUX1208PWR | C494728 | 12 | 0 | 2 | 0 | U21 to U32 | Pins: SHEET, direction seen. **VERIFY** settling time on the test board |
| LM66200DRLR | C3235556 | 2 | 0 | 0 | 0 | U3 to U4 | Pins: SHEET. **VERIFY** direction in the preview |
| TLV75733PDBVR | C485517 | 2 | 0 | 2 | 1 | U8 to U9 | Pins: SHEET, direction seen |
| UMW TP4056 ESOP-8: values are for this maker only | C725790 | 2 | 0 | 0 | 0 | U5 to U6 | Pins: SHEET. Only this maker: others use different resistor values. **VERIFY** direction, and the temperature of the Backspace sensor next to it while charging |
| TS-1187A-B-A-B | C318884 | 2 | 0 | 2 | 1 | SW1 to SW2 | Pins: SHEET, direction seen |
| MLZ2012M100WT000 0805 | C88173 | 1 | 0 | 0 | 1 | L3 | **VERIFY** size and rating against the datasheet |
| X322512MSB4SI 20 pF | C9002 | 1 | 0 | 1 | 0 | Y1 | Pins: SHEET, direction seen |
| SWPA4030S1R0NT 4.15 A | C42193 | 1 | 0 | 0 | 0 | L2 | **VERIFY** pad size against the datasheet |
| SWPA4030S2R2NT 2.95 A | C279948 | 1 | 0 | 0 | 0 | L1 | **VERIFY** pad size against the datasheet |
| 2N7002 SOT-23 | C8545 | 1 | 0 | 0 | 0 | Q1 | **VERIFY** pins against the maker's datasheet, and direction |
| X322532MOB4SI 12 pF 3225 | C9009 | 1 | 0 | 0 | 1 | Y2 | **VERIFY** pins, direction and the 12 pF rating |
| SN74AHCT1G125DBVR | C7484 | 1 | 0 | 1 | 0 | U2 | Pins: SHEET, direction seen in the preview (Standard assembly quote) |
| AT32F405RCT7-7 | C19674180 | 1 | 0 | 1 | 0 | U1 | Pins: SHEET, direction seen in the preview. **VERIFY stock** just before ordering: only 76 seen. The boards are useless without it |
| CH585F QFN-32 | C42381475 | 1 | 0 | 0 | 1 | U11 | Pins and middle pad: SHEET. **VERIFY** direction, the update over the slow USB pins, and the radio test with two receivers before the main board is ordered |
| MSK12C02 slide switch | C431540 | 1 | 0 | 0 | 0 | SW3 | **VERIFY** drawing against the datasheet. Its place depends on the knob opening (measuring.md D3) |
| SM14B-GHS-TB(LF)(SN) | C265343 | 1 | 1 | 0 | 0 | J2 | **VERIFY** drawing, direction, and free height under the PCB (measuring.md D4) |
| TPS61023DRLR | C919459 | 1 | 0 | 0 | 0 | U10 | Pins: SHEET. **VERIFY** direction |
| TPS63000DRCR | C24966 | 1 | 0 | 0 | 0 | U7 | Pins: SHEET. **VERIFY** direction, and the 0.3 mm holes in its middle pad with the factory |
| BSMD1206-200-6V 1206: holds 2 A | C883134 | 0 | 1 | 0 | 0 |  | Holds 2 A. **VERIFY** size against the datasheet |
| BSMD0805-050-24V 0805 | C910822 | 0 | 0 | 1 | 0 |  | Test board only |
| SMF6.0A SOD-123FL | C708002 | 0 | 1 | 0 | 0 |  | **VERIFY** direction: the band must face VBUS |
| TPD4E05U06DQAR | C138714 | 0 | 1 | 0 | 0 |  | **VERIFY** direction |
| TYPE-C-31-M-12 | C165948 | 0 | 1 | 1 | 1 |  | Pins: SHEET, direction seen |
| USBLC6-2SC6 | C7519 | 0 | 0 | 1 | 1 |  | Pins: SHEET, direction seen |
| XY-S2B-PH-SM4-TB: battery plug type not known yet | C54582899 | 0 | 2 | 0 | 0 |  | **Placeholder**: battery plug type and polarity unknown (measuring.md C) |
| KT-0603R | C2286 | 0 | 0 | 1 | 1 |  | Direction seen |

## Resistors and capacitors

The direction does not matter. No open checks apart from stock.

| Value | JLCPCB | Part | Main | USB-C | Test | Receiver | Places on the main board |
|---|---|---|---|---|---|---|---|
| 100nF | C1525 | CL05B104KO5NNNC 0402 | 203 | 1 | 17 | 2 | C1 to C3 C5 C9 to C10 C21 to C32 C48 C60 C63 to C65 C101 to C190 C301 to C390 |
| 3.3k | C25890 | 0402WGF3301TCE | 93 | 0 | 5 | 1 | R2 R41 to R42 R101 to R190 |
| 100k | C25741 | 0402WGF1003TCE | 18 | 0 | 5 | 0 | R3 R31 to R40 R43 to R47 R54 R56 |
| 100 | C25076 | 0402WGF1000TCE | 7 | 0 | 1 | 0 | R21 to R26 R51 |
| 10uF | C19702 | CL10A106KP8NNNC 0603 | 7 | 0 | 3 | 0 | C41 to C45 C47 C56 |
| 1M | C26083 | 0402WGF1004TCE | 7 | 0 | 0 | 0 | R49 to R50 R52 R59 to R62 |
| 1uF | C52923 | CL05A105KA5NQNC 0402 | 7 | 1 | 3 | 3 | C6 C52 C54 C61 C82 to C84 |
| 22uF | C45783 | CL21A226MAQNNNE 0805 25 V | 5 | 0 | 0 | 0 | C46 C50 to C51 C57 to C58 |
| 4.7uF | C19666 | CL10A475KO8NNNC 0603 | 4 | 0 | 1 | 1 | C4 C53 C55 C59 |
| 1 | C22936 | 0603WAF100KT5E 0603 | 2 | 0 | 0 | 0 | R81 to R82 |
| 10k | C25744 | 0402WGF1002TCE | 2 | 0 | 2 | 0 | R57 to R58 |
| 150k | C25755 | 0402WGF1503TCE | 2 | 0 | 0 | 0 | R48 R53 |
| 30pF | C1570 | 0402CG300J500NT | 2 | 0 | 2 | 0 | C7 to C8 |
| 0 | C17168 | 0402WGF0000TCE | 1 | 0 | 0 | 1 | R80 |
| 12k 1% | C25752 | 0402WGF1202TCE | 1 | 0 | 1 | 0 | R1 |
| 2.2pF | C1559 | 0402CG2R2C500NT | 1 | 0 | 0 | 0 | C49 |
| 2.2uF | C12530 | CL05A225MQ5NSNC 0402 | 1 | 0 | 0 | 1 | C62 |
| 750k | C122545 | 0402WGF7503TCE | 1 | 0 | 0 | 0 | R55 |
| 22 | C25092 | 0402WGF220JTCE | 0 | 0 | 0 | 2 |  |
| 220pF | C1530 | 0402B221K500NT | 0 | 0 | 1 | 0 |  |
| 5.1k | C25905 | 0402WGF5101TCE | 0 | 2 | 3 | 2 |  |

## In the drawings without a part number (not fitted by the factory)

- main board: J1, DEBUG
- main board: AE1, 2.4GHz
- main board: C80, tune
- main board: C81, tune
- main board: TP1, BOOT
- main board: TP2, GND
- main board: TP3, D+
- main board: TP4, D-
- USB-C board: H1, M2
- USB-C board: H2, M2
- USB-C board: H3, M2
- USB-C board: H4, M2
- test board: H1, M2
- test board: H2, M2
- test board: H3, M2
- test board: H4, M2
- test board: J2, DEBUG
- test board: TP1, HE1
- test board: TP2, HE2
- test board: TP3, HE3
- test board: TP4, HE4
- test board: TP5, ADC
- test board: TP6, GROUP0
- test board: TP7, GND
- receiver board: AE1, 2.4GHz
- receiver board: C8, tune
- receiver board: C9, tune
- receiver board: H1, M2
- receiver board: H2, M2
- receiver board: TP1, GND
- receiver board: TP2, +3.3V
- receiver board: TP3, RX
- receiver board: TP4, TX
- receiver board: TP5, RESET
- receiver board: TP6, DEBUG_1
- receiver board: TP7, DEBUG_2

## Not in the drawings yet

Screen socket, bottom and corner lights, 3 indicator lights, a case for the receiver, the 14-wire cable (JST GHR-14V housings with crimped wires, two of
them; **VERIFY** that a ready-made cable of the right length exists), switches, stabilisers and the knob's encoder (kept from the stock keyboard).
