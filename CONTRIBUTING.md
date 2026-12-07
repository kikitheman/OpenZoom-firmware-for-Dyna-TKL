# Contributing

OpenZoom is experimental. Be careful: bad flashes can leave a keyboard unusable until recovered
([docs/flashing.md](docs/flashing.md)). Never flash an image for a different board.

## Build
See [docs/development.md](docs/development.md). Needs the QMK branch with AT32F405 support (qmk/qmk_firmware#25215,
commit in that file). Copy `firmware/qmk/keyboards/meletrix` into its `keyboards/` and run `make meletrix/zoom_dyna:default`.

## Code style
- Match the surrounding files (naming, indentation, `zd_` / `zw_` prefixes).
- Each new source file starts with an SPDX header: `// SPDX-License-Identifier: GPL-3.0-or-later`. Files derived from QMK keep their `GPL-2.0-or-later` header. By contributing you license your work under GPL-3.0-or-later.
- Keep changes small, one subsystem at a time. Do not add placeholder features that don't talk to the hardware.
- Update the docs and [docs/testing.md](docs/testing.md) when behaviour changes. Compiling is not testing.
- If `keymap.c` changes, raise `ZD_KEYMAP_VERSION` (see development.md).

## Testing rules
- Compiling is not testing. Never mark a feature as working from a successful build.
- Use the levels: Implemented / Compiles / Tested on hardware / Fully verified, and record them in [docs/testing.md](docs/testing.md).
- Test one subsystem at a time; check that scanning, RGB, screen and radio do not disturb each other.
- Never invent pin mappings, protocols or specs. If a fact is not measured or documented, write UNKNOWN.
- No placeholder features that look operational but do not talk to the hardware.
- Ask before anything that could brick the keyboard (flashing, option bytes, `AT+OTA`, `AT+FTYRESET`). Establish recovery first ([docs/flashing.md](docs/flashing.md)).

## Clean-room rule
- **Never paste vendor code** (original firmware, disassembly or other reverse-engineered output, phone-app, PC-software or web-page code) into
  the project, issues or pull requests, and do not paraphrase it line by line. Write from [docs/protocol-specs.md](docs/protocol-specs.md),
  public documentation and behaviour you observed on the wire or on hardware.
- Never commit the original firmware image, flash dumps, disassembly or other reverse-engineered output.
- Describe facts as facts about the hardware or protocol (a pin, a frame format, a timing you measured), not as quotes from vendor code.
- Credit sources (zoom-sync is MIT).

## Reporting issues
Include: firmware commit, connection mode, what you did, what happened. Attach output of (keyboard connected):

    python tools/winhid.py trace    # reset log: why and how the last runs ended
    python tools/winhid.py screen   # screen link counters
    python tools/winhid.py flog     # screen link events while the screen was off

Say whether you were on USB or battery. Do not attach the original firmware.
