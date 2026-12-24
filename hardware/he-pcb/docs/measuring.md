# What to measure

Tools: caliper, multimeter, phone or flatbed scanner. Do the parts in any order. Write down the number, not a rounded guess.

## A. Case and board (caliper)

Unplug USB and both batteries first.

The shape is already drawn from the photos; these numbers confirm it. Expected (mm): board 346.7 x 118.1 without tabs, 129.9 over the tabs. Tab 5.25 wide, sticking out 5.9 from the long edge. Middle to middle of the tab pairs 82.1, 76.0, 82.1. Loose holes 2.8, hole in the wing 2.5. Cut-out 24.0 x 6.7. Only a difference of more than 0.2 matters.

1. Flat scan of each side of the PCB with a ruler in the picture. Two overlapping halves are fine.
2. PCB length and width without the tabs, and its thickness.
3. One tab: width, how far it sticks out, notch size. Then the distance from each tab to the nearest board corner.
4. Each loose hole: diameter, and distance to two board edges.
5. The rectangular cut-out: size, and distance to two board edges.
6. Underside of the plate to the top of the PCB.
7. Underside of the PCB to the case floor, and to the top of the batteries.
8. Stock USB-C board: length, width, thickness, the four screw holes (diameter, distance to both edges), and how far the USB-C connector sticks out past the edge.
9. Length of the stock USB-C ribbon.

## B. Screen ribbon

Photos first:
1. The ribbon plugged in at both ends, showing which side its contacts face.
2. The ribbon next to the caliper. Expected width: 4.5 mm.
3. The 8 spring pins under the screen module, and the place they press on when the screen is fitted. Measure the distance from
   the first to the last pin (centre to centre).

Number the contacts 1 to 8 on the main board socket, contact 1 nearest to a mark that shows in the photo.

**Step 1: ground.** USB and both batteries unplugged, ribbon out. Multimeter on continuity (beep). One probe on the metal
shell of the USB connector, the other on each contact in turn. Write down which ones beep.

**Step 2: voltages.** Leave this step until test firmware for it exists. It will switch one screen line at a time, so the
contacts can be identified on the socket without touching the main chip's tiny pins. The ribbon stays unplugged.
Slipping with a probe on a powered board can short two contacts, so use thin probes and go slowly.

## C. Batteries

1. Close-up of each battery plug, with the wire colours visible.
2. Multimeter on DC volts, one probe on each contact of the plug. Never let the probes touch each other.
   A reading without a minus sign means the red probe is on the positive contact. Write down the voltage and which wire it is.
3. Width of the plug, and the distance between its two contacts (centre to centre).
4. Do not connect the two batteries to each other.

## D. Knob, plate gap, corner lights

1. Knob: photo of its underside, showing the contacts. On the PCB, the size of each of the 5 gold pads and its distance
   (centre to centre) from the middle of the large hole, sideways and up/down.
   Then, with everything unplugged and the knob removed, find which pads beep to ground.
2. Gap between the PCB and the plate, and the foam thickness in it.
3. The plate opening around the knob: width and height, and how far each edge is from the middle of the large hole. The power switch has to fit in it.
4. Free height under the PCB in the strip between the F row and the number row. The new cable socket is about 4 mm high there.
5. One corner light board: size, thickness, how far it hangs below the PCB, and a close-up of its solder pads.
