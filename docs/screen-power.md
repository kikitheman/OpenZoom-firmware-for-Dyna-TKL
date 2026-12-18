# Screen module: power audit and the doze between events

Status (2026-12-18): **built and PC tests pass; on the module since 2026-12-18; no power or current measured.** Two passes: the doze
(below) and the drawing speed-ups (section "Second pass"). The image on the module has sha256 `c463d56211ed...` (the same plus repeated writes, fast flash, 16 MHz with the display off, and motion that goes on
where it stopped when the display comes back: confirmed by the owner).

## Audit (from the source; ranked by judgement, not by measurement)

| # | Finding | State |
|---|---------|-------|
| 1 | The main loop polled without ever sleeping: the core ran 100 % of the time at 96 MHz (48 MHz with the display off). | Changed: `cpu_idle()` |
| 2 | Backlight: probably the largest load. Already under the user's control (brightness). | Unchanged |
| 3 | The radio never uses its own sleep modes (system option bit 3 clear). | Unchanged: needs low-power clock calibration and PMU save/restore that this firmware does not have |
| 4 | Pixels are pushed by the CPU except for solid fills (DMA); it spins on the SPI FIFO. | Unchanged: the SPI clock is already PCLK / 2 |
| 7 | Moving themes: every repainted pixel went through every widget of the page (`th_taken`, `th_inked`), each field read was a function call, and every repaint recomputed every moving dot. | Changed: second pass |
| 5 | Code and pictures run from QSPI flash through the cache. | Hot drawing code stays in RAM |
| 6 | Fades and display start-up use busy delays (0.24 s now and then). | Unchanged: negligible |

## The change

`screen.c`, `cpu_idle()`, called once per pass of the main loop. WFI (plain sleep, `SLEEPDEEP` cleared) until the keyboard's
UART, the radio or SysTick is pending. It does not sleep during an upload, with bytes waiting, with radio data waiting to be
sent, or when the receive interrupt is off (command 0x78). Interrupts are masked round the WFI, so there is no SysTick handler.

Two Bluetooth timers counted CPU cycles, which may stop in sleep; they now use the millisecond clock (`ble_ms_now`, the
transmit time-out). The radio's kernel runs on the first pass after every wake-up.

Latency: UART and radio interrupts run as soon as they arrive (a few extra cycles for the wake-up, not measured). Work that
is polled can start up to 1 ms later. Theme uploads do not sleep.

Cost: flash + about 120 bytes. The clocks are unchanged.

## To verify on the module (FreqChip registers and behaviour, not taken from a datasheet)

- SysTick keeps running in sleep (if not: the clock stops and animations stall until a byte arrives).
- The UART, radio and PSRAM are unaffected by WFI.
- Bluetooth: connect, theme upload speed, reconnect after idle.
- Current drawn before and after.

If the screen misbehaves, write the previous image again: the boot loader's window at power-up does not depend on this code.

## Not done, and why

- **Deep sleep / radio sleep:** wake sources, retention and the 32 kHz calibration are unknown for this firmware.
- **DMA for pictures, TE-synced bursts:** the tearing pin is read by nothing today; DMA from flash is untested.
- **-O2 / LTO:** not tried: the RAM window is small and the section placement matters.

## Memory after the first pass (BLE image, RAM window 0x11003000 to 0x11005C00; superseded by "Memory now" below)

| Change | Bytes |
|--------|-------|
| Free before | 64 |
| `app()` (start-up and main loop) runs from flash; it only calls the flash writers, which stay in RAM | about +1200 |
| Up to 24 (was 10) moving things mixed in one patch: fixes dots missing under text on snow-heavy themes | about -400 |
| Free now | 804 (normal image: 316 below its stack) |

Checked: no flash erase or write function branches into flash. Left alone: the receive ring, the upload and PC-page buffers
(used at the same time as each other or across a write), and the radio's 8 KB stack (its use has to be read from the module with
the test command 0xE2 before shrinking it).

