# Meletrix Zoom TKL Dyna (OpenZoom)

**Status:** see the feature table in the top-level README and `docs/testing.md`.

Build: `make meletrix/zoom_dyna:default` with qmk/qmk_firmware#25215 (commit `12c4655`).
Details: `docs/`.

## Keys (hold Fn)
| Keys | Action |
|---|---|
| Z / X / C | Bluetooth 1-3 (hold 3 s to pair) |
| V | 2.4 GHz (hold 3 s to pair) |
| Space | USB |
| knob turn / press | screen menu move / select |
| Esc | screen menu back |
| P ; [ ' ] \ and arrows | RGB, as on the original firmware |

## Enter DFU
* both Shifts + B
* Fn + Right Shift + R
* hold Esc while plugging in (with a battery, unplugging may not restart the board)
* DFU button under the PCB

Test builds also jump to DFU if USB power is present but no host configures them within 10 s.
