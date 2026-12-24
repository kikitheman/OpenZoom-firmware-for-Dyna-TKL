# Layout rules and pre-order checklist

For the main board (`kicad/main-board`). Tags as in [spec.md](spec.md). "Checked by": the script that fails when the rule is broken.

## 1. Rules

| # | Rule | Value | Why | Checked by |
|---|---|---|---|---|
| 1 | Layers | parts and wires below, ground on 1, 3 and 4, 3.3 V for the sensors on 2 | every wire has ground close to it | - |
| 2 | Wire, gap, via | 0.15 mm, 0.13 mm, 0.5 / 0.3 mm | above JLCPCB's 4-layer minimum, no extra cost. VERIFY in the quote | `check_layout.py` |
| 3 | Sensor position | 2.85 mm beside the key centre | the socket's holes are in the middle. **VERIFY with the test board** | `main_board_pcb.py` |
| 4 | Same place and same angle for every sensor | all 90 | same reading for the same travel | `main_board_pcb.py` |
| 5 | 3.3 kΩ resistor between sensor and socket contact | every key | a mechanical switch shorts the line to ground | `tests/zoom_dyna_he` |
| 6 | 100 nF at each sensor and at each light | within 3 mm | switched on and off thousands of times a second | - |
| 7 | Shared light supply | 5 mm or more from every sensor | its current makes a magnetic field | strips in `main_board_pcb.py` |
| 8 | Light supply strips | 2 mm wide or more, no rows of vias across them | at 0.87 mm a few vias cut one strip in two (found and fixed 2026-12-22) | `main_board_pcb.py`, `check_layout.py` |
| 9 | No steel, coil or magnet near a sensor | coils L1 and L2 in the strip above the number row | they bend or add to the field. VERIFY: reading of the nearest keys with lights and charger on | - |
| 10 | Power converters | capacitors at the chip's pins, short wide copper, ground joined next to the chip | large currents that switch quickly | read against the datasheets |
| 11 | Middle pads of chargers, 3.8 V converter and radio chip | vias to ground | heat | - |
| 12 | USB pair | 90 Ω, side by side, over unbroken ground | 480 Mbit/s | width CALC; VERIFY with JLCPCB's calculator for the ordered layer stack |
| 13 | Antenna | board edge, upright, no copper on any layer in x 108.55 to 116, y 127.5 to 133.4 and x 108.55 to 119, y 133.4 to 143.5 | copper detunes it | rule area, `check_layout.py` |
| 14 | Antenna wire | 50 Ω (about 52 Ω CALC), ground beside it, empty places C80, C81 and 0 Ω R80 for tuning | tuned after measuring | - |
| 15 | Parts under the board | height below the free height to foam and cells | VERIFY: measuring.md A7 and D4 | - |
| 16 | Board shape | tabs, wing and the steps between the tabs hold no copper, wires or parts | the case grips there | limits in `main_board_pcb.py` |

| 17 | Flex cuts | 1.5 mm wide, round ends, wires 0.35 mm and copper areas 0.3 mm away, no part closer than 1 mm | the factory asks for 1.0 mm, round ends and 0.2 mm, and mills to ±0.2 mm | `check_layout.py`, `check_flex.py` |

## 2. Before the outline is final

These need the owner's measurements. Until then the shape is a drawing from photos (about ±0.2 mm) and **must not be ordered**.

- [ ] Confirm `scripts/outline.py`: length, width, one tab, distances between tabs, wing, loose holes (measuring.md A2 to A4)
- [ ] Screen cut-out and what the 8 pins press on (A5, B)
- [ ] Gap plate to PCB: switches need about 3.5 mm with a 1.5 mm plate, "about 1 mm" was reported (A6)
- [ ] Free height under the PCB, above all at the cable socket (A7, D4)
- [ ] Knob pads and opening, then the place of power switch SW3 (D1, D3)
- [ ] Corner lights (D5) and the 3 indicator lights

## 3. Before the main board is ordered

Because the order is planned for about two years from now, first:
- [ ] Are all chips still made and in stock? Above all sensor, main chip and radio chip
- [ ] Do newer clicky magnetic switches fit the socket and the sensor's place?
- [ ] Factory limits and prices read again

