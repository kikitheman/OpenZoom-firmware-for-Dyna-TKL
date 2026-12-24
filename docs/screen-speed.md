# Screen speed: faster link and DMA (investigation, 2026-12-15)

Two ideas were checked: running the keyboard-to-screen link at 921600 baud for live data, and DMA for the display.
Steps 2 to 5 below are now implemented (see "Implementation"); none is measured or seen on the module yet. Tags: **V** verified (code, earlier hardware result),
**S** from the FR800x SDK headers (addresses and register layouts only, no SDK code used), **E** estimate.

## 1. Faster link for live data

| Point | Finding | Tag |
|---|---|---|
| Mechanism | It already exists. Command 0x64 switches keyboard and screen to 460800 or 921600 baud. Both drop back to 115200 after 3 s without upload commands (0x60-0x64). | V (`zd_screen_clean.c`, `oza_upload.h`) |
| Keyboard change needed | None. The PC app could send 0x64 every 2 s while live data runs, and the link would stay fast. | V |
| What live data needs | Values about 100 B/s, spectrum about 600 B/s (5 % of 115200), album art about 8 KB per track change. | E (arithmetic) |
| Where uploads are limited | Uploads at 921600 reached 4 to 10 KB/s, less than 115200's 11.5 KB/s ceiling, so the USB round trips (PC report, keyboard ACK) limit them, not the UART. | V (measured on the owner's keyboard) |
| Screen receive | Polled, not interrupt-driven. The UART FIFO holds 16 bytes; the firmware reads it between characters and every 64 pixels of a fill. 16 bytes last 1.4 ms at 115200 but only 0.17 ms at 921600. A large character or a long fill takes longer than 0.17 ms, so at 921600 bytes would be lost while the screen draws. Broken frames fail the checksum and are dropped, not misread. | V (code), E (timing) |

**Conclusion:** a faster live link alone gives little (the USB side is the limit) and would lose frames while the
screen draws. It needs interrupt-driven receive on the screen first: a UART interrupt filling a ring buffer in RAM.
That also makes 115200 safer and now fits in RAM (1.5 KB free). One condition: the interrupt vector table has to be in
RAM, or interrupts off during flash writes, because flash cannot be read while it is written. After that, the PC
could keep the link fast with a 0x64 every 2 s. Album art would then be limited by USB (about 1 to 2 s), as now.

## 2. DMA (and quad SPI) for the display

| Point | Finding | Tag |
|---|---|---|
| DMA controller | At 0x20020000, 3 channels, linked lists, up to 4095 items per block | S (`plf.h`, `driver_dma.h`) |
| Display SPI with DMA | The SPI block at 0x50030000 (ours) has DMA enable (DMACR) and a transmit DMA level (DMATDLR). The SDK's display examples use DMA request 1 for this block, on the same pins (PB0 to PB5). | S |
| Stock firmware | Full-frame updates with quad SPI (command 0x32) and DMA, 7 linked blocks of 4000 words, from two frame buffers | V (already in investigation-screen-firmware.md) |
| Our firmware | Single-lane SPI (command 0x02), 8-bit frames, the CPU feeds every byte and waits for FIFO room each time | V (code) |
| SPI clock | Ours: divider 2 on a source clock we do not set (unknown). The SDK selects a 48 or 96 MHz source with a system clock register. | V / S |
| Byte order | With 16-bit SPI frames a little-endian RGB565 pixel goes out high byte first, so stored frames need no swap | S (frame size field), E |

**What this means:**
- **Quad SPI** sends 4 bits per clock instead of 1. The module is wired for it (four data pins muxed to the SPI block)
  and the stock firmware uses it, so a full screen (110 KB) could take a quarter of the wire time.
- **DMA** moves the bytes without the CPU. Solid fills work with a fixed source address. Stored full frames could go
  straight from memory; whether DMA can read flash through the cache is not known (the stock firmware copies to RAM
  frame buffers first). The CPU is then free to read the UART during long draws, which also solves the receive problem
  above.
- **Limit:** most of our drawing is generated pixel by pixel (text, decoded animation runs). DMA helps fills, picture
  frames and the album art; text and the animation decoder stay CPU-fed. Quad SPI with 16-bit frames still helps
  those, because each CPU write carries a whole pixel.

## Recommended order

1. **Measure first:** use the existing playback timing (command 0x63, n = 5 and 6) on the picture page, and add a timer
   around a full status-page draw. One run on the module gives the baseline.
2. **Quad SPI for pixel data, CPU-fed, 16-bit frames:** commands stay single-lane (0x02), only memory writes (0x2C)
   use 0x32. Small change, the biggest expected gain, easy to undo by a screen write. Risk: wrong register setup
   shows garbage until the next write; the module stays reachable (the restore flow is proven).
3. **UART receive interrupt + ring buffer:** fixes byte loss during long draws; prerequisite for a fast live link.
4. **DMA for fills and whole frames:** frees the CPU during big draws.
5. **Optional:** the PC keeps the link at 921600 while the spectrum or album art runs.

Each step needs a screen write and a check on the module before the next one.

## Implementation (2026-12-15; run on the module the same day: picture normal, no DMA give-ups, no lost bytes, times in [screen-ram-clock.md](screen-ram-clock.md))

