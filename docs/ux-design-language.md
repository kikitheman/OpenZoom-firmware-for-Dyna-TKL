# Design language going forward

Status: **direction given by the owner on 2026-12-24 with 13 pictures; no design made from it yet.** The pictures belong to others and stay out of this repository. They show a direction: everything here is drawn new, nothing is traced.

## What the pictures share
- **Flat and graphic, not photographic.** Depth comes from layers that overlap, not from shiny material.
- **Two to four strong colours** on one calm ground.
- **Pattern and line are the material**: what would be a shaded surface elsewhere is filled with a pattern, lines or characters.
- **One large subject**, much empty space, small details as an accent.

## Four families

| Family | Made of | Colours |
|---|---|---|
| **Japanese pattern** | waves, hemp leaf, lattice, chrysanthemum, fans, cloud bars; a large moon or sun; brush strokes on paper | indigo and off-white; sand, gold; vermilion |
| **Line art** | bundles of fine lines that twist like ribbon, thin mountains, letters with a stack of lines behind them | white, black and vermilion; light blue to pink |
| **Techno poster** | cut corners, hatching, dot grids, targets, thin circuit lines | black with yellow and red; dark green with cyan |
| **Built from characters** | a jellyfish, a face, an emblem made only of letters, signs or bars | black ground, cyan, coral, amber |

## What it means on the 35 x 20 mm screen
- About 9 pixels to a millimetre: a line needs 1 to 2 pixels, a pattern cell about 12 or more, a character cell about 5 x 7 or 6 x 8. [calculated]
- The time stays the first thing the eye finds: patterns keep away from the figures or go quiet behind them.
- Flat colours and patterns are kind to the display's 16-bit colours: few gradients, few steps.
- **Characters make live 3D cheap.** With cells of 6 x 8 pixels the whole screen is 53 x 21, about 1,100 cells. A live 3D object then needs one calculated point for each cell, not one for each of 55,040 pixels. [calculated, not tried]
- Calm line icons stay (no coloured tiles).
- **Movement follows the clock, up to 60 pictures a second** ([screen-themes.md](screen-themes.md), "Rule for new themes").

## Open
- How this goes together with the earlier favourites *Coloured glass* and *The street* ([ux-clock-themes.md](ux-clock-themes.md)). The clock themes are paused until the owner says so.
