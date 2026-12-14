# Investigation: new firmware for the screen module's chip (Freqchip FR8008HP)

Updated 2026-12-14 (night). Tags: **V** verified (source or hardware result named), **I** inferred, **U** unknown. The chip is **I**: the marking reads "FR800HP UQS1072429 TAP", which fits the Freqchip FR8008HP.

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
| Pins from the analysis: LCD CS PA5, RST PA2, TE PA3, backlight on/off PA4 (confirmed 2026-12-14); the serial link to the keyboard is UART0 at 115200 baud | V / I |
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
| On this chip the UART0 pins default to PA0 and PA1, which are exactly the boot UART pins, and the stock firmware's flash code parks PA0 and PA1 around writes. So the module's link to the keyboard is **on the boot UART pins** | V (confirmed below) |

**Test link (2026-12-14, host only, no hardware): the closed library links with GNU tools.** The 113 objects in `fr8000_stack.lib` are ordinary ELF files for Cortex-M3. GNU ld first rejects them (armcc writes the symbol table in an order GNU ld does not accept), and passing each object through `arm-none-eabi-objcopy` fixes that. With the ROM symbol list from the SDK (`syscall.txt`, 1006 symbols) turned into linker symbols, all 126 outside functions the library needs resolve; the only 12 others are armcc scatter-load symbols, which a GNU linker script defines. Linking every object (no section discarding) gives 169 KB of code, 0.8 KB initialised data and 3.9 KB zero-initialised data with no unresolved references; it is too big for the 128 KB flash region of the SDK's example linker script, so size will need care. This proves only that linking works, not that the result runs: start-up code, the jump table, the memory map and the SDK driver sources are untested. Licence status is unchanged (none declared).

**GNU build of the SDK example (2026-12-14, host only).** [`tools/screen_fw_gcc/`](../tools/screen_fw_gcc/README.md) builds the SDK's `ble_simple_peripheral` example with GNU tools and the closed library: our own vector table and linker script, 85 KB of code, reproducible with one script. The start of the resulting image matches the stock screen firmware's structure word for word where it is not address-dependent (same fixed words at the same offsets), which supports that the stock firmware was built from this SDK layout (flash window 0x10000000, code from 0x10002000, RAM vectors at 0x11000000). Differences seen: the image-size field (ours 0x19000 from the example, stock 0x30000) and the stack pointer. Not tested: that the image boots; the SDK's boot checks on the image are not documented.

### The vendor's download tool (read offline, FR801xH version, never run)

`FR8010H_Download_Tool.exe` is a Python 2.7 / Qt program. Unpacked offline, its `uart` module shows the **ROM boot protocol** over a serial port (115200 8N1, baud can be raised to 230400, 460800 or 921600):

- Handshake: the chip sends text containing `f` and `reqchip` after reset; the tool answers `FR801HOK` and the chip answers `ok`. The tool then writes one byte (3) to a system register in RAM to set up the chip, and asks for the storage type.
- Packet: 7-byte header = command, address (4 bytes, little endian), length (2 bytes, little endian), followed by data for write commands.
- Commands: 0 get type, 2 write flash, 4 write RAM, 6 read enable, 8 read flash, 10 read RAM, 12 block erase (4096 bytes), 14 chip erase, 16 disconnect, 18 change baud rate, 21 run code in RAM. The tool also downloads a small helper program to RAM and runs it before flashing.
- **Read-out is enabled with the fixed text `MAGIC` sent in the read-enable command**: a constant in the tool, not a secret. That points to **no real read-out protection in the ROM**, at least on the FR801xH. **I** for the FR8008HP: the FR800x ROM and tool may differ (a third-party note says the FR3000 and FR8000 tools are not interchangeable).
- The tool also has a flash-protect option and a "config" side (keys, Bluetooth address, tone files); not needed here.

### Full backup, boot ROM and a new Ghidra pass (night of 2026-12-14, read-only)

Everything here was read over the module's Bluetooth OTA service with read commands only (opcode 6 for flash, opcode 8 for the boot ROM at 0x0). Nothing was written. The files stay private (they contain vendor code and the module's Bluetooth keys).