Test board first:
- [ ] A reading does not change when the board bends. The test board has a flex cut between its two rows of keys, as on the main board. Keys up, start `tools/he_test.py live`, then press hard on the plate beside a key without touching a key. Compare the change with the full travel of the key
- [ ] Every wanted switch reads cleanly over its full travel, at 2.85 mm beside the centre and through 1.6 mm
- [ ] Neighbour keys do not trip each other
- [ ] Sensor is ready after 60 µs, multiplexer settled after 6 µs (the values the firmware uses)
- [ ] 100 pF at the multiplexer input: fit or leave off
- [ ] A mechanical switch works in the same socket and does no harm

Radio, with two receivers (one plays the keyboard, wired to a serial port at its test pads):
- [ ] CH585F answers over the serial line and reaches the other receiver
- [ ] Update over USB with the button held, and the fast USB with R3 and R4 fitted
- [ ] Lost packets, reports per second, delay and range measured, also with a metal plate where the case would be
- [ ] Antenna tuning parts R1, C8, C9 settled; the same values then go to the main board (R80, C80, C81)

Files:
- [ ] `check_layout.py` in a new folder: 0 everywhere, except the changed drill of U7 under "other"
- [ ] KiCad's drawing check: only the known open lines (knob, screen)
- [ ] `tests/zoom_dyna_he/run.py` with a fresh netlist: ALL OK
- [ ] `check_cable.py`: both ends of the cable agree
- [ ] `make_bom.py` run again; every VERIFY in [bom.md](bom.md) closed
- [ ] Printed 1:1 on paper and laid on the stock PCB and in the case

At JLCPCB, before paying (the owner orders, never a script):
- [ ] 4 layers, 1.6 mm, layer stack as used for the USB and antenna widths
- [ ] Direction of every chip, light, socket, diode and switch in the placement preview
- [ ] Stock of the main chip (76 seen), sensors (254 seen, 90 per board) and radio chip
- [ ] Holes in the middle pad of U7: accepted as they are, or filled (extra cost)
- [ ] Coupons (spec section 10)

## 4. First power-on

1. No batteries, no switches fitted. Measure the supplies to ground for shorts.
2. USB from a supply limited to 100 mA. Check 3.8 V and both 3.3 V.
3. Chip appears as a USB bootloader. Only then load firmware built for this board.
4. Sensors, then lights at the lowest brightness, then one charger with a cell of measured polarity.
5. Feel for heat at the chargers and coils after 10 minutes.

## 5. Flex cuts

18 slots, up to 109 mm long, in the four gaps from the number row down to the bottom row (`FLEX` in `scripts/outline.py`). They make typing softer. The stock board has none.

- **Effect (CALC, `scripts/flex_calc.py`):** the bare board bends 1.9 to 2.5 times as far under the three letter rows (up to 3.5 times at single keys), 1.7 times under the number row and 1.1 to 1.2 times under the F row and the bottom row. The plate and the switches make the whole keyboard stiffer, so the difference you feel is smaller. VERIFY on the real board.
- **Gaps between the slots** carry the wires and the strength. They stand in different places from row to row. The multiplexers sit in them or outside the slots (`MUX` in `scripts/main_board_pcb.py`).
- **Other patterns compared (CALC, letter keys in the middle of the board, 1.0 = no cuts):** 24 shorter slots 1.8; the same plus a cut beside each letter key 1.9, or 2.5 when those cuts join the slots; one unbroken slot per row 11. Cuts that join would cut the light supply into pieces. An unbroken slot sends every wire round its ends, and lets the sensors move most.
- **No cuts** between F row and number row (chip, coils, chargers, large capacitors) and at the radio: bending cracks large ceramic capacitors. The 100 nF ones near the slots are small (0402), but not free of that risk.
- **Risk for the sensors:** a reading depends on the distance between the magnet and the sensor. The switch sits in a socket on the same board, so both should move together, but nobody has measured that here. VERIFY with the test board, which has the same cut (`SLOT` in `scripts/test_board_pcb.py`). It is smaller and held at four corners, so it bends less than the main board: press harder.
- **Factory (JLCPCB's capability page, read 2026-12-23):** slots of 1.0 mm or wider, round ends, copper 0.2 mm away, ±0.2 mm. It says nothing about many slots, their cost, or fitting parts on such a board. Ask before ordering.
