# Investigation: new firmware for the screen module's chip (Freqchip FR8008HP)

Updated 2026-12-14. Tags: **V** verified (source or hardware result named), **I** inferred, **U** unknown. The chip is **I**: the marking reads "FR800HP UQS1072429 TAP", which fits the Freqchip FR8008HP.

What this page rests on: desk research of public documents, the owner's own earlier work on this module (a read-only dump of the first 512 KB of its flash over its Bluetooth OTA service on 2026-12-07, and a Ghidra analysis of that dump), and an offline reading of the vendor's Python download tool. Nothing was written to the module. The dump and the analysis files are vendor-derived and stay private (never committed); only conclusions are written here.

## Why this would matter

An open firmware on the screen module could draw its own screens, relay data from its Bluetooth link to the keyboard processor (which would make program profiles work natively over Bluetooth and 2.4 GHz), and remove a proprietary dependency. It would replace the whole product firmware of the module.

## What is known

### The chip (public documents)

| Fact | Tag | Source |
|---|---|---|
| FR8008HP: Arm Cortex-M3 up to 96 MHz, Bluetooth 5.1 LE, 56 KB SRAM, 128 KB ROM (BLE controller and boot code), 16 MB flash + 2 MB PSRAM in the package, QFN40 5x5, 8080 LCD interface, 2 UART, SWD | V | Freqchip FR800x specification v0.3.2 ([PDF](https://atta.szlcsc.com/upload/public/pdf/source/20231208/1BCE51BBEAB02CB1F057DAEB0957A227.pdf)); [LCSC listing](https://lcsc.com/product-detail/Microcontrollers-MCU-MPU-SOC_FREQCHIP-FR8008HP_C7293546.html) |
| An FR800x SDK exists ("fr8000" on Gitee) but could not be opened (HTTP 403); nothing else was found | I | search |
| No public reverse engineering, OpenOCD target or custom firmware for the FR800x family | V (searched) | search |
| The sibling FR801xH family: SDK on [Gitee](https://gitee.com/freqchip/FR801xH-SDK), mirror with the vendor tools on [GitHub](https://github.com/zoobab/FR801xH); builds with GCC (arm-none-eabi) but links closed BLE stack libraries; no licence file | V | those pages |
| FR801xH flashing: a USB-to-UART converter on PA2/PA3 supports erase and write, a J-Link (SWD, PC6/PC7) writes only; the boot program talks to the tool after power-on, no boot pin is named | V (FR801xH) | [Tuya guide](https://developer.tuya.com/en/docs/iot/burn-and-authorize-FR801xH-series-chip?id=Kasrepep3xrf1) |

### The module as it is (owner's hardware and analysis, 2026-12-07)

| Fact | Tag |
|---|---|
| The module's flash (at least the first 512 KB, firmware about 135 KB) was read over its Bluetooth OTA service with the read-only command (a single read; not yet repeated and compared); the sha256 of the 512 KB file starts 2b49ef1f | V |
| The module runs **one application** that does everything: the serial link to the keyboard, the Bluetooth vendor service, the LCD driver and the user interface. There is no second processor | V (Ghidra) |
| Memory map of this chip differs from the FR801xH docs: flash window and SRAM at different base addresses, so FR801xH addresses must not be reused | V (Ghidra) |
| LCD: SPI with DMA, 320 x 172, RGB565, the full initialisation sequence is known; the controller is probably a Jadard JD9853 | V (sequence), I (controller) |
| Pins from the analysis: LCD CS PA5, RST PA2, TE PA3, backlight enable probably PA4; the serial link to the keyboard is UART0 at 115200 baud | V / I |
| The Bluetooth OTA service is the **unmodified SDK sample with no authentication**: it can read any flash and any memory, write memory, erase and write flash, and reboot. Reading and a memory write worked on the real module | V (hardware) |
| The module never sends the keyboard anything but acknowledgements to what it was sent (and poll answers); it has no message that carries data from the PC's Bluetooth link to the keyboard | V (Ghidra), I (complete) |
| The brightness register guessed earlier is not the visible backlight: no way to dim the screen was found | V (hardware) |
| Fonts, icons, the built-in animations and the user GIF slot sit above the 512 KB that was dumped (user GIFs near 10 MB, a dial record near 16 MB) | V |

### The FR800x SDK and tools (obtained 2026-12-14)

The official Gitee repository `freqchip/FR8000` answers HTTP 403 without an account, but a public fork ([suniv/FR8000](https://gitee.com/suniv/FR8000), last vendor commit July 2021, "repository doesn't specify license") could be cloned. It is kept in the private research folder, not in this repository.

| Fact | Tag |
|---|---|
| Contents: drivers (including an 8080/6800 LCD driver, PSRAM, SPI, PWM, USB), FreeRTOS and RT-Thread ports, Keil projects, ROM symbol list, `FR8000.FLM` flash algorithm, `JLinkDevices.xml`, `fr8000_config.exe`, a flashing guide (FR800x v1.0.0, 2021-05) | V |
| The BLE stack is only a closed library (`fr8000_stack.lib`, 1.6 MB, in the Keil/armcc archive format). No licence file; the repository states none | V |
| GCC: a Makefile and linker script exist only for the FreeRTOS and RT-Thread examples, and they still link the FR801xH library name (`fr8010h_stack`) and the FR801xH flash address (0x01000000). So GCC support for FR800x is stale or absent, and whether GNU ld can link the armcc library is **unknown** | V / U |
| **UART download pins on the FR800x: PA0 (chip RX) and PA1 (chip TX).** The boot program tries to talk to the PC tool right after power-up. Wiring order matters because the converter's TX can back-power the chip (connect ground last), or press reset after connecting | V (vendor guide) |
| **SWD on PC6 (clock) and PC7**, J-Link device entry: Cortex-M3, flash window at **0x10000000**, work RAM 0x11000000, loader `FR8000.FLM`. This matches the module's own firmware (flash window 0x10000000) | V (vendor guide + Ghidra) |
| The FR800x tool (`fr8000_config.exe`, Python 2.7) uses **the same serial command set as the FR801xH tool** (same opcodes 0 to 21, same packet layout, same `MAGIC` read enable); only the handshake text differs (`FR8000OK` instead of `FR801HOK`) | V (read offline, never run) |
| On this chip the UART0 pins default to PA0 and PA1, which are exactly the boot UART pins, and the stock firmware's flash code parks PA0 and PA1 around writes. So the module's link to the keyboard is probably **on the boot UART pins** | I |

**Test link (2026-12-14, host only, no hardware): the closed library links with GNU tools.** The 113 objects in `fr8000_stack.lib` are ordinary ELF files for Cortex-M3. GNU ld first rejects them (armcc writes the symbol table in an order GNU ld does not accept), and passing each object through `arm-none-eabi-objcopy` fixes that. With the ROM symbol list from the SDK (`syscall.txt`, 1006 symbols) turned into linker symbols, all 126 outside functions the library needs resolve; the only 12 others are armcc scatter-load symbols, which a GNU linker script defines. Linking every object (no section discarding) gives 169 KB of code, 0.8 KB initialised data and 3.9 KB zero-initialised data with no unresolved references; it is too big for the 128 KB flash region of the SDK's example linker script, so size will need care. This proves only that linking works, not that the result runs: start-up code, the jump table, the memory map and the SDK driver sources are untested. Licence status is unchanged (none declared).

**GNU build of the SDK example (2026-12-14, host only).** [`tools/screen_fw_gcc/`](../tools/screen_fw_gcc/README.md) builds the SDK's `ble_simple_peripheral` example with GNU tools and the closed library: our own vector table and linker script, 85 KB of code, reproducible with one script. The start of the resulting image matches the stock screen firmware's structure word for word where it is not address-dependent (same fixed words at the same offsets), which supports that the stock firmware was built from this SDK layout (flash window 0x10000000, code from 0x10002000, RAM vectors at 0x11000000). Differences seen: the image-size field (ours 0x19000 from the example, stock 0x30000) and the stack pointer. Not tested: that the image boots; the SDK's boot checks on the image are not documented.

If that last point holds, the keyboard processor's serial port to the screen (PB6/PB4) would reach the ROM boot loader, and the module could be reflashed through the keyboard itself, if the module can be reset into the boot window (the roles of the three control pins PA4, PA11, PC15 on the keyboard side are unknown). That would be a recovery path without soldering. It needs checking with a logic analyser and the board.

### The vendor's download tool (read offline, FR801xH version, never run)

`FR8010H_Download_Tool.exe` is a Python 2.7 / Qt program. Unpacked offline, its `uart` module shows the **ROM boot protocol** over a serial port (115200 8N1, baud can be raised to 230400, 460800 or 921600):

- Handshake: the chip sends text containing `f` and `reqchip` after reset; the tool answers `FR801HOK` and the chip answers `ok`. The tool then writes one byte (3) to a system register in RAM to set up the chip, and asks for the storage type.
- Packet: 7-byte header = command, address (4 bytes, little endian), length (2 bytes, little endian), followed by data for write commands.
- Commands: 0 get type, 2 write flash, 4 write RAM, 6 read enable, 8 read flash, 10 read RAM, 12 block erase (4096 bytes), 14 chip erase, 16 disconnect, 18 change baud rate, 21 run code in RAM. The tool also downloads a small helper program to RAM and runs it before flashing.
- **Read-out is enabled with the fixed text `MAGIC` sent in the read-enable command**: a constant in the tool, not a secret. That points to **no real read-out protection in the ROM**, at least on the FR801xH. **I** for the FR8008HP: the FR800x ROM and tool may differ (a third-party note says the FR3000 and FR8000 tools are not interchangeable).
- The tool also has a flash-protect option and a "config" side (keys, Bluetooth address, tone files); not needed here.

## Assessment

**It is further along than first thought.** The module can be read and written over the air without soldering and without any lock, and the stock firmware is understood well enough to know what a replacement must do. The remaining blockers are different:

1. **The Bluetooth stack.** The chip's controller is in ROM, but the host stack (and the SDK's BLE profile code) comes as closed libraries in the FR800x SDK, which could not be opened here. Without them there is no Bluetooth at all. The same code is inside the dump, but copying it out of the manufacturer's image would break the project rule against reusing proprietary code and redistributing the manufacturer's firmware. Obtaining the FR800x SDK in a browser (and reading its licence) is the first thing to settle.
2. **A full replacement has to redo everything the stock firmware does**: the serial command parser (documented), the LCD driver (the initialisation is known, the panel offsets are not), the user GIF storage in the 16 MB flash and PSRAM, the Bluetooth service the PC app already talks to, and the clock, weather and system-info pages. No part of the stock image can be reused.
3. **Recovery is not proven.** The SDK's over-the-air update writes the new image to the inactive of two slots and only switches after a successful check, so a bad image should leave the old one running (I; this is the SDK sample's design, not tried on this unit, and the stock layout has the staging area at 0x32000). The ROM serial boot loader (PA2/PA3 on the FR801xH; the FR8008HP pins are not confirmed) is the fallback, but it needs soldering to pads that have not been found.
4. **Only 512 KB of 16 MB is backed up.** A restore of user GIFs and settings needs the rest; `tools/screen_flash_backup.py` (read-only, not yet run) is written for that.

The earlier hope that the stock firmware could be made to carry data from the PC to the keyboard ([investigation-screen-relay.md](investigation-screen-relay.md)) now looks very unlikely: the stock module sends the keyboard only acknowledgements.

## Recommended path

Zero risk, done in this session: read the existing dump analysis; unpack and read the vendor tool offline (above); write the read-only full-flash backup tool.

Done 2026-12-14: the FR800x SDK and tools were obtained (above) and read; the backup tool was checked on the first 8 KB (identical to the earlier dump) and a full read-only backup was started (see Status at the end).

Next, zero risk (owner):
1. Photograph both sides of the screen module's board; re-read the chip marking; look for the UART pads (PA0/PA1), SWD pads (PC6/PC7), reset and ground.
2. Capture the serial lines to the screen module with a logic analyser while the keyboard powers up.
3. Read the SDK licence situation with Freqchip (sales@freqchip.com is the contact their repository gives), since the SDK declares none.

Then, only if the SDK is usable and licensed: build a minimal test firmware that does nothing but blink or print on the serial link, and try it on a **spare module** through the over-the-air update. Nothing is written to the owner's only module until the full backup exists twice and the spare module has been recovered at least once.

## Decision points

- If the FR800x SDK cannot be obtained or its licence forbids use: stop. The PC-side program remapper stays the wireless answer.
- If the SDK works: the smallest useful goal is a firmware with the serial commands, a clock and status page, and a Bluetooth write that is forwarded to the keyboard as a new frame type. That is still a complete replacement of the stock firmware.
