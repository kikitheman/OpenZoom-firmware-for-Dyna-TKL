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

**A second module needs the power set-up first (2026-12-28, issue 1).** Release 1.1.0 switched the supply on 10 us before the first PSRAM command and did the
rest of the PMU set-up only when the radio started. A second user's module stopped dead soon after the first page: no interrupts, no fault. With the whole
PMU set-up first, 2 ms before the first command (as in the test images) and a check that 256 words come back, it starts and runs at 96 MHz (`ble_power_first`,
`ble_psram_start` in `ble_radio.h`). Which of the two differences matters is **U**: they were not tried one by one.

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

## 6. The test image `psram_test` (**run on the owner's module, 2026-12-17: passed**)

**Result (read from the screen by the owner; hardware-tested, one module):** all five stages green (walking bits, address-in-address, pseudo-random, byte/halfword/word widths, timing); `RES FF0513FF`, `INFO 00000715`. Decoded: all stages ran and passed, controller up, set-up reached step 7 (done); no bad 64 KB block anywhere in the 2 MB window (no aliasing seen by the address-in-address stage). Rates: word write 19.1 MB/s, word read 5.9 MB/s, burst write 21.4 MB/s, burst read 11.6 MB/s. **The IO LDO was not already on: our image switched it on (info bit 2), so the bit must be set before using the PSRAM.** The watchdog was armed and switched off again (info bits 0 and 4). Not yet known: long-term stability, behaviour with the display DMA reading the window, effect of the controller on keyboard-link timing. A 320x172 RGB565 frame (110,080 bytes) would take about 5.8 ms to write by words and about 9.5 ms to read in bursts.

Image note: the image carries the tag `OpenZoom screen firmware v5` so that `tools/screenwrite.py` accepts it; restore the normal firmware with `screen.bin` afterwards.

(Below: the description of the image as it was before the run.)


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

## 7. The frame-buffer demo `psram_fb` (**run on the owner's module, 2026-12-17: DMA-PSRAM PASS**)

**Result (read from the screen by the owner, one module; hardware-tested):** `DMA-PSRAM PASS`, about 20.5 fps, frame 49 ms, draw 30.5 ms, flush 16.5 ms (16 ms with the CPU idle, 17 ms with the CPU reading the PSRAM during the transfer), 7 blocks, read mismatches 0, DMA timeouts 0, DMA error flags 0. So the display DMA does read a frame from the PSRAM window, the frame buffer stays intact during it, and CPU reads of the PSRAM during a flush cost about 1 ms. Drawing, not the PSRAM or the DMA, is the limit: with a second buffer (drawing one while flushing the other) the frame time should approach the draw time (estimate, not tested). Not reported by the owner yet: the picture itself (test card colours, byte order, tearing at the 16,000-byte block boundaries); a PASS cannot show that the display received the right pixels. Still untested: long-term stability, a power cycle of the PSRAM, the keyboard UART link while the DMA reads.

(Below: the description of the image as it was before the run.)


`firmware/screen/psram_fb/`: `psram_fb.c`, `psram_fb_render.h` (scene drawing, no hardware access), `psram_fb_tables.h` (generated by `gen_tables.py`: sine, arc sine and circle tables, about 1 KB), `psram_fb.ld`, `build.sh`, `.gitignore`, and `host_render.c` (PC-only check that draws the scene into ordinary memory and writes pictures; not part of the firmware). Build: `sh build.sh` gives `psram_fb.bin`, 9,630 bytes of image padded with 0xFF to 0x26000 (155,648 bytes), `-Wall -Wextra -Werror` clean, 852 bytes of RAM variables, tag `OpenZoom screen firmware v5` once (so `tools/screenwrite.py` accepts it; restore the normal firmware with `screen.bin` afterwards). Status: **implemented and compiles; the scene drawing was looked at on the PC through `host_render.c`; nothing of it has run on a module.** The display, UART, PMU and PSRAM bring-up code is copied from `psram_test` (ours), including the IO LDO step and the watchdog, so the part that passed on the owner's module is unchanged.

**Purpose:** the first test of the plan in section 5: one frame buffer in the PSRAM, drawn by the CPU, sent to the display by DMA that reads the PSRAM window. It answers the unknowns listed at the end of section 6: does the display DMA work with the PSRAM as source, how long does a flush take, what does CPU drawing cost when the memory is the PSRAM, and does the CPU read the PSRAM correctly while the DMA reads it.

**PSRAM layout (own choice):** 0x22000000 frame buffer, 320 x 172 RGB565, 110,080 bytes (27,520 words); 0x22020000 a 16 KB check area holding a known pattern; 0x22040000 the planet's surface map, 256 x 128 bytes of palette indices, generated at start-up from value noise (no stored picture). One buffer only, as asked: the next frame is drawn after the flush has ended, so drawing and flushing do not overlap in this image (a second buffer, section 5 item 3, is the next step if the numbers say it pays).

**Flow (stages, each shown on the screen with the CPU-only text path and noted in the RAM marker and on the UART):** 1 controller bring-up (watchdog and IO LDO first, then `psram_up()` exactly as the passed test; nothing touches the window without an armed watchdog); 2 address-in-address over the whole 2 MB, both polarities (about 1 s; a quick check that the window is still good on this start); 3 surface map and check pattern written; 4 test card: colour bars, grey and red/green/blue ramps, a checker, white border and four coloured corner marks, drawn into the frame buffer and flushed by DMA twice (once without, once with CPU reads running), then held 3 s so the owner can compare colours, corners and geometry; 5 the demo, which never ends. A failure in stage 1 or 2 stops with a red message, the watchdog disarmed and nothing more run.

**Flush (our reading of the stock firmware, section 4, plus the app's own DMA set-up):** window 0,0 to 319,171, chip select low, header `32 00 2C 00` single-lane, SPI block to quad mode with 16-bit frames (the same switch `screen.c` uses), then DMA channel 0 with the SPI data register as destination and the frame buffer as source: **source address incrementing** (the only difference from `screen.c`'s `dma_fill`, whose source is fixed), 32-bit reads, 16-bit writes, source bursts of 16, request line 1, blocks of at most 4000 words (16,000 bytes; the stock firmware does the same): six of 4000 words and a last one of 3,520. Each block is waited for with a 100 ms limit; at the end the SPI block's FIFO is waited empty and the link returned to single-lane. Pixels are stored as ordinary RGB565 values (the same 16-bit values `screen.c`'s `px_put` sends), so no byte swap is needed; the stock firmware stores them byte-swapped, which suits its own path and is not needed here (this is an inference from the 16-bit frame mode, to be confirmed by the first run: wrong colours would show it at once on the test card). If a block times out, DMA is given up for the rest of the run and the CPU pushes the frames (it still shows the picture, and the test line says FAIL).

**The scene:** a planet, orthographic sphere, spinning once in 14 s, texture from the generated map, lit from the upper left with a dot product per pixel (3 to 32 brightness steps), ice caps, 40 twinkling stars, and a moon on a 9 s orbit that passes in front of and behind the planet (drawn after or before it by its depth), also lit. Per row the latitude is fixed and along the row the longitude is the arc sine of the position over the half chord (tables, no per-pixel division or square root); the map row is first copied out of the PSRAM into RAM with eight-word bursts. Animation speed follows the cycle counter, not the frame rate. The surface was inspected as pictures on the PC; on the module it is the same code, with the frame buffer in the PSRAM.

**What the screen shows (all measured on the module by the image itself):**

- Top, large: `DMA-PSRAM PASS n/m` (green), `FAIL n/m` (red) or `WAIT` (yellow). Checked flushes: the first demo frame and every 64th (about every 2 s). A check is one flush with: a checksum over all 110,080 bytes before and after (add, xor, rotate, eight-word bursts), eight pixels read back (corners, centre, three others) and compared with their values from before, and no DMA timeout or DMA error flag. The line is PASS only if every check passed and no timeout, DMA error or check-area mismatch has occurred. `n/m` = passed checks over all checks.
- Second line: frames per second, wall-clock time per frame, CPU drawing time, flush time (average of the two below).
- Bottom: flush time on frames without and with CPU reads of the check area running during the DMA (alternate frames), the number of words the CPU read meanwhile, mismatches, DMA timeouts, DMA error flags. The difference between the two flush times shows what bus contention between the CPU and the DMA costs.
- UART: one short line (`FB fps=.. ok=n/m tmo=.. cerr=..`) every 8 seconds, plus the stage letters. The keyboard only keeps the first bytes after a start, so the screen is the report.

**What a PASS does and does not mean:** the checksum and pixel checks prove that the frame buffer content stayed unchanged while the DMA was reading it (the DMA only reads), and the timeout / error / mismatch counters show that the DMA finished and the CPU read correct data meanwhile. **They cannot prove that the display received the right pixels: nothing reads the display back. That is judged by eye** from the test card and the picture (wrong colours, shifted or doubled picture, tearing at block boundaries every 16,000 bytes, noise). Both the PASS line and the look of the picture are needed. Not covered: long-term stability beyond the first minutes, behaviour after a power cycle of the PSRAM, effect on the keyboard UART link (the image does not speak the keyboard protocol), temperature. Frame rate and drawing time are estimates until the first run (design target: 20 to 30 frames a second, by arithmetic only).