## Drawing

Dots, moving pictures and colour cycling share one path (`th_layer_move`): each patch is mixed from all layers, and text
pixels are written once, with what is behind them. PC replay of every moving theme over 40 s: no pixel changes twice in a
step, and the screen equals a full redraw.

## Second pass: drawing speed-ups (theme.h, screen.c)

Why this matters for the battery: between events the core sleeps (above), so energy follows the time spent drawing. On a
moving theme the drawing is most of the awake time: it runs every 50 ms step. Every change below draws **exactly the same
bytes to the display** (same windows, same pixels, same order); nothing is skipped or approximated, the clocks and the
display and radio timing are untouched.

| Change | What | Gain |
|---|---|---|
| A. Field readers inlined | `th_u16`, `th_u32`, `th_i16`, `th_widget_at` were separate functions (`TH_CODE` implies `noinline`): a 2-instruction read cost a call. Now `TH_INLINE` (always inlined). | Measured on the PC: about 1.2 billion such calls in 40 s of *Black Hole* before. Flash about -100 bytes. |
| B. Holes as boxes | A repaint behind other widgets tested every pixel against every widget of the page (`th_taken`, and `th_inked` for see-through text). Now the boxes are found once per repaint (`th_holes_find`) and each row is cut into the same runs (`th_holes_paint`). More than 16 boxes: the old pixel-by-pixel walk. | The biggest one: *Black Hole*, *Synthwave*, *Piri Piri*. |
| C. Nothing moving there | A repaint with no dot or picture in it reads the backdrop directly instead of going through `th_layer_px` (which returns the same). | Colour-cycling themes (*Event Horizon*, *Planetfall*). |
| D. Picture copy box | Each gathered picture copy keeps its exact screen box (trail included, clipped to its widget); `th_layer_px` rejects a pixel outside it with four compares. | Themes with moving pictures. |
| E. Dot cache | All dots of a page at a step are worked out once (`th_dotc`, 64 dots, 524 bytes) instead of once per repaint (a step repaints each moving dot twice). Emptied whenever the theme context changes; more than 64 dots: as before. | Snow and rain themes. |
| F. Colour cycling | `(p + shift) mod n` by comparison instead of a division (the same value in every case; a division remains for an out-of-range shift). | Small. |
| G. `handle_frame` in flash | It ran from RAM but only runs from the main loop's poll, never during a flash erase or write. | RAM -624 / -752 bytes, used for E and a larger stack. |

### Measured on the PC (not on the module)

`firmware/screen/app/test/motion_replay.c --bench`: the firmware's own drawing code on the PC, 2 minutes of steps of each design
theme's moving page, best of 3, x86 at -Os, about 42 ms of process start subtracted. The Cortex-M3 should gain more than this,
because a call costs it relatively more than it costs the PC; that is a judgement, not a measurement.

| Theme | Before ms | After ms | | Theme | Before ms | After ms |
|---|---|---|---|---|---|---|
| Black Hole | 2898 | 672 | | Rain Street | 162 | 100 |
| Synthwave | 172 | 46 | | Night Train | 70 | 30 |
| Piri Piri | 172 | 53 | | Deep Sea | 73 | 45 |
| Planetfall | 185 | 145 | | Winter Cabin | 60 | 42 |
| Event Horizon | 149 | 115 | | Koi Pond | 46 | 32 |

The other 12 themes: 10 to 40 % less. Before, *Black Hole* made about 122 million widget tests and 1.2 billion field-reader
calls in 40 s of replay (counted on the PC); at 96 MHz that is more than the core can do in real time, so (estimate) the core
never slept on that theme and its motion ran slow. Now the same theme does about a quarter of the work.

### How it was checked

- Equivalence: `motion_replay` prints a hash of every window, pixel and fill sent. Old and new `theme.h` give the same hash for
  all 22 design themes; also with the limits forced small (`-DTH_DOTC=1u -DTH_HOLES=1u`, `5/2`, `16/4`, `20`), which runs the
  fallbacks. Blinking pixels 0, pixels unlike a full redraw 0, for every theme.
