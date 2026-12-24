# The keyboard is the interface

Status: **this is the app's window since 2026-12-24**, after the owner had used it with the real keyboard. The window before it is **deprecated**: it still opens with
`python -m openzoom_qt --old`, gets no new functions and will be removed. Automatic tests use a stand-in keyboard (`OZ_PRETEND=1`). The code is in `pc-app/openzoom_qt/qml/bench`, the drawing and its data in `boardbridge.py` and `boardshape.py`.
The first pictures were a mockup ([ux/keyboard-first.qml](ux/keyboard-first.qml)).
Labels: **[measured]**, **[photo]** = maker's or owner's pictures, **[assumed]**.

![Keys, light](images/ux/next-keys-light.jpg)
![Lights, dark](images/ux/next-lights-dark.jpg)

## What the app was before

- PySide6 and Qt Quick, drawn by the graphics card; the Python logic is already behind it. **No change of technology needed**: Widgets are not used, so there is nothing to move.
- 21 pages in five areas, 141 calls and 23 settings. The full list with every call is in [ux-redesign.md](ux-redesign.md) sections 1 and 2; `tools/ux_coverage.py` checks that none gets lost.
- It talks to the keyboard over the USB cable or the screen's Bluetooth. Macros, switch counts, pictures, updates and flash mode need the cable. Keyboard traffic runs on its own thread.
- Device states today: not connected, connecting, cable, Bluetooth, busy, saving, failed write, updating, update failed, flash mode. Questions: confirm window, system-code warning, file pickers, hold-to-confirm buttons.

## What is wrong with it for this goal

| Found | Detail |
|---|---|
| The drawing is not this keyboard | Screen and knob stand in an extra column on the right. On the real one the screen covers two keys and the knob one key at the top right [photo]. The bottom row is drawn 1.25 wide keys and a 6.25 space; the board has 1.5 / 1 / 1.5 and a 7 wide space [measured]. The three diamond lights above the arrows are drawn below the board |
| Every page draws its own keyboard | It disappears and comes back at each page change, and 18 pages have none |
| Dragging a light slider blocks the window | 11 ms per step, 22 ms at worst; a 240 Hz picture has 4.2 ms. Each step refreshes everything that shows keyboard data |
| The keyboard follows a slider only when it stops | The value is sent 120 ms after the last change |
| The settings file is written at every page change, on the drawing thread | 1.7 ms |
| The screen preview is drawn on the drawing thread | 6.8 ms, for every colour change |
| First opening of a page | 26 ms on average, 57 at worst; later 6 and 8 |

Measured on a Ryzen 9 7900X3D with a Radeon RX 7900 XT, Direct3D 11, 240 Hz at 150 %, with a stand-in keyboard. These are times of single calls, not yet picture times.

## Direction: a keyboard on a workbench

The keyboard lies in the middle and stays there. What you work with lies below it and changes.

- **Colours** come from the metal: aluminium greys, keycap white and graphite. One accent, the soft green of the lights in the maker's pictures [photo]. Everything colourful is the keyboard's own lighting. Light = silver case, dark = gunmetal case, both real colours of this model.
- **The thing to remember: the diamonds.** The three lights above the arrows are the app's sign language. Three filled = connected; they fill one after another while it connects or sends; empty = no keyboard. The same diamond marks what is chosen, everywhere. A word always stands beside it.
- **The key you edit becomes the accent keycap**, as if you had swapped it, with a ring around it. Its legend shows the new job.
- **Type:** Barlow (SIL Open Font License, may be shipped), slightly rounded like keycap print. Approved by the owner. Checked: its `tnum` figures are all equally wide; it has no arrows, so those are drawn icons. The mockup shows Bahnschrift from Windows, which looks similar and may not be shipped.
- **Space instead of boxes:** no cards; one thin line between the keyboard's tools and their content; steps of 4 px.

### Colours