**Risks (honest list):**

| Risk | Effect | Mitigation |
|---|---|---|
| The DMA's reads of the PSRAM window have never been seen on hardware; a stalled access in the DMA path | the picture stops; the DMA timeout (100 ms) leaves the wait and falls back to CPU flushing; a stalled CPU access is left only by the watchdog | watchdog stays armed all the time and is fed once a frame (and during the long set-up loops); if it fires, the module restarts through the ROM's 30 ms boot-loader window |
| Watchdog reset during the demo | next start shows `PREVIOUS RUN DID NOT END, STAGE 5` and stops (the marker stays set while the demo runs); the image never loops. The same message also appears after a quick re-plug if the RAM kept its contents, once | reset or replug again; the marker is cleared by that start |
| The DMA block size or burst length does not suit the PSRAM controller's page boundary (0x40) | DMA error flag or corrupted pixels; shown as FAIL, noise, or stripes at block boundaries | the numbers (timeouts, error flags, mismatches) and the picture say which; the stock firmware uses the same block size |
| The DMA error register read (0x2E0) is the standard DW_ahb_dmac layout, not verified on this chip | a wrong reading could show a false DMA error (FAIL) or miss one | a FAIL with no visible picture fault and no timeout points to this reading rather than the memory |
| The watchdog is left armed on purpose | unplugging the screen cable or writing another image is the way out; there is nothing to disarm | the normal recovery of section 11 (boot-loader window, `screen.bin`) |
| Frame time too long for the watchdog feed | none seen on paper: the longest span without a feed is one frame, about 40 ms by estimate; the passed test worked with spans of that size | if the watchdog fires, the image stops at stage 5 as above |
| Writing the image | the same as for the passed test: the image never writes flash and keeps the valid-image header and the 30 ms boot-loader window | `screenwrite.py` the way section 12 describes, and `screen.bin` afterwards |

**Run it (owner, after approval):** exactly as in section 13, with `firmware/screen/psram_fb/psram_fb.bin`. Read off: the stage lines, the test card (colours, corner marks, checker squares square and not shifted), the PASS/FAIL line after 3 s, the fps and times, and photograph the bottom lines after a minute.

## 8. The double-buffer demo `psram_fb2` (**run on the owner's module, 2026-12-17**)

