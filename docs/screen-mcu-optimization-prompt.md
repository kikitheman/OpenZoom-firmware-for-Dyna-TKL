# Prompt: optimize the screen firmware for frame rate and 3D

Paste everything below the line into a new session, opened in this repository's own folder on the owner's PC. A fresh clone or a separate worktree lacks the uncommitted firmware it needs.

---

You are optimizing the firmware of the small screen in a Meletrix Zoom TKL Dyna keyboard. This is an open source community firmware for an existing keyboard: the hardware cannot be changed. The firmware is in `firmware/screen/app/`. The full investigation behind this prompt, with evidence, is `docs/screen-mcu-analysis.md`; read it first.

In this prompt **[M]** = measured on the owner's module, **[C]** = read in the code or build output, **[I]** = calculated or concluded, **[U]** = unknown. Keep these labels in your own notes, because several plans here rest on [I].

## 1. Goal

The owner wants both speed and detail:

- **Today's themes keep their look and speed of motion, and run as smoothly as possible.** The owner does not accept that heavy themes stay at 20 pictures a second.
- **New scenes combine a detailed picture rendered on a PC with one live 3D object in it.** The two goal scenes are *Coloured glass* and *The street* (`docs/ux-clock-themes.md`, pictures in `docs/images/ux/clock-themes/worlds.png`). The clock page matters most, heavy themes second.
- **Every theme made from now on adapts itself to the frame rate, up to 60.** The owner does not want to rebuild themes for speed again. The rule is in `docs/screen-themes.md`, "Rule for new themes"; the new format of 4.6 and every live scene must follow it.
- **On the USB cable: full speed. On battery: no more power than today.**

**The ceiling.** The panel refreshes 60.1 times a second on the cable (16.65 ms) and 47.1 on battery (21.2 ms) [M]. More cannot be seen. Even motion on the cable needs 60, 30 or 20 a second, so today's 20-step themes fit exactly. On battery the even steps are 47, 23.5 and 15.7. The display link is at the panel's documented limit (48 of 50 MHz [I]).

**Targets**

| Case | Today | Target | Why it is realistic |
|---|---|---|---|
| Heavy theme, first stage: today's file | *Black Hole* 61 ms a step, 16 a second; *Cataclysm* 50 to 58 ms; can tear [M] | 20 steps a second on time, each within 21 ms, no tearing | 80 % of a step is waiting for flash [M] |
| Heavy theme, second stage: art rendered again with more pictures | | **60 a second on the cable**, an even 30 as the fallback | only 4,500 to 9,700 pixels really change a step [M on the PC]; see 4.6 |
| Light stored theme | up to 20 steps a second, can tear | paths move at 60, no tearing | a few ms a picture [I] |
| Goal scene with a live object in a window of about 160 x 160 | does not exist | **an even 30 a second**, 60 if the measured time allows it | 15 to 17.5 ms estimated in 4.7 [I], against 16.65: 60 needs a smaller window, about 128 x 128 |
| Battery | | processor awake no longer per second than today, for the same theme | read by the measuring build |

Today's theme files hold one picture per 50 ms step, so they contain only 20 pictures a second. Faster drawing alone cannot add any; the second stage does.

Do not aim at 60 a second with the whole screen live and detailed.

## 2. Verified facts

**Chip:** FR8008HP, Cortex-M3, no floating point unit, no SIMD. 96 MHz while drawing [M], 48 during uploads and radio start, 16 with the display off [C]. 56 KB RAM, 2 MB PSRAM, 16 MB flash with a cache of about 4 KB [M]. No 2D accelerator found.

**Display:** 320 x 172, RGB565, quad SPI at 48 MHz = 24 MB/s [I]. The refresh signal (TE) is on pin PA3 [M]. **The panel stands upright inside: it refreshes along our long side, one 172-pixel column after the other, from our right edge** (from the left when `sn_rev` is set) [C]. A picture sent row by row therefore tears diagonally.

**Speeds**

