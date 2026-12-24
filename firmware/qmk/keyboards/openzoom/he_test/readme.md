# HE test board

Firmware for the 4-key Hall Effect test board in `hardware/he-pcb/kicad/test-board`. **Not for the Zoom TKL Dyna.**

State: builds, and passes `tests/he_test/run.py` on a simulated board. Never run on real hardware.

The keys type 1, 2, 3 and 4, with magnetic or normal mechanical switches. A light is blue with the key up and green when pressed.
`tools/he_test.py` shows live levels and measures noise, start-up time and switching time.

Build: copy this folder to `keyboards/openzoom/he_test` in the QMK tree used for the Dyna, then `make openzoom/he_test:default`.

Flashing: **unplug the Dyna first.** Both use the same chip and look identical in flashing mode (2E3C:DF11), so the wrong one
could be overwritten. Hold BOOT, press RESET, then flash the `.bin` to 0x08000000 like any at32-dfu board.
