# OZA1: animations for the OpenZoom screen firmware

The OpenZoom screen firmware (`firmware/screen/app/`) plays animations in its own compressed format, OZA1.
The PC app converts any picture or GIF into it and uploads it over USB through the keyboard
(`pc-app/openzoom_app/oza.py`). The stock screen firmware stores raw frames (110,080 bytes each) and at most 9 of
them. OZA1 has no frame limit except the storage area of 2,818,040 bytes (since 2026-12-18, when themes got 2 MB; v5 had 4,653,048 before, v4 4,915,192). Typical clips get 5 to 60 times smaller
than raw frames.

Status: format, encoder, reference decoder and upload are tested on the PC (`pc-app/tests/test_oza.py`). The test
also builds the firmware's own decoder (`oza_decode.h`) for the PC and checks every screen it draws, and the
firmware's own upload commands (`oza_upload.h`) against a simulated flash with write protection (data arrives exactly,
a bad checksum leaves no animation, nothing outside the area changes). **Tested on the owner's screen module (2026-12-14):** a 90-frame test clip (147 KB) uploaded in 36 s and plays smoothly.

## When a clip does not fit

The PC app's default compression, "Auto (fit the screen)", tries lossless first. If the result is larger than the
area, it gives up detail step by step and stops at the first step that fits:

| Step | What is lost |
|---|---|
| 256 colours, tolerance 12 | a pixel keeps what the screen shows unless a colour channel changes by more than 12 of 255 |
| 128 colours, tolerance 24 | fewer colours, larger tolerance |
| 64 colours, tolerance 40 | |
| then every 2nd, 3rd, ... frame | the kept frames stay on longer, so the clip keeps its length and speed |

The tolerance compares against what the screen shows, not against the previous source frame, so the error never
grows above it. "Lossless only" (command line `--lossless`) refuses a clip that does not fit instead.

## Storage

| Item | Value | Note |
|---|---|---|
| Flash area | **0x400000 to 0x6B0000** (2.69 MB) [built 2026-12-24; an animation at the old place is still shown until a new one comes]. Until then 0xB40000 to 0xDF0000 (2.69 MB; before 2026-12-18: to 0xFB0000; v4: to 0xFF0000) | VERIFIED blank on the owner's module before use; it starts right after the largest animation the stock app writes (9 frames from 0xA4C000). 0xFB0000 to 0xFF0000 is kept for themes and fonts; the stock dial record at 0xFFA000 is never touched |
| Written by | the screen firmware itself, with the boot ROM's `flash_erase` (0x4881, 4 KB) and `flash_write` (0x4D1D); from v5 whole 64 KB blocks are erased with the ROM's own command routine (`qspi_stig_cmd` 0x1A279: write enable 0x06, address, block erase 0xD8 from the ROM command table, `flash_wait_wip_clear` 0x4CF9) | addresses from the FR800x SDK's ROM symbol list; the firmware refuses any address outside the area |
| Protection | lifted with the volatile status write (status 0x0200) for the upload, put back afterwards (0x027C) | volatile: a power loss restores it |

## Image layout

All numbers little endian. Offsets are from the start of the image.

| Offset | Size | Field |
|---|---|---|
| 0 | 4 | magic `OZA1` (written last by the screen, see upload) |
| 4 | 2 | header size, 64 |
| 6 | 2 | width, 320 |
| 8 | 2 | height, 172 |
| 10 | 2 | frame count n (1 to 65535) |
| 12 | 2 | palette entries (1 to 256) |
| 14 | 2 | reserved, 0 |
| 16 | 4 | total image size in bytes |
| 20 | 4 | CRC-32 (zlib) of bytes 64 to the end |
| 24 | 4 | palette offset: entries of RGB565 |
| 28 | 4 | frame table offset (8-aligned): n entries of 8 bytes, change-list offset (4), display time in ms (2, at least 10), reserved (2) |
| 32 | 4 | key frame offset: frame 0 complete, as a change list |
| 36 | 28 | reserved, 0 |

Playback: draw the key frame, wait its display time (entry 0), then apply table entry 1, 2, ... n-1, 0, 1, ...
Entry j turns frame j-1 into frame j. Entry 0 turns the last frame back into frame 0, so the loop needs no full
redraw. The display keeps the previous frame, so only changed pixels are sent.

## Change lists

A cursor walks the 55,040 pixels left to right, top to bottom, starting at the top left.

| Code | Meaning |
|---|---|
| 00 to 3F | skip 1 to 64 pixels (unchanged) |
| 40 to 7F, c | repeat colour index c 1 to 64 times |
| 80 to BF, c... | 1 to 64 colour indices follow |
| C0 lo hi | skip 1 to 65535 pixels |
| C1 lo hi, c | repeat c 1 to 65535 times |
| C2 lo hi, c... | 1 to 65535 colour indices follow |
| FF | end of frame; the rest is unchanged |

