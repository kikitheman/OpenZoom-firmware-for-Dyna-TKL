# Screen speed: faster link and DMA (investigation, 2026-12-15)

Two ideas were checked: running the keyboard-to-screen link at 921600 baud for live data, and DMA for the display.
Nothing here is implemented or measured on the module yet. Tags: **V** verified (code, earlier hardware result),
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
