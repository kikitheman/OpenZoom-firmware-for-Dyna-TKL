# Development

## Toolchain (Windows recipe used in this project)

On a new Windows PC, `powershell -ExecutionPolicy Bypass -File tools\setup_windows.ps1` installs Git, Python, the GitHub CLI, the Python packages, QMK MSYS and the pinned QMK tree (`-AppOnly` skips the firmware tools). It has not yet been run on a clean PC; if a step fails, the manual recipe below still applies.
- QMK MSYS 1.12.0 in `C:\QMK_MSYS`. It adds WinUSB/libusbK drivers for common bootloaders; the Artery DFU ID `2E3C:DF11` is not
  in its list, but Windows 11 handles it with WinUSB.
- QMK source: `C:\qmk_work\qmk_firmware`, branch `at32f402_405_pr` of `qmk-arterytek/qmk_firmware`, commit
  `12c465554b23b20440a55d2932abe67720e6f4fc` (qmk/qmk_firmware#25215, AT32F402/405 support, unmerged).

## Build
1. Copy `firmware/qmk/keyboards/meletrix` into `C:\qmk_work\qmk_firmware\keyboards\` (the whole `meletrix` folder; overwrite).
2. Start bash from MSYS with the environment set (the `qmk` CLI fails with "Could not determine home directory" if `HOME` is
   missing):

       MSYSTEM=MINGW64 CHERE_INVOKING=1 /c/QMK_MSYS/usr/bin/bash.exe -lc 'cd /c/qmk_work/qmk_firmware; make meletrix/zoom_dyna:default'

   (from a "QMK MSYS" window: `cd /c/qmk_work/qmk_firmware && make meletrix/zoom_dyna:default`).
3. Output: `meletrix_zoom_dyna_default.bin` in the QMK folder. Copy it elsewhere before building again.
4. Compiling is not testing: flash and test on hardware ([testing.md](testing.md)).

`tools/build_release.sh` does all of this with `ZD_RELEASE=yes` and writes `build/release/openzoom_tkl_dyna.bin` plus its SHA-256.

## Release build (debug logs off)
`make meletrix/zoom_dyna:default ZD_RELEASE=yes` sets `ZD_DIAG 0`: the radio AT log (`rlog`), the screen link log (`flog`) and the
PC sampler (`pcs`/`pcx`, `ZD_WDT` builds) are left out; `trace` and `screen` still work.

## Test builds with timers
`config.h` wraps these in `#ifndef`, so a build can override them: `ZW_SLEEP_MS`, `ZW_DEEP_MS` (idle stages in ms; release 10 min
each), `ZW_LIGHTS_MS`, `ZD_SLEEP_SETTLE_MS`, `ZD_MCU_SLEEP`, `ZD_IDLE_YIELD`. Test builds with 1-minute timers were used for
sleep tests. QMK's `EXTRAFLAGS=-DZW_SLEEP_MS=60000` make variable is the usual way (not re-verified here). Never release a build
with shortened timers.

## Diagnostics (`tools/winhid.py`, Windows, keyboard connected by cable)
| Command | Shows |
|---|---|
| `trace` | reset log: start reason, how each of the last 6 runs ended, uptime, USB power / wireless / Shift / screen state, battery, counters, scan rate (`loops_per_s`) |
| `flog` | screen link events (last 24), including while the screen was off |
| `rlog` | radio AT command log (last 120; not in release builds) |
| `pcs`, `pcx` | program counter samples and UART state before the last watchdog reset (test builds only) |
| `screen` | screen link counters |

The reset log lives in RAM and survives software and pin resets but not a power loss. A fault resets the keyboard instead of
freezing it (`zd_trace.c`).

## Behaviours worth knowing
- **VIA keeps its own keymap copy.** Keys changed in `keymap.c` do not appear on a keyboard whose flash already holds a VIA
  keymap. `ZD_KEYMAP_VERSION` in `zd_tune.c` says which version it holds; **raise it whenever `keymap.c`
  changes** and add a step to `zd_tune_keymap_check()` that gives saved keymaps the new keys (only where the owner put nothing).
  Without such a step the saved keymap is reset. QMK itself drops the saved keymap, macros and settings at every new build date;
  `via_init_kb()` keeps them from version 10 on. This only holds while their place in the EEPROM stays the same.
- **Command keys** (Left Shift + Right Shift + B / N) only act while both Shift keys are physically held (`IS_COMMAND` in
  `config.h`): after a reset a Shift could stay pressed on the host side, and typing "b" then jumped to DFU.
- **Tool page** (`zd_tune.c`): USB polling rate (1 to 8 kHz; at High Speed only 1/2/4/8 kHz exist, other values round down;
  applies at the next enumeration) and debounce mode and time, saved with the VIA settings. Defaults: 8 kHz, eager debounce
  5 ms. Debounce logic is unit-tested on the PC (`tests/debounce`).
- **Cable and mode:** unplugging while on USB switches to the last wireless host; plugging in goes back to USB, also at
  start-up. Right after a flash both Shifts are sometimes still held on the host; pressing them once clears it.
- **Web configurator:** a VIA-style web page that filters Raw HID devices only by usage (0xFF60 / 0x61) should keep
  connecting if the USB ID changes; not tested here.

## Tests
- `tests/debounce`: C program that compares the debounce fast path with a reference over millions of random scans.
- `tests/scan`: electrical RC-model test of the fast matrix reader (`zd_matrix.c`); a model, not a measurement.
- `tests/socd`, `tests/layerlight`: key pairs and lighting per layer, the firmware's own code on the PC; the first lines of each file say how to build it.
- `pc-app/tests`: `python -m pytest` (protocol helpers, VIA, layout, weather, tray, sensors).

## CI builds and release files

- `firmware-build` (Linux) and `PC app (Windows)` run on every change or tag. They prove the source builds and packages; their outputs are workflow artifacts, not release files.
- Hashes differ from the release files: the Linux compiler gives different firmware bytes than the maintainer's Windows toolchain, and PyInstaller zips are not byte-reproducible. The release notes give the hash of the file actually published and tested.

### Beta releases
A tag with a `-` (`v1.1.2-beta.1`) makes a draft marked as pre-release. The app offers it only to those who switched *Get beta releases* on
(`updater.allowed`). **Apps up to 1.1.1 take the newest release, pre-releases included**, so the files they look for have other names in a
pre-release: `...-windows-flasher-beta.zip` and `beta_openzoom_screen_<tag>.bin`. Never add the usual names to a beta by hand. While a beta is
the newest release, those old apps say that the release has no flasher zip and no screen firmware; their users get a finished release from
the release page, or in the app again when the next finished one is out. The version in `pc-app/openzoom_app/__init__.py` must be the tag without the `v`.
