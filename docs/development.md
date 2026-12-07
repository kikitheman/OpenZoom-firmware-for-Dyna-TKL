# Development

## Toolchain (installed 2026-12-06)
- QMK MSYS 1.12.0 in `C:\QMK_MSYS` (installer SHA-256 `21df7d55f80870b22121d99867a541cc2a2ed834a28b908d379006a1f7c24c1c`,
  matches the published checksum). Its installer also adds WinUSB/libusbK drivers for common bootloaders.
  **Artery DFU (2E3C:DF11) is not in that list.**
- QMK source: `C:\qmk_work\qmk_firmware`, branch `at32f402_405_pr` of `qmk-arterytek/qmk_firmware`,
  commit `12c465554b23b20440a55d2932abe67720e6f4fc` (qmk/qmk_firmware#25215, unmerged).

## Build
Windows recipe used in this project (QMK MSYS, no `qmk` CLI needed):
1. Copy `firmware/qmk/keyboards/meletrix` into `C:\qmk_work\qmk_firmware\keyboards\` (the whole `meletrix` folder; overwrite).
2. Start bash from MSYS with the environment set (the `qmk` CLI fails with "Could not determine home directory" if `HOME` is missing; seen in a build log here):

       MSYSTEM=MINGW64 CHERE_INVOKING=1 /c/QMK_MSYS/usr/bin/bash.exe -lc 'cd /c/qmk_work/qmk_firmware; make meletrix/zoom_dyna:default'

   (from Git Bash; in a "QMK MSYS" window just `cd /c/qmk_work/qmk_firmware && make meletrix/zoom_dyna:default`).
3. Output: `.build/meletrix_zoom_dyna_default.bin` (name not re-checked). Copy it to `build/` (not committed) before overwriting.
4. Compile is not a test: flash and test on hardware ([testing.md](testing.md)).


## Release build (debug logs off)
`make meletrix/zoom_dyna:default ZD_RELEASE=yes` sets `ZD_DIAG 0`: the radio AT log (`rlog`), screen link log (`flog`) and the
PC sampler (`pcs`/`pcx`, `ZD_WDT` builds) are left out; `trace` and `screen` still work. See [performance.md](performance.md).

## Test builds with timers
`config.h` wraps these in `#ifndef`, so a build can override them, e.g. `ZW_SLEEP_MS`, `ZW_DEEP_MS` (idle stages in ms; release 10 min each),
`ZD_SLEEP_SETTLE_MS`, `ZD_MCU_SLEEP`, `ZD_IDLE_YIELD`. Test builds with 1-minute timers were used for sleep tests.
The exact make invocation used to pass `-D` flags is not recorded in the repo (UNKNOWN); QMK's `EXTRAFLAGS=-DZW_SLEEP_MS=60000` make variable
is the usual way (not verified here). Never release a build with shortened timers or the DFU fallback.

## Diagnostics (`tools/winhid.py`, Windows, keyboard connected by cable)
| Command | Shows |
|---|---|
| `trace` | reset log: start reason, how each of the last 6 runs ended, uptime, VBUS/wireless/screen state, battery, counters |
| `flog` | screen link events (last 24), including while the screen was off |
| `rlog` | radio AT command log (last 120) |
| `pcs` | program counter samples before the last watchdog reset (test builds only) |
| `pcx` | UART/NVIC state sampled at the last watchdog hang (test builds only) |
| `screen` | screen link counters |

## Merged build (2026-12-06)
VIA persistence, split space, RGB, screen and wireless merged; compiles (56,300 bytes). The merged build was
flashed later the same day ([flashing.md](flashing.md)). The older wired-only build is not kept under a fixed name:
`build/pre_merge/last_wired.bin` does not exist in `build/` (not committed; the folder holds ad-hoc test
images such as `pre_trace.bin`). To go back to a wired-only image, rebuild an older commit or restore the stock backup.

## Web configurator Tool page (2026-12-06; compiled, not flashed)
`zd_tune.c` handles the Meletrix page's custom values (protocol read from the page script):
USB rate, debounce mode and debounce time, saved with the VIA settings. USB rate applies at the next
enumeration; only 1/2/4/8 kHz exist at high speed, other choices round down. Default 1 kHz, deferred 5 ms debounce.
"onLine RGB" is not implemented. Debounce logic is tested on the PC (`tests/debounce`); nothing is tested on hardware.

## VIA keeps its own keymap copy (2026-12-06)
Keys changed in `keymap.c` do not appear on a keyboard whose flash already holds a VIA keymap. `ZD_KEYMAP_VERSION`
in `zd_tune.c` forces a one-time reset to the built-in keymap; raise it whenever `keymap.c` changes.

## Diagnostics (2026-12-06)
- `python tools/winhid.py trace`: reset log kept in RAM that survives resets (not power loss). For the last
  six runs: reset reason (pin, software, power-on, watchdog), how the run ended (fault, DFU fallback, QMK
  reset), uptime, VBUS / wireless / Shift / screen state, battery level, screen frames sent and received,
  and whether the voltage monitor saw the supply below 2.9 V. A fault now resets the keyboard instead of
  freezing it (`zd_trace.c`).
- `python tools/winhid.py screen`: screen link counters (frames, late wakes, stuck-Shift releases).
- Shifts+B / Shifts+N (QMK Command) only act while both Shift keys are physically held (`IS_COMMAND` in
  `config.h`): after a reset a Shift could stay pressed on the host side, and typing "b" then jumped to DFU.

## Cable and connection mode (2026-12-06, owner-tested)
- Unplug while on USB: switches to the last wireless host (as Fn+V / Z / X / C). Plug in: back to USB, also at
  start-up with the cable in. The wireless choice stays saved.
- Known: right after a flash both Shifts are sometimes still held on the host; pressing them once clears it.


## Web configurator and the USB ID (checked 2026-12-07)
`https://zoomtkldyna.meletrix.com/` (script `assets/index-*.js`) connects with `navigator.hid.requestDevice({filters:[{usagePage:0xFF60, usage:0x61}]})`:
**no vendor or product ID filter**, only the QMK Raw HID usage. The strings 5542 / C987 do not appear in the script; it only compares the
vendor and product ID of a disconnecting device with the connected one. So changing the USB ID should not stop the page from connecting
(not tested on hardware; other checks, e.g. on the device name, were not seen). The page also loads GIF libraries (screen image upload).
