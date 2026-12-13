# Screen module firmware: GNU build experiment

Host-only experiment (nothing is flashed, nothing here runs on hardware yet). It builds the Freqchip FR800x SDK's `ble_simple_peripheral` example with `arm-none-eabi-gcc` instead of Keil, linked against the SDK's closed Bluetooth library.

- `boot.S`: our own RAM vector table (layout read from the stock image and the SDK's documentation of it).
- `fr.ld`: our own linker script, equivalent to the SDK's Keil scatter file (`ER_TABLE` at 0x10000000, code from 0x10002000, vectors at 0x11000000, `ram_code` at 0x11001000).
- `make_rom_ld.py`: converts the SDK's ROM symbol list to linker symbols.
- `build.sh <SDK> <out>`: the whole build.

The SDK is **not** in this repository (it declares no licence); download it yourself. Result on 2026-12-14: builds and links, 85 KB code, and the first bytes of the image (the "jump table") have the same structure as the stock screen firmware. Whether it boots is untested. See `docs/investigation-screen-firmware.md`.