| Fact | Tag |
|---|---|
| **Full 16 MB flash backup, read twice, identical** (sha256 d53d4267…7e74ab). Its first 512 KB equal the 2026-12-07 dump byte for byte | V |
| **128 KB boot ROM read twice, identical.** Its reset vector (0x6E5) and stack (0x1100C000) match the FR8000 SDK's ROM symbol list exactly, so the public FR8000 SDK is the right SDK for this chip | V |
| Flash layout seen from the dump and from the firmware's own constants: firmware image 0x0 to about 0x24000 (one image, no second copy), blank to 0x80000, fonts and pictures 0x80000 to 0x930000 (a resource pack starting with the text `HPLX`), a Bluetooth upload area at 0x5A4000, the user GIF area at 0xA4C000, a dial record at 0xFFA000, and Bluetooth bonding and key records at 0xFFD000 to 0xFFF000 (the last one starts with the text `FREQ`) | V (dump), I (roles of some areas) |
| The stock firmware contains the SDK's closed stack: 311 of its functions match functions of `fr8000_stack.lib` byte for byte (apart from addresses). So it was built with this SDK's library | V |
| **How the ROM starts the chip** (decompiled with the SDK's symbol names): it checks the flash, then, if the image's word at 0x60 is 0x51525251 and the handshake byte at 0x4C is 0xFE, starts the image at once. Otherwise it **opens the serial boot loader on PA0/PA1 at 115200 baud**, sends `freqchip`, waits for `FR8000OK` (one try per millisecond, as many tries as the byte at 0x4C says; 100 when there is no valid image) and answers `ok`; then it takes the 7-byte-header commands listed above | V (ROM decompile) |
| The stock image has 0x1E (30) at 0x4C: **the boot loader listens for about 30 ms after every reset of the module** | V |
| **The stock firmware's own serial link to the keyboard uses PA0/PA1 (UART0) at 115200**, exactly the ROM boot loader's pins and speed | V (stock firmware decompile) |
| A ROM-level safe update path exists: an image staged at flash 0x1000 is copied into place only if two CRC32 checks pass (header and image), and the valid-image word at 0x60 is written last, so an interrupted copy is retried at the next start. The ROM can also apply compressed delta updates | V (ROM decompile), untested |
| If the image is invalid (word at 0x60 wrong), the ROM stays in the boot loader instead of starting it | V (ROM decompile) |

What this means:

- **Recovery without soldering is likely possible through the keyboard itself.** The keyboard processor's UART5 (PB6/PB4) is wired to the module's PA0/PA1, and the ROM listens there after every module reset. If the keyboard can reset or power-cycle the module (one of the control pins PA4, PA11, PC15 may switch its power; unknown) and answer `FR8000OK` within 30 ms, it can erase and write the module's flash. And a broken image leaves the ROM in the boot loader for good, which is the easy case.
- **First step, passive:** the keyboard firmware now keeps the first 24 raw bytes it hears from the module after start-up or after a pin-set change, with the time of the first byte (`python tools/winhid.py screen boot`). If `freqchip` shows up, the keyboard sees the boot window. This sends nothing new to the module.
  - **Result (2026-12-14, owner's keyboard):** run after the restart at the end of a DFU flash, and again after the owner unplugged and replugged the keyboard (it has no power switch). Both times: first byte after 303 ms, normal module frames (`a5 35 …`, `a5 38 …`, `a5 fe …`), no `freqchip`. The same 303 ms both times suggests these are the module's replies to the keyboard's first commands, not a module start. ASSUMPTION: the battery keeps the module powered, so these keyboard resets did not reset the module and there was no boot window to catch. Open: whether any keyboard pin can reset or power the module.
  - **Result 2 (2026-12-14): the boot window is reachable from the keyboard. VERIFIED once.** The owner disconnected the screen module's cable, plugged in USB (the keyboard started a fresh capture with nothing on the line: 0 bytes), then reconnected the screen cable with the keyboard running. Capture, 17,522 ms after the keyboard start: `00 66 72 65 71 63 68 69 70 …` = `\0freqchip` followed by `chip id & mac:\r` (the ROM goes on to print the chip id and MAC; only the first 24 bytes are kept, so these were not captured). Afterwards the module started normally and answered the keyboard (22 frames). So the keyboard's UART5 (PB6/PB4) does receive the ROM boot loader on the module's PA0/PA1, and a module power-up is enough to open the window. Not yet tested: answering `FR8000OK` within the window from the keyboard; a way to power-cycle the module without unplugging its cable.
- **Next step, read only (built 2026-12-14, not yet run):** `zd_screen_rom.c` and `python tools/winhid.py screen rom [addr] [len] [--compare backup.bin]`. After arming, the keyboard stops its own screen traffic (stray bytes inside the window would make the ROM skip the boot loader), waits up to 2 minutes for `freqchip`, answers `FR8000OK` from the main loop (the longest loop pass measured is well under 1 ms, the window is 30 ms), waits for `ok`, then sends three commands only, all fixed in the code: read enable (6, data `MAGIC`), read flash (8, at most 256 bytes) and leave (0x10 with address 1, which makes the ROM start the module's firmware as after the window). There is no erase, write or run command in the keyboard code. Read from the ROM decompile, not yet seen on hardware: replies are 7 bytes (`07` read enabled, `14` refused, `11` left), a read reply is `09`, the address and length echoed, then the data; flash addresses are 0-based. If the module is left in the boot loader (no reply to leave), reconnecting its cable again starts it normally, because the ROM gives up after 30 ms without an answer.
  - **Result (2026-12-14, owner's keyboard): VERIFIED once.** Armed, screen cable reconnected 5 s later. The keyboard answered the greeting in time, got `ok`, read enable was accepted (`07`), the read of 128 bytes at flash 0x0 came back as `09` with the address and length echoed, and the leave command was answered (`11`). Bytes from the ROM: 151, exactly the expected 2 + 7 + 135 + 7. **The 128 bytes match the 16 MB backup at offset 0** (image header, including the valid-image word 0x51525251 at 0x60), which also confirms that read addresses are 0-based. The module then started its firmware and answered the keyboard as usual. So the keyboard can reach the ROM boot loader both ways without any adapter or soldering; only a reconnect of the screen cable is needed to open the window. Not tested: erase and write (deliberately not in the keyboard code), larger reads, and a restart of the module without touching its cable.
- **Next, read only (built 2026-12-14, not yet run): a whole range in one session.** Arming with the "stay" flag keeps the boot loader's command loop open after the first read; the PC then asks for one 256-byte read at a time (`winhid.py screen rombackup <start> <end> --out F --compare backup.bin`) and finally sends leave. If the PC goes quiet for 10 s, the keyboard sends leave by itself so the module starts. Still only read enable, read and leave. Goal: read the firmware area (0x0 to 0x30000) through the keyboard and compare it with the Bluetooth backup, so a backup no longer depends on the module's own firmware running.
  - **Result (2026-12-14, owner's keyboard): VERIFIED once.** 0x0 to 0x30000 (196,608 bytes, 768 reads of 256 bytes) in 47 s, about 4 KB/s at 115200 baud, then leave answered and the module started normally. **Identical to the 16 MB Bluetooth backup over the whole range** (same SHA-256). In the backup the used 4 KB blocks below 0x80000 are 0x0 to 0x26000 (slightly more than the 0x24000 estimated earlier); 0x26000 to 0x80000 is blank (all 0xFF). A full 16 MB read this way would take about 70 minutes at this speed; the ROM's baud-rate command (18) could shorten it but is not used.
- **Next, control pins (built 2026-12-14, not yet run):** the module answers only while the keyboard holds PA4, PA11 and PC15 high (docs/protocol-specs.md), so one of them may switch its power or reset. `winhid.py screen rompin <pin> [ms]` arms the read test, drives one pin low for 200 ms (up to 2000), puts it back, and waits 3 s for `freqchip`. A greeting means that pin restarts the module, and the read test then runs as usual (read 128 bytes at 0x0, leave). The pins are ones the keyboard already drives; an older build kept PA4 and PA11 low on battery without harm.
  - **Result (2026-12-14, owner's keyboard): no pin restarts the module.** PA4, PA11 and PC15 each pulled low for 200 ms and for 2000 ms, and all three together for 2000 ms: no greeting within 3 s after any pulse (not one byte received), and the module answered the keyboard normally afterwards. So none of these pins cuts the module's power or resets it, at least not within 2 s. Recovery still needs the screen cable reconnected (or the battery disconnected) to open the boot window; with a broken image this does not matter, because the ROM then stays in the boot loader. Repeated once with the owner watching the screen: same result, and no visible change on the screen (no flicker, no blanking) during any pulse. Not tested: longer pulses, pins held high-impedance instead of low.

### Second decompilation pass (2026-12-14, offline)

An Opus 5.5 pass over the full dump and the boot ROM named most of the stock firmware's functions (about 890 of 1167, up from 414; each name tagged verified or guess, from SDK library matches, ROM calls and register use). The detail stays private; the conclusions:

| Fact | Tag |
|---|---|
| Start-up follows the SDK pattern: power unit, clocks, serial link at 115200, Bluetooth address from the chip's efuse, Bluetooth stack, the vendor service and the Freqchip OTA service, real-time clock, a hardware watchdog, then the screen and the main loop | V |
| The main loop feeds the watchdog every pass, handles the serial frames from the keyboard (only the power command is handled straight in the interrupt), updates the page, and handles Bluetooth commands and uploads | V |
| After about 10 idle seconds the module sleeps and wakes on activity on its serial receive line from the keyboard | V |
| Display: 320 x 172 RGB565 over quad SPI, rows offset by 34, full-frame DMA updates from two frame buffers. The controller is not identified (ST7789-class is a guess) | V / I |
| **Backlight: on/off only (PA4), no brightness control.** The register earlier taken for brightness is the radio's transmit power, which explains why it never dimmed the screen | V (on/off), I (transmit power) |
| The tearing-effect line (PA3) is wired but the firmware does not wait on it | V |
| Pictures in the resource area are run-length sprites with optional per-pixel transparency; the user's still image and GIF frames are stored as raw RGB565 frames | V (format read from code), not yet checked by decoding a real picture |
| Pages: boot animation, status (clock, connection, battery, caps lock), WPM animation, dial (built-in animation, still image or GIF), settings and info | V |
| The serial command set from the keyboard is fully listed in the private notes (reset, baud rate, poll, power, status, time, weather, UI events, key presses for WPM, colours, temperatures); one command opens a flash-write session limited to the resource area | V |
| Two extra input pins (PA6, PA7) post UI events; whether anything is connected is unknown | V (code), U (board) |

Still open: the exact display controller, which checksum the ROM compares at the end of a delta update, and about 270 unnamed functions (mostly Bluetooth stack internals and small drawing helpers).

### Write test (built 2026-12-14, not yet run)

The boot-loader test code is now a build option (`ZD_SCREEN_ROM=yes`), off in normal and release builds. In that build, `winhid.py screen romwrite` runs the first write to the module, kept away from everything in use: it reads the 4 KB block at 0x70000 (inside the blank area 0x26000 to 0x80000) and stops without writing if any byte is not 0xFF; otherwise it erases the block (ROM command 12), writes 512 bytes of a test pattern in two 256-byte writes (command 2), reads the block back, erases it again and checks it is blank, then leaves the boot loader. The keyboard refuses erase and write outside 0x70000 to 0x80000 twice (in the USB request handler and again just before sending). From the ROM decompile: an erase works on whole 4 KB blocks (address rounded down), a write splits at 256-byte flash pages itself, and both reply with 7 bytes (`0D` erase, `03` write) echoing the address and length. Not known: whether the flash's own write protection is set (the read-back would show it).

**First run (2026-12-14): failed at the erase, bug found and fixed.** Step 1 passed (block 0x70000 blank); the erase got no reply, twice. Cause, in the ROM decompile: after the 7-byte header the ROM reads as many data bytes as the length field says for every command except the two reads, and our erase carried length 0x1000, so the ROM waited for 4,096 data bytes. The keyboard's "leave" was swallowed as data, it reported the session as ended and went back to its normal screen traffic, which the waiting ROM kept counting as data. After 4,096 bytes (about 5 minutes of normal traffic) the ROM would have run the erase (harmless: the blank test block) and then read further keyboard traffic as boot-loader commands, where a stray byte could act as an erase or write anywhere. The owner disconnected the screen cable; whether that point was reached is not known. Fixes: the erase now sends length 0 (the ROM then erases one 4 KB block, `flash_erase` defaults to 0x1000); and any session that ends without a confirmed leave reply now leaves the keyboard **silent** towards the screen (step STUCK) until the host clears it with `winhid.py screen romclear` after the module was power-cycled. Check afterwards (same day, fixed build): 0x0 to 0x80000 read through the keyboard (512 KB in 123 s) is **identical to the backup** (firmware, the blank area and the test block), and the module started normally. Not checked: the rest of the 16 MB (pictures, Bluetooth records), which only an unlikely stray command could have touched.

**Second run (2026-12-14, fixed build): erase and write accepted, but the write did not change the flash.** Block 0x70000 blank; erase answered `0D`; both 256-byte writes answered `03` with the right echo; the read-back differed in 510 of the 512 pattern bytes, which is what an unchanged blank block gives (the pattern contains 0xFF twice); the final erase and blank check passed; leave answered; the module started normally. So the boot loader takes the commands but the flash does not program. Whether the erase did anything cannot be told (the block was blank before). Leading explanation (from the ROM decompile, not verified): the flash's own write protection in its status register. The ROM's staged-update path clears protect bits before copying an image, using a mask from the image header at 0x1080, which shows that protection is part of the design; the stock image has 0 there. The ROM has commands to read the status register (0x1B, reply 0x1C) and to write it, also in a volatile form that is lost at power-off (0x1D). Next, read only: read the status register through the keyboard.

**Status register read (2026-12-14, read only): the flash is write-protected.** Through the keyboard, ROM command 0x23 answered `24 20 42 18 …` (JEDEC ID `20 42 18`: manufacturer code 0x20, capacity code 0x18 = 128 Mbit = 16 MB, matching the size read; exact part not identified yet) and command 0x1B answered status register 1 = **0x7C** and status register 2 = **0x02**. In the usual SPI NOR layout that is all block-protect bits set (BP0 to BP2, TB, SEC or BP3/BP4: the whole array, or nearly, protected), status-register protect bits SRP0/SRP1 clear (the register can be changed by software), and QE = 1 (quad mode on, which the module's quad reads need). This explains the second write test: the ROM accepted erase and write, and the flash ignored them. The ROM's command 0x1D can write the status register either permanently or in a volatile form that is lost at power-off (from the decompile: bit 17 of the address field selects permanent, bit 16 selects writing both registers). A volatile write of SR1 = 0x00 with SR2 = 0x02 kept would lift the protection until the module is next powered off.

**Next (built 2026-12-14, not yet run): `winhid.py screen romwrite --unprotect`.** Inside one boot-loader session: read the status register, lift the protection with the volatile write (SR1 0x00, SR2 0x02), read it again and stop if the flash did not take it, run the write test on block 0x70000 as before, then put the protection back (volatile SR1 0x7C, SR2 0x02) and read it again. The ROM's flash command table confirms the volatile path (opcode 0x50, volatile write enable, then 0x01 write status with both registers). The keyboard sends only these two status values and never the permanent form (address bit 17); the erase/write window is unchanged. Unplugging the screen cable afterwards restores the protection in any case.

**Result (2026-12-14, owner's keyboard): WRITE TEST PASSED. VERIFIED once.** Status before SR1 0x7C / SR2 0x02; after the volatile write SR1 0x00 / SR2 0x02; block 0x70000 blank; erased; 512 bytes written; read back matches the pattern with the rest of the block blank; erased again and blank; protection back on (SR1 0x7C / SR2 0x02); leave answered; the module started normally. So the keyboard can erase and write the screen module's flash through the ROM boot loader, once the volatile write protection is lifted, and put everything back as it was. With the full backup and the proven read path, this makes a replacement of the screen firmware recoverable without any adapter.

**Next (built 2026-12-14, not yet run): identical rewrite of the firmware area, `winhid.py screen romrestore --image backup.bin`.** Needs a keyboard build with `ZD_SCREEN_ROM=yes ZD_SCREEN_ROM_RESTORE=yes` and a session armed for restore (an explicit flag in the arm request); only then does the keyboard accept erase and write in 0x0 to 0x26000 as well as the test block. Sequence: read the whole firmware area and compare it with the image (stop, writing nothing, if it differs, unless `--force`); lift the write protection (volatile); then for blocks 0x1000 to 0x25000 and **block 0 last**: erase, write the non-blank pages, read the block back and compare, one retry; put the protection back; leave. Block 0 holds the image header, so until it is rewritten the ROM keeps its 30 ms window at every power-up, and if block 0 is ever missing the ROM stays in the boot loader (it does not start an image without the valid-image word at 0x60): in both cases a cable reconnect and a new restore reach it. Once anything has been written, a failure no longer sends "leave" (that could start a half-written firmware): the PC tool stops, and the keyboard turns silent after 10 s idle (STUCK) and keeps the module in the boot loader.

### Screen board photos (owner, 2026-12-14)

Component side of the screen board, photographed in the case. V = read from the photo, I = inference.

| Fact | Tag |
|---|---|
| Main chip **FR8008HP**, marking `UQS107`, date code `2429` (likely 2024, week 29), QFN package | V (marking), I (date) |
| **24.000 MHz crystal** next to it | V |
| **No separate flash chip on this side.** The 16 MB read over Bluetooth and through the boot loader is most likely inside the FR8008HP package; the back of the board has not been photographed | I |
| **Four labelled through-hole pads at the bottom edge: GND, VCC, RX, TX.** Very likely the chip's download UART (PA0/PA1, the boot-loader pins), the same signals the keyboard reaches. A 3.3 V USB-serial adapter on these pads would be a second recovery route, independent of the keyboard. Not measured: which pad goes to which chip pin, and VCC's voltage. Do not power the board from an adapter while the keyboard also powers it | V (labels), I (role) |
| **Eight spring (pogo) pins on the right edge**: the connection to the keyboard's main board (power, UART, control pins) | V (pins), I (count of signals in use) |
| **13-pin flex connector for the display panel**; the panel's flex is marked 1 to 13 and has two larger pads at its end, likely the backlight LED | V, I |
| A SOT-23 part marked `34K` near the flex connector: role unknown (backlight switch or regulator are guesses) | V (marking) |
| Two unlabelled ring pads near the round sticker: possibly SWD (PC6/PC7) test points, not checked | V (pads), I (role) |
| The round white sticker with a 1 to 12 dial is a factory date or inspection sticker, not a component | I |
| No reset button | V |

**Display controller: Jadard JD9853 (strong inference).** The stock firmware's display start-up sequence (private decompile) opens with the register-unlock command `DF 98 53`, which is the JD9853's documented password sequence, and it drives the panel over quad SPI with the instruction-plus-address framing (`0x32`, address `0x00 cmd 00`) that the JD9853 and similar QSPI controllers use. JD9853 panels of 1.47" with 172 x 320 pixels are a common part, which matches the 320 x 172 window with a 34-line offset seen in the firmware. Not verified on the panel itself (no marking visible on the flex). The same start-up code first pulses one module pin high, low, high with 120 ms steps, a panel reset; which pin this is (PA4, which the earlier pass named as the backlight switch, or another) is not settled.

## Assessment

**Further along than first thought, and recovery now looks solvable.** The module can be read over the air without any lock, a full verified backup exists, the exact SDK and its ROM are known, and the ROM's boot path is understood. What is left:

1. **Licence of the Bluetooth library.** It links and builds with GNU tools (above), but the SDK declares no licence. Fine for personal builds; ask Freqchip before shipping it with anything.
2. **A full replacement has to redo everything the stock firmware does**: the serial command parser (documented), the LCD driver (the initialisation is known), the user GIF storage, the Bluetooth service the PC app talks to, and the clock, weather and system-info pages. The stock fonts and pictures already in the module's flash could be drawn by a new firmware in place (they would not be copied or redistributed), but their format is only partly known.
3. **Recovery is likely but not proven.** Two routes: the ROM boot loader through the keyboard's UART (needs the handshake seen, and a way to reset the module), and the ROM's own staged update (an image that never starts leaves the ROM in the boot loader). Neither has been tried.

The earlier hope that the stock firmware could be made to carry data from the PC to the keyboard ([investigation-screen-relay.md](investigation-screen-relay.md)) looks very unlikely: the stock module sends the keyboard only acknowledgements.

## Recommended path

Done 2026-12-14 (zero risk): SDK and tools obtained and read; full 16 MB backup taken twice and verified; boot ROM read twice and decompiled; stock firmware re-analysed with all 16 MB mapped and 386 named functions; GNU build of the SDK example; passive boot-handshake capture added to the keyboard firmware.

Next, zero risk (owner):
1. Flash the keyboard build with the capture, power the keyboard off and on (and plug and unplug USB, which changes the pin set), then run `python tools/winhid.py screen boot`. If it shows `freqchip`, the boot window is reachable from the keyboard.
2. Photographs of both sides of the screen board (UART and SWD pads, reset, power switching).
3. Ask Freqchip about the SDK licence (sales@freqchip.com).

Then, only after step 1 succeeds: a keyboard-side tool that answers the ROM handshake and reads the module's flash through the boot loader (read-only first; read commands 6 and 8 only), and compare with the backup. Writing anything comes after that, and only with a proven way back.

## Decision points

- If the keyboard never sees `freqchip`: recovery needs the pads on the screen board (photos) and a USB-serial adapter, and nothing is written until that is proven.
- If the SDK licence is refused: personal builds only, or stop; the PC-side program remapper stays the wireless answer.
- If both work: the smallest useful goal is a firmware with the serial commands, a clock and status page, and a Bluetooth write that is forwarded to the keyboard as a new frame type. That is still a complete replacement of the stock firmware.
