# Performance review (2026-12-07, branch `worktree-agent-aecfd2207962f5e7b`, based on `battery-screen-fixes` 4cde0ec)

Goal: scan rate and input latency, main-loop time, time awake on battery, flash/RAM, interrupt and serial cost.
Nothing here was flashed or run on the keyboard. Tags: **Verified** = checked by a test or measurement named in the item,
**Compiles** = built with the QMK tree (docs/development.md), **Untested** = not run on hardware.

## 1. Where the main loop's time goes

| Fact | Source |
|---|---|
| About 1,700 scans/s on cable, so one main-loop pass is about 590 us | testing.md W9 (owner, `winhid.py trace`, `loops_per_s`) |
| QMK's ROW2COL scan waits `MATRIX_IO_DELAY` (30 us, QMK default, never tuned here) after each of the 16 columns: **about 480 us per pass, about 80 % of the loop**, pure busy-wait | `quantum/matrix.c`, `matrix_common.c` (QMK tree) |
| The select delay before reading the rows is `CPU_CLOCK/1e6/4` = 54 cycles (0.25 us) per column | `platforms/chibios/_wait.h` |
| Everything else (debounce, RGB matrix, USB, radio, screen, housekeeping) is therefore about 110 us per pass | difference of the two lines above |
| Every `timer_read32()` does a 64-bit division (`__aeabi_uldivmod`, ChibiOS `TIME_I2MS` at 100 kHz tick); 47 call sites in the image | disassembly of `build/perf1/baseline.elf` |
| Flash 60,904 B of 240 KB allowed; static RAM about 22.7 KB of 96 KB (rest is heap) | `arm-none-eabi-size` (section 3) |

Conclusions:
- Scan rate is set almost entirely by the 30 us column wait. Our own per-loop code is small next to it.
- Input latency on cable is dominated by the default **deferred 5 ms debounce** (Tool page setting), not by the
  0.6 ms scan or the 1 ms USB poll. On 2.4 GHz the radio frame gap (2 ms, spec value) adds to that.
- Flash and RAM are not constrained, so size flags (`-Os` today) or LTO have no practical value (see section 4).

## 2. Changes made (each a separate commit)

| # | Change | Default build behaviour | Status |
|---|---|---|---|
| C1 | **`ZD_DIAG` debug flag.** Radio AT log (`rlog`), screen link log (`flog`), PC sampler (`pcs`/`pcx`, TMR6 handler) and their Raw-HID commands 0x21-0x24 are built only with `ZD_DIAG 1` (default). `make ... ZD_RELEASE=yes` sets 0: logging calls become empty inlines (no `strncmp`/`strstr`/`strncpy` per radio line), about 2.4 KB of no-init RAM freed. `ZD_WDT 1` with `ZD_DIAG 0` is a build error. Reset log (`trace`), fault reset, screen counters stay in both. | identical (flag on) | Compiles (default and release). Untested |
| C2 | **Debounce row fast path** (`zd_debounce.c`). A row whose raw and debounced state agree (nearly every row on nearly every scan) skips the 16-key loop: defer mode clears that row's counters with one `memset`, eager mode skips when no time passed or no counter runs, "none" skips. | identical results | **Verified on PC**: `tests/debounce/test_equiv.c` compares it with the old code (`reference_debounce.c`) over 12.6 million random scans, all modes, 0-255 ms: no difference; two deliberately broken variants are caught. Old unit test passes. Compiles. Untested on hardware |
| C3 | **Opt-in fast scan `ZD_FAST_SCAN`** (default 0, so not in any image). Keeps the 30 us wait only after a column with a pressed key. | identical (off) | Compiles (ZD_FAST_SCAN=1 test build, see section 3). **Untested** |

Expected effect of C2: removes most of the about 96-cell debounce loop per pass (estimate a few us of the ~110 us; not measured).
Expected effect of C3 (estimate from section 1, not measured): idle loop about 110 us instead of 590 us (about 5x the scan rate);
with a key held only that column waits. On battery after the 10 s idle-yield point the processor would be awake
about 10 % of each pass instead of about 37 % (0.11 ms work + 1 ms sleep vs 0.59 + 1).
Known risk of C3: a key pressed in the 0.3 us between two column reads, while the previous column is still low, can read as a
one-scan press of the same row in the next column. The default deferred debounce filters a one-scan blip; eager and "none" modes
would pass it. A safer variant adds `#define MATRIX_UNSELECT_DRIVE_HIGH` (column driven high at once instead of pulled up),
which only works if every key has its diode (assumed from `ROW2COL`, not checked on the PCB) and changes the column state the
deep-sleep code restores (`zd_sleep.c` sets columns input-pull-up; harmless, the next scan drives them again). Not done.

## 3. Builds and sizes (build/perf1, not committed)

Built in the QMK tree under temporary keyboard names (`keyboards/zd_perf0`, `keyboards/zd_perf1`) so the owner's
`keyboards/meletrix` copy was not touched; the name only changes the output file name.