| What | Value |
|---|---|
| Flash read, DMA not tried | 17 MB/s; one cache miss about 1.9 us = 180 cycles if a line has 32 bytes [I] |
| PSRAM, CPU at 48 MHz | burst write 21.4, burst read 11.6, word read 5.9 MB/s [M]; at 96 MHz [U] |
| One full screen: link alone / CPU sends it / DMA from PSRAM | 4.6 ms [I] / 8.5 ms [M] / at most 14.3 ms [M] |
| Code from RAM / from flash | 1 / 1.8 to 2.7 cycles an instruction [M] |
| Photo backdrop, full screen | 21 ms, 37 cycles a pixel [M] |

The PSRAM reads slower than the flash, so do not move pictures there to make reading faster.

**RAM is nearly full** (menu build, linker [C]):

| Area | Use | Free |
|---|---|---|
| 0x11001000, 8 KB | fast code of the page menu and the Glass/Calm pages, loaded from flash (`.low`, `menu_hw.h:15-24`) | 268 bytes |
| 0x11003000, 11 KB | fast code and variables | 732 bytes |
| 0x11005C00, 1 KB | clock and flash tests | 228 bytes |
| 0x11006000, 8 KB | stack | 1.3 KB used on a theme page [M]; the menu uses 3.2 KB plus calls |
| 0x11008000, 16 KB | sprite loop, radio variables, 10 KB of radio memory (the linker enforces it) | about 216 bytes |
| 0x1100C000, 4 KB | notifications | 0 |
| 0x1100D000, 4 KB | one flash sector, used only while a firmware is installed (`fwup.h`) | shareable [I] |

PSRAM: about 1.5 MB free from 0x22080000. Flash: 2 MB for the firmware with its art (0.65 used), 9.25 MB for one theme (map: `docs/screen-update.md`).

**How a moving page is drawn** (`theme.h`): there is no live 3D and no picture buffer.
`pages_task` (`screen.c:2311`) → every 50 ms (`TH_MOTION_MS`) `th_motion` → `th_layer_move`, one moving picture at a time → `th_trim_row` / `th_spr_extent` read the old and the new frame from flash to find the changed part → `th_layer_gather` → `th_rect_paint` opens a window per band of rows → `th_layer_row` mixes 64 pixels at a time in RAM (backdrop, then pictures) → `px_puts`, where the CPU feeds the display and waits.
`uart_rx_poll` runs about every 256 pixels for the keyboard and the radio.

**What already works well; build on it**
- `menu.h` and `menu_hw.h`: the page menu draws columns in the panel's order, DMA sends one while the CPU makes the next, and waits for TE (`mn_begin`, `mn_send`, `mn_wait`, `mn_sync`). It takes 24.5 ms a full screen [M].
- `firmware/screen/psram_3d_fast/`: our own test renderer. One row at a time, 16-bit depth for one row, light per corner, 1/16-pixel edges, up to 200 triangles. A torus of about 160 visible triangles ran at 70 pictures a second, full screen, plain background [M]. It has no textures, blending or smooth edges. It needs 6.4 KB of RAM (`arena32`) plus two row buffers.
- Dithering is done everywhere already (`screentheme.py`: `picture`, `_even_shades`; `theme.h:531`). Do not add it again, except on the live object.

