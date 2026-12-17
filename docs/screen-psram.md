# Screen module: the 2 MB PSRAM (investigation and test image, 2026-12-17)

Design note for the PSRAM test image `firmware/screen/psram_test/`. **Built, not run on any module yet.** Tags: **V** verified
(our analysis of the stock firmware and the boot ROM; nothing here has been seen on hardware yet), **S** FR800x SDK headers
(register layouts and values only; no SDK code is used), **I** inference, **U** unknown. The SDK, the stock firmware and the ROM
stay private; only facts and our own wording are written here. Related: `screen-ram-clock.md` (the RAM and clock tests this
follows), `investigation-screen-firmware.md` (boot ROM, recovery).

## 1. What the PSRAM is

| Finding | Tag |
|---|---|
| The FR8008HP package holds 2 MB of PSRAM next to the 16 MB flash, behind a second QSPI controller | V (FR800x specification), see section 1 of `screen-ram-clock.md` |
| Controller registers at 0x500F0000 (the SDK calls it "QSPI0"; the flash controller is at 0x500B8000) | S (platform header); V (the stock firmware's data image holds 0x500F0000 in the pointer its PSRAM set-up functions use, flash 0x2368C -> RAM 0x11003934) |
| Direct-access window: 0x22000000 (set as the controller's remap address; the SDK's own test also writes there) | S, V (stock set-up writes 0x22000000 into the controller's remap register) |
| Size of the window | 2 MB = 0x200000 by the specification (V); that the whole range works and does not alias is **U**: the address-in-address stage tests it |
| 0x22000000 to 0x23FFFFFF is also the Cortex-M3's bit-band alias of SRAM. The stock firmware and the SDK use it as PSRAM, so on this chip it reaches the controller | V (stock firmware), I (no alias hardware active) |
| Wiring: the controller's pins are port C pins PC0 to PC5, function 0xC (clock, chip select, four data lines in some order). The controller's `qspi0_remap` bit (register 0x50000008 bit 7) is left at its reset value: "mapped to port C" | V (stock: six calls `system_set_port_mux(2, 0..5, 0xC)`, bit 7 untouched), S (bit meaning). The order of the six signals is **U** and not needed |
| The module's own pins in use (PA0 to PA5, PB0, PB2 to PB5) do not overlap PC0 to PC5 | V (`investigation-screen-firmware.md`, stock GPIO table) |

## 2. Bring-up sequence of the stock firmware (V)

Our analysis of the stock `psram_init` (called once from the start-up, and again after every wake from deep sleep, which also
re-runs the display and buffer set-up: V). The order matters; the test image follows it.

| # | Step | Register / value | Tag |
|---|---|---|---|
| 1 | Clock enable bit 5 and bus clock bit 26 | 0x50000004 \|= 0x20; 0x50000010 \|= 0x04000000 (both already set by our display set-up) | V |
| 2 | Stock changes the **flash** controller's reference clock (register 0x50000008 bits 8-9 = 1 = 96 MHz, bit 12 set) and calls a RAM routine that sets the flash controller's baud divider to 2 and its capture delay | 0x50000008, flash controller at the pointer in RAM 0x11000208 | V. **Not done by the test image** (see below) |
| 3 | Pins PC0 to PC5 to function 0xC | 0x50000028 nibbles 0 to 5 = 0xC (ROM routine `system_set_port_mux`, whose body we read: one nibble per pin) | V |
| 4 | Controller clocks: bits 22-23 (pad output control) cleared, bits 10-11 (reference select) = 1 (96 MHz), bit 17 (reference clock) and bit 19 (bus clock) set | 0x50000008 | V (stock arithmetic), S (field names) |
| 5 | Reset enable, reset: controller command engine, opcodes 0x66 then 0x99, no address or data | 0x500F0090 = opcode << 24, then execute bit; wait until progress bit (bit 1) clears | V (command words 0x66000000, 0x99000000 in the stock constant table), S (layout) |
| 6 | Wait 50 us | stock `co_delay_10us(5)` | V |
| 7 | Quad mode on: opcode 0x35 | same command register | V (0x35000000), S |
| 8 | Controller set-up: read command 0x0B, instruction, address and data all four-wire, 4 dummy cycles, no mode byte, mode bits 0; write command 0x38 (quad page program), address and data four-wire, no dummy, write-enable latch off; clock polarity and phase 0; direct access on, legacy off, address remap on, baud divider 2 (field 0), address decoder on; status polling off; capture: loop-back clock on, delay 3; delay register: start 2, end 2, de-select 2; chip-select control: read break on, page-boundary protect on, CS off after the first byte on, page boundary 0x40; remap address 0x22000000 | registers 0x04, 0x08, 0x28, 0x00, 0x38, 0x10, 0x0C, 0xB4, 0x24 | V (every value read from the stock disassembly), S (field positions) |
| 9 | Controller enable | 0x500F0000 bit 0 | V |

The stock firmware does **not** read an ID, set the IO LDO, or wait for any status after step 9: it just uses the window.

**What differs from the SDK driver (S):** the SDK additionally switches the IO LDO (PMU register 0x08 bit 3) first and has the same
values as the stock firmware for everything else. The stock firmware never writes that PMU bit in its PSRAM set-up, and its
general PMU set-up (`pmu_sub_init`) writes registers 0x09 and 0x0B, not 0x08. Whether the PSRAM needs the switch when our image starts
(the ROM has not run its later start-up stages; the stock firmware has run its whole PMU set-up) is **U**. The test image reads the
register first, sets bit 3 only if it is clear, and reports which of the two happened (info bits 1 and 2): that answers the question.

**Why the test image skips step 2:** it is about the flash controller, not the PSRAM, and changing the flash's reference clock
while our own code runs from flash is the one thing here that could break instruction fetch. Nothing in the PSRAM path needs
it (V: the PSRAM controller has its own clock enables and reference select in step 4). Whether the stock firmware needs step 2 for
some other reason is **U**.

## 3. Speed and mode (E = estimate, not measured)

- Mode: quad (QPI-style: opcode, address and data on four lines), read 0x0B with 4 dummy cycles, write 0x38. V (stock values).
- Clock: reference 96 MHz, baud divider 2: serial clock **48 MHz** (I: field 0 = divide by 2 per the SDK enum). Raw ceiling 4 bits x 48 MHz = 24 MB/s.
- Overhead per access: the command (2 cycles in quad), address (6), dummy (4 on reads) are paid per burst; the controller breaks a burst at the
  page boundary 0x40 (units U, 64 bytes I). One 32-bit read costs about 12 + 8 = 20 cycles = 0.42 us (about 9.6 MB/s at best); a 64-byte
  burst costs 12 + 128 = 140 cycles (about 22 MB/s). E. A CPU at 48 MHz adds its own loop overhead. The test image measures
  word loops and eight-word LDM/STM bursts separately, read and write.
- Full-screen frame (320 x 172 x 2 = 110,080 bytes = 0x1AE00): at 8 MB/s about 14 ms to read or write completely; a DMA flush to the display is limited by the display
  link (about 12 million pixels a second, `screen-speed.md`), not by the PSRAM. E.

## 4. How the stock firmware uses it (V, from the decompiled stock firmware)

- **Two full-screen frame buffers**, 0x1AE00 bytes each. A small state block in RAM (0x110038A0) holds, at +4 and +8, the two buffer pointers;
  in the stock firmware's initial data they are 0x22000000 and 0x2206A088 (the gap, and why the second is not at 0x2201AE00, is **U**). A
  further pointer, 0x22110000, sits in RAM at 0x11003854; what it points to is **U**.
- Drawing: the UI code draws into the buffer that is not being sent (rectangles, text and sprites are written pixel by pixel, RGB565 already
  **byte-swapped to big endian**, so the DMA needs no conversion). `fb_clear_both` zeroes both buffers at set-up (`memclr` of 0x1AE00 each); `fb_clear`
  zeroes the draw buffer before a page.
- Flip: `swap_framebuffers` waits until the previous DMA flush is finished, starts the flush of the buffer just drawn and exchanges the draw / show
  indices. Two state bytes hold which buffer is drawn and which is shown.
- Flush: the buffer goes to the display as seven DMA blocks of 4000 words (16,000 bytes each; total 112,000 bytes, the last block is cut short to
  110,080), source address = buffer pointer + n x 16,000, **read straight from PSRAM by the DMA**, destination the display's SPI FIFO in quad mode with the
  RAMWR command (0x32, address 0x003C00 sent first), chip select PA5 handled by software. The DMA interrupt sets the "ready" flag the next flip waits on.
- Window: 0, 0x13F, 0, 0xAB (the 320 x 172 area, the 34-row offset is added by the display's own coordinates in the stock code).
- So the PSRAM is used as CPU-written, DMA-read frame memory; it holds no code. Whether other assets (animation frames, the 0x22110000 area) live there is **U**.

## 5. What it would take for our firmware (proposal, nothing built beyond the test image)

1. **Same sequence as section 2**, steps 1, 3 to 9 (once the test image has shown which of the PMU steps is needed). About 80 bytes of code plus a few register constants. Called at start and again after a deep sleep or any power loss of the module (contents are not kept across power loss, and the stock firmware re-runs the whole bring-up on wake: V).
2. **One frame buffer in PSRAM** (110,080 bytes at 0x22000000, byte-swapped RGB565), drawn by the theme code with the existing widget routines writing words instead
   of sending pixels; then one DMA flush (our `dma_setup` path, source address in the PSRAM window, destination the display FIFO as today). Gains: no flicker (the display always shows a complete frame), widgets can overlap and be
   alpha-blended against the buffer, dirty-rectangle updates cost only the changed area, and the CPU is free during the flush. 0x1AE00 of 0x200000 is 5 %.
3. **Second buffer** (+0x1AE00): flip between two for tear-free animation, as the stock firmware does. The controller serves one AHB master at a time (I), so a flush from one buffer slows CPU drawing in the other; to be measured.
4. The remaining 1.8 MB: decoded animation frames, album cover and notification pages (now in the 36 KB RAM), larger fonts, a sprite cache.
5. Decision after the test: if word writes into the window are slow (below about 5 MB/s) the draw code should compose a strip in RAM and copy it with 8-word bursts (the burst numbers decide).

Do not start step 2 before the test image passes on the owner's module with all five stages and the speed numbers are known.

## 6. The test image `psram_test` (built; **not run**)

`firmware/screen/psram_test/` (new files only): `psram_test.c`, `psram_test.ld`, `build.sh`, `.gitignore`. `sh build.sh` gives `psram_test.bin`, 6,140 bytes of
image padded with 0xFF to 0x26000 like `screen.bin` (155,648 bytes; SHA-256 8ca99161...f35b4 of the first build). Build: `arm-none-eabi-gcc -Os -Wall -Wextra -Werror`, no warnings. Header as `screen.bin` (entry, stack 0x11005C00,
flash options bits 25 and 10, QSPI divider 1, boot-loader window 30 ms). Code and constants run in place from flash, variables in RAM from 0x11003000 (56 bytes). Our own code; the display set-up, init table and the 5 x 7 font are
the ones of `firmware/screen/app` (the font header is included from there). It does not speak the keyboard protocol: it prints text on the UART like `hello`. The theme, animations and keyboard link are absent.

**Flow, with the guard against a hang:**

1. UART `PSRAM-TEST v1 A`, CPU to 48 MHz through the ROM routine, cycle counter on, display and backlight up. Nothing risky has happened yet.
2. **Marker check.** Before each stage the image writes a magic word and the stage number to RAM at 0x1100DFF8 (the top 8 KB passed the owner's RAM test; the ROM does not use it, V
   in `screen-ram-clock.md`). The marker is cleared when the test ends. If the image finds the magic at the next start (the previous run was reset by the watchdog or otherwise cut short **without losing RAM power**), it prints which stage that was
   and does nothing else, so it cannot loop. After a power loss RAM is random and the test simply runs. Whether RAM survives a watchdog reset is **U**.
3. **PMU access** through the FRSPIM block (0x50020000: control +0, write data +4, read data +8; V stock access routines, S layout). Every wait has a timeout.
4. **IO LDO** (PMU 0x08 bit 3): read, set only if clear (S; see section 2). **Watchdog** armed with the stock firmware's settings (count 0x27100, timeout length 0xFF, reset not disabled, enable, PMU register 0x56 bit 4: V stock start-up, S register names), read back as enabled. It is fed
   between all stages and every 8 KB inside the long loops (about every 0.1 ms to a few ms of work). The real timeout is **U** (160,000 counts: if the counter runs at 32 kHz about 5 s, I). **If the watchdog cannot be armed, nothing touches the PSRAM controller or window**: the image reports "NOT RUN" and the info word says why.
5. **Controller bring-up** (section 2, steps 1, 3 to 9) with a 20 ms timeout on every idle and command wait; the controller's ID register at +0xFC is read once its clocks are on and must not be 0 or 0xFFFFFFFF; the command engine reads the PSRAM's ID with 0x9F before quad mode (3 bytes, S layout; **informational only**, the meaning of the three bytes is not verified and not part of pass/fail).
6. **Stages over the window** (each announced on the screen, the UART as `S2 ` to `S6 ` and in the marker):
   2. walking one and walking zero through all 32 data bits (64 patterns), neighbours with opposite pattern, at the start, the middle and the end of the window;
   3. address-in-address over the **whole 2 MB**, then its complement (finds stuck or aliased address lines and a smaller real window);
   4. pseudo-random (xorshift) over the whole 2 MB, then its complement; all written before read;
   5. byte stores read as words, halfword stores read as words and bytes, in a 4 KB block at 1 MB (little endian);
   6. speed: 256 KB at 512 KB, word-loop write and read, eight-word LDM/STM burst write (and verified) and read, timed with the CPU cycle counter, 10 x MB/s (1 MB = 10^6 bytes).
7. Watchdog switched off again (read back; if that fails the idle loop keeps feeding it), marker cleared, result shown and printed.

**Result bit-field** (like the RAM test's, section 3 of `screen-ram-clock.md`): bit 0 all stages ran to the end, bit 1 everything passed, bit 2 controller up (all set-up steps answered), bits 3 to 7 walk, address, random, widths, speed good, bits 8-15 word-loop write MB/s (whole number),
16-23 word-loop read MB/s, 24-31 first bad 64 KB block of the window (0xFF = none). Info word: bit 0 watchdog armed, 1 IO LDO already on, 2 IO LDO switched on by us, 4 watchdog off again, bits 8-15 last set-up step reached (7 = done). On the screen: title, PASS / FAIL / NO CONTROLLER RESPONSE / NOT RUN, ID and result, five
stage lines (green OK, red FAIL, grey not run), word and burst rates, and for a failure the first bad address, the value read and the value expected. The same on the UART as one line (`PSRAM res=... info=... id=... ctrl=... W= R= BW= BR= bad= got= exp=`); `winhid.py screen boot` captures it (the keyboard
only keeps the first bytes after a start, so the screen is the primary report).

**What the test does not prove:** it is one run of about 3 s. It does not test retention across screen-off or deep sleep, DMA reads from the window, the stock firmware's step 2, other baud dividers, or temperature. Passing it is not "fully verified"; running our own frame buffer from it needs the longer tests of section 5.

## 7. Risks and recovery

| Risk | Consequence | Mitigation / recovery |
|---|---|---|
| Any CPU access to 0x22000000 while the controller is off, unclocked or the PSRAM is not answering stalls the bus; there is no timeout on that access | the CPU stops; the screen shows the last stage line | Watchdog armed first; image refuses to touch the window without it. If it does not fire (**U**, timing and effect never seen), unplug the screen cable. |
| Register access to the controller before its clocks are on | same stall | the clocks are enabled first (step 4); the first controller read is the ID register after that. |
| Watchdog resets the module in a loop | repeated screens "previous run did not end" or a flicker loop if RAM does not survive | each reset passes through the ROM's 30 ms boot-loader window, so the keyboard can always take the module over; unplugging the screen cable also stops it. |
| Watchdog left on by the image | module restarts about every few seconds after the test | the image disarms it and reads it back; otherwise the idle loop feeds it. |
| Watchdog timeout much shorter than assumed (below the 80 ms of one text row) | reset at the first stage lines | visible as "previous run did not end, stage 1 or 2"; the result then says the timeout is shorter and the next build must feed more often. |
| IO LDO switch or the pin function of PC0 to PC5 disturbs something else on the board | unknown (the stock firmware sets the pins the same way; the switch is the SDK's) | the image reports whether the switch was needed. |
| Writing the image | none new: the image never writes flash, touches no flash register, and keeps the 30 ms boot-loader window and the valid-image header | recovery is the usual one: `winhid.py screen romrestore` with the 16 MB backup's firmware area (`screen.bin` or the stock image), as in `investigation-screen-firmware.md`; a module left in the boot loader is reached by reconnecting its cable. |

Nothing in this image can change what the module keeps in flash; a failed run is cured by power-cycling the module (unplug the top half or its cable) and, if the module is to run the normal screen firmware again, writing `screen.bin` the same explicit way.

## 8. Unknowns that the first run answers

- Whether the PSRAM answers at all with only what this image does (IO LDO, no ROM start-up stages, no `pmu_sub_init`).
- Whether the IO LDO bit was already set (info bit 1) or had to be set (bit 2).
- The watchdog's real timeout and what it does with a stalled bus.
- Real window size, byte-lane behaviour of byte/halfword stores, read and write rates (word and burst).
- The meaning of the three ID bytes (given, not used).

## 9. How the owner runs it (existing explicit write flow)

1. Close the PC app. Disconnect the top half (so the keyboard is not talking to the screen).
2. Say "out".
3. In terminal tab c2: `python tools/screenwrite.py firmware/screen/psram_test/psram_test.bin` (one long-lived process, as in `screen-update.md`).
4. Reconnect; the screen shows the report after about 3 s. Photograph or read the `RES` and `INFO` values and the rates.
5. Back to the normal firmware: `python tools/screenwrite.py firmware/screen/app/screen.bin` the same way.