| Image | Build | .bin | .text | .rodata | .data | .bss | .ram0 (no-init logs) |
|---|---|---|---|---|---|---|---|
| `baseline.bin` | 4cde0ec, default | 60,904 | 52,120 | 6,380 | 1,900 | 15,248 | 2,516 |
| `perf1_default.bin` | C1-C3, default | 60,984 (+80) | 52,200 | 6,380 | 1,900 | 15,248 | 2,516 |
| `perf1_release.bin` | C1-C3, `ZD_RELEASE=yes` | 60,232 (-672) | 51,474 | 6,352 | 1,900 | 15,240 | 164 (-2,352) |
| `perf1_fastscan.bin` | C1-C3, `EXTRAFLAGS=-DZD_FAST_SCAN=1` (test only) | see build folder | 52,200 | | | | 2,516 |

All four compiled without warnings from our files. Checked in the images: `perf1_default` keeps QMK's unconditional
`matrix_output_unselect_delay`; `perf1_fastscan` has the conditional one; `perf1_release` has no `zd_rlog`/`zd_flog`/`zd_pcs`
symbols (only ChibiOS's weak `Vector118`). The +80 B in the default image is the debounce fast path.

## 4. Recommended, not done

| Item | Why not done / what is needed |
|---|---|
| Turn on C3 (`ZD_FAST_SCAN 1`) | Biggest win for scan rate and awake time. Needs the hardware tests below, in all three debounce modes |
| Default debounce to eager instead of deferred 5 ms | Would cut press latency by about 5 ms (largest latency term). It is a user-visible behaviour change and eager is more sensitive to chatter; owner decision |
| Stop TMR10 PWM + DMA while `led_power_off()` (battery lights-off phase 1-10 min, USB suspend) | QMK's ws2812 PWM driver streams the frame buffer by circular DMA forever, and `rgb_matrix_task` keeps rendering and flushing every 16 ms to unpowered LEDs. Datasheet figures suggest about 1 mA (GUESS: DMA 3.8 uA/MHz, TMR 2.3 uA/MHz). Needs a clean stop/restart of the RGB driver and a lights test |
| Fewer `timer_read32()` calls per pass (each about 100-200 cycles for the 64-bit division) | Our code makes about 6 per pass (estimate); saving is about 1 % of the loop. Not worth the churn |
| LTO (`LTO_ENABLE = yes`) | Flash is 25 % used, so no need; LTO is known to interfere with `-Wl,--wrap` (used for the USB polling-rate descriptor in `zd_tune.c`) and with the naked fault handlers. Do not enable without checking `__wrap_get_usb_descriptor` is still called |
| `-O2` instead of `-Os` | Could shorten the ~110 us non-scan part a little; image grows. Only worth it after C3, and then measure `loops_per_s` |
| Remove the QMK console interface (`"console": true`) | Saves flash/RAM and one HID interface, but changes the USB interface list (stock has it too; `command`'s NKRO toggle prints to it). Owner decision |
| `zd_tune.c` descriptor copy is 512 B static RAM | RAM is plentiful; shrinking risks silently losing the polling-rate patch if the descriptor grows. Leave |
| UART TX by DMA instead of one interrupt per byte | Only matters during screen image uploads (about 11.5 k interrupts/s at 115200 baud, estimate under 2 % CPU). Driver change, not worth the risk |

Nothing was found in our own code that busy-waits in the loop, except the intended short UART writes (`sdWriteTimeout`,
non-blocking while the 512 B queue has room) and `wait_us(50)` / `wait_us(100)` once at start-up and before deep sleep.
Repeated status sends (screen status block every 2 s, battery query every 60 s) are protocol timings and were left alone.
The UART break-flag fix (`mute_error_irqs()` and the PRIMASK-protected `sdStart`) is unchanged.

## 5. Hardware tests for the owner

Use `build/perf1/perf1_default.bin` (C1-C3, behaviour as before) unless noted.
1. **Regression, default image:** typing and NKRO on cable (W2, W3), Fn+Z/X/C/V switch and 3 s pairing (B1, B4, G1), cable unplug/plug (W7),
   screen link, Fn+Del off/on and key wake, deep sleep and wake on battery (B5), idle yield first key after 10 s idle, Caps Lock LED (W10),
   RGB effects, VIA and Tool page (debounce mode change applies at once: try none, eager, defer).
2. **Debounce (C2):** in each mode (Tool page) hold a key, tap fast, roll several keys; no double or missed keys. `winhid.py trace`: note `loops_per_s` on cable (was about 1,700).
3. **Release image** `perf1_release.bin`: same as 1; `winhid.py trace` and `screen` still work, `rlog`/`flog`/`pcs` return nothing useful (expected).
4. **Only if C3 is wanted**, image `perf1_fastscan.bin` (ZD_FAST_SCAN=1): `loops_per_s` on cable (expect several thousand);
   a ghosting test: hold one key, press every other key in the same row and column one by one, then 3- and 4-key combinations;
   fast typing and gaming rolls in **eager** mode for 10 minutes looking for stray characters; knob turns; then battery: first key after idle yield and after deep sleep.
