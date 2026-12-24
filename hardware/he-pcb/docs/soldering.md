# Soldering the test board by hand

For `kicad/test-board-hand`. Nobody has built this board yet, so go step by step and measure in between.

## Tools

- Soldering iron with temperature control, a fine chisel or bevel tip (1 to 2 mm), about 330 °C with leaded and 360 °C with lead-free solder
- Thin solder (0.5 mm or less), plenty of flux gel, copper braid, fine tweezers
- Magnifier or a phone macro lens. The sensors are 1.1 x 1.4 mm
- Multimeter

## Parts

`order/test-board-hand/shopping-tme.csv` is the list for TME, `shopping-lcsc.csv` the four parts TME does not have. Both include spares.
If something is sold out at TME, any brand with the same value, size and kind will do for resistors and capacitors.

Left empty: the key lights and what belongs to them (D1 to D4, U7, C24 to C28, R17). The test works without them.
The key sockets SW11 to SW14 are only needed for mechanical switches. Magnetic switches have no contacts and are held by the plate.

## Order of work

All parts go on the underside, the side with the part names, except the crystal and the pin header.

1. **Sensors U11 to U14**, while the board is still flat and empty. Practise on a spare first.
   - Put a very thin layer of solder on the four pads and wipe the rest off with braid. The four must be equally flat.
   - Add flux. Put the sensor in the middle. Pin 1 of the chip goes to the printed dot.
   - Hold it down with the tweezers and touch the end of one long pad for about a second, until the solder runs under the chip. Then the pad diagonally across, then the other two.
   - The middle of the chip has no joint on purpose. Four thin joints alone hold it, so do not push on it later.
   - Measure: no short between the two still empty pads of C15, C16, C18 and C20.
2. **Main chip U4**: line up all four sides, pin 1 at the printed triangle, fix two corners, then drag solder along each side with much flux. Remove bridges with braid.
3. **U5, U6, U1, U2, U3** in the same way, pin 1 at the triangle.
4. **USB socket J1**: small contacts first, then the four legs of the shell.
5. **0603 parts beside the sensors** (R6 to R9, C15 to C20), then all 0805 parts. D5: its minus side goes to the ground pad, the one towards the lower board edge (J2).
6. **Buttons SW1 and SW2**, and the key sockets SW11 to SW14 if you want to try mechanical switches.
7. **Crystal Y1** from the top side, soldered on the underside. J2 only if you need the debug pins.

## Before the first USB cable

Measure resistance to ground (TP7), without power. None of these may be near 0 ohm:

| Where | Net |
|---|---|
| F1, both ends | USB 5 V |
| C4, the pad that is not ground | 3.3 V for the main chip |
| C5, the pad that is not ground | 3.3 V for the sensors |

Then plug it into a USB port of a hub or a charger you can spare. D5 must light up, and C4 and C5 must read 3.2 to 3.4 V. If something gets hot, unplug at once.

## Firmware

1. **Unplug the Zoom Dyna first.** Both use the same chip and look the same while flashing.
2. Plug the board into the PC, hold SW2 (BOOT), press and release SW1 (RESET), let go of SW2. It should appear as USB device `2E3C:DF11`.
3. Flash as described in [he_test](../../../firmware/qmk/keyboards/openzoom/he_test/readme.md).
4. `tools/he_test.py report` with no key pressed, then `tools/he_test.py live` while you press keys.

| Problem | Look at |
|---|---|
| `2E3C:DF11` does not appear | U4 pins 33 to 36, U1, J1, R4 (12k), Y1, C12, C13 |
| One key shows 0 V or 3.3 V all the time | that sensor's four joints, its 3.3k resistor (R6 to R9) |
| Two keys behave the same | bridge at U5 or U6 |
