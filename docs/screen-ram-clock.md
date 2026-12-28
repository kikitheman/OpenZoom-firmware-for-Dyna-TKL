# Screen module: more RAM and a 96 MHz CPU (investigation, 2026-12-15)

Sections 1 and 2 are the investigation; section 3 is the test image built from it (run on the module, results there). Tags: **V** verified (our analysis of the boot ROM and the stock
firmware, or our own hardware results), **S** FR800x SDK headers (addresses and layouts only), **I** inference,
**U** unknown. The ROM and stock-firmware analysis stays private; only conclusions are written here.

## 1. RAM

Today the firmware uses 0x11003000 to 0x11005400 (9216 bytes: vectors, code that runs from RAM, variables), with the
stack below 0x11005C00. That window was chosen conservatively for the first test images, not from a known limit.

| Finding | Tag |
|---|---|
| The chip has 56 KB of SRAM (0x11000000 to 0x1100DFFF) | V (FR800x specification) |
| The boot ROM's own data lies at the bottom: its variables are at 0x11000000 to about 0x11000C30 (for example the flash hook 0x11000204, the clock variable 0x1100020C, the QSPI controller 0x11000208) | V (ROM literal pools) |
| The ROM boots with its stack at 0x1100C000 (reset handler; also `__initial_sp` in the SDK's ROM symbol list), so the top of RAM up to 0x1100C000 is powered and works at every start | V |
| Other ROM references above 0x11001000: 0x11002000 is where the ROM boot loader puts an image it loads into RAM (boot-loader mode only); 0x1100EA49, 0x1100EBC0 and 0x1100F892 belong to the Bluetooth stack (periodic advertising, scheduler), which our firmware never starts | V |
| The ROM loads the stack pointer from the image header (ours 0x11005C00) before calling our entry, and our firmware never returns to the ROM, so the ROM's boot stack area is free after the start | V |
| The stock firmware (built with the SDK) uses RAM from 0x11001000 upwards; its data reaches about 0x11008800 and its vector table is at 0x11000000 | V |
| The SDK's own layout puts application RAM code at 0x11001000 and everything else after it, without a lower limit than the end of RAM | S |
| The area 0x1100C000 to 0x1100DFFF is not referenced by the ROM or the stock firmware | V (none found), U (what it is for) |

**Conclusion:** 0x11003000 to 0x1100C000 (36 KB) is free for our firmware after the start, four times what we use
now. That is inferred from the ROM and the stock firmware, not tested with our own code. The bottom 12 KB (ROM data,
the SDK's region, the boot loader's load area) and the top 8 KB stay untouched.

**What it would buy:**
- room to move the theme code back from flash into RAM (no cache misses while drawing),
- a larger receive ring (4 KB: 44 ms at 921600 baud instead of 5.5 ms),
- a line or strip buffer, so a widget can be composed in RAM and sent by DMA in one go (no flicker, CPU free),
- an end to the byte-by-byte RAM budgeting of the last builds.

**Also in the package:** 2 MB of PSRAM behind a second QSPI controller (mapped at 0x22000000; the stock firmware keeps
its two full-screen frame buffers there, 2 x 110 KB). It needs an initialisation sequence (the SDK has a driver;
only facts could be used). That would allow full frame buffers. A separate, larger project.

## 2. CPU at 96 MHz

| Finding | Tag |
|---|---|
| The clock select (0x50000000 bits 0-2) offers 8, 16, 24, 32, 48 and 96 MHz; the chip is specified up to 96 MHz | V (ROM table), V (specification) |
| The stock firmware asks the ROM for 16 MHz (header byte 0x4B) and does not change it later (no call of the ROM's clock routine found). It relies on DMA for the display instead | V (header), I (no call found) |
| Our firmware runs at 48 MHz since v2 (written directly to the register) | V |
| The 96 MHz clock source already runs in our firmware: the display's SPI block is fed from it (0x50000000 bit 6) and the display works | V (hardware result), I (that the CPU can use the same source as is) |
| The UART's clock is a fixed 48 MHz (bit 9 left at 0), so the keyboard link does not change with the CPU clock | V |
| The flash controller has its own reference clock (48 or 96 MHz select) and the header's divider, so flash timing should not follow the CPU clock | S (register layout), I |
| The ROM's clock routine (`system_set_pclk`, 0x1C49D) also stores the MHz value (table 8/16/24/32/48/96) at 0x1100020C. Our firmware never calls it, so the ROM still believes 8 MHz | V |
| That value is read only by the ROM's `co_delay_10us` / `co_delay_100us`. Of the ROM routines we call, the flash erase, write and status-write routines use `co_delay_100us(1)` as the pause between busy polls in `flash_wait_wip_clear`; a too-short pause only polls more often | V |

**What depends on the CPU clock in our code:** the SysTick reload (`CPU_HZ / 1000`), `delay_ms` (a counted loop:
12000 passes a millisecond), the two timing divisions for page draws and animation frames (`CPU_HZ / 10000`), and the
backlight PWM (system clock / 16: 30 kHz now, 60 kHz at 96 MHz; still fine for the backlight, but the PWM part itself
is not verified yet). The UART, the display SPI and the flash do not depend on it.

**Expected gain:** everything the CPU computes per pixel: text, theme widgets, the animation decoder, album art. With
quad SPI (up to 12 million pixels a second on the wire) those paths are limited by the CPU, so up to about 2x faster.
Solid fills (DMA) and pictures read from flash (cache misses) gain less. Power use goes up; not measured.

**Risks:**
- The 96 MHz CPU clock may need oscillator settings the ROM does not make. The stock firmware writes power-unit
  registers 0x74 to 0x76 (the SDK calls 0x76 the 96 MHz oscillator delay) during its start, but it never runs the
  CPU at 96 MHz. **U**
- If flash reads were to fail at 96 MHz, theme code (run from flash) would crash. The flash's own timing is
  independent (above), but the cache's bus runs at the CPU clock. **U**
- Recovery in either case is the usual screen write through the ROM boot loader, which does not depend on our firmware.

## 3. Test image `selftest1` (built and run 2026-12-15)

**Result on the owner's module [HW]:** RAM 0x11005C00 to 0x1100C000 good, code runs from it; 95 MHz measured for 96, flash
sum right; the CPU then stayed at 96 MHz through a keyboard flash. Picture normal. Full page draw (last, ms):

| | 48 MHz | 96 MHz |
|---|---|---|
| mode 0 (as before `speed1`) | 309.6 | 167.7 |
| mode 1 (quad) | 280.7 | not measured |
| mode 7 (quad, DMA, interrupt) | 280.2 | 153.2 |

So the CPU is the limit: quad SPI saves about 9 %, DMA nothing on this page, the clock nearly half. No DMA give-ups and no
bytes lost. This was minutes of use, not a long-term test.

`speed1` plus a self-test that runs **only on request**, not at every start as first planned: if the CPU stops at
96 MHz, unplugging the screen cable brings it back at 48 MHz, with no screen write needed.

`python -m openzoom_app.oza --self-test run` (in `pc-app/`, with the PC app closed), command `0x78 00 FC`:

1. **RAM:** patterns over 0x11005C00 to 0x1100C000 (25 KB), all written before they are read back, then inverted.
2. **Clock** (only if the RAM is good): the test code is copied to 0x11006000 and runs there, so this also tries running
   code from the new RAM. It times 12 bytes on the UART (whose clock does not change) and sums the whole firmware area in
   flash with an emptied cache, at 48 MHz and again at 96 MHz.
3. Measured 93 to 99 MHz and the same sum: the CPU stays at 96 MHz until the screen restarts. Otherwise it goes back to
   48 MHz at once. Starting an upload or deleting an animation or theme also goes back to 48 MHz first, so flash is
   only written at the proven clock.

`--self-test show` (`00 FD`) repeats the last result, `--self-test stop` (`00 FB`) goes back to 48 MHz. Answer value:
bit 0 RAM tested, 1 RAM good, 2 clock tested, 3 speed right, 4 flash sum right; bits 8-15 measured MHz; 16-23 MHz in
use; 24-31 first bad KB. `--draw-times` before and after gives the gain.

Also changed: the start-up sets 48 MHz through the ROM's routine, so the ROM's own delays are right (they assumed
8 MHz); the tick, delays, timings and the backlight PWM follow the clock in use.

**Checked on the PC only:** the build has no warnings; the RAM test finds stuck bits, aliased addresses and missing memory
in a host test; flash routines, interrupt and clock test call nothing outside RAM and ROM (disassembly); 236 bytes of
the old RAM area are free. The measurement takes the 48 MHz as given: it checks the ratio, not the absolute clock.

**If both pass**, the next build moves the stack to 0x1100C000, gives the linker the 36 KB, moves the theme code back to
RAM and enlarges the receive ring. A pass is one short test: 96 MHz becomes the default only after longer use.

## 4. 96 MHz by itself (image `fast96`, 2026-12-15; on the owner's module it passed its own test and reached 96 MHz unasked, full page draw 159 ms)

At the owner's request. 1.5 s after the start, with the page already up, the firmware runs the same self-test and stays at
96 MHz if it passes; if not, it stays at 48 MHz until the next start. Back to 48 MHz while flash is erased or written
(upload, delete) and while the display is off (saves power), then to 96 MHz again without a new test.
`--self-test stop` keeps 48 MHz until the next start.

Risk: if a module stopped at 96 MHz it would do so at every start, so replugging would no longer help; the way back is a
screen write through the ROM boot loader, which does not depend on this firmware. The owner's module passed the test
with the three images it was run on (`selftest1`, `weather1`, `fast96`); there is no long-term test yet. Battery use at 96 MHz is not measured.

## 5. First use of the RAM: the album cover (image `cover1`, 2026-12-15, runs on the owner's module)

0x11005C00 to 0x11005D4F holds the clock code (it was at 0x11006000), 0x11005D50 to 0x1100BE5F the cover (24,848 bytes) and
0x1100BE60 to 0x1100BFFF the now-playing page from the PC (416 bytes; image `page1`, runs on the owner's module. In `cover1` the
cover began at 0x11005E00). Image `main1` (built, not yet run): cover 154 x 154, 0x11005D50 to 0x1100BBF3 (24,228 bytes), then two pages
of 448 bytes: notifications from 0x1100BBF4, now playing from 0x1100BDB4 to 0x1100BF73.
It is only written after the RAM test passed; running the test again drops the cover and the PC sends it once more.
On the module: 15 of 15 covers of random data arrived with the right sum, 2.2 s each at 921600 baud; the ring lost nothing.

## 6. What could be removed or moved to free RAM (list, nothing done yet; sizes measured in the build of 2026-12-15)

The main window (0x11003000 to 0x11005400, 9,216 bytes) has 148 bytes free. Theme code, fonts, icons, the built-in pages and
the start-up code run from flash already: removing a page such as the typing pet frees flash (plenty is free), not RAM.

| # | Change | Frees | Cost or risk |
|---|---|---|---|
| 1 | Use 0x11001000 to 0x11002FFF as well (8 KB; the stock firmware uses it, the boot ROM only in its loader mode) | 8,192 bytes | nothing is lost; not tested with our firmware: needs the same read/write test as the area above the stack |
| 2 | Run the parts of the upload code that do not touch flash from flash (`upload_command`, checks in `begin`, `write`, `end`); only the few lines around a flash write must be in RAM | about 700 bytes | uploads need a new test |
| 3 | Run the rest of the main loop and `picture_task` from flash | about 600 bytes | check that animations keep their speed |
| 4 | Remove playback of pictures and animations stored by the stock app (`draw_frame`, part of `picture_task`) | about 250 bytes | pictures sent with the stock app no longer show; ours are not affected |
| 5 | Share the animation palette (512 bytes) with another buffer that is idle while an animation plays | 512 bytes | easy to get wrong; needs care with uploads during playback |
| 6 | Fewer items in a theme (48 to 32) | 128 bytes | large themes with a system page need up to 40 |
| 7 | Smaller receive ring (512 to 256 bytes) | 256 bytes | not advised: lost bytes at 921600 baud |
| 8 | Remove the album cover (it lies above the stack, not in this window) | 24,228 bytes there | the cover goes |

**In use now, out of 56 KB (57,344 bytes):** main window 9,068 + stack 2,048 + clock code, cover and two pages 25,460 =
36,576 bytes (64 %). The boot ROM's data needs the lowest 4 KB. Free: 16 KB never touched by us, and about 0.4 KB in between.

## 7. The rest of the 56 KB (image `design1`)

**Result on the owner's module [HW], 2026-12-15:** the pattern test passed over all 16 KB, and the pattern was still there a few
seconds later. It was also intact after a 109 KB theme upload. Still to do: `rest-kept` after some hours of use.

The ROM routines we call (flash erase and write, clock) keep their variables in the lowest 4 KB, so at most 52 KB can be ours.
`python -m openzoom_app.oza --self-test rest` (`0x78 00 F7`) runs the pattern test over 0x11001000 to 0x11002FFF and
0x1100C000 to 0x1100DFFF as one area and leaves the last pattern there. `--self-test rest-kept` (`0x78 00 F6`), after an
upload, a theme change and some hours of use, checks that the pattern is untouched: then no ROM routine uses the area either.
It runs on request only. If the area did not exist or mirrored other RAM, the screen could stop: unplugging its cable is the cure.
If both pass, the linker can have 0x11001000 to 0x11005BFF in one piece and the top 8 KB for buffers. Until then nothing is placed there.

**The lower 8 KB:** the pattern was still intact on 2026-12-24 with the radio running, after uploads and use of the page menu [HW]. The test build of the page menu puts
the code that draws its columns there (`.low` in `screen_ble.ld`, `mn_load` in `menu_hw.h`); the normal build still leaves it empty.

**First use (image `design3`):** 0x1100C000 to 0x1100DF7F holds the notifications that can be browsed (18 pages of 448 bytes, command
0x7C, `notif_read.h`). The test of the 16 KB now runs at every start, like the one of the area above the stack; without a pass nothing is
placed there. `rest-kept` checks the lower 8 KB only while the upper ones are in use. The pattern was intact after 13 minutes of
normal use with the app and two theme uploads; the lower 8 KB stay unused and can be checked again after a longer time.

Image `design3` on the owner's module [HW], 2026-12-15: the start-up tests passed, a 103 KB theme took 10.4 s, 16 notification pages arrived in
1.1 s with the right sum, full page draw 148 ms, no bytes lost. Fn+Enter opens them (owner, app `design4`).

## 5. Flash speed (2026-12-18)

**Measured on the owner's module** (image `3677e145d465`, command `0x78 00 F4`, theme *Cataclysm*, CPU 96 MHz):

| What | Time |
|---|---|
| 64 KB of flash, empty cache | 22.3 ms (2.9 MB/s) |
| the same again: 2 KB / 4 KB / 8 KB | 0.03 / 0.2 / 2.8 ms: the cache holds about 4 KB |
| a screen of one colour, pixel by pixel | 8.5 ms |
| the page's backdrop (110 KB photo) | 55 ms |
| backdrop and everything that moves | 230 ms |
| one step of the animation | about 240 ms (4 steps a second; 50 ms is the aim) |

The drawing waits for the flash. Moving the two pixel loops to RAM (same image) did not change that.

**Why:** the boot ROM starts the flash controller at 48 MHz / 16 and our image header sets 48 MHz / 4 = 12 MHz, two data lines: 3 MB/s at best.
The maker's firmware runs it from 96 MHz / 2 (section 2 of screen-psram.md, step 2).

**Change (`fl_test`, `fl_regs`, `fl_switch` in `screen.c`; only the BLE image has the RAM for it):** after the 96 MHz test, before the radio starts,
the firmware area is read in up to four modes, fastest first: 96 MHz / 2 with four lines (command 0xEB), with two (0xBB), then 48 MHz / 2 with four
and two. In each, all 16 capture delays are tried against the checksum of the slow reads. Two neighbouring delays must work; the middle of the
widest range is taken and must pass four more times: twice at 96 MHz, once with the CPU at 48 MHz and once at 16. If no mode passes, the slow set-up stays.

**After a crash the slow set-up stays, too** (`self_test`), until the next start without a crash before it. A second module (2026-12-28, issue 1) passed the test
with delays 2 and 3 in mode 1 at one start (`0C21`) and 1 and 2 in mode 3 at another (`0613`). With the fast reads on it crashed once on an instruction the
image holds right (pc 0x10029450, CFSR 0x00010000): probably a wrong read (**I**). More neighbouring delays cannot be asked for: the owner's module has the same two.
The test reads the first 0x26000 bytes only, and that instruction lies behind them.

**Erase and write** (owner's request) also stay at the fast clock. The ROM's routines send them on one line. A chunk that does not read back right is
repeated in the slow set-up and counted (`0x63 00 07`).

`0x78 00 F4 05 00` answers mode | delay << 4 | delays that worked << 8 | mode in use << 24; `F4 06 00` / `F4 06 01` switches the fast mode off / on;
`F5` answers the last and the worst animation step (0.1 ms).

Controller registers used: +0x00 configuration (divider bits 19-22), +0x04 read command, +0x10 capture delay (bits 1-4); 0x50000008 bits 8-9 reference clock.

**Display off (owner's idea):** the CPU goes to 16 MHz (was 48), the clock the maker's firmware always uses, and still sleeps between events.
Waking, uploads and flash writes go to 48 MHz first. The saving is not measured; it is probably small, because the core already slept most of the time.

**Result on the owner's module** (image `680e28d9e518`, 2026-12-18; the owner: "much smoother"):

| What | Slow flash | Fast flash |
|---|---|---|
| 64 KB of flash, empty cache | 22.3 ms (2.9 MB/s) | 3.9 ms (17 MB/s) |
| the page's backdrop | 55 ms | 21 ms |
| backdrop and everything that moves | 228 ms | 65 ms |
| one step of *Cataclysm* | 235 ms | 58 ms (about 17 a second), worst 63 in 80 samples |

Mode 1 (96 MHz / 2, four lines) is in use. Only capture delays 2 and 3 of 16 work, 2 is taken: the smallest range the test accepts, so the margin is
narrow (heat and other modules: unknown). The full repaint (`F4 04`) sometimes answers about 5 ms instead of 65: not explained, the steps are steady.

**Erase and write at the fast clock:** a 2,049,072-byte theme went through in one pass (199 s, 10.1 KB/s: the USB link is the limit). Two chunks did not
hold; both were still wrong when read again and right after being written again. Its animation step: 50.4 ms mean, 52.5 worst (40 samples).

**16 MHz with the display off:** sleep and wake look normal (owner, image `680e28d9e518`). Bluetooth with the display off: not yet tested.