| | Light | Dark |
|---|---|---|
| Bench | #ECEEED to #DFE2E1 | #26292B to #1D2022 |
| Text / second text | #1A1D1E 13:1 / #566063 5.0:1 | #ECEEED 12.6:1 / #A5ADAF 6.4:1 |
| Accent / text on it | #17705B 4.6:1 / white 6.0:1 | #8FCFBA 8.2:1 / #0B1F19 9.6:1 |
| Letter keys / other keys | #F2F3F1 / #5A6063 | #566066 / #2F3336 |

### Where everything goes

| Place | Holds |
|---|---|
| **Keys** | Keymap, Macros, Advanced keys, Programs, Key lock |
| **Lights** | Whole keyboard, Single keys, Per layer, Brightness and sleep |
| **Screen** | Theme, Pages, Picture or GIF. The small screen is lifted out of the keyboard and shown large |
| **Games** | Your games, Steering, Key pairs, Speed |
| **The status at the top right** (rare) | Connection, Battery, Switch health (on the drawing), Updates, Backup and history, Recovery |
| **Preferences** (rare) | Appearance, Startup, Logs and about |

All 21 pages have a place. The keyboard shrinks a little on long pages and in small windows; it never leaves.

### Motion

| What | Time |
|---|---|
| Press, hover | 90 ms, begins on press |
| Diamond glides, lists, folds | 200 ms, exits 130 ms |
| The bench changes | 280 ms: new content comes from the side it lies on; the keyboard stands still |
| Switches, slider handles | spring, no overshoot |
| **Plugging in** | 0.8 s: the three lights one after another, the screen comes on, legends rise from left to right, the keys take their real colours. Clicks count from the start |

Every movement can be turned round at any moment. Off with *Smooth animations* or the system's setting. Nothing moves when nothing changes; the live lights pause when the window is hidden.

## How it stays smooth

1. One keyboard item for the whole app; the lights are a few moving colour sheets clipped to the case openings (no shader: the Qt package we use has no shader compiler), so no Python runs per picture.
2. A slider changes the drawing at once and touches only its own value. The keyboard gets at most about 20 values a second while dragging and saves only when you press Save, as now.
3. Settings file, preview and page loading leave the drawing thread or happen ahead of time.
4. If the keyboard refuses a change, the old value comes back and a line says why.

The device protocol, file formats and update code are not touched.

## Needs a decision or a check

- **Your case and keycap colours.** The keyboard cannot report them. Without an answer: silver in light, gunmetal in dark.
- **Which modules are fitted.** Screen and knob can be swapped for keys. PrtSc, ScrLk and Pause lie under them, so *Board shape* gets two switches, otherwise those keys could not be set any more.
- **The Glass style** stays, as the owner asked, in a form that fits: the keyboard is solid metal over the soft backdrop, the bench below it lies on one frosted pane, and lists and questions are frosted. No other panes.
- The accent colour stays a setting; the soft green is the new default.
- Risk: the biggest part is the one drawing that serves all pages. It is built first, beside the present app, which keeps working until the change.

## Measured in the finished window

Same computer as above, average and worst time between two pictures, 2026-12-24, `Smooth animations` on:

| | Flat | Glass |
|---|---|---|
| Changing pages | 7 ms, worst 14 | 11 ms, worst 21 |
| A light slider dragged for 2 s | 7 ms, worst 21 | 11 ms, worst 29 |
| Nothing moves | 0 pictures, 0.5 % of one core | the same |

The live lights on the keyboard run at 30 steps a second on purpose. A slower computer was not measured.

Checked: both themes and both styles, windows from 1000 x 660 to 1500 x 900, 100 %, 150 % and 200 % scaling, no keyboard, unplugged, refused change, update ready, running and failed; every page with the Tab key,
every stop has a name for a screen reader. Not checked: a real screen reader, moving between two monitors, Linux, the real keyboard.

## Ideas for later, not part of this

Choosing one of the maker's 15 case colours; a colour per keycap group; finding a key by pressing it; printing the keymap.
