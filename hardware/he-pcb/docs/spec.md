# Zoom TKL Dyna Hall Effect PCB: spec

Draft 17, 2026-12-22. Nothing here has been built or tested. The test board and drafts of the USB-C board and the main board are laid out
(section 10). Rules and the checklist before ordering: [layout-rules.md](layout-rules.md). Parts: [bom.md](bom.md).

Tags:
- **HW**: seen working on the stock keyboard (see [docs/hardware.md](../../../docs/hardware.md)).
- **OWNER**: decided or stated by the owner.
- **PART**: from a distributor page or datasheet excerpt read on 2026-12-22.
- **SHEET**: read in the maker's own datasheet on 2026-12-22.
- **BOARD**: read in the files or notes of another project's keyboard; section 4 lists them. Not tested by us.
- **MODEL**: read from a 3D model of an older Zoom TKL that the owner supplied. Not the Dyna; comparison only.
- **PHOTO**: worked out from the owner's photos using the key spacing. Accurate to about 1 mm at best.
- **CALC**: arithmetic from other values here.
- **ASSUMED**: a design choice or recollection that still needs a check.
- **PROPOSED**: suggested, waiting for the owner.
- **VERIFY**: must be checked before the schematic is frozen.

## 1. Goal

A drop-in Hall Effect replacement for the stock PCB (`WQ301A1UBTG2 V2.0`), plus a small USB-C board. (OWNER)

| Item | Decision | Tag |
|---|---|---|
| Case, plate, screen module, batteries | Stock parts are reused | OWNER |
| Layout | ISO, split spacebar | OWNER |
| Right Shift, Backspace | One key each, not split | OWNER |
| Main chip | AT32F405RCT7-7 | OWNER |
| Radio | WCH CH585F on the board, and our own CH585F receiver with a USB-C socket; the original receiver will not work | OWNER |
| Knob and screen | Removable, as now: the knob can be swapped for 1 key and the screen for 2 keys | OWNER |
| Power switch | Physical slide switch, reached by pulling off the knob (section 5) | PROPOSED, position to be checked |
| Corner lights | LEDs directly on the main board if there is space | OWNER |
| Sensors | TMAG5253, one per key, read through TMUX1208 multiplexers | OWNER |
| Switches | Every key takes a magnetic switch or a normal MX-style mechanical switch, 3-pin or 5-pin, in a hot-swap socket | OWNER |
| Key lights | One individually addressable LED per key, as on the stock board | OWNER |
| Assembly | All parts fitted by the factory (JLCPCB) | OWNER |
| Board thickness | 1.6 mm | OWNER |
| Layers | 4 | ASSUMED |
| Flex cuts | Yes, slots between the key rows ([layout-rules.md](layout-rules.md) section 5). Changed 2026-12-23, before: none | OWNER |
| Goal | A real board, to be ordered in about two years (around the end of 2028) | OWNER |

## 2. Key channels

The matrix has 93 cells. One is the knob press, and two are only used by the split Right Shift and split Backspace.
That leaves **90 sensors**, including the 2 keys under the screen and the 1 key under the knob. (CALC from `via.json`)

The stock key matrix uses eight pins that can also read analog signals (QMK `analog.c`):

| Mux | MCU pin | ADC input |
|---|---|---|
| M0 to M3 | PC0, PC1, PC2, PC3 | IN10 to IN13 |
| M4, M5 | PC4, PC5 | IN14, IN15 |
| not used for this | PB0, PB1 | IN8, IN9 |

The 90 sensors reach PC0 to PC5 through 12 multiplexers, two per input (option A, section 4).

## 3. MCU pins

Unchanged, so the existing firmware for these can be kept:

| Function | Pins | Tag |
|---|---|---|
| Radio serial, reset | PA2 TX, PA3 RX, PC14 | HW |
| Screen serial | PB6 TX, PB4 RX | HW |
| Screen control, role unknown | PA4, PA11, PC15 | HW |
| Key lights: data, supply switch | PB8, PA1 | HW |
| Knob | PC10, PA15 | HW |
| Charging, USB power present | PA0, PA9 | HW |
| Debug | PA13, PA14 | public datasheet |
| USB High Speed | pins 34 (D-) and 35 (D+), 12 kΩ 1 % on pin 33 | SHEET |

Freed by removing the key matrix, besides the analog pins (14):
PB12, PD2, PC13, PB7, PB3, PC12, PC11, PF7, PF6, PA8, PC9, PC8, PC7, PC6.

| New function | Pins |
|---|---|
| Multiplexer address | PC6, PC7, PC8 |
| Multiplexer enable, A and B | PC9, PC11 |
| Sensor groups 0 to 7, switched directly by the chip | PB0, PB1, PB2, PB5, PB9, PB10, PB12, PB13 |
| Knob press | PD2 |
| Radio debug lines, to update the radio from the keyboard | PB3, PB7 |
| Charger 1 off, charger 2 on | PA8, PF6 |
| How much current the USB port offers (CC1, CC2) | PA5, PA6 |
| Free | PA7, PA10, PA12, PC12, PC13, PF4, PF5, PF7 |

Earlier drafts used a shift register for the groups. It is not needed: our own board has enough free pins, and one port write
switches all groups at once.

All 64 pin numbers: Artery datasheet v2.02, and 62 of them compared by script with the built HE60 board, no differences. (SHEET, BOARD)

**Another chip?** No reason found (2026-12-23). The AT32F405 is a Cortex-M4 with 216 MHz, 102 KB of memory and USB High Speed (SHEET), a class above the
Cortex-M3 chips in many QMK boards. Scan speed is limited by the sensors' wake-up time and the current budget, not by the chip.

## 4. Sensing

**Option A is chosen: TMAG5253 with TMUX1208 multiplexers. (OWNER, 2026-12-22)** The tables below were made for a sensor at the
key centre. Hot-swap sockets move it: see "Switch fit". Section 4 of the earlier drafts was wrong: it gave the DRV5055 as 2 to 4 mA and 70 µs wake-up. Older
datasheets say up to 10 mA and up to 330 µs.