| Part | What | Where |
|---|---|---|
| Quad SPI pixels | `px_begin`, `px_put`, `px_end`: header `32 00 2C 00` single-lane, then 16-bit quad frames, transmit only, the 16-bit instruction phase in quad too (so every FIFO entry is a pixel), back to 8-bit single-lane after the stream. Every pixel stream uses it: fills, text, theme widgets, animations, stored pictures, album art. Commands stay single-lane. | `screen.c` |
| DMA fills | Solid fills of 64 pixels or more in quad mode: channel 0, request 1, fixed source word (colour twice), 32-bit reads, 16-bit writes, blocks of up to 4095 words. A block that does not finish in 100 ms switches DMA off until the next start and redraws the page. | `screen.c` `dma_fill` |
| Receive interrupt and ring | UART0 interrupt (number 9) at FIFO half full or timeout, into a 512-byte ring; frames are handled only outside pixel streams and never inside the handling of another frame. This also fixes a bug: a banner or album-art frame that arrived during a draw used to be drawn in the middle of the other picture. The 50 ms "half frame" rule now uses arrival times. Vector table in RAM at 0x11003000, all other interrupts left off. The line-speed change blocks the interrupt while the divider latch is open. | `rx_ring.h`, `screen.c` |
| Switches | Command `0x78`: `00 m` sets the mode for this start (1 quad, 2 DMA, 4 interrupt; default 7), `00 FF` answers mode, DMA give-ups << 8, bytes lost by the ring << 16; `00 FE` answers the last and slowest full page draw (0.1 ms units, low and high 16 bits). `python -m openzoom_app.oza --display-mode N` (-1 shows) and `--draw-times`. | `screen.c`, `oza.py` |
| Fast link for live data | `oza.FastLink`: switches to 921600 baud, then a harmless query (`0x63 00 00`) every 2 s keeps both ends there; no answer at the fast speed: leave it for 30 s (both ends are back at 115200 after 3 s). Used by the spectrum sender for every frame and by the live feed for bursts of 8 or more frames (album art). | `oza.py`, `spectrum.py`, `screenfeed.py` |

**Checks done (PC only):** both builds without warnings; the disassembly shows the flash routines, the receive
interrupt and everything they call in RAM; the ring logic passes its host test (`test/rx_ring_host.c`, run by the PC
tests); `FastLink` and the `0x78` helpers pass tests against fake links; RAM 8896 of 9216 bytes (320 free).

**Not checked, and what to look at on the module:**
- Quad: the picture must look the same as before. If it is noise or shifted, `--display-mode 6` (quad off) must bring
  it back; that tells quad apart from the rest.
- DMA: `--display-mode -1` shows "DMA gave up" > 0 if the request number or the clock write is wrong.
- The DMA request level (15, from the SDK's display example) assumes a transmit FIFO deeper than 19 entries; not known.
- Receive interrupt: if the screen stops reacting to the keyboard after start, the interrupt is the suspect (there is
  no way to switch it off then; a screen write back to `themes7` restores it).
- Fast link: whether 921600 holds while the screen draws heavily (the ring should cover it); `--display-mode -1`
  shows bytes lost.
- Speed: `--draw-times` with mode 7 and mode 0 gives the gain; `--stats` for the animation.

## Clock, start-up and page keys (2026-12-24; built and tested on the PC only, not yet run on the module)

**1. The clock lost milliseconds while drawing.** `tick_poll` asked SysTick "did a millisecond pass?" and counted one, however many had passed, and
a large moving picture was drawn without asking. By the count of pixels between two looks and 2.0 us a pixel (50.4 ms for a step of Cataclysm was
measured), Cataclysm lost about 38 ms of every 88 and moved 11 times a second in place of 20.
Now (`tick.h`) the CPU's cycle counter tells how many milliseconds passed and SysTick the exact place inside the one that runs, so nothing is lost
whatever the length of a draw, a flash erase or a wait. In sleep, where the cycle counter may stop, SysTick itself ends the sleep and is counted.
`th_rect_paint` looks after the keyboard and the radio about every 256 pixels (at most 735 without a look, was up to 11,379). A step still comes at most every 50 ms.

What relied on the slow clock:

| What | Result |
|---|---|
| Pause of 50 ms between received bytes (`rx_ring.h`) | the interrupt now asks for the time itself (`tick_now`); a long flash erase would otherwise have looked like a pause |
| Upload time-out (15 s), fast link back to 115200 (3 s) | start again after each upload command, so an erase does not count |
| Radio: one packet in flight for at most 1 s, connection steps, pairing windows, log-in time-outs | real time now, as they were meant; an erase would have to take over 1 s to matter |
| "PC gone" after 10 s, toasts, timer, notifications, clock, spectrum | real time; the PC sends every 1 to 5 s |
| Waits and fades (`delay_ms`) | exact, by the cycle counter; the counted loop took at least 6 cycles a pass where 4 were assumed, so they were at least 1.5 times too long (calculated) |
| Animation after sleep, after the start | goes on from the step that is shown |
| Animation files (OZA) | their own rule for slow frames is unchanged |

**2. Start-up.** The self-test (RAM, 96 MHz, fast flash) runs while the display's reset has to be waited for (3 x 120 ms, kept), so the first page is
drawn at 96 MHz with the fast flash. The widgets are drawn before the light comes up. The receive interrupt is on before the waits. Order: receive
interrupt, PSRAM, self-test, display, page, light, 48 MHz, key store, radio, and 100 ms later 96 MHz (was 1.5 s). The small build keeps its order,
except that the widgets come before the light.

**3. Page keys.** While a step of a moving theme is drawn, a complete page-key frame in the receive ring ends it (`rxq_page_key`, `TH_STOP`): at most
735 more pixels, about 1.5 ms (calculated), where up to a whole step (50 ms) was waited for. The new page is always drawn in full, so nothing half drawn stays.

**4. Outlined letters:** the search for ink around a pixel stops at the first full one.

**Checked on the PC:** pictures and pixels sent are the same as before for 26 designs and 3 imported themes, 20 s of movement each; the clock against
a made-up CPU, 2 million random looks, sleeps and clock changes; a page key at every place of a step. `firmware/screen/app/test/test_speed.py`.