- PC tests, one file at a time (`D:/OpenZoom-research/qt-venv/Scripts/python.exe -m pytest -q -p no:cacheprovider`): screentheme 58,
  sprites 31, designs 74, oza 19, ble_link 9, radiowords_fw 3, wireless_proto 25, screenflash 26, ble_provision 21 (1 skipped),
  notif_read 9, screenbright 10, fastlink 11, layout 6, btvia 3, sysfont 13, screenextras 25, radiowords 8: all pass.
- Flash safety, by disassembly of both images: from every function that switches the cache off (the flash operations), no
  reachable function and no function-pointer constant is in flash.
- Stack, from `-fcallgraph-info=su`: deepest static path of the normal image 944 bytes (was 916) in 2124 bytes of room (was
  1340); the ROM's flash routines and the interrupt frames come on top and are not counted by the compiler.

## Third pass: rows instead of pixels, and only what changed (theme.h, screen.c)

The "3D" objects of the themes are moving pictures: frames rendered beforehand on a PC, 16 colours each. (Real-time 3D exists only in
the test images `psram_3d` and `psram_3d_fast`.) Unlike the second pass, this one sends **fewer** pixels; the picture on the screen after
every step is the same.

| Change | What |
|---|---|
| H. Rows | Pixels are mixed 64 at a time, layer over layer (`th_back_row`, `th_layer_row`), instead of asking every layer for every pixel. The widget's fields, the picture's row address and the reach of each layer are worked out once per piece; see-through picture pixels are skipped two at a time. Text over moving things uses the same rows. Compiled with -O2. |
| I. Only what can have changed | When a picture moves or turns, each row is sent from the first to the last solid pixel of its old and new frame, not its whole box (`th_trim`). With colour cycling, from the first to the last cycling colour in the row. Rows are joined into one window while that costs less than opening another (`TH_WINDOW_COST`, an estimate). |
| J. Free areas as rectangles | Around other widgets, a run that stays the same over many rows is one window instead of one per row. |
| K. Pixel output | `px_puts` sends a piece with the link's mode looked up once. The wait for room in the display's FIFO is unchanged. |
| L. Colour cycling bug | The cycling box was repainted on every step even when the colours had not moved. Now only when they move. |
| M. Text over cycling colours (bug) | Text redrawn between two steps was mixed with the colours of position 0 for up to one step. Now with those on the screen. |

Measured on the PC (x86, -O1, 10 minutes of steps, best of 5; **not on the module**):

| Theme | Pixels sent per step | Drawing time |
|---|---|---|
| Black Hole | 22714 -> 3281 | 13 times faster (mostly L) |
| Shepherd Moon | 7230 -> 3704 | 2.7 times |
| Synthwave | 1656 -> 879 | 2.0 times |
| Piri Piri | 2263 -> 1711 | 1.9 times |
| Event Horizon | 12360 -> 7635 | 1.6 times |
| Planetfall | 15120 -> 11399 | 1.5 times |
| Orbit, Rain Street | 464 -> 375, 1670 -> 1160 | 1.2 times |
| Northern | 184 -> 184 | 1.1 times |

Checks: `motion_replay` now also prints a hash of the whole picture after every step. 23 themes: the same as the old code with fixes L and
M applied, also with the small limits (`-DTH_DOTC=1u -DTH_HOLES=1u`, `5/2`); 0 blinking pixels; equal to a full redraw at every step of 20 s. 19,000
damaged themes: no crash, no read past the image. 12,000 of them compared with the old code: 3 differ, in themes that neither version
draws correctly (a cycling box smaller than its colours; two see-through texts on top of each other). PC tests: 657 passed, 4 skipped.
Deepest static stack of the normal image 1212 bytes (was 944) in 2080 bytes of room. Images: 146380 and 161972 bytes. Not yet run on the module.

### Better pictures on top (same day)