### Sensors compared (3.3 V)

| | TMAG5253BA3 | MT9102ET | DRV5055A3 |
|---|---|---|---|
| Current each, typical / maximum | 2.6 / 5 mA | 6 / 7 mA | 6 / 10 mA (2021 and 2025 sheets), 2 / 4 mA (June 2026 sheet) |
| Own on/off pin | yes, 8 nA when off, output disconnects | no | no |
| Wake-up, typical / maximum | 20 / 45 µs | up to 30 µs | 175 / 330 µs (older sheets); new value not readable in our copy |
| Range | ±80 mT | ±85 mT | ±88 mT |
| Output | 15 mV/mT ±15 % | 16 mV/mT ±7 % | 15 mV/mT |
| Bandwidth | 15 kHz | 30 kHz | 20 kHz |
| Both magnet directions | yes | yes | yes |
| Package | X2SON-4, 1.1 x 1.4 mm, no legs | SOT-23 | SOT-23 |
| JLCPCB | C22401868, 4883 in stock, $0.64 to $0.39 | C5447698, **0 in stock** | C266128, 9552 in stock, $0.65 to $0.33 |

Electrical values: SHEET (TI SBASAI5F, MagnTek MT910X 2.1, TI SBAS640B/C and the Q1 sheet). Stock: PART. Wake-up time means
"within 5 % of the final value"; the time needed for key accuracy is longer and must be measured (VERIFY).

MT9102ET and DRV5055 share one pinout. TMAG5253 needs its own footprint.

### Boards studied

