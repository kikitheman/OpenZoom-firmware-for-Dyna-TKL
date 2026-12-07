# Meletrix Zoom TKL Dyna (OpenZoom)

**Status (2026-12-07):** flashed and used on the owner's keyboard: wired USB, Bluetooth (3 hosts), 2.4 GHz with the original
receiver, screen, RGB, battery idle stages. Per-feature test levels: `docs/testing.md`. MCU: AT32F405 (QMK PR #25215).
Full key list: `docs/keybindings.md`.

Build: `make meletrix/zoom_dyna:default` with qmk/qmk_firmware#25215 (commit `12c4655`); see `docs/development.md`.
`ZD_RELEASE=yes` leaves the debug logs out. Keymap version `ZD_KEYMAP_VERSION` is in `zd_tune.c` (raise it whenever `keymap.c` changes).

## Keys (hold Fn)
| Keys | Action |
|---|---|
| Z / X / C | Bluetooth 1-3 (hold 3 s to pair) |
| V | 2.4 GHz (hold 3 s to pair, then replug the receiver) |
| Space | USB only |
| knob turn / press | screen menu move / select |
| Esc, Backspace | screen menu back |
| Del | screen on / off |
| Insert | battery level on the number row while held |
| Caps | sleep now (battery only) |
| N | NKRO on / off (default on) |
| Win | Windows key lock |
| Q / W held 5 s | Windows / Mac layout |
| P ; [ ' ] \ and arrows | RGB (with Left Shift: bottom light only) |
| Left Shift + R held 5 s | factory reset of the settings EEPROM |
| Right Shift + R | restart (not DFU) |

## Enter DFU
* both Shifts + B (the documented way)
* DFU button under the PCB (hold it, plug in USB)
* hold Esc while plugging in (QMK bootmagic; with a battery, unplugging may not restart the board)