**Where a heavy step goes** [M, 2026-12-24, owner's *Black Hole*]: 60.6 ms = 53.0 composing + 5.3 sending + 2.4 keyboard and radio; 16.3 steps a second; processor awake 99 %.
With the slow flash setting it takes 299 ms, so about 49 of the 61 ms are waiting for flash. The pictures explain only 7 to 14 ms of that [I]. The likely cause of the rest: drawing code that runs from flash (`th_rect_paint`, `th_trim_row`, `th_spr_extent`, `th_layer_gather`, `ble_service`) is pushed out of the small cache by the pictures. The menu had the same problem: 64 ms a frame from flash (comment in `menu.h`), 24.5 ms after moving code to RAM and further work.

## 3. Budgets at 96 MHz

| | 23.5 a second | 30 | 47 | 60 (cable) |
|---|---|---|---|---|
| Time a picture | 42.6 ms | 33.3 ms | 21.3 ms | 16.7 ms |
| Cycles a pixel, full screen | 74 | 58 | 37 | 29 |
| Cycles a pixel, 160 x 160 | 160 | 125 | 80 | 62 |
| Link time, full screen / 160 x 160 | 4.6 / 2.1 ms | same | same | same |
| Flash data that fits in the whole time | 720 KB | 570 KB | 360 KB | 280 KB |

RAM for the renderer: aim at **11 KB, shared, not added**: the 7.5 KB of menu and Glass/Calm code (load what the current page needs) and the 4 KB sector buffer. Take from the stack only what the measured deepest use, plus at least 1.5 KB of margin, leaves over.

## 4. Work, in order

Finish and verify one step before starting the next.

### 4.1 Baseline (partly done)
*Black Hole* was measured on 2026-12-24 (section 2, and question 24 of the analysis). Still needed: *Cataclysm* and one light theme, in the same way.
1. Build the measuring version: `cd firmware/screen/app; PERF=1 BLE=1 PYTHON=python sh build.sh` → `screen_perf_local.bin`. It has neither the page menu nor the Glass/Calm pages.
2. Ask the owner for the write (section 5). `screenwrite.py` ends with "The screen did not come back": a false alarm, because this build does not know the last question; `perf_read.py` shows whether it runs.
3. `python firmware/screen/app/test/perf_read.py 20 --parts`, app closed. Record composing, sending, radio, slowest step, awake share, stack. The value "backdrop and what moves" can be too small, because it ends early.
4. **Repeat the slow-flash comparison after each change of 4.4**: `0x78 00 F4 06 00` slow, `F4 06 01` fast again. The difference tells how much flash a step still reads.
Make `PERF=1` work together with `MENU=1` once 4.3 has made room, so that the daily build itself can be measured.

### 4.2 Panel refresh: done
`hz_task` (`screen.c`) sets 60.1 a second on USB power and 47.1 on battery, by bytes 5 and 6 of display register `C4` (formula in the analysis, question 4). The owner looked at 60 for ten minutes: good, very smooth. The picture takes 11.8 ms of every refresh; the pause is 4.8 ms at 60 and 9.4 ms at 47. It is in the menu build only: **the measuring build still refreshes 47 times a second** until `PERF=1` and `MENU=1` work together. Do not go above 60, and leave all voltage registers and the controller's one-time memory alone. Open: the power it takes.

### 4.3 Make room in RAM
**Problem:** 732 bytes free in the main area; every later step needs RAM.
**Where:** `screen_ble.ld`, `menu_hw.h:15-24`, `screen.c:772`.
**Approach:** three code sets (menu, Glass/Calm, scene renderer) take turns in 0x11001000 to 0x11003000 and are copied from flash when needed; 7.5 KB take under 1 ms [I]. Share the sector buffer at 0x1100D000 with the renderer; installing a firmware must first stop the renderer.
**Gain:** none by itself. **Risk:** a call into code that is not loaded is a crash. Make one function responsible for loading, keep a "which set is loaded" variable and check it at each entry point.
**Confirm:** linker map; `test_menu.py`; on the module, open the menu from every page 20 times.

### 4.4 Heavy themes, first stage: a step in under 21 ms
Do these one at a time and measure each.

| Change | Where | Expected gain [I] | Risk |
|---|---|---|---|
| Run the per-row code from RAM: `th_rect_paint` (376 bytes), `th_trim_row` (352), `th_spr_extent` (240), `th_blend` (78) | `theme.h`, section macros in `screen.c` | the largest: up to half of a step; measure each function | RAM |
| Find the changed rows once: first and last solid pixel of each row of each frame, made when the theme is loaded, kept in PSRAM (two bytes a row). The theme file format stays as it is | `load_theme` in `screen.c`, `th_spr_extent` | 5 to 7 ms: the search and about half of the sprite reads | loading a theme takes longer; do it in pieces with `uart_rx_poll` between |
| DMA sends a row while the CPU makes the next, two buffers | `th_rect_paint`, `px_puts`; pattern in `menu_hw.h` | about 3 ms | the display block's mode must be idle before a command; reuse `mn_wait`'s time limit |
| Read the backdrop two pixels at a time (`rev16` swaps both) | `th_back_row`, `theme.h:642` | 1 ms | alignment at odd x |
| Table instead of divisions for colour cycling and trails | `th_back_row`, `th_blend` | only for themes that use them | the result must be identical |

**Trap:** at `-O2` the compiler "vectorizes" pixel loops into slow halfword shuffles (55 cycles a pixel in the menu). Use the flags of `MN_HOT` (`menu.h:25`) and read the disassembly of every hot loop.

### 4.5 No tearing, even motion
**Problem:** nothing on a normal page waits for the refresh.
**Approach:** begin a step at TE and draw in vertical slices about 32 to 40 pixels wide, in the direction the panel refreshes, each slice complete before the refresh reaches it. Slices keep the sprite rows readable from flash; true columns would miss the cache on every pixel. No picture buffer is needed.
Between two 50 ms steps, let paths (`th_sprite_at`, `th_dot_at`) advance with every refresh when the measured time allows it. Frame numbers and speeds must stay those of the 50 ms steps. The PC preview (`screentheme.py`, `_sprite_at`) mirrors this code (`ms // 50`) and must follow.
**Gain:** smoother to the eye, no time saved. **Risk:** a late slice tears; count late slices in the measuring build. On the cable 50 ms are 3 refreshes: count refreshes there instead of milliseconds, and old themes move evenly. On battery 50 ms are 2.35 refreshes and a slight unevenness stays.
**Confirm:** extend the refresh model in `test/menu_host.c` to theme steps, at 60 and at 47 a second.

### 4.6 Heavy themes, second stage: 60 pictures a second
**The format must follow the owner's rule** (`docs/screen-themes.md`): loop length in milliseconds, 60 pictures a second in the file, the picture chosen by the clock, and the pictures between the 30-a-second ones as a separate layer, so that a slower screen or battery leaves them out without reading them. Count what the separate layer costs in size.

**Problem:** the files hold 64 pictures for a loop of 3.2 seconds. 60 a second need 192. Stored as today that is 3.3 MB for *Black Hole* and 5.1 MB for *Cataclysm*, and mixing them costs too much time.
**Approach:**
1. **The PC finishes the pictures.** It lays the moving pictures over the backdrop and stores for each picture only the pixels that change, as runs: skip, length, colours (one byte a pixel from a shared palette). The screen then neither mixes nor searches.
2. **The screen keeps the finished picture in PSRAM**, stored in the panel's column order. A step writes only the changed pixels (fast: 19 to 21 MB/s), then the DMA sends the area in the background, started by TE.
3. **Texts go on top as today**, drawn into that picture. Where a text lies, keep the art under it, so that a new digit does not leave traces.
4. **Render the art again with more pictures**, at the same loop time and with the same scene: `tools/render_cataclysm.py`, `render_black_hole_disk.py`, `render_shepherd.py`. The scripts of the owner's private themes are outside the repository; ask for them.

**Estimate a picture** [I]: read 8 to 17 KB from flash 0.5 to 1 ms, write 4,500 to 9,700 pixels 1 to 3 ms, texts and radio 2 to 3 ms, sending up to 14.3 ms in the background [M]. It fits 16.65 ms just: if it does not on the module, show 30.
**Size** [I]: at most 1.2 MB for *Black Hole* and 2.5 MB for *Cataclysm*, less because smaller steps change fewer pixels. A theme can take 9.25 MB, so storage is no limit here. Sending is: about 10 KB a second over the cable, 4 minutes for 2.5 MB. Keep files small for that reason.
**Risk:** it is a new kind of widget, an addition to the theme format: old theme files must go on working, and old firmware must refuse new ones cleanly. DMA and CPU share the PSRAM: measure both at once. The battery setting shows every second or third picture.
**Confirm:** a PC program decodes the stream and compares every picture with the renderer's; then the measuring build.
**Existing theme files** profit from 4.4 and 4.5 only, until the owner sends the new version of the theme.

### 4.7 One live object in a rendered scene
**Approach,** adapted from `psram_3d_fast/p3d_scenes.h`:
- **Draw by panel columns** in the refresh direction, one column of up to 160 pixels at a time, with depth for one column. Two colour buffers of 320 bytes, one being sent by DMA. This needs no picture buffer in PSRAM and does not tear while drawing stays ahead of the refresh.
- **Backdrop with depth:** the PC render delivers the window's colours and one byte of depth a pixel, stored by columns so that flash reads stay in order. The object can then pass behind things in the scene.
- **Metal, glass and ice** by looking up a small reflection picture (32 x 32) with the surface direction, blended across the triangle. For glass add a second lookup into the backdrop, shifted by the surface direction. This replaces textures, so perspective correction and mipmaps are not needed.
- **Edge smoothing only at the object's outline:** the renderer knows edges to 1/16 pixel; mix the first and last pixel of the outline with the backdrop.
- **4 x 4 ordered dithering** on the object, or its gradients show steps in RGB565.
- **Baked in the PC render:** shadows, light on the table, coloured light patches. They are too costly live.
- Fixed-point only. Budget: 200 triangles listed, 180 corners.
- Text (the time) is drawn over the window as today; keep the time readable and unmistakable first.

**Estimate a picture, 160 x 160** [I]:

| Part | ms |
|---|---|
| Read colours and depth from flash (77 KB) | 4.5 |
| Copy and compare | 3.2 |
| Corners and triangle set-up | 0.8 |
| Edges, stepped from column to column | 1.5 to 2.5 |
| About 14,000 object pixels with depth and reflection, 25 to 35 cycles each | 3.6 to 5.1 |
| Text, keyboard, radio | 1.5 |
| **Sum** | **15 to 17.5; one refresh is 16.65** |

An earlier PC model of this renderer was 1.55 to 1.7 times too fast against the module. If that repeats (23 to 30 ms), 30 a second still fits (33.3 ms) and 60 is out of reach at this size. So **build the smallest version first** (one object, plain backdrop, no smoothing), measure it, then add features while the time allows.
**Risk:** RAM and the time limit.
**Confirm:** port `host_render.c` to the new code and look at the pictures on the PC, then measure on the module.

### 4.8 Moving light on stored objects (cheap, optional)
Store for each pixel which way the surface faces (about 250 directions) instead of its colour, and compute one table of 250 colours per picture. A highlight then travels over a detailed object at the cost of a normal moving picture, with 1 frame instead of 64. Useful for the parts of both goal scenes that do not turn. It is a new kind of widget: discuss it at checkpoint C, because older firmware will not know it.

### 4.9 Assembly, only if needed
Only for a loop that the disassembly and the measurement show to be the limit after all steps above. Keep a C version as the reference and test both against each other on the PC with random input.

### Left out on purpose
Drawing the whole picture anew in PSRAM for every frame (110 KB written and read takes 14.6 of the 16.65 ms [I]; writing only the changes, as in 4.6, is different), moving art to PSRAM, a graphics library, tiles with depth, higher flash, PSRAM or display link clocks.

## 5. Constraints and why

- **Typing and Bluetooth come first.** Call `uart_rx_poll` at least every 2 ms while drawing. Inside an open pixel stream it only collects: messages that would draw wait until the stream ends (`px_active`), so keep that mark right when the DMA sends. It serves the keyboard link and the radio; without it keys on the screen lag and connections drop.
- **Never read or run from flash while it is being written.** Uploads run at 48 MHz and stop the renderer.
- **Battery rule:** byte 13 of the status message is 0 on battery (`st.charge`, `screen.c:1151`). On battery keep the awake time a second at or below the baseline of 4.1 for the same theme; new live scenes drop to 23.5 a second or lower until they meet the awake time of a heavy theme today. Check it with the measuring build's idle share, on the cable with the battery setting forced by a test command in that build only.
- **Clocks stay as they are**. Flash timing works at only 2 of 16 settings, so there is no margin to go faster.
- **Do not touch** the start-up area, the radio-words block (0x2FF00 to 0x30000), `to_rom.h`, the update path (`fwup.h`, `oza_upload.h`) or the 30 ms start window. They are the way back from a bad build. If 4.3 needs a change near them, stop and ask.
- **Message formats, theme files, saved settings and pairing keep working unchanged.** New theme features are additions that old files do not notice.
- **Licences:** the project is GPL-3.0-or-later. The chip kit has no licence: use facts, never its code or text. Do not commit vendor data, keys or images containing radio words; `ble_key_private.h` is off limits.
- **The working folder is the source of truth.** Much of this firmware is not committed; the last commit (30c6d4c) is older than what runs on the screen. Never reset, stash, clean or check out over it. Commit or push only when the owner asks.
- **Ask before every write to the screen**; each yes covers one write. Write with `python tools/screenwrite.py IMAGE` with the OpenZoom app closed (about 70 seconds; it may ask the owner to take the top half of the keyboard off and put it back). Only one program may use the keyboard cable at a time. Do not use Git Bash's `timeout` command.
- **Going back:** `MENU=1 BLE=1 PYTHON=python sh build.sh` from the unchanged tree reproduces the image that is on the screen today byte for byte (`screen_menu_local.bin`, 651,264 bytes, SHA-256 starts 45b661077b1d8777, radio words added at writing). Before your first change, build it and keep a copy outside the source folder.
- Talk to the owner in short, plain sentences, and show a picture of any visual change.

## 6. Verification

**On the PC, after every change:**
- `test/motion_replay.c`: compile the version before and after, run both on *Cataclysm*, *Black Hole*, *Shepherd Moon*, *Planetfall*, *Piri Piri* and *Synthwave*. The **"picture" hash must be the same**, with 0 blinked pixels and 0 unlike a full redraw. (The "sent" hash may change.) This is the proof for "looks exactly the same". When paths move between steps (4.5), compare at the 50 ms moments.
  `test_page_key_during_a_step` in `test_speed.py` shows how to build the theme files.
- `python -m pytest firmware/screen/app/test/test_speed.py firmware/screen/app/test/test_menu.py firmware/screen/app/test/test_nav.py firmware/screen/app/test/test_fwup.py -q`
- Build all three images (`BLE=1`, `MENU=1 BLE=1`, `PERF=1 BLE=1`) without warnings and read the map for RAM.

**On the module, at each checkpoint:** step time and slowest step, late slices, awake share, stack use, radio memory; keys typed during a heavy theme arrive; Caps Lock shows no later than today; Bluetooth stays connected for 10 minutes; a theme upload works; the display goes off and on.

**Never present an estimate or a PC time as a measurement.** Put measured numbers next to the estimate they replace.

## 7. Checkpoints: stop and wait for the owner

- **A, after 4.1:** show the numbers of *Cataclysm* and the light theme next to those of *Black Hole*.
- **B, after 4.5:** the owner compares old and new on the screen with their heavy theme.
- **B2, inside 4.6:** one theme (*Black Hole*) complete, with its real size and measured time, before the others are rendered again.
- **C, after the smallest live object:** show it on the module with its measured time. Decide together: 60 or 30 a second, window size, which goal scene first, and whether to build 4.8.
- **D, before the goal scene's art is final:** pictures for approval first. The clock themes are paused; the owner decides when they go on.
- Also stop when a test on the module fails twice for a reason you cannot explain, or when a step needs anything from the "do not touch" list.

Start with 4.1: build the measuring version, then ask the owner for the write.