| Board | What it shows |
|---|---|
| [HE60](https://github.com/peppapighs/HE60) (GPL-3.0) | Same MCU as ours, 69 sensors, MT9102ET, nine 8-way multiplexers, always on. The author also used GH39FKSW, SS39ET and DRV5055A3 |
| [wish40-he](https://github.com/chcbaram/wish-he) (MIT) | 42 x TMAG5253BA3 with TMUX1308A multiplexers, sensors underneath, 1.6 mm board. Built and measured |
| [he-piantor-42](https://github.com/ihsinoky/he-piantor-42) | Study for a battery keyboard: picks TMAG5253BA3 and switches it by its on/off pin. Only a study |
| [Keychron HE firmware](https://github.com/Keychron/qmk_firmware/tree/2025q3) | Wireless product: selects columns, waits 40 µs, reads 6 inputs; the whole matrix can be switched off. Sensor type unknown |
| [wireless-he-macropad](https://github.com/mcskny/wireless-he-macropad) (GPL-3.0) | Wireless, DRV5055A4 on a switched supply, plus a separate wake sensor per key |
| kbhe 75HE, 65HE, Flux60-HS, dboard, Zellia80-HE, Shego75HE, ember, Wooting 80HE | Same principle: one linear sensor per key and 8 to 32-way multiplexers |

No code or drawing is copied from any of them.

### What wish40-he measured (GEON Raw HE switch, 1.6 mm board, one key)

| | Field |
|---|---|
| Key at rest | 4.7 mT |
| Key at the bottom | about 56 mT |

- A pressed key changes its direct neighbours slightly, in the release direction.
- 820 pF at the sensor output made one reading leak into the next. Its author plans 100 pF; not yet confirmed.

### Magnet strength on our board

Makers publish the field for a 1.2 mm board. Ours is 1.6 mm, so the field is weaker. (CALC, simple magnet model)

| Switch | Published, at the bottom | On 1.6 mm, estimated |
|---|---|---|
| Gateron KS-20 (strongest found) | 90.5 ±8 mT | 67 to 69 mT, up to 75 mT with tolerance |
| Gateron Magnetic Fox | 80 ±8 mT | 62 to 63 mT, up to 69 mT |
| Gateron Jade Pro | 70 ±3 mT | 54 to 55 mT, up to 57 mT |

A ±80 mT sensor covers these. The model assumes the sensor chip sits at the same depth as in the maker's test.

### Options

| | A (chosen) | B | C | D |
|---|---|---|---|---|
| Sensor | TMAG5253BA3 | TMAG5253BA3 | MT9102ET | DRV5055A3 |
| Reading | 12 x TMUX1208 (8-way) on 6 inputs | no multiplexers: 12 groups share 8 inputs | multiplexers | multiplexers |
| Saving power | on/off pin per group | on/off pin per group | extra supply switches | extra supply switches |
| All 90 on, typical / maximum | 234 / 450 mA | not possible | 540 / 630 mA | 540 / 900 mA, or 180 / 360 mA with new parts |
| Fast mode, full scans per second | about 8000, half the sensors on: 125 / 240 mA | about 1600, 8 on: 21 / 40 mA | about 2000, one group on: 48 / 56 mA | about 250 with older parts, one group on |
| Battery mode | about 2200, 12 on: 31 / 60 mA | same as above | same as above | same as above |
| Shown working | sensor and multiplexing: wish40-he. Switching groups: not found in a built keyboard | shared outputs: TI datasheet only | on our MCU: HE60, always on | several boards, always on |

All rates and currents: CALC, sensors only, using the maximum wake-up time for A and B.

- A: TMUX1208 is C494728, 17251 in stock, 9 Ω typical and 15 Ω maximum at 3.3 V. (SHEET, PART) HE60's SN74LV4051A
  (C7793, 18384 in stock) allows up to 190 Ω.
- A: the sensor supply stays on, so the 100 nF capacitor at each sensor is not recharged at every scan. In C and D it is:
  about 60 mA extra at 2000 scans per second. (CALC)
- A and B: the package has no legs, so hand repair is hard. Factory yield is unknown.
- B: one faulty sensor can disturb every key on its line.
- HE60's always-on method does not fit our board: 90 MT9102ET alone need more than USB's 500 mA.

**USB current limit:** the stock board asks for 500 mA. All sensors, key lights and charging together can exceed that, so
the firmware must budget it and slow charging down first.

**Lights and sensors:** Wooting 80HE owners measured that sending data to the LEDs disturbs the sensor readings. LED data is sent
between scans. (BOARD, [openwoot](https://github.com/Mewski/openwoot))

**Converter:** libhmk reads HE60 on our MCU at a 27 MHz converter clock. (BOARD) The datasheet allows up to 28 MHz. (SHEET)

### Still unknown about sensors
- Glorious Raptor HE: no published magnet strength or direction. Glorious sells it for the GMMK 3 HE only. "Geon Raptor HE" is
  a different switch.
- Glorious Panda HE: one report says it only works on Glorious and Keychron boards. Cause unknown.
- How long the TMAG5253 needs after switching on before it is accurate enough for a 0.1 mm setting.
- Which DRV5055 generation JLCPCB ships.

**Firmware per key:** rest value, bottom value, direction, actuation point, rapid trigger distances. 90 keys at 12 bytes is
about 1.1 KB. The current settings area is already full, so calibration needs its own flash sectors.

### Knob and screen positions (owner photo, 2026-12-22)
- The knob is a removable part. Under it is a normal key position, which already counts as one of the 90 sensors. (OWNER)
- Around that position are **5 gold contact pads**, 3 on the left and 2 on the right. (ASSUMED: 3 for turning, 2 for
  pressing) A maker's photo of a similar Zoom, supplied by the owner, shows the knob part from below: a clear housing the size of a
  key switch with 5 gold spring contacts, 3 on one side and 2 on the other. That fits the 5 pads. (PHOTO)
- The owner calls it a potentiometer. The stock keyboard reads it as a rotary encoder on two pins (PC10, PA15), and that works. (HW)
- The new board copies the pads and holes at the same place, with gold plating. No new knob part is needed.
- Pad size, position and function: VERIFY.
- The firmware must ignore a sensor that has no switch above it, or the screen and knob positions could type by themselves.

### Switch fit
Every key takes both kinds of switch. (OWNER) The Glorious GMMK 3 HE does the same: Kailh sockets, sensor off centre.
([TechPowerUp](https://www.techpowerup.com/review/glorious-gmmk-3-pro-he-wireless-keyboard/3.html))

- **Socket:** CPG151101S11 type, C41430893, on the underside, contacts on the north side as on the stock board. (PART, PHOTO)
  Dimensions: [marbastlib](https://github.com/ebastler/marbastlib) (CERN-OHL-P-2.0), not measured by us.
- **Holes:** 4.0 mm in the centre, 1.75 mm at 5.08 mm left and right. The side holes serve 5-pin mechanical switches and the two
  posts of magnetic switches (Gateron drawing: 1.70 ±0.05 mm). A magnetic switch does not use the contacts.
- **Sensor position:** the centre hole is needed by the post of every mechanical switch, so the sensor sits **2.85 mm to the
  right** of the centre, on the underside. No socket part or light is there.
- **Signal beside the centre:** (CALC, simple magnet model)

| Switch | At the centre, bottom | 2.85 mm beside, bottom | Smallest change per 0.1 mm of travel, before / now |
|---|---|---|---|
| Gateron KS-20 | 67 to 69 mT | 20 mT | 0.32 / 0.18 mT |
| Gateron Magnetic Fox | 62 to 63 mT | 25 to 26 mT | 0.36 / 0.21 mT |
| Gateron Jade Pro | 54 to 55 mT | 20 to 21 mT | 0.38 / 0.21 mT |

- **Sensor version:** BA2 (±40 mT, 30 mV/mT) instead of BA3. Its noise is 4.6 mV peak to peak, and 0.1 mm of travel at the top is
  about 5.5 to 6.5 mV. (SHEET, CALC) So 0.1 mm steps need averaging, and precision is roughly two thirds of a centred sensor.
- **Neighbour keys:** pressing the key on the right side changes a sensor by up to 0.4 mT, like about 0.2 mm of travel. (CALC) The
  firmware has to subtract it.
- **BA2 stock:** C35414983, 254 pieces, $0.80 each. A keyboard needs 90. (PART) A web search showed 2850 and 4536 at DigiKey; not
  confirmed on the live page.
- **Alternatives for this position:** BA3 (4883 in stock) fits the same pads with half the output per mT, so it is the backup. BA1
  ends at ±20 mT and would clip. DRV5055A2 (C266131, 8621) and MT9103ET (C5447699, 15008) have a fitting range but come in SOT-23:
  with that size the middle of the sensor is at least about 3.7 mm from the key centre, where the calculated KS-20 signal no longer
  falls steadily. They also have no on/off pin. (PART, SHEET, CALC)
- The calculated signal still falls steadily up to 3.15 mm for all three switches, so 2.85 mm leaves 0.3 mm for tolerances. (CALC)
- **Mechanical switches:** the switch contact pulls the key's line to 0 V. A 3.3 kΩ resistor behind the sensor keeps the sensor
  within its 1 mA limit. The sensor alone stays above 0 V, so the firmware can tell both apart, and all keys can be pressed at once.
  Such a key is plain on/off: no adjustable actuation point and no rapid trigger.
- **Contact voltage:** the socket's maker states at least 2 V and 10 µA. With the sensor on, a contact would see only about
  1.65 V. So the firmware reads the contacts with the sensors off: a switched-off TMAG5253 lets go of its output, and the chip's
  own pull-up (65 to 130 kΩ) puts about 3.3 V and 25 to 50 µA on the contact. No extra parts. (SHEET, CALC) The test firmware
  does this in every scan. The time it costs on 90 keys is about 0.6 ms per pass (CALC), so the main board cannot do it 8000 times
  per second; the 0 V reading with the sensor on stays available as the fast one.
- The resistor slows each reading: about 6 µs to settle. (CALC) Two readings then fill 13 of the 15 µs per group, so the 8000
  scans per second have little margin. The test board measures this.
- **Light:** SK6812MINI-E on the south side, 5.08 mm from the centre, shining up through a slot, as on the stock board. (PHOTO)
- **Do the lights disturb the sensors?** Not noticeably on the test board, by calculation. Not measured.
  - Magnetic field of the light wiring: at most 0.012 mT = 0.4 mV at any sensor, with all four lights at full white (36 mA each, SHEET)
    and every track adding up. The sensor's own noise is 4.6 mV, 0.1 mm of travel is 5.5 mV. (CALC)
  - Distance: Zellia80-HE and MoonBoard use the same light type 5.06 mm from each sensor. Ours is 5.82 mm. Both also run the
    lights from 5 V and the sensors from 3.3 V, as we do. (BOARD)
  - Supply: [Wooting](https://wooting.io/post/hall-effect-vs-tmr-pause-the-funeral) names RGB as one of three noise sources, but
    blames unstable USB power more often. Our sensors have their own 3.3 V regulator.
  - Warmth: the resting level may drift up to 25 mV between 25 and 85 °C (SHEET), so about 4 mV for 10 °C, close to 0.1 mm. (CALC)
    This is the largest effect. The keyboard firmware must follow the resting level slowly.
  - Not known: whether the light's metal legs are magnetic (no source names the metal). They do not move, so calibration removes it.
  - Rule for the main board: a track gives about 0.2 mT per ampere at 1 mm, falling with distance. (CALC) The shared light supply
    must stay at least 5 mm from every sensor, or run directly above its own return path.
- Switches whose magnet is off centre may read differently or not at all. (VERIFY per switch)
- **Magnet direction:** both kinds are sold. Gateron, Akko Astrolink and Kailh Mistral point north down, Kailh Flame south
  down. The firmware learns the direction of each key during calibration.
- "Every HE switch" cannot be promised. The test board checks the wanted switches first.

## 5. Power

- Two cells, 3.7 V, 4000 mAh each, own protection boards. (label photo)
- One charger per cell, UMW TP4056 (C725790). Its 3.3 kΩ resistor sets 364 mA, 400 mA at most with the chip's 10 % tolerance. (SHEET, CALC) Another maker's "TP4056" uses other
  resistor values, so only this part number may be fitted.
- Charger 1 is on when the chip is in reset or off; our firmware switches it off at the start until the port is known. Charger 2 is off until the firmware switches it on, because both together take up to 800 mA and a basic
  USB port gives 500 mA. The firmware reads the port's strength on CC1 and CC2 first.
- LM66200 picks the fuller cell, a second LM66200 picks USB over the cells. (SHEET) The LM66100 was rejected: it only blocks
  backward current above 0.5 to 1 A, so one cell could charge the other.
- TPS63000 makes 3.8 V from 3.0 to 5 V. Two TLV75733 make 3.3 V for the chips and a separate 3.3 V for the sensors, the same as on
  the test board, so its results carry over.
- **USB port strength:** (OWNER asked for USB 3 to draw more power) USB 3 is not needed for that, and the main chip has no USB 3. A USB-C port
  states what it can give (500 mA, 1.5 A or 3 A) on the CC pins, whatever the data speed. The board has the resistors for it, and the
  firmware charges at any time from 1.5 A up. Our limit is about 2 A (fuse, two cable contacts). On a USB-A port the CC pins always say 500 mA.
- **Charging from a 500 mA port:** a switch in the PC app, saved in the keyboard. (OWNER)
  - On (from the factory): the key lights go off, the sensors drop to one group at a time and 1000 scans per second, then charger 1 starts. When the
    cell is full or the cable is out, the lights come back. Charger 400 + sensors 34 + chips 60 = 494 mA at most. (CALC, VERIFY on hardware)
  - Off: the lights stay on and nothing charges there.
  - Cell B is not charged by any setting yet.
- Key lights get 5 V from a TPS61023, switched by PA1. A cell alone is too low for the lights when it runs down.
- All values: SHEET and CALC, nothing measured.
- **Power switch:** a slide switch on the **underside**, with its lever reaching into a small slot in the PCB. The slot sits
  inside the knob's opening in the plate, so pulling off the knob uncovers it. The case stays closed and nothing stands up
  into the foam.
  - Example part: SHOU HAN MSK12C02 (JLCPCB C431540), 8 x 2.8 mm, 1.4 mm high, lever 1.6 mm. (PART)
  - It switches the enable pin of the cell selector, not the full current.
  - Off: the keyboard still works on USB, and the batteries can still charge.
  - VERIFY: room for the slot between the gold pads and the edge of the opening, room for the switch body next to the
    sensor, and that the slot does not touch the knob or a key switch.
- **Charger control:** each cell has its own TP4056. Its pin 8 (CE) enables charging when high and stops it when low. (PART;
  datasheet copies give different threshold voltages, VERIFY for the exact part)
  - UMW datasheet: on above 1.3 V, off below 0.7 V. (SHEET)
  - Charger 1: pulled up to the USB supply, a small transistor driven by PA8 stops it. Charger 2: driven directly by PF6.
  - With the MCU in reset or being flashed, charger 1 keeps working.
  - The software can then stop at a chosen level, for example 80 %, and pause charging when USB current is short.
  - Software only adds an earlier stop. The TP4056 and the cells' own protection boards stay in charge of safety.
- PA0 stays low while either charger is charging. The radio module measures both cells and reports the lower one.

**Corner lights:** the stock board has four small light boards soldered on, about 3 mm high from the PCB. (OWNER) The new
board has the LEDs directly on its underside, fitted by the factory.
The LEDs sit lower than now, so the light may spread a little differently. The photos show 5 LEDs on each light board, but the firmware
addresses only 8 lights for the whole underside, so how they are wired is unknown (VERIFY).

## 6. USB-C board

The stock board is square with a screw hole in each corner. (OWNER) Ours keeps that and follows the owner's sketch: USB-C at the back,
cells left and right with the plugs going in from the sides, main board cable at the front.

| Ref | Part |
|---|---|
| 1 | USB-C connector, two 5.1 kΩ CC resistors, ESD part on D+, D- and CC, surge diode on VBUS, 2 A resettable fuse |
| 2, 3 | JST 2-pin, one per cell |
| 4 | JST wire connector to the main board (replaces the stock ribbon) |

Lines on connector 4 (14 contacts, JST GH 1.25 mm, C265343):

| Lines | Contacts |
|---|---|
| VBUS | 2 |
| Cell A +, cell B + | 2 + 2 |
| Ground | 4 |
| D+, D- | 1 + 1 |
| CC1, CC2 | 1 + 1 |

Order, contact 1 to 14: `BAT_A, GND, BAT_B, VBUS, CC2, GND, D+, D-, GND, CC1, VBUS, BAT_B, GND, BAT_A`. It is the same read backwards,
apart from D+/D- and CC1/CC2. A cable fitted or crimped the wrong way round stops USB but cannot short a cell. Both drawings take it
from `scripts/cable.py`; `scripts/check_cable.py` compares the finished drawings.

- **Taken from the [Unified Daughterboard C5](https://github.com/Unified-Daughterboard/UDB-C-JSH)** (MIT licence, credited in
  `THIRD_PARTY.md`): the USB socket, fuse size, SMF6.0A surge diode, TPD4E05U06 ESD part, CC resistors, and one screw that joins
  ground and case. Zellia80-HE and MoonBoard use the same family of board for their USB. (BOARD) Ours adds the cells and sends CC to the main board.
- The fuse holds 2 A. The board needs about 1.3 A (charging plus keyboard).
- **Plug-in spike:** the cable and the capacitors on VBUS can ring to 7 or 8 V when USB is plugged in, and the LM66200 stands 6 V.
  (CALC, SHEET) The SMF6.0A does not help here: it limits at about 10 V. A 1 Ω resistor in series with each charger's 10 µF capacitor
  brings it to 5.3 to 5.9 V with 0.2 Ω or more in the cable, up to 6.6 V with only 0.1 Ω and a long cable. Measure it on the first prototype.
- One GH contact carries 1 A. (PART) Each cell has two, so the firmware must keep a cell below 2 A.
- There is no protection against a cell plugged in backwards.
- The chargers sit on the main board, so the USB-C board stays simple.
- D+ and D- run at 480 Mbit/s: twisted pair, next to a ground wire, as short as the case allows. If High Speed is not
  stable over the wires, a ribbon cable or a USB-rated connector replaces the JST.
- Never plug in a cell before its polarity has been measured.

## 7. Radio

| | nRF52840 | CH582F (first choice) | CH585F (chosen) |
|---|---|---|---|
| In the keyboard | E73-2G4M08S1C module, $7.74 | bare chip, $1.11 for one | bare chip, $1.44 for one |
| Receiver | ready-made stick, about EUR 10 to 16 before VAT | our own small board | our own small board |
| USB of the receiver | Full Speed, 1000 reports per second | Full Speed, 1000 reports per second | High Speed, up to 8000 reports per second |
| JLCPCB stock | 236 | 8367 | 2065 |
| Bluetooth and 2.4 GHz | yes | yes | yes |
| Antenna | on the module, tuned by its maker | ours to design: more risk | ours to design: more risk |

Prices and stock: JLCPCB C356849, C3001175 and C42381475, distributor pages, 2026-12-22. (PART)

- **Why the CH585F:** the owner wants more than 1000 reports per second. The CH582F cannot do that over USB. The CH585 datasheet (V1.5) gives
  480 Mbit/s USB and "up to 8 kHz" reports in its 2.4 GHz mode. (SHEET) Both ends use it, so both radios are the same.
- **Link to the MCU:** same two pins as the stock module. The stock speed of 230400 baud is too slow for this: one key message takes 0.65 to 0.96 ms.
  The CH585F's serial port goes up to 9 Mbit/s (SHEET), so our firmware will run the line faster. The sensors are read about 6000 times per second,
  so 4000 reports per second carry new information. (CALC)
- **Parts around the chip:** crystal, coil and capacitors follow the datasheet. Middle pad: maker 2.7 ±0.2 mm, ours 2.65 mm. Antenna tuning parts:
  values after measurement. Antenna at the board edge, no copper under or beside it, away from the batteries and metal.
- **Receiver:** `kicad/receiver`, board 40.2 x 18.0 mm, 4 layers, with a USB-C socket so it can lie anywhere on a cable (OWNER), and two M2 holes.
  All parts are fitted by the factory. The PC sees a normal USB keyboard and needs no driver. The cable must be a data cable; a charge-only cable
  will not work.
- **One button:** pairing, or update over USB when held while plugging in. The chip's built-in update program most likely answers only on its slow
  USB pins, so these are joined to the socket through 22 ohm (R3, R4). **VERIFY** on the first board: the update, and that these parts do not
  disturb the fast USB. If the update fails, the debug pads remain.
- **Same radio circuit on both sides:** chip, coil, crystal, antenna line and antenna keep the main board's exact arrangement, and the layer stack is the
  same. Two receivers therefore replace the development boards: one plays the keyboard. Test pads: ground, 3.3 V, serial line, reset, debug.
- **Radio software without WCH's closed library:** [ch32fun](https://github.com/cnlohr/ch32fun) (MIT) has an open driver, `iSLER.h`, that sends and
  receives on the CH584/585 at 1 and 2 Mbit/s with a checksum test, according to its notes. It has no acknowledgement. (read 2026-12-22, not tried)
  Its register list seems to come from studying WCH's library: check before copying any of it.
  [dadato/QMK-Wireless](https://github.com/dadato/QMK-Wireless) and FallenSigh/wch-mouse have **no licence**: their code cannot be used.
- **Link, to be written:** 2 Mbit/s. A packet of 19 to 25 bytes takes 76 to 100 µs, so one fits in every 250 µs (4000 per second). There is no time
  to wait for an answer each time: every packet carries the recent key states, so the next one repairs a lost one. Answers come now and then.
  Several channels to avoid Wi-Fi, encrypted with a key agreed at pairing. (CALC, not measured)
- **Not measured yet:** report rate, delay, range inside the metal case, battery use. 4000 per second is the goal, not a result.
- **Fallback:** an nRF52840 module, if the CH585F fails the radio test. That needs a different footprint and is limited to 1000 per second.
- The board has no radio certification. It is for personal use; selling it would need testing.

## 8. Screen

The owner's ribbon photos show **8 contacts**, probably 0.5 mm apart. A ribbon like that is normally 4.5 mm wide; the owner
measured about 4 mm. (VERIFY with a caliper)

The screen module has **8 spring pins** in one row on its underside. (OWNER) A maker's photo of a similar Zoom shows the same kind of module with
only 4, so photos and pinouts of that model must not be used here. 8 pins and 8 ribbon contacts suggest one wire per pin. (ASSUMED)
What the pins press on, the main board or a small board in the cut-out, is not known. (VERIFY)

**Stock socket on the main board** (PHOTO, owner, 2026-12-22): a white socket with a black flap, on the underside between the
last keys of the first and second row. It has 8 contacts; the photo gives 0.52 mm apart, so 0.5 mm. The solder contacts and the flap
face the right board edge; the ribbon goes in from the side of the cut-out. In the drawing's coordinates the outer ends of the 8 solder
contacts lie at x = 363.5, y = 44.1 to 47.8 (about ±0.2 mm). Body about 5 x 7 mm (rough: it stands above the board, which shifts
it in the photo). Which side of the ribbon the contacts touch cannot be seen for certain. (VERIFY)
Conflict: our power switch SW3 (x 349.5 to 358.5, y 43.1 to 49.1) sits in the ribbon's way. The switch or the socket must move.

**The function of each contact is unknown.** A wrong supply contact can destroy the screen module. The socket is not drawn
until [measuring.md](measuring.md) part B is done.

The main board has a rectangular cut-out between the first and second key rows of the right-hand block. It makes room for
the screen module's small board (OWNER) and is copied at the same place.

### Outline: what is known so far

The owner supplied a model of an older Zoom TKL (`Zoom87`). Its units give a 19.05 mm key spacing, so the scale is right.

| Item | Older Zoom (MODEL) | Dyna (PHOTO) |
|---|---|---|
| Top key row to number row | 28.6 mm | 23.8 mm (1.25 keys) |
| PCB without tabs | 346.2 x 122.4 mm | 346.7 x 118.1 mm |
| Last key centre to the top and right PCB edge | 8.8 mm, 8.8 mm | 8.8 mm, 8.9 mm |
| Mounting | gaskets on the plate, 4 small PCB holes | 16 notched tabs on the PCB, several holes |
| Screen cut-out | none | 24.0 x 6.7 mm |
| Plate underside to PCB top | 3.5 mm | owner: about 1 mm (VERIFY) |
| PCB underside to case foam | 2.1 mm | unknown |
| Typing angle | 5 degrees | unknown |

**The shape of the new board** is `scripts/outline.py`: the edge, 16 notched tabs, the small wing with its hole at the top right corner, 5 loose
holes and the screen cut-out. (PHOTO) It was measured in 5 photos, each fitted to the switch holes; they agree within about ±0.2 mm. The drawn
line lies on the edge of the stock board in every photo. Not copied: two tiny holes that belong to a stock switch part, and the rough spots
where the stock board was broken out of its panel. A caliper check and a 1:1 paper print are still needed before ordering.

- The bottom edge steps back between the two tabs of each pair, so parts, wires and copper stay above that line everywhere.
- The radio moved to where the stock board has it, left of the first space key, with the antenna turned upright beside it. The earlier place
  sat on a pair of tabs. (PHOTO, ASSUMED: that place works for our antenna too)

**The model cannot be used for the outline, tabs or holes.** The key grid can be drawn from the known key spacing. The
model is not part of this repository: its author and licence are unknown.

The 1 mm and 3.5 mm plate gaps do not agree. MX-style switches normally sit with the top of the plate 5 mm above the PCB, so
a gap of about 3.5 mm is expected with a 1.5 mm plate.

### Key positions (PHOTO)

The key list in `via.json` is a drawing for the PC app, not a measurement. `scripts/keys.py` now uses positions read from the photos
of the underside of the stock PCB. 46 key holes were fitted to a 19.05 mm grid: 0.08 mm rms, 0.26 mm at worst. Second photo: within 0.5 mm.

- Top row to number row 1.25 keys. Top row centres 0.5, 1.75 to 4.75, 6 to 9, 10.25 to 13.25, 14.5, then 15.75, 16.75, 17.75.
- Right-hand block at 15.75, 16.75, 17.75: a quarter key closer than in `via.json`.
- Bottom row 0.75, 2.0, 3.25, space keys 5.5, 7.5, 9.5, then 11.75, 13.0, 14.25, and arrows 15.75, 16.75, 17.75.
- The photos of the top side show all 90 keys, also the four hidden before (Esc, knob key, bottom left, bottom right): 0.10 mm rms, 0.25 mm at worst.
- Stabiliser holes at Backspace, Enter, Right Shift and the two outer space keys, as on the stock board.
- Three more lights sit between the right-hand block and the arrow keys (about 17.4, 17.75 and 18.1 across, 3.88 down). They are not in our drawing yet.

## 9. Parts seen at JLCPCB / LCSC, 2026-12-22

| Part | Code | Stock seen | Note |
|---|---|---|---|
| AT32F405RCT7-7, LQFP64 7 x 7 mm | C19674180 | 76 | Low stock: reserve before ordering boards |
| CH585F, QFN-32 | C42381475 | 2065 | |
| MSK12C02 slide switch | C431540 | not read | |
| TMAG5253BA2IQDMRR | C35414983 | 254 | Chosen version for the sensor beside the centre |
| TMAG5253BA3IQDMRR | C22401868 | 4883 | Backup: fits the same pads, half the output per mT |
| CPG151101S11-16 socket | C41430893 | 107818 | $0.045 |
| TMUX1208PWR | C494728 | 17251 | |
| DRV5055A3QDBZR | C266128 | 9552 | Alternative sensor |
| MT9102ET | C5447698 | 0 | Alternative sensor, pre-order |

All other parts: [parts.csv](../scripts/parts.csv).

## 10. Order of work

1. Agree this spec.
2. Measurements ([measuring.md](measuring.md)).
3. 4-key test board: sensor wake-up time, multiplexer speed, neighbour effect, the wanted switch models, bending with a flex cut.
4. Radio test with two receivers.
5. Schematic, then the USB-C board, then the main board outline and layout. (steps 3 and 5 run side by side: OWNER)
6. One assembled prototype before any larger order.

| Drawing | State |
|---|---|
| Test board schematic | KiCad check: 0 errors, 0 warnings |
| Test board layout, 92 x 45 mm, 4 layers | One flex cut between the two rows of keys, added 2026-12-23 (R10 and R11 moved aside, wires laid again). KiCad check: 0 electrical errors, everything connected; the other notes are about printed text |
| Test board order files | `order/`, made by `scripts/make_order.py`. Four BA2 sensors. Checked in JLCPCB's placement preview on 2026-12-22: all 70 parts placed, direction of every chip, light, socket, button and the crystal correct after turning U4, U7, the USB socket and the key sockets, and moving the USB socket 1.46 mm. Chip, button, crystal and socket pins compared with the makers' datasheets. The key lights need JLCPCB's Standard assembly. Quotes for 5 boards, 2 of them assembled, without shipping and tax: $105.59 complete (Standard), $62.29 without the key lights and U7 (Economic). Chosen: without lights, files in `order/test-board-no-lights` (OWNER). It uses 33 pF instead of 30 pF at the crystal, a part without loading fee. The board is the same, so lights and U7 can be soldered on later. Files made again after the flex cut was added; the preview and the prices above are from the board without it, so look at both again. Not ordered |
| Test board for hand soldering | `kicad/test-board-hand`, 100 x 45 mm, made by the same two scripts with `--hand` (OWNER, 2026-12-23). Same circuit, keys, sensors, flex cut and plate. Most small parts 0805 instead of 0402, 0603 beside the sensors, the main chip as 10 x 10 mm AT32F405RCT7 (same pins, 0.5 mm apart), a wired crystal, longer pads, USB socket GCT USB4105-GF-A and buttons C&K PTS645SM43SMTR92 because TME has them. KiCad check: 0 electrical errors, one accepted note: the pads of the USB socket are longer than in the library; the firmware passes `tests/he_test/run.py` with its netlist. **Chosen: soldered at home with an iron, no hot air (OWNER, 2026-12-23).** The sensors have no legs, so their pads reach 0.55 mm out from under the body. Their middle pad stays under the solder mask: it has no function, but TI asks for it to be soldered for mechanical support, so the joints are weaker than on a factory board. Guide: [soldering.md](soldering.md). `order/test-board-hand` holds the board files and the two shopping lists made by `scripts/make_shopping.py`. BOM/CPL there are for the sensors alone, if the factory should fit only those. Not ordered |
| Test board firmware | `firmware/qmk/keyboards/openzoom/he_test`, PC tool `tools/he_test.py`. Builds, and passes `tests/he_test/run.py`, a model wired from the test board's netlist. Never run on hardware |
| USB-C board | `kicad/usb-board`, 4 layers, all parts on top. KiCad check: 0 electrical errors, everything connected. Square shape with four corner holes as on the stock board. **The size (33 x 30 mm), hole positions, position of the USB socket and the battery sockets (JST PH) are placeholders** until the stock board is measured. The 14-wire socket between two screws needs about 33 mm of width; if the stock board is narrower, a smaller socket is needed |
| Switch plate for the test board | drawn, bare board without parts |
| Main board schematic | sensors, multiplexers, chip, key lights, power, radio, USB cable. KiCad check: 8 open lines, knob and screen |
| Main board layout | `kicad/main-board`, made by `scripts/main_board_pcb.py` and `scripts/main_board_rest.py`: 90 keys, chip, power, radio and antenna, all parts on the underside, 4 layers, 18 flex cuts. `scripts/check_layout.py` (KiCad's check in groups, plus a geometry test of the filled areas): 0 errors, everything connected. One note is left: U7's holes are 0.3 mm instead of the library's size, on purpose. Power and radio were compared with the makers' datasheets and nine points corrected. **Placeholders until measured:** outline and cut-out (from photos), place of the power switch SW3 and of the cable socket J2 |
| Receiver | `kicad/receiver`, made by `scripts/receiver_sch.py` and `scripts/receiver_pcb.py`. KiCad check of drawing and layout: 0 electrical errors, everything connected. Four notes are accepted: the USB-C socket's printed outline reaches the board edge, and its grounded shell pads sit beside the screw heads. No firmware and no case yet. Not ordered |
| Main board firmware | `firmware/qmk/keyboards/openzoom/zoom_dyna_he`. Builds, and passes `tests/zoom_dyna_he/run.py`, a model wired from the drawing. USB only: no radio, screen or battery yet. Never run on hardware |
| Not drawn | screen socket, knob contacts, bottom lights, 3 indicator lights |

**KiCad or EasyEDA:** stays in KiCad. The boards are made and checked by scripts that need KiCad 10; EasyEDA's guide only names import from KiCad 5.
The gain would be one $10 coupon a month.

### Coupons (owner's list, 2026-12-22)

Whether coupons can be combined in one order is not known. (VERIFY in the cart, before paying)

| Coupon | Use for us |
|---|---|
| New user: $6 PCB, $10 SMT assembly, $10 shipping (from $15 shipping) | test board |
| Every month: $6 and $9 SMT | later orders: USB-C board, receiver, main board |
| Monthly $10 PCBA | no: needs files exported from EasyEDA, ours come from KiCad |
| New user: $10 3D printing, twice | switch plate of the test board, printed instead of ordered as a PCB |
| New user: $20 CNC | only if a metal plate is wanted |
| $20 layout service, $7 stencil, $10 flex heater, $10 mechanical parts twice | not needed |

Test board without lights: $62.29. With the PCB and SMT coupons $46.29, if both can be used together. Shipping and tax come on top, with $10 off
shipping from $15. The new user coupons count once, so they are best used on this first order. (CALC)

### Price estimate, 2026-12-22

Five bare boards are the minimum order. Without shipping, tax and coupons. Not a quote: bare board prices from JLCPCB's order page (by size, 4 layers,
default options), part prices from its parts pages, fees from the real test board quote and from
[its price page](https://jlcpcb.com/help/article/pcb-assembly-price). (CALC)

| | 2 of 5 assembled | 5 of 5 assembled |
|---|---|---|
| Keyboard board (Standard assembly) | about $302: bare boards $53, parts $140 (sensors $94), 39 part types loaded $60, setup and the rest $49 | about $527 |
| Receiver (Economic assembly) | about $39: bare boards $2, parts $4, loading 6 part types $18, setup and the rest $15 | about $51 |

- Five keyboard boards need 450 sensors; 254 were in stock.
- Not included: USB-C board, 14-wire cable, screen socket and the other parts that are not drawn yet, switches. JLCPCB's page showed $26 to $31 for
  shipping of the bare boards alone, probably for the USA, its default country.

### Test board: factory or by hand, 2026-12-23

Prices without VAT. Bare boards: JLCPCB's order page, 5 pieces, 4 layers, $8.00 (special offer). Parts: lcsc.com, smallest orders.

| | Goods | EU fee, see below |
|---|---|---|
| Factory fits everything except lights, 2 of 5 boards | $62.29 | 1 code: about 5 euro |
| Bare boards, all parts from LCSC, one board without lights | $8.00 + $17.40 = $25.40 | boards 1 code, parts 11 codes: up to about 60 euro |
| Factory fits only the sensors on 2 boards, the rest by hand | about $27 + $14 for the other parts (CALC) | boards 1 code, parts 10 codes: up to about 55 euro |

- **EU fee:** 3 euro duty per customs code since 2026-07-01 and 2 euro handling since 2026-11-01, for parcels up to 150 euro
  ([JLCPCB](https://jlcpcb.com/help/article/eu-customs-reform-faq), [EU](https://taxation-customs.ec.europa.eu/customs/eu-customs-reform_en)). That the 2 euro
  also count per code is JLCPCB's statement. How LCSC declares a mixed bag is not known. (VERIFY at its checkout) Parts from a shop inside the EU avoid this fee.
- **Plan: buy from TME (Poland, inside the EU) (OWNER, 2026-12-23).** `shopping-tme.csv`: 20 part numbers with spares, all seen in stock, at most $18.60 without VAT.
  TME delivery to Romania: 31 RON (37.51 RON with VAT), 3-4 working days.
  TME does not list the sensor and the main chip, and had no TMUX1208PWR and TLV75733PDBVR. Those four come from LCSC: `shopping-lcsc.csv`, $14.34, 3 customs
  codes, up to about 15 euro of fees. Key sockets: 4 Kailh MX hot-swap sockets from a keyboard shop, only for mechanical switches.
- Shipping of the bare boards to Romania: $1.50 (10 to 12 working days), $8.50 (7 to 10), from $23.77 express. LCSC's shipping is only shown at checkout.
- The large main chip showed 0 in LCSC's own stock, and about 300 at its other suppliers with 3 to 7 working days.

### Work by hand

- The factory fits every part of the keyboard board, the USB-C board and the receiver. Nothing in today's drawings needs soldering at home.
- By hand: plug in the switches, stabilisers, knob, cable, screen ribbon and batteries, and screw the boards in.
- Possible exceptions: the antenna tuning parts (C80, C81, R80 and the same on the receiver, 1 x 0.5 mm) if the radio test asks for other values, a
  temporary wire to load the keyboard's radio chip the first time, and the four corner lights, which are soldered on the stock board and not
  designed here yet.

### Printed picture

Piri Piri, the owner's cat, in white print on the keyboard board (24 mm, left of the arrow keys) and on the receiver (11 mm). Made by `scripts/make_piri.py`
from the portrait of the screen theme and placed by `scripts/piri.py`. `scripts/touch_up.py` moves it, or frees blocked ground pads, without a new wiring run. White print is part of the normal board price.

## 11. Open questions

| # | Question | Blocks |
|---|---|---|
| 1 | Board outline, tabs, holes, cut-out, plate gap, height under the PCB | main board outline |
| 2 | Screen ribbon contacts and which side they face | screen socket |
| 3 | Battery plug type and polarity | final USB-C board |
| 4 | Knob: size, position and function of the 5 gold pads | main board layout |
| 5 | Outline and screw holes of the stock USB-C board | final USB-C board |
| 6 | Sensor option: answered, A | |
| 6b | Magnet strength and direction of the Raptor HE | sensor version |
| 7 | Plate gap, and room for the power switch at the knob | power switch position |
| 8 | How the corner lights are wired | light chain |