Any other code ends the frame. The firmware stops at the end of the screen and at the end of the image.
The encoder sends short unchanged stretches (under 8 pixels) again instead of skipping them, because every skip
costs a new display window (column and row address commands).

## Upload commands (OpenZoom screen firmware only)

Frames go from the PC to the keyboard as Raw HID 0x1C reports (protocol-specs.md B.6). The keyboard forwards them
to the screen and passes the screen's answers back for 1 s. First send the info query 0xFB (payload `00`). The stock
screen answers with its Bluetooth address. The OpenZoom screen answers `FE 07 'O' 'Z' 'S' 'C' 'R' 00 00 <version>`.
Send the commands below only after that answer. The stock screen ignores them (its frame handler has no case for
0x60 to 0x63), but there is no reason to send it unknown commands.

| Cmd | Payload | Action |
|---|---|---|
| 0x60 begin | `00` total(4) | lifts the protection, erases the header sector (an old animation stops being valid), shows the upload page |
| 0x61 write | `00` offset(4) data(1 to 448) | in order, offsets multiples of 8; erases each 4 KB sector before its first write, writes, reads back; the same chunk twice is answered OK without writing |
| 0x62 end | `00` total(4) crc32(4) | compares the CRC-32 of the received bytes 4 to the end, then writes the magic, puts the protection back and shows the animation |
| 0x63 control | `00` n | n = 0 query (value = area size), 1 cancel the upload, 2 delete the stored animation |
| 0x60 begin, v5 | `00` total(4) [target] | target 0 (or missing) animation, 1 theme ([screen-themes.md](screen-themes.md)) |
| 0x63 control, v5 | `00` n | n = 3 delete the theme, 4 theme area size, 5 playback timing (average ms*10 in the low 16 bits of the value, worst in the high 16), 6 frames drawn (low 16) and frames slower than their delay (high 16) |
| 0x64 link speed (v5) | `00` n `A5` | n = 0 115200, 1 460800, 2 921600 baud. The keyboard writes the A5 (an older keyboard does not, and the screen then refuses with status 1). The screen answers at the old speed, then switches; the keyboard switches when the answer has arrived and its queue is empty. Both go back to 115200 after 3 s without upload commands |

Every command is answered with `A5 cmd 00 06 FE status value(4)`:

| Status | Meaning |
|---|---|
| 0 | ok; value = next offset (begin, write), total (end), area size (query) |
| 1 | bad request (length, alignment or range) |
| 2 | wrong offset; value = the offset the screen expects |
| 3 | flash erase, write or read-back failed (the upload is cancelled; the PC app starts it over, up to 5 times) |
| 4 | checksum mismatch (the upload is cancelled) |
| 5 | no upload in progress |

**Writes that do not hold (measured 2026-12-18, owner's module, 2 MB theme area).** Sending a 2,011,636-byte theme ended with status 3 at
offsets 74816, 970816, 1231104, 340032 and 461440 and went through twice: about once in 1.5 MB, never at the same place. It is the write that
fails, not the read-back (see below); why is not known. Firmware built after that reads again and writes the same chunk again, up to 4 times, and counts both:
`0x63 00 07` answers chunks read again | chunks written again << 16 since the start. On the module (2026-12-18, one
2,049,072-byte theme): 2 chunks failed, both also when read again, both right after being written again; the upload finished in one pass.

The screen cancels an upload after 15 s without a command. The first 4 bytes are sent as FF and the magic is
written only after the checksum matched, so a broken or cancelled upload never plays.

## Time-aware fit (PC app)

`oza.build_fit(..., smooth=True)` does not only make the animation fit in the animation area (0x400000..0x6B0000, 0x2B0000 bytes): it also checks that the screen can *draw* it at its own frame rate. The screen draws about 540
pixels a millisecond (measured: 1.85 µs a pixel plus 14 µs a window), so a frame that changes more pixels than the
previous frame's delay allows would run late and the animation would stutter or slow down. `build(speed=...)` then
limits the pixels each frame may change to that share of the previous frame's delay (`speed` = 0.7, then 0.5); busy
frames lose detail first (colour tolerance, fewer colours), then whole frames are dropped (the remaining ones are
shown for as long as before). `play_cost()` / `plays_smoothly()` give the screen-side estimate; the result text says
what was given up. The drawing cost (1.85 µs a pixel, 14 µs a window) was measured on the screen; whether a fitted clip really plays
at its own speed on the owner's screen has not been checked yet, and the estimate is a model, not a guarantee.
