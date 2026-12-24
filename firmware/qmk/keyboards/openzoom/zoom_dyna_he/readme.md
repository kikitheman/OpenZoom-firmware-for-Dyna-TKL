# Hall Effect main board for the Zoom TKL Dyna

Firmware for the board in `hardware/he-pcb/kicad/main-board`. **Not for the stock keyboard.** The board does not exist yet.

State: builds, and passes `tests/zoom_dyna_he/run.py`, a model wired from the board's drawing. Never run on hardware.

| Part | State |
|---|---|
| Keys, magnetic and normal switches, over USB | written, simulated |
| Rapid trigger | written, simulated, off (`HE_RAPID` 0) |
| Knob turning | same pins as the stock board; the contacts are not in the drawing yet |
| Key lights | written, brightness capped at 15 of 255 so a 500 mA USB port is enough |
| Charging | written, simulated. Charger 1 on ports of 1.5 A or more; on 500 mA ports with the key lights off, or not at all: a switch in the PC app (Keyboard settings). Charger 2 always off |
| Keymap, lighting and charging changed from the PC app, saved in flash | written, only the charging part is simulated |
| Radio, screen, battery level, sleep on battery, calibration | not written |

The trigger level is a guess until the test board has been measured. `keyboard.json` and `he_wiring.h` are made by
`hardware/he-pcb/scripts/make_firmware.py` from the same key list as the drawing.

Build: copy this folder to `keyboards/openzoom/zoom_dyna_he` in the QMK tree used for the Dyna, then `make openzoom/zoom_dyna_he:default`.