**Result (read from the screen by the owner, one module; hardware-tested):** about 30 fps, frame 33 ms, draw 32 ms, flush 18 ms. Against the single-buffer demo (20.5 fps, frame 49 ms, draw 30.5 ms, flush 16.5 ms): the frame time fell by a third because the flush of one buffer now overlaps the drawing of the other; the draw itself did **not** get faster (32 ms against 30.5 ms), although the model below predicted about 21.5 ms. The model was wrong, or it left out something that costs time (flash instruction-fetch waits, or the CPU's burst writes slowing while the DMA reads the same PSRAM). Which, is unknown. Drawing is now the limit, with the flush hidden behind it. Also read by the owner: **HIDDEN 18 ms** (the whole flush is hidden behind the drawing: the CPU never waited for the DMA) and **PASS 52/52** (every checked flush passed, both buffers). The owner also reports that the colours and the planet look right (colour order confirmed by eye). Not reported yet: WAIT, the per-buffer check counts, TMO/DERR, tearing or stripes at the block boundaries; a PASS cannot show that the display received the right pixels.

(Below: the description of the image as it was before the run; the speed numbers there are estimates from a model and are superseded by the result above.)


`firmware/screen/psram_fb2/`: `psram_fb2.c`, `psram_fb2_render.h` (scene drawing, no hardware access), `psram_fb2_tables.h` (generated by `gen_tables.py`), `psram_fb2.ld`, `build.sh`, `host_render.c` and `host_compare_old.c` (PC only). `psram_fb` (section 7, the version that ran) is not changed. Build: `sh build.sh` gives `psram_fb2.bin`, 14,784 bytes of image padded with 0xFF to 0x26000 (155,648 bytes), `-O2 -Wall -Wextra -Werror` clean, 3,016 bytes of RAM variables (of 5,120 in the linker's RAM window), tag `OpenZoom screen firmware v5` once. SHA-256 of the padded image: `4f23dd853d3793e7b8de91c98e4183069d879ada760172a962f19e1921b63b60`. Status of every item below: **implemented and compiles; the drawing was compared on the PC with the drawing of `psram_fb`; nothing of it has run on a module.** Every number marked (E) is an estimate from a model, not a measurement.

**Why:** section 7 measured 20.5 fps: frame 49 ms = draw 30.5 ms + flush 16.5 ms, one after the other. Drawing, not the PSRAM or the DMA, was the limit. This image does what section 5 item 3 proposes (second buffer at +0x1AE00) and makes the drawing cheaper without changing the picture.

**1. Two frame buffers, drawing overlapped with the flush.** A at 0x22000000, B at 0x2201AE00 (110,080 bytes each), surface map at 0x22040000. Per frame: the CPU draws into buffer `cur` while the DMA sends the other buffer; the display DMA is advanced from inside the drawing code (after every one of the 172 rows, `fl_poll()` looks at the running block and starts the next of the 7 blocks of at most 4000 words); after drawing, `fl_wait()` waits for the flush to end (that wait is the **WAIT** figure on the screen), then the watchdog is fed, the flush of `cur` is started and the roles swap. A buffer is never drawn while it is being sent, and never sent before its drawing is finished. Completion is checked properly: a block counts as done only when the DMA channel-enable bit has cleared, then the DMA error flag is read, then the next block is started; every block has its own 100 ms limit (cycle counter); the SPI block's FIFO is waited empty and the link returned to single-lane at the end of each frame (as `psram_fb`). A block that times out stops the channel, counts a timeout, gives DMA up for the rest of the run, and the following frames are pushed by the CPU (`CPU FLUSH` on the screen, the test line FAIL), as in `psram_fb`. The flush time on the screen runs from the start of the flush to the first poll that saw it finished (up to about one row of drawing, a fraction of a millisecond, late).

**2. Cheaper drawing, the same picture.** The picture is built row by row in a 640-byte line buffer in RAM (background, stars, moon if behind, planet, moon if in front, text, in the order of `psram_fb`) and each finished row is copied into the buffer with 20 eight-word bursts. Consequences: no clearing pass (the one burst write of the row replaces it), **no halfword or single-pixel store reaches the PSRAM at all** (only bursts and, in the start-up map, the same writes the passed tests did), and the text, stars and moon cost RAM accesses instead of PSRAM accesses. Per-pixel work of the planet (the part that dominates): the position along the row is stepped by an addition (same numbers: the product is exact), the three tables are read from RAM copies, a pixel is shaded with one multiplication instead of two, the dead clamp is removed, the half chords and character indices are tables, the moon's square root is a 256-byte table instead of a 16-step loop per pixel, and of the 256-byte map row only the 160 bytes that the row can show are read from the PSRAM (5 bursts instead of 8; the visible half is 129 texels wide). The compiled inner loop of the planet is about 37 instructions per pixel against about 52, and its store goes to RAM, not to the PSRAM.
**Checked on the PC (`host_compare_old.c` against `host_render.c`):** 600 frames (about 104 s of animation: more than a full turn of the planet and several moon orbits) with the same text are **byte-identical** between the old and the new drawing; the new `shade565` equals the old one for all 65,536 colours times all 33 scales. The test card is built by the same row machinery (same bars, ramps, checker, corner marks; a third text box names the buffer) and was looked at as a picture on the PC. This proves the picture is the same as `psram_fb`'s; it does not prove what the display shows.

**Estimated draw time (E).** Model: cycle counts at 48 MHz. PSRAM costs from the measured rates of section 6 (burst write 21.4 MB/s = 72 cycles per 32 bytes, burst read 11.6 MB/s = 132 cycles per 32 bytes, a single store 10 cycles, an assumption), CPU cost from the instruction counts of the compiled inner loops times 1.25 cycles per instruction (an assumption; flash instruction fetch wait states are not known and are not in the model), pixel counts from the PC (planet 11,287 pixels in 119 rows, moon about 390 pixels, 2,471 text-pixel writes in the old HUD).

| Part | `psram_fb` (E) | `psram_fb2` (E) |
|---|---|---|
| clear the buffer / write all rows | 5.2 ms | 5.2 ms (the row bursts; the floor of this design) |
| planet pixels | 17.6 ms | 11.3 ms |
| planet rows (square root, map row from the PSRAM) | 3.4 ms | 1.9 ms |
| moon | 2.3 ms | 0.6 ms |
| text, stars, line clear | 2.8 ms | about 2.3 ms |
| **draw total** | **31.2 ms (measured: 30.5 ms)** | **about 21.5 ms** |

The old model lands within 3 % of the measured 30.5 ms, which is the only check of the model there is (it was built with that number known, so it is a fit, not a prediction). The new figure inherits the same assumptions; a fair range is 18 to 25 ms. The saving is about 30 %. What would give more: the 5.2 ms row write is now a quarter of the frame and could be hidden by a second DMA channel copying the line buffer into the PSRAM while the CPU composes the next row, but a memory-to-memory transfer on this chip has not been tried and is not in this image.

**Expected result (E):** the flush (16 to 17 ms) is now hidden behind the drawing. Frame time about the draw time plus a little for the contention between the DMA's reads and the CPU's burst writes in the same PSRAM (not measured; section 7 measured 1 ms for CPU reads) and the polling, so **about 22 to 25 ms, 40 to 45 fps** instead of 49 ms and 20.5. If the drawing were faster than the flush the frame time would sit at the flush time, about 17 ms, 58 fps; this image should not reach that.

**What the screen shows:** top, large: `DMA-PSRAM PASS n/m` / `FAIL n/m` / `WAIT` (PASS needs both buffers checked at least once, no failed check, no timeout, no DMA error). Line 2: `FPS`, `FRAME` (wall time), `DRAW`, `FL` (flush), in milliseconds, averages over the last second. Line 3: `WAIT` (time the CPU waited for the flush), `HIDDEN` (flush time minus wait: the part of the flush that ran while the CPU drew), `BUF` (the buffer this frame is drawn into), `SHOWN` (flushes completed since the demo started). Bottom: `CHK A n/m B n/m 7 BLOCKS` (passed over total checks per buffer) and `TMO`, `DERR` (DMA timeouts and error flags; red if not 0). Frames that contain a check are left out of the averages of draw, flush and wait (a check reads the whole buffer twice, about 20 ms of CPU), but not out of FPS and FRAME, so FPS dips by roughly 1 % because of them. The UART line (`FB2 fps=.. ok=n/m tmo=.. shown=..`) comes every 8 seconds.

**Checks (both buffers).** Stage 4 draws a test card into A and into B and flushes each with a check twice (the second time with the result of the first on the card), holding each card 1.5 s. In the demo every 63rd frame is a checked flush; 63 is odd, so the checks alternate between A and B. A check is: checksum of the whole buffer and eight pixels read back before the flush starts, the same after it has ended, no DMA timeout or error flag. In the demo the CPU is drawing the other buffer the whole time in between, so an unchanged checksum also shows that neither the drawing into the other buffer nor the DMA's read corrupted this one. The checks cannot show that the display received the right pixels (nothing reads the display back): the picture is judged by eye, as in section 7. The old check "CPU reads another PSRAM area while the DMA runs" is dropped: the CPU's drawing into the other buffer is a stronger form of it.

**Safety, unchanged from `psram_fb`:** watchdog armed before anything touches the controller (an unarmed watchdog stops the image with a red message), fed once per frame and after the long steps; RAM stage marker (a reset in the demo shows `PREVIOUS RUN DID NOT END, STAGE 5` and the image stops); IO LDO switch on by the image; address-in-address test of the whole 2 MB window before anything else is stored (stage 2); 30 ms boot-loader window kept; nothing writes flash.

**Risks and unknowns specific to this image:**

| Risk | Effect | Note |
|---|---|---|
| The CPU's burst writes and the DMA's reads share the controller; the slowdown of drawing while a flush runs has not been measured | draw and frame times higher than estimated | the screen shows DRAW and FL separately, so the owner's numbers show it |
| The DMA is advanced only between rows (about 0.15 ms apart); a block that ends just after a poll waits for the next one | the flush takes slightly longer (estimate 0.5 to 1 ms over 7 blocks); the gaps between blocks are longer than in `psram_fb` | if the picture shows tearing or stripes at the 16,000-byte block boundaries, this is a candidate cause |
| The longest span without a watchdog feed is a checked frame (two checksums, about 20 ms, plus drawing and the flush), roughly 45 ms by estimate; the spans of `psram_fb` were about 70 ms and passed | none expected | the feed is also done after the pre-check |
| The line buffer, tables and strings take 3 KB of the RAM window; the stack has the rest below 0x11005C00 | none seen at link time | the linker would refuse an overflow of the window |
| Pixel values are not byte-swapped (as `psram_fb`); the colour order on the display is not yet reported by the owner | wrong colours would show on the test card at once | a finding of the first `psram_fb` photo applies here unchanged |
| The picture equality was shown on the PC with the PC's own memory | the PSRAM write path of the new code is bursts only, which the passed tests exercised (burst copy of the map rows, burst fill of the old buffer) | the first run is the real test |

**Not done / not claimed:** no hardware run of any kind; the speed figures are estimates; nothing is said about long-term stability; the mem-to-mem DMA idea above is untried; the stock firmware's own two-buffer flip is not compared.

**Run it (owner, after approval):** exactly as in section 13 with `firmware/screen/psram_fb2/psram_fb2.bin` (the tag the write tools require is in the image; restore the normal firmware with `screen.bin` afterwards). Read off: the stage lines, both test cards (colours, corner marks, checker, `BUFFER A` and `BUFFER B`), PASS after the cards, then fps, draw, flush, wait, hidden, `SHOWN` counting up, and photograph the screen after a minute. Compare with section 7's 20.5 fps, 30.5 ms and 16.5 ms.

## 9. The 3D demo `psram_3d` (**the RAM-code image ran on the owner's module, 2026-12-17**)

**Hardware result (reported by the owner, one module):** the RAM-code image `psram_3d_ram.bin` (which of two builds is not certain: the write was started at 12:41:52 and the file was rebuilt at 12:41:55, so it was most likely the earlier build, sha256 starting `edbddfa7`, but it can have been the rebuilt one, `8bd947a2`; the two differ in the early backlight and green band at the start) runs; it shows the torus and the black hole and "looks really good" (owner's words). The first flash image (`psram_3d.bin`, sha256 starting `8ef8aa22`) gave a completely dark screen: cause found by reading the disassembly (V): its start-up switched the stack pointer to the linker symbol `__stack_new`, which was 0, and the compiler folded the "non-zero" test to true, so sp became 0 before any display access; fixed in the rebuilt images (stack 0x11005C00, early backlight and green band signs), the fixed flash image has not been run yet. **Measured from photos of the screen (owner's module, RAM-code image `psram_3d_ram.bin`, CPU at 48 MHz as the screen states):** all checked flushes passed (`DMA-PSRAM PASS 70/70` torus, `75/75` black hole), TMO 0, DERR 0, WAIT 0.0 (the flush is fully hidden: frame time = draw time, so 30 fps is not a cap). **Torus:** 28.6 and 30.3 fps, draw 34.0 and 32.7 ms, flush 17.7 and 17.8 ms; phases in ms: CLR 2.2, VTX 0.8, TRI 0.8, EDG 13.4 to 14.6, PIX 0.5, TXT 6.5, CPY 8.4 to 8.6, POL 0.15; 159 triangles, at most 43 active on a row, no overflow. **Black hole:** 25.2 fps, draw 39.4 ms, flush 18.1 ms; CLR 1.22, STR 0.43, MAP 9.02, PIX 14.79, TXT 6.38, CPY 7.46, POL 0.10; 12,201 table entries, no overflow. The pictures look right (owner). **Reading (inference):** the model's draw estimates (torus 19 to 22 ms, hole about 25 ms) were too optimistic by about 50 to 60 percent; about 6.4 ms of every frame is the on-screen HUD text, which a product would not draw; the row copy into the PSRAM costs 7.5 to 8.6 ms (floor from the burst rate is about 5 ms); torus edge set-up is the largest part. The CPU clock of 48 MHz is a choice of these test images, not a limit: **the owner confirms (2026-12-17) that the CPU works at 96 MHz on this module**, as the `fast96` image already showed on 2026-12-15 (`screen-ram-clock.md` section 4: self-test passed, 96 MHz reached, normal firmware runs at 96 MHz). Using 96 MHz in the PSRAM images is therefore expected to help the CPU-bound parts (EDG, PIX, TXT) and is not an untested risk in itself; what depends on the CPU clock in these images (delay loops, cycle-counter timing, SysTick) still has to be adjusted. Planet scene on this image: 30 fps (owner). 

(Below: the description as written before the run; its speed numbers are model estimates.)


`firmware/screen/psram_3d/` (new, standalone; `psram_fb`, `psram_fb2` and the screen firmware are not changed; the planet scene reuses `../psram_fb2/psram_fb2_render.h` by include, read only): `psram_3d.c` (platform: the bring-up, DMA and checks of `psram_fb2` plus the profile stage and the scene loop), `p3d_scenes.h` (all drawing, no hardware access), `p3d_tables.h` (generated by `gen_tables.py`), `psram_3d.ld` and `psram_3d_ram.ld`, `build.sh`, `host_render.c` (PC only). Two images, both `-Wall -Wextra -Werror` clean, padded with 0xFF to 0x26000 (155,648 bytes), tag `OpenZoom screen firmware v5` exactly once in each (checked by `build.sh`):

| Image | Build | Code and constants | Image bytes | RAM variables | SHA-256 of the padded file |
|---|---|---|---|---|---|
| `psram_3d.bin` | `sh build.sh` (`-O2`) | run in place from flash, as `psram_fb2` | 36,580 | 8,356 of 9,216 in the linker's window (stack: at least 3 KB below 0x11005C00) | `b868d26804d27ada49b902208f6b364f9f65ad1107475d14966f9ac59cbf620c` |
| `psram_3d_ram.bin` | `RAMCODE=1 sh build.sh` (`-Os`, the drawing code in `p3d_scenes.h` at `-O2`) | copied to RAM and run there | 23,512 | 8,360; RAM window 0x11003000 to 0x1100B800, stack at 0x1100C000 | `8bd947a2683176a9ac9a2f9e6c3dcc314b34ced1a88e6684912608ed80bad46f` |

`SCENE=torus`, `hole` or `planet sh build.sh` builds one scene only (default: all three in turn, 12 s each: torus, hole, planet). **Status of everything below: implemented, compiles, pictures checked on the PC; not run on any module. Every speed figure is a MODEL ESTIMATE (E).** The model for `psram_fb2` predicted a 21.5 ms draw and the owner measured 32 ms, so read every (E) below as "probably 30 to 50 percent too low, until the first run".

**Hardware finding, first build (2026-12-17, owner): the first `psram_3d.bin` (sha256 `8ef8aa22...28b2`) left the screen completely dark.** Cause (V, read in the disassembly): the start-up code switched the stack pointer with `if (__stack_new)`; the compiler folded the test away (the address of an extern array is never zero), and the flash build's linker script gave the symbol 0, so the code loaded sp = 0 and died before the display was touched. The RAM-code build (symbol 0x1100C000) was not affected. Fixed: the flash script now gives the header's own value 0x11005C00 and the switch is unconditional (V: the disassembly now loads 0x11005C00). Other start-up paths were compared with `psram_fb2` and found equal up to the first picture (U: nothing else was proven to be wrong, since the module has not run the fixed image). New early signs: the backlight goes on right after the pin set-up (before the display init), and a green band 12 rows high is drawn right after the display init, before any other work.

### 9.1 Where do the 32 ms go? (what one run on the module will measure)

Two instruments, both using the cycle counter (DWT CYCCNT, which `psram_fb2` already used and which works on this core).

**The profile stage** (stage 6, after the test cards; the result stays on the screen for 12 s and goes to the UART as one `P3D profile ...` line). The page shows a title, the code type (`CODE FLASH` or `CODE RAM`) and these lines, all measured with nothing else running unless said:

| Line on the screen | What is measured | How to read it |
|---|---|---|
| `ALU 8K COLD x.xx C/I` | 4,096 one-cycle instructions in a row (8 KB of code, more than any cache holds), first run, cycles per instruction | 1.00 = flash delivers an instruction a cycle; clearly above 1 = instruction-fetch waits (hypothesis H1 of section 8) |
| `ALU 8K WARM x.xx C/I` | the same code again (best of three) | if warm is also well above 1.00, the flash path is slow even when cached |
| `ALU 1K RAM x.xx C/I` | 512 instructions copied into RAM and run there | the reference: should be 1.00 |
| `WR172 x.xx +DMA y.yy` | 172 rows of 640 bytes burst-copied into buffer A (as every frame does), alone, then while the display DMA reads buffer B | `+DMA` much larger than the first = the CPU's writes wait for the DMA's reads in the PSRAM (hypothesis H2) |
| `RD160 x.xx FILL y.yy` | 172 times 160 bytes burst-read from the PSRAM (the planet's map rows); 172 times a 640-byte fill in RAM | bus read cost and line-clear cost |
| `PLANET x.xx TXT y.yy` | the planet's 172 `planet_row()` calls on their own; the 15 text items of the HUD tested against 172 rows | the CPU work of the picture, without the bus writes |
| `FLUSH x.xx STARS y.yy` | the DMA flush time measured during the second write test; the star dots of 172 rows | |
| `TMR n CYC` | cost of one cycle-counter read, in cycles | the instruments' own overhead (a phase read costs a few cycles more than this) |

**The phase split in the demo.** Every scene times its own parts of the drawing with the same counter and shows them on the screen, per frame, averaged over the last second, in milliseconds with two decimals. Labels: `CLR` line clear, `STR` stars, `TXT` text, `CPY` copy of the finished row into the PSRAM (the burst writes), `POL` the DMA polling between rows (`fl_poll`); then scene-specific: planet `MON` moon, `PLN` planet rows; torus `VTX` vertices, `TRI` triangle set-up, `EDG` edge set-up per row and triangle, `PIX` pixel loops; hole `MAP` the map read from the PSRAM, `PIX` the disk pixels. Also on the screen: `DRW` (draw), `FL` (flush), `WAIT`, `HID` (hidden flush), `SUM` (sum of the phases) and `OTH` (draw minus sum: the loop overhead and anything not covered), `HUD` (time to build the text), `TMR`. The planet scene is exactly the picture of `psram_fb2` (checked on the PC: the instrumented drawing and `render_frame()` give byte-identical frames, 24 frames compared), so its split is the answer for the 32 ms: **compare `CPY` of the planet scene with the 5.2 ms the burst rate predicts, `PLN` with 11 to 13 ms, `TXT` with the profile's `TXT`.** The phase times of a frame that contains a check are left out of the averages (as in `psram_fb2`).

**Suspects and what each reading would mean (hypotheses, not findings).** H1 flash instruction fetch: the tiny inner loops should sit in a cache, but the rest of the drawing code (about 27 KB of drawing and bring-up code in this image, not counting the test routines, against 14.6 KB in `psram_fb2`) may not; a reading of `ALU 8K` far above 1.00 and a `PLN` far above its 11 ms would say so, and the RAM-code image is the cure (it runs everything from RAM). H2 the DMA reading the PSRAM slows the CPU's burst writes: `WR172 +DMA` against `WR172`, and `CPY` in the planet scene. H3 the text: 15 items are tested against every row; the model says about 2.4 ms. H4 something on the bus that the model does not have (polling reads over the peripheral bus, the cycle counter's own reads); `OTH` and `TMR` show it.

### 9.2 Choosing the renderer (what the PSRAM bus allows)

The bus facts (section 6, measured): CPU word write 19 MB/s, burst write 21 MB/s, word read **5.9 MB/s**, burst read 11.6 MB/s; RAM is about one access a cycle but only about 5 KB are free in the flash image's window (the RAM-code image has about 25 KB).

| Approach | Per-frame cost (E) | Verdict |
|---|---|---|
| 16-bit Z-buffer in the PSRAM, read-compare-write per pixel | 10 to 15K pixel tests times a PSRAM word read of about 32 cycles = 7 to 10 ms, plus 110 KB of clearing (5 ms), plus the single-pixel stores | rejected: the reads alone cost half the frame |
| Painter's order into the PSRAM frame buffer | a halfword store per pixel (unmeasured bus behaviour; the frame buffers are written only by bursts so far) and no correct order for a torus (it overlaps itself) | rejected |
| Bands of rows in RAM with sorted triangles per band | a 4-row band with Z needs 5 KB of RAM: the whole window | rejected for the flash image; possible later in the RAM-code image |
| **Scan-line renderer, one row at a time, Z-buffer one row long (640 bytes in RAM), triangles bucketed by the row where they start** | 19 to 22 ms (E) | **chosen**: the Z-test and the colour go to RAM, the PSRAM sees one burst write per row, exactly like `psram_fb2` |
| Analytic shapes per pixel (sphere, disc: the planet does this) | cheap for a sphere; a torus is a quartic per pixel (thousands of cycles times 10K pixels) | used where it fits (the planet); not for the torus |

The scan-line renderer in detail (`p3d_scenes.h`): vertices are rotated (a 3x3 Q8 matrix from three angles), perspective-projected to 1/16 pixel, and lit at the vertices (diffuse plus a (n.h)^16 highlight, fixed light from the upper left), so the shading is Gouraud. A triangle is dropped if its screen area says it faces away, otherwise its vertices are sorted by height and it goes into the list of its first row. For each row the triangles that start there join an active list; each active triangle draws one span: the two edge crossings at the pixel-centre height (long edge and the short edge that applies), left and right sorted, depth and intensity interpolated linearly along the span, a depth test against the 320-entry Z-line, the colour from a 128-entry ramp. Pixel centres and one rounding rule for both edges mean triangles that share an edge neither leave a gap nor draw a pixel twice. Limits: depth and intensity are interpolated linearly in screen space (not perspective-correct; fine for this object, wrong for large polygons seen at a steep angle); no clipping against the near plane (the object stays at a fixed distance); at most 200 visible triangles, 64 active at a row and 176 vertices (the scene needs at most 168, 46 and 170 over 950 frames on the PC; overflows are counted and shown as `OVF`). Division is the hardware `SDIV` (2 to 12 cycles); no 64-bit division and no library is used (the link would fail).

### 9.3 Scene 1: torus and ball (`SCENE=torus`)

A torus of 16 x 8 quads (256 triangles, about half of them facing the camera) tumbling in front of the camera, and an icosphere (42 vertices, 80 triangles, one subdivision of an icosahedron, smooth normals) that flies up and down the torus's axis through its hole, with its own colour ramp. HUD in a column at the left, the scene right of it. **PC counts per frame (4 moments):** 157 to 161 visible triangles, 170 vertices, 9,900 to 13,800 pixels written to the line (8,600 to 13,800 pass the depth test: little overdraw because the back faces are dropped), 1,800 to 2,300 triangle-row spans, at most 43 active at a row in these four, 46 over 950 frames.

| Part | Estimate (E), ms |
|---|---|
| `CLR` colour line, Z-line, star dots | 1.7 |
| `VTX` 170 vertices | 0.4 |
| `TRI` 336 triangles tested, about 160 listed | 0.6 |
| `EDG` about 2,000 to 2,300 spans at about 120 cycles (two to four divisions and the interpolation set-up) | 4.5 to 5.8 |
| `PIX` pixel loops at 19 cycles a passing pixel and 14 a failing one (counted from the compiled loop) | 4.1 to 5.8 |
| `TXT` the HUD | 2.4 |
| `CPY` 172 row bursts | 5.3 |
| `POL` | 0.2 |
| **draw total** | **19 to 22 ms (E)**; the DMA flush (18 ms, measured in section 8) is hidden behind it, so the frame time would be the draw time plus whatever the bus adds: **about 20 to 25 ms, 40 to 50 fps (E); 30 ms if the model is as wrong as last time** |

What would make it faster (not done): stepping the edges incrementally instead of dividing on every row would save about 3.5 ms (E) but needs about 2.7 KB of per-triangle state: it fits the RAM-code image, not the flash image's window. A smaller mesh (12 x 6) halves `EDG` and shows visible facets.

### 9.4 Scene 2: black hole with a tilted accretion disk (`SCENE=hole`)

The look: a black shadow (radius 5.2 M, about 31 pixels), the disk seen at 76 degrees from its axis so that its far side is lensed up over the hole in an arch, its near side crosses in front below the shadow, and the light that went once around the hole forms the thin lower arc; one side of the disk is brighter (Doppler beaming), the inner part is hotter and rotates faster; stars slide behind the hole and are lensed into two images each.

**How it is made, and what is approximated.**
1. *Light paths (start-up, once).* For 129 impact parameters (0 to 32 M in steps of a quarter M) the equation of a light ray in the Schwarzschild metric, u'' = -u + 3 M u^2 (u = 1/r, angle phi around the hole), is integrated with 512 leapfrog steps per turn in Q24 fixed point (64-bit multiplies, no 64-bit division). The result is a table T[b][phi] = radius reached by that ray at that angle (0 = captured by the horizon or escaped, 255 = far); 16,641 bytes in the PSRAM. The integrator's error is of the order of a percent (second-order method, step 0.7 degrees). Pure geometry; no free parameter except the scale (6 pixels per M), the viewing angle and the disk radii (6 M to 17 M).
2. *Lens map (start-up, once).* For every pixel of the right half of the picture (the left half is its mirror image) the ray's plane through the hole and the camera is found; the angles at which it crosses the disk plane (direct image, and half a turn later: the image that went round) give a radius from T and, from the position there, an azimuth. Both are stored with a brightness that includes the radial fall-off, the Doppler factor and a gravitational redshift (one number per hit, 7 bits). Pixels with no hit are not stored. Result: **12,201 entries of 4 bytes (48.8 KB) in the PSRAM** (x 9 bits, brightness 7, azimuth 8, radius 6, a flag for the second hit of a pixel), in rows padded to 32-byte blocks, with a row table. Estimated start-up time (E): the table about 70 ms, the pixels about 0.4 s: about half a second, watchdog fed every few milliseconds.
3. *Every frame.* For each row the entries are burst-read from the PSRAM (8 per burst) into RAM and drawn: the colour comes from two rotating noise rings (the azimuth plus a shift that grows with time and falls with the radius, so the inner disk turns faster) multiplied by the stored brightness, through a 256-colour temperature palette; a second hit of a pixel is added with saturation. **Only the texture moves**: nothing about the geometry is recomputed per frame. The stars (56, each drifting sideways) are lensed per frame with the point-lens formula (two images per star, positions from one square root each, brightness from the magnification), and drawn as dots, in the shadow's outside only.
What is NOT physical (so do not call this a simulation): the disk is a thin, flat, emitting ring with an invented radial profile and noise texture; the Doppler factor and redshift are simple closed formulas without a proper emission model; only the direct and the once-around image are drawn (no third and fourth images, so the photon ring is thinner than the real one); the star lensing uses the weak-field point-lens formula with a ring radius of 56 pixels chosen for looks, not the Schwarzschild paths of the disk; the camera is fixed (a different angle means a new map); colours are art-directed.

**PC check:** the PNG pictures were looked at (`host_render.c`); the structure is as intended (shadow, arch, near-side band, lower arc, one side brighter). Gain, palette and rotation speed were tuned by eye on the PC, not on the module's screen.

| Part | Estimate (E), ms |
|---|---|
| `CLR` | 1.0 |
| `STR` 56 stars, about 20 images | 0.6 |
| `MAP` about 1,600 burst reads of 32 bytes at 132 cycles | 4.4 |
| `PIX` 12,201 entries at about 45 cycles (counted from the compiled loop) | 11.4 |
| `TXT`, `CPY`, `POL` | 2.4, 5.3, 0.2 |
| **draw total** | **about 25 ms (E); frame 25 to 30 ms, 33 to 40 fps (E); 38 ms if the model is as wrong as last time** |

Cheaper variants if it is too slow (not done): draw every second entry row, or half the disk radius range (fewer entries), or drop the stars; the entry count is the cost.

### 9.5 The planet scene (the baseline)

The picture of `psram_fb2` unchanged (so the first run can be compared with section 8), shown last of the three. **Measured by the owner (section 8): draw 32 ms.** Its phase split on the screen is the experiment of 9.1.

### 9.6 Memory

RAM (flash image): 8,356 bytes of variables in the 9,216-byte window 0x11003000 to 0x11005400 that the screen firmware itself already uses (it used to be 5,120 in `psram_fb2`; the larger window is the range the normal screen firmware proves), the stack below 0x11005C00 keeps at least 3 KB; of the variables 4,224 bytes are one shared arena that each scene lays out for itself (torus: vertices, triangles, Z-line, row lists; hole: row table, noise rings, star images). RAM-code image: code and constants (23,516 bytes) at 0x11003000, variables after them, stack moved to 0x1100C000; its start-up code first tests 0x11005C00 to 0x1100C000 (every word its own address, then the complement), on a fault it writes `R` to the UART and stops with a dark screen (the keyboard can still restore the module: the header and the 30 ms boot-loader window are unchanged), then copies the code, reads the copy back word by word (`C` and a stop on a mismatch), zeroes the variables and enters the program with the new stack. The RAM above 0x11005C00 passed the owner's RAM test with the screen firmware (`screen-ram-clock.md` section 3); that test is repeated on every start of this image anyway. PSRAM: buffers A and B (0x22000000, 0x2201AE00), planet map 0x22040000, light-path table 0x22048000, row table 0x2204C000, lens map 0x22050000 to at most 0x22080000; the rest of the 2 MB is unused. The torus scene uses no PSRAM data at all.

### 9.7 Safety (the same as `psram_fb2`, and what differs)

Unchanged and copied from `psram_fb2` (a diff of the bring-up part shows only the layout comment, three added PSRAM addresses, and the start-up routine `entry`): IO LDO step, watchdog armed before the controller is touched and fed once per frame and every few milliseconds inside the long start-up steps, RAM stage marker (`PREVIOUS RUN DID NOT END, STAGE n`; stage 7 is the demo), address-in-address test of the whole 2 MB first, CPU fallback if a DMA block times out, checked flushes (checksum before and after, eight probe pixels, per buffer; every 63rd frame; the check frames are left out of the averages), the `DMA-PSRAM PASS n/m` or `FAIL` line, the DERR and TMO counters, UART summary line every 8 s (now two lines: the numbers and the phases). New: stage 4 builds the lens map (half a second, E), stage 6 the profile (12 s hold); the 8 KB test code of the profile runs from flash (flash image) or is left out (RAM image); a 1 KB copy of a test routine runs from RAM; the byte and halfword stores of the light-path and row tables go to the PSRAM at start-up only (the passed `psram_test` exercised byte, halfword and word widths, but not with this access pattern). Nothing writes flash. Written the same explicit way (section 13) and restored with `screen.bin`.

### 9.8 Verified, not verified

* **Verified on the PC:** all three scenes draw the intended pictures (looked at); the planet scene's instrumented drawing is byte-identical to `psram_fb2`'s over 24 frames; torus 950 frames and hole 300 s of animation ran with no overflow of any list; the ARM images link without any library (no 64-bit division, no `memset`), `-Werror` clean; the start-up code of the RAM image was read in the disassembly; event counts per frame (pixels, spans, entries) are exact for the PC model of the same code.
* **Not verified (needs the module):** everything about speed (all (E) above); that the display and DMA path behave as in `psram_fb2` with this code; that code runs from 0x11003000 to 0x1100B800 after the copy (code did run at 0x11006000 in the self-test of `screen-ram-clock.md`); the stack depth (the deepest call chain is the profile's text formatting; estimated well below 1 KB, not measured); that the light-path integration and lens map finish in the time estimated and within the watchdog; that the picture looks on the LCD as on the PC.

### 9.9 What to read off the first run (owner, after approval)

Write `psram_3d.bin` as in section 13. Stage lines as before; PASS after the cards; then the profile page (12 s: photograph it); then each scene for 12 s (photograph the HUD of each after a few seconds: `FPS`, `DRW`, `FL`, `WAIT`, the phase lines, `SUM` and `OTH`, `PASS`). Then restore, write `psram_3d_ram.bin`, repeat: the profile's `ALU` lines tell whether flash fetch was the problem and the planet scene's `DRW` is the first measurement of how much the RAM copy buys. Compare with the estimates above and with section 8's 32 ms, 18 ms and 30 fps.

### 9.10 Next steps (proposals)

1. Run both images; use the measured split to rebuild the model (per-event cycle costs) before trusting any other estimate.
2. If the RAM image is clearly faster, make it the base of the next step and use its 25 KB: incremental edges (est. -3.5 ms), a two-row band renderer, a larger HUD font.
3. A second DMA channel for the row copy into the PSRAM (the `CPY` phase, 5.3 ms (E), is the floor of every scene here); the memory-to-memory DMA on this chip has not been tried.
4. CPU at 96 MHz (the screen firmware already runs at 96 MHz on the owner's module, `screen-ram-clock.md` section 4): would roughly halve the CPU-bound parts (`EDG`, `PIX`, `TXT`) but not the PSRAM-bound ones (`CPY`, `MAP`).
5. Hole: tune on the module (gain, palette, rotation speed), a second camera angle as a second map, a Kerr-like asymmetry is not planned.

## 10. The fast variants `psram_3d_fast` (**built, NOT run on any module**; the baseline below is the owner's measurement of 2026-12-17)

Tags: **V** verified (read in our code or disassembly, or a hardware result of ours), **S** FR800x SDK header (layout only), **I** inference, **U** unknown, **E** estimate of the PC model (section 10.9). Nothing in this section has run on a module except the baseline numbers; "built" means compiled `-Wall -Wextra -Werror` clean and padded to 0x26000.

### 10.1 Baseline: what the owner measured on `psram_3d_ram.bin` (photos of the screen, CPU 48 MHz as the screen states, code in RAM)

| Phase (ms per frame) | Torus (two readings) | Black hole |
|---|---|---|
| CLR line clear | 2.19 | 1.22 |
| VTX / STR | 0.77 | 0.43 |
| TRI | 0.81 | |
| EDG / MAP | 13.4 to 14.63 | 9.02 |
| PIX | 0.45 to 0.54 | 14.79 |
| TXT (HUD text) | 6.47 | 6.38 |
| CPY (row copy into the PSRAM) | 8.41 to 8.60 | 7.46 |
| POL (flush polling) | 0.15 | 0.10 |
| Sum / draw | 33.97 / 34.0 and 32.7 | 39.40 / 39.4 |
| Flush, WAIT, HID | 17.7, 17.8; 0.0; 17.7 | 18.1; 0.0 |
| fps, frame | 28.6 and 30.3; 34.8 and 32.9 ms | 25.2; 39.6 ms |
| Checks | PASS 70/70, TMO 0, DERR 0, 159 triangles, ACT 43, OVF 0 | PASS 75/75, 12,201 entries, OVF 0, IMG 19 |

The planet scene of the same image ran at 30 fps. **Two things in these numbers explain themselves once the code is read again (V):** in `psram_3d` the pixel loop of a triangle was charged to the NEXT `PH` call, so `EDG` contained the pixel loops of all but the last triangle of a row and `PIX` only the last one; `EDG` plus `PIX` (14 to 15 ms) is therefore edge set-up plus all pixels. The fast images charge the loop to `PIX` (the numbers of the two families are not comparable phase by phase, only in the sum). And the flush is fully hidden (WAIT 0.0), so frame = draw + 0.8 ms: **everything that shortens the draw shortens the frame until the draw reaches the flush time of 17.7 to 18.1 ms** (about 55 fps), or the PSRAM bus time (section 10.9).

### 10.2 Calibration of the PC model (E)

The model of section 9 (per-event cycle costs read from the ARM code, no bus waits) was **1.55 to 1.7 times too fast**: torus draw 19.3 to 22.3 ms against 34.0 and 32.7 measured (factor 1.5 to 1.75), hole 25.4 against 39.4 (1.55). By phase (measured / model): CLR 1.27, VTX 1.97, TRI 1.35, TXT 2.65 (2.44 modelled against 6.4), CPY 1.6 (hole 1.4), MAP 2.0 (hole), PIX (hole) 1.3; the torus pixel loops are cheap and the edge set-up costs 221 cycles per triangle row (model: 120). The new model (`host_render.c`, `./host_new count`) uses constants fitted to these phase times, so it reproduces the baseline (torus 32.8 ms against 32.7 to 34.0, hole 39.4 against 39.4) **by construction**; its predictions for the options rest on stated assumptions, not on any measurement: (1) CPU work done from RAM scales with the clock (time = cycles / MHz); (2) PSRAM bus time does not; the split of a row copy is assumed to be about 600 CPU cycles plus 34 microseconds of bus time (torus; 31 for the hole), a map block read about 40 CPU cycles plus 5.1 microseconds; (3) the text costs 147 000 (full HUD with the row index and the fast glyph loop), 69 000 (lite) or 8 000 (off) cycles a frame; (4) the new edge step costs about 85 cycles per triangle row plus 350 cycles per triangle for the set-up (4 divisions, 64-bit set-up); (5) a DMA-overlapped row copy costs the CPU about 60 cycles per row. Because assumptions 2 to 5 are guesses, every table below also gives a **conservative** figure: half of the predicted gain in draw time (the true gain could also be larger).

### 10.3 What the images contain; the options (`sh build.sh`, environment variables)

`firmware/screen/psram_3d_fast/` (new, standalone; `psram_3d`, `psram_fb`, `psram_fb2` are not changed; the scene and platform code are copies of `psram_3d`'s with the changes below, plus a copy of `psram_fb2_render.h` with two line buffers). **RAM-code images only** (they use the start-up of `psram_3d_ram.bin`: test of 0x11005C00 to 0x1100C000, copy and read back, stack at 0x1100C000). Options:

| Option | Values (default in the `all` image) | What it changes | Section |
|---|---|---|---|
| `SPEED` | 96 or 48 (96) | CPU clock; 96 only after a UART timing check, else back to 48 and a red line on the report screen | 10.4 |
| `ROWDMA` | 0 or 1 (1) | finished rows are copied from RAM into the PSRAM by a second DMA channel while the next row is drawn in a second line buffer | 10.5 |
| `INCEDGE` | 0 or 1 (1) | torus: edges stepped from row to row, one division set per triangle instead of per row | 10.6 |
| `HOLEOPT` | 0 or 1 (1) | hole: the entries of a row are read as one block (by a third DMA channel one row ahead, if its self-test passes) and decoded from RAM | 10.8 |
| `HUD` | full, lite or off (lite) | the text on the screen; always on in every image: row index and a faster 5 x 7 glyph loop | 10.7 |
| `PROFILE` | 0 or 1 (0) | keep the profile stage of `psram_3d`; does not fit in RAM (linker error, over by 448 to 4,032 bytes), so 0 | |
| `SCENE` | all, torus, hole or planet (all = torus, hole, 12 s each) | the planet scene is not in the images: its tables do not fit in RAM (`SCENE=planet` fails at link time, over by 1,888 bytes); `SCENE=torus` and `SCENE=hole` build | |

Every image prints on the UART `P3D fast v1 A`, `B`, `C`, `K` (96 MHz only) and then, after the PSRAM and DMA tests, one line `P3D dmx ch1=.. ch2=.. rowdma=.. entdma=.. clk=.. meas=.. stk=..`; a stage-6 **report screen** (8 s, photograph it) shows the clock in use and measured, whether each DMA channel is on or off (and why), the options, the unused stack and the PASS line.

### 10.4 SPEED=96: what depends on the CPU clock, and how each item is handled

The CPU works at 96 MHz on this module (owner, 2026-12-17; `fast96` passed its self-test on 2026-12-15 and the normal firmware runs at 96 MHz, `screen-ram-clock.md` sections 2 to 4: **V**). The images switch exactly as the screen firmware does (`ROM_SET_PCLK(5)`, the ROM's clock routine at 0x1C49D with select 5, which also tells the ROM's delays; no direct register write). The switch is made right after the display init and the green band, so a module that stops there shows the green band and nothing else (UART: `C`, no `K`). Then it measures 12 UART characters in cycles at 48 and at 96 MHz (the UART clock is fixed at 48 MHz, so the count doubles) and keeps 96 MHz only if the ratio says 93 to 99 MHz; otherwise it calls the routine with select 4 again and says `96 FAILED n` in red on the report screen.

| Item | Follows the CPU clock? | Handling in the images | Tag |
|---|---|---|---|
| DWT cycle counter | yes (counts CPU cycles) | every conversion of cycles to time divides by the variable `cpu_mhz` (48 at start, 96 after the check): HUD times (`hms`, the averages), the animation time base, the UART summary | V (code) |
| Delay loops, `wait_for`, `delay_us`, `delay_ms`, the UART timeout, the 100 ms DMA block limit, the DMA channel tests | yes (cycle-counter based) | all use `cpu_mhz`; no counted loops anywhere | V (code) |
| SysTick | not used by these images (interrupts are off, no tick) | nothing to change | V (code) |
| UART baud | no: the UART clock is a fixed 48 MHz | unchanged; also the reference of the clock check | V (`screen-ram-clock.md` section 2, and `fast96` talking to the keyboard at 96 MHz) |
| Display SPI | no: the block is fed from the 96 MHz source whatever the CPU runs at; divider unchanged (2) | **left as it is; the SPI clock is not touched** | V (`fast96` drew pages at 96 MHz with the same divider) |
| Display DMA (flush) | its bus clock follows the system clock | unchanged set-up; ran at 96 MHz in `fast96` for the single-colour/animation paths (mode 7, page 153 ms), not with the PSRAM as source | V / U for this image |
| PSRAM controller | its QSPI clock comes from its own reference (select 96 MHz) and its own divider: no; its bus interface (CPU and DMA side) does | unchanged; address test of the whole window, checksums and probe pixels as before show a problem | U (never run with the CPU at 96 MHz) |
| PMU access (watchdog) | the PMU's SPI block may be clocked from the system clock | if arming fails the image stops with `WATCHDOG NOT ARMED` before touching the PSRAM; if feeding fails silently the module resets after a few seconds and the next start says `PREVIOUS RUN DID NOT END, STAGE 7` | U |
| Watchdog timing | no (PMU counter); fed once per frame (at most 40 ms apart) and inside the long steps | unchanged | V (code), U (counter's clock) |
| Backlight | not PWM in these images: the pin is simply set | nothing to change | V (code) |
| Flash (XIP) | the flash has its own reference and divider (header `qspi_divider`); the cache's bus follows the CPU | not relevant: the images run from RAM and never read flash after the copy | V (code), U (cache) |
| Power draw | rises | not measured | U |

**Risk of 96 MHz (the one that needs care):** if a module did stop at 96 MHz it would do so at every start (the clock is set by the image itself); the way out is the usual screen write through the ROM boot loader (the 30 ms window), as in section 11. The module passed three images at 96 MHz without problems; there is no long-term test.

### 10.5 `ROWDMA`: the row copy by a second DMA channel

The flush path (V, section 8): DesignWare-style AHB DMA at 0x20020000, **channel 0**, 7 blocks of at most 4000 words, source = the PSRAM window (incrementing), destination = the display block's data register (fixed), hardware handshake request 1, 16-bit transfers into the quad link; a block's end is seen by the channel-enable register, the error flag by the raw-error register at +0x2E0 (**DMA error register**: S, one bit per channel as in that controller family; in all runs of the owner's modules it read 0 after every block, DERR 0, so it never fired; whether it would fire on a bus error on this chip is **U**). The new copy uses **channel 1** (registers 0x58 above channel 0: S by layout; the image probes it): source = the finished 640-byte row in RAM, destination = the row in the frame buffer, 32-bit transfers, both addresses incrementing, bursts of 8 words, software handshake, no interrupt, one block of 160 words. **Memory-to-memory DMA on this chip has never been tried before this image, and so is U in everything below**; the image therefore protects itself:

* **Probe and self-test at stage 6** (before the demo, with the code on the report screen): the channel's source and destination registers must hold written values (else code 1: the channel does not exist); a pattern of 160 words is copied RAM to PSRAM scratch (the last 64 KB of the window) and must arrive exactly with the word after it untouched (code 2), then copied back PSRAM to RAM with an odd length of 157 words (code 3); a timeout (code 4, 5 ms) or the error flag (code 5) also fail it. On any failure `rowdma` stays off and the CPU copies as in `psram_3d`.
* **During the run:** every row transfer has a 5 ms limit (on timeout the channel is stopped, the row is copied by the CPU and the DMA stays off); one frame in 16 the last row is compared with its source (counters `RV n/m` on the full HUD, `rv=` on the UART); any mismatch or error switches the DMA off.
* **Double-buffer logic:** two 640-byte line buffers; row y is drawn in one while row y-1 is copied from the other; the channel takes one row at a time (the next start waits for the end of the previous one), so a buffer is reused at least one row-draw later (about 100 microseconds against a copy of about 30 to 40). **Checked on the PC** (`host_render.c`, `-DSIM_DMA=1`): every copy done at the LATEST moment the code allows, and also at the earliest (`-DSIM_DMA=2`): the frames are byte-identical to the plain copy for all three scenes; with the buffer swap removed on purpose the test fails (it detects the hazard it is meant to).
* Not modelled by anything on the PC: the DMA's competition with the display DMA and the CPU for the PSRAM controller. The PSRAM bus time per frame is the floor (section 10.9).

### 10.6 `INCEDGE`: incremental edges for the torus

Per triangle, once, when it becomes active: slopes of its long edge and of both short edges (one division each for x, depth and intensity through a reciprocal and 64-bit products), the plane gradients of depth and intensity per pixel (one more division), which edge is on the left; per row: four additions and the span. 2,560 more bytes of RAM (the shared arena grows from 4,224 to 6,448 bytes; MAXACT 64 active triangles of 40 bytes). The depth and intensity of a span now come from the triangle's plane instead of an interpolation between the two edge values of the row, so the values differ by rounding. **Checked on the PC against the old edge code** (four frames): 52 to 122 of 55,040 pixels differ (0.1 to 0.2 percent), at most two of them by more than a few colour steps; the pictures look the same; the hole and planet frames are byte-identical (they do not use it). Estimated gain E: about 136 cycles per triangle row (2,050 rows a frame) minus 56,000 cycles of set-up = 4.6 ms at 48 MHz.

### 10.7 `HUD`: the text

The text was 6.4 ms of every frame (all 15 items tested against every row, then a glyph loop with per-pixel bounds tests). Now (always, all images): a per-frame table maps each screen row to the one HUD item that has pixels on it (the items never share a row), and a scale-1 fast path writes the five pixels of a glyph row without bounds tests (the picture is byte-identical: checked on the PC with the planet scene). `HUD=full` is the HUD of `psram_3d` (15 lines) plus two lines (`S96 R1 E1 I1 H1 U0`: clock, row DMA on, entry DMA on, incremental edges, hole option, HUD mode; `RV a/b EV c/d Tn En`: the row-copy and entry checks, timeouts, errors); `HUD=lite` has 11 lines (status, fps/frame, draw/flush, wait/hidden, scene and clock, the options, the phases packed three to a line with one decimal, SUM/HUD/STK and TMO/ERR/OVF); `HUD=off` draws no HUD, only **a corner readout at the bottom left: two numbers, the frames per second and the draw time in ms, rounded** (for example `54 8`), and the UART summary then comes every 2 s instead of 8. `STK` is the number of stack bytes never used (the stack is painted at start). The HUD text is built once per frame as before; because every frame is drawn from scratch into a double buffer, "redraw the text only every Nth frame" is not possible without a cached overlay (there is no RAM for one), so the text cost was cut by bucketing and the modes instead.

### 10.8 `HOLEOPT`: the black hole

`MAP` (9.0 ms) is the PSRAM bus: 1,525 reads of 32 bytes at 283 cycles each, about 5.9 microseconds, half the burst-read rate because the display DMA reads the other buffer at the same time (E, from the numbers). With `HOLEOPT` the entries of a row are read as ONE block into one of two 216-word buffers (the strongest row of the map has 206 entries; the buffers sit in the arena area that only the map build uses): by **channel 2** one row ahead while the row is drawn (same probe, self-test, timeout and one-in-16 comparison as the row copy; counters `EV`, `ev=` on the UART), or, if channel 2 is not usable, by the CPU as one burst call per row (still fewer calls and no per-block bookkeeping). The inner loop decodes from RAM with the pointers kept in registers (estimate 53 against 58 cycles per entry, E; the rest of the 14.8 ms is the 12,201 entries). The hole map is generated and checked as before: with `HE_MAX` 216 no entry is dropped (the PC count is 12,201 with overflow 0, the pictures are byte-identical to the old loop, also with the DMA model above).

### 10.9 The images and the estimates (E)

All nine are RAM-code, `-Os` with the drawing code at `-O2`, `-Wall -Wextra -Werror` clean, padded to 0x26000 = 155,648 bytes, tag `OpenZoom screen firmware v5` exactly once (checked by `build.sh`). RAM: code 18.5 to 21.7 KB, variables 8.3 to 10.6 KB, in the 33 KB window 0x11003000 to 0x1100B400, so the stack has at least 3 KB (4.5 KB in `all`; it needs about 1.2 KB, estimate from `-fstack-usage`; the image reports the unused part).

| Image | Options | Image bytes | SHA-256 of the padded file |
|---|---|---|---|
| `psram_3d_fast_all.bin` | everything: 96 MHz, row DMA, entry DMA, incremental edges, hole option, HUD lite | 21,848 | `86d9181f105b14473c0de6389bac980c39b5e608a6f321046a445a23b3252f1b` |
| `psram_3d_fast_s48.bin` | as `all`, but 48 MHz | 21,560 | `7897723979f4768eb944e0ebff65473abb4bbcfed69190e2b81371bcd1a86a54` |
| `psram_3d_fast_base.bin` | nothing (48 MHz, CPU row copy, old edges, old hole loop, HUD full) | 20,180 | `449f7b8ca672e3786ddfd4542e30c3c9c3aa4582564860f1f0c3823970c78a3c` |
| `psram_3d_fast_only96.bin` | base + 96 MHz | 20,444 | `e5e6b12e0a6f09fd1c4c56d15ba7e5c3e5188ee7d8bf400edd960eafc55045bf` |
| `psram_3d_fast_onlyrow.bin` | base + row DMA | 20,540 | `64e8fc7fd06e69d46cdd7a133285170dcff5c9ab63b9a87ad878abd7663123b1` |
| `psram_3d_fast_onlyedge.bin` | base + incremental edges | 21,084 | `f057cc76979def00c4260715637bbc41c105a4653f9ffcc59879f0a77d8fbd12` |
| `psram_3d_fast_onlyhole.bin` | base + hole option (with the entry DMA) | 21,028 | `e1e564bc9ad6d86f67ef0f7e44ad8be10601b3ba40c6f6783ddab152907feed6` |
| `psram_3d_fast_onlyhud.bin` | base + HUD lite | 19,712 | `3b11456a4effa866d09fed68e7bae4b7438797cd987c9f095335320fad4ea7eb` |
| `psram_3d_fast_hudoff.bin` | base + HUD off (corner readout) | 18,636 | `54307661fddc73f0ebb8dce7c877063cde0f88bc8f059a13ff0be1d75e0921ac` |

`base` is not `psram_3d_ram.bin`: it has the always-on text speed-up (10.7), the corrected phase attribution, the stack canary, the clock variable and no planet scene or profile stage. The exact old behaviour is `psram_3d_ram.bin` itself (unchanged, sha256 `8bd947a2...bad46f`).

**Estimates (E, model of 10.2; draw and frame in ms, fps; "half" = half of the predicted gain):**

| Image (torus scene) | Draw | Frame | fps | fps if half the gain |
|---|---|---|---|---|
| `psram_3d_ram.bin` (measured 32.7 to 34.0 ms, 28.6 to 30.3 fps) | 32.8 | 33.6 | 29.8 | 29.8 |
| `base` | 29.5 | 30.3 | 33 | 31 |
| `only96` | 17.7 | 18.6 | 54 | 38 |
| `onlyrow` | 21.7 | 22.5 | 44 | 36 |
| `onlyedge` | 24.8 | 25.6 | 39 | 34 |
| `onlyhud` / `hudoff` | 27.8 / 26.6 | 28.6 / 27.4 | 35 / 36 | 32 / 33 |
| `s48` | 15.4 | 18.6 | 54 (flush-limited) | 40 |
| `all` | 7.7 | 18.6 | 54 (flush-limited) | 47 |

| Image (hole scene) | Draw | Frame | fps | fps if half the gain |
|---|---|---|---|---|
| `psram_3d_ram.bin` (measured 39.4 ms, 25.2 fps) | 39.4 | 40.2 | 24.9 | 24.9 |
| `base` | 36.1 | 36.9 | 27 | 26 |
| `only96` | 24.6 | 25.4 | 39 | 30 |
| `onlyrow` | 28.8 | 29.6 | 34 | 29 |
| `onlyhole` | 26.0 | 26.8 | 37 | 30 |
| `onlyhud` / `hudoff` | 34.5 / 33.2 | 35.3 / 34.0 | 28 / 29 | 27 / 27 |
| `s48` | 17.1 | 19.6 | 51 (bus-limited) | 34 |
| `all` | 8.6 | 19.6 | 51 (bus-limited) | 40 |

**Limits (E):** the display flush takes 17.7 to 18.1 ms (measured, the display link: independent of the CPU), and the PSRAM bus must carry, per frame, 110 KB of flush reads, 110 KB of row writes and (hole) 49 KB of entry reads: at the measured burst rates (11.6 MB/s read, 21.4 MB/s write) that is 18.8 ms for the hole and 14.6 ms for the torus. So the best case is about 54 fps (torus) and 51 fps (hole), and the draw time of the `all` image (7.7 and 8.6 ms) is far below them: **once the options work, the frame is limited by the flush and the bus, and more CPU savings buy nothing**; the next gain would have to come from the display link (not planned) or from drawing less. The speeds of the single-option images are the better test of the model: each prediction can be compared with one measurement.

### 10.10 What to read from the screen, and the order to test

Test order proposed (each image written the usual explicit way, section 13; restore `screen.bin` at the end): `base` first (it shows how far the always-on text speed-up and the corrected phases move the numbers against `psram_3d_ram.bin`), then `only96`, `onlyedge`, `onlyhole`, `onlyrow`, `onlyhud` or `hudoff`, and `all` last. Photograph: the **report screen** (CPU line: `CPU 96 MHZ (MEAS 95)`, or `(96 FAILED n)` in red; `ROW DMA ON` or `OFF CODE n`; `ENT DMA ON` or `OFF CODE n`; `STACK FREE n B`; the PASS line) and each scene's HUD after a few seconds: `FPS`, `FRM`, `DRW`, `FL`, `WAIT`, the phases, `SUM`, `STK`, `RV`/`EV`, `TMO`/`ERR`/`OVF`. Reading: `PASS` stays green and `TMO`, `DERR`/`ERR`, `RV` and `EV` show only matching counts (a mismatch or error means the DMA copy was switched off; its code and the first line of the UART say which test failed); `WAIT` above 0 means the draw has become shorter than the flush (the good case for the options); a DMA channel code of 1 means the chip has no such channel, 2 or 3 means the copy ran but the data were wrong (the first real result about memory-to-memory DMA here), 4 means it never finished. At 96 MHz compare `DRW` with the 48 MHz images: CPU-bound phases (`CLR`, `VTX`, `TRI`, `EDG`, `PIX`, `TXT`) should roughly halve, `CPY` and `MAP` should not.

### 10.11 Verified, not verified

* **Verified on the PC:** all nine images compile `-Werror` clean, link without any library and have the right size and tag; the torus with incremental edges, the hole with the block loop and both scenes with the DMA double-buffer model give the pictures described above (counted against the old code); the number of triangle rows, pixels and entries per frame; the stack depth of the deepest call chain (about 1.2 KB, from `-fstack-usage`); the clock switch in the disassembly (ROM routine with select 5, measurement, ratio test, fall back with select 4).
* **Not verified (needs the module):** everything about speed; that the memory-to-memory DMA works at all on this chip (channel 1 and 2 registers, RAM as a DMA source, PSRAM as a DMA destination); that the PSRAM controller and the PMU access work with the CPU at 96 MHz; the whole of 10.9; the long-term stability.

## 11. Risks and recovery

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

## 12. Unknowns that the first run answers

- Whether the PSRAM answers at all with only what this image does (IO LDO, no ROM start-up stages, no `pmu_sub_init`).
- Whether the IO LDO bit was already set (info bit 1) or had to be set (bit 2).
- The watchdog's real timeout and what it does with a stalled bus.
- Real window size, byte-lane behaviour of byte/halfword stores, read and write rates (word and burst).
- The meaning of the three ID bytes (given, not used).

## 13. How the owner runs it (existing explicit write flow)

1. Close the PC app. Disconnect the top half (so the keyboard is not talking to the screen).
2. Say "out".
3. In terminal tab c2: `python tools/screenwrite.py firmware/screen/psram_test/psram_test.bin` (one long-lived process, as in `screen-update.md`).
4. Reconnect; the screen shows the report after about 3 s. Photograph or read the `RES` and `INFO` values and the rates.
5. Back to the normal firmware: `python tools/screenwrite.py firmware/screen/app/screen.bin` the same way.

**Owner result (2026-12-17), `psram_3d_fast_all.bin` (96 MHz, all speed-ups):** black hole 60 fps, torus 70 fps (read from the screen; earlier 48 MHz builds: 25 and 30).