Moving pictures got 254 colours, soft edges (17 strengths) and up to 64 frames, and backgrounds a colour of their own for every pixel. The 3D objects now
turn 20 times a second, not 10. Drawing time per step on the PC (x86, -O1): before the third pass / after it / with the better pictures:
Piri Piri 26.5 / 13.9 / 20.6 us, Shepherd Moon 56.4 / 20.8 / 24.8, Black Hole 266 / 20.6 / 22.2, Synthwave 22.3 / 11.3 / 10.6. A theme takes 75 to
206 KB instead of 75 to 105 (the screen keeps 2 MB since the same day, 256 KB before), so sending one takes up to twice as long. Not yet run on the module.

Shepherd Moon (1.86 MB) and Black Hole (1.13 MB) were then redone with 64 full pictures of everything that turns, in place of colour cycling: 89.9 and
67.5 us a step, 18,100 and 14,300 pixels sent. That is about four times the work of the versions before, so these two use the most power of all designs.

## Memory after the second pass (both images, from the linker)

| | Normal image before | after | BLE image before | after |
|---|---|---|---|---|
| Image bytes (limit) | 143644 | 144356 (155648) | 159516 | 159900 (196352) |
| Code in flash (`.xip`) | 138049 | 139369 | 152908 | 154116 |
| Code in RAM (`.ram`) | 4920 | 4312 | 5500 | 4676 |
| Variables (`.bss`) | 3852 | 4700 | 4828 | 5676 |
| Room left below 0x11005C00 | 1340 (the stack) | 2124 (the stack) | 548 | 780 |

The radio area (stack 8 KB, controller memory) is unchanged; the link-time check of at least 10 KB for the controller passes.

## Unverified assumptions (FreqChip FR8008HP)

- WFI leaves SysTick, the UART, the radio, the PSRAM and the SPI block running (first pass; not from a datasheet).
- The cycle counter (DWT) stops in sleep: assumed, so nothing that spans a sleep relies on it.
- The cache: size and replacement are unknown. A picture backdrop streams through it and may evict the drawing code; moving the
  pixel loop to RAM might help further but was not done (no way to measure it here).
- Current draw at 48 and 96 MHz, awake and in WFI: unknown; every gain above is in time spent drawing, not in milliamperes.

## Considered and not done

- Sleeping longer than 1 ms (changing the SysTick period): the clock, the 50 ms receive gap and the radio's time-outs count in
  1 ms; the pass that runs on each tick is short (estimate well under 1 % of the time). Not worth the risk.
- Radio: longer advertising or connection intervals would save more than anything here, but they change Bluetooth timing.
- Gating the PWM, DMA and SPI clocks while the display is off: register meanings from the SDK only, gain unknown, small.
- Busy delays of the fades and display start (about 0.3 s per sleep or wake): negligible energy.

## Hardware test checklist (owner; in this order)

The image to try is `firmware/screen/app/screen_ble_local.bin` (made with `tools/radiowords_patch.py`, git-ignored).

1. Keep the way back ready: `D:\OpenZoom-research\screen_ble_local_flashed.bin` is the image on the module now (sha256
   `f679deac55b1...`). If anything below fails, write that file back the usual way; the boot loader's window at power-up does
   not depend on this firmware.
2. Write the new image. The screen comes up, the status page draws, the clock counts seconds.
3. Keyboard link: layer change, Caps Lock, battery, time frame; the picture page and back.
4. A plain theme, then *Black Hole*, *Synthwave*, *Rain Street*: motion smooth, text over the motion clean, no flicker; the
   clock still exact after 10 minutes against the PC.
5. Theme upload over the cable, then over Bluetooth: completes, the new theme shows.
6. Bluetooth: connect, live data (time, now playing, spectrum), disconnect, reconnect after 5 minutes idle.
7. Display off and on from the keyboard (sleep and wake), three times.
8. If possible: current at the battery on a moving theme, old image against new, display on; then display off.
