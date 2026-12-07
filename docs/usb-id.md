# USB ID and names plan

Decision date: 2026-12-07 (owner: "let's set that").

## Now (development builds)
- Names are already ours: manufacturer `OpenZoom`, product `OpenZoom TKL Dyna` (`keyboard.json`).
- VID:PID stays **0x5542:0xC987** (the stock ID). Reason: it keeps the stock web configurator, the PC app and
  existing host drivers/profiles working while we test, and it makes switching back to stock painless.
- 0x5542 belongs to the vendor's chipset/OEM, not to us. We do not own it.

## Before the public release
1. Request a free **pid.codes** allocation (open-source hardware/firmware, VID 0x1209) via a pull request to
   github.com/pidcodes/pidcodes.github.com. Needs a public repo with GPL-3.0 licence and a short description.
   Do this only after the repo is public (owner decides when).
2. Switch `keyboard.json` to `vid 0x1209`, `pid <allocated>`.
3. Update everything that matches the old ID: PC app (`openzoom_app/via.py`, HID discovery), `tools/winhid.py`,
   docs/flashing.md. Search for `5542` and `C987`.
4. Windows keeps per-ID driver/profile state; the first connection after the change is treated as a new device
   (re-pair Bluetooth hosts; 2.4 GHz receiver binding is not affected by the USB ID of the keyboard, but test it).
5. The DFU bootloader ID (AT32 ROM DFU) is chip-defined and is **not** changed.

## Risks
- Shipping with the stock vendor ID publicly would be impersonation of the vendor's ID space: avoid in releases.
- Changing the ID makes the vendor's web configurator stop recognising the keyboard (intended; our PC app replaces it).

## Status
Names: done. pid.codes ID: pending public release. Not yet tested on hardware: the ID switch.
