# USB ID and names plan

Decision date: 2026-12-07 (owner).

## Now (development builds)
- Names are ours: manufacturer `OpenZoom`, product `OpenZoom TKL Dyna` (`keyboard.json`).
- VID:PID stays **0x5542:0xC987**, the ID the original firmware uses. Reason: it keeps existing host drivers and profiles, the
  PC app and VIA-style tools working while we test, and it makes switching back to the original firmware painless.
- 0x5542 belongs to the keyboard's chipset or OEM vendor, not to this project. We do not own it. The same ID is also sent to the
  radio module (`AT+VIDPID=5542C987`).

## Before a public release
1. Request a free **pid.codes** allocation (open-source hardware and firmware, VID 0x1209) by pull request to
   github.com/pidcodes/pidcodes.github.com. It needs a public repository with an open licence and a short description. Do this
   only after the repository is public.
2. Switch `keyboard.json` to `vid 0x1209`, `pid <allocated>`.
3. Update everything that matches the old ID: PC app (`openzoom_app/via.py`, HID discovery, the Linux udev rule in
   [linux.md](linux.md)), `tools/winhid.py`, `AT+VIDPID=` in the radio driver, and [flashing.md](flashing.md). Search for `5542`
   and `C987`.
4. Windows keeps per-ID driver and profile state, so the first connection after the change is treated as a new device (re-pair
   Bluetooth hosts; test the 2.4 GHz binding).
5. The DFU bootloader ID (`2E3C:DF11`) is defined by the chip and is not changed.

## Risks
- Shipping a public release with the vendor's ID would reuse an ID from the vendor's ID space: avoid it in releases.
- Changing the ID makes tools that match that ID stop recognising the keyboard (intended: the OpenZoom PC app replaces them).

## Status
Names: done. pid.codes ID: pending a public repository. The ID switch has not been tested on hardware.

## PC app and tools

The PC app and `tools/winhid.py` accept both `5542:C987` and `1209:CA75` (the ID requested from pid.codes). The firmware, `keyboard.json`, `via.json` and the radio module's `AT+VIDPID` string still use the stock ID until the request is approved.
