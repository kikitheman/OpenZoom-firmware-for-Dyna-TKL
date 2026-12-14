# Screen themes (OZT1)

Status: **built and tested on the PC** (the screen firmware's drawing code runs on the PC and is compared pixel for pixel
with the app's preview). **Not yet tested on the keyboard's screen** until the first theme upload there.

The keyboard screen's status page (connection, battery, clock, layer, Caps Lock, system) is drawn by the OpenZoom screen
firmware (v5 and later) from a *theme*. Without a stored theme the built-in one is used (the v4 look). A theme can change
colours, positions, sizes, which items appear, and the fonts. The PC app's **Theme** page makes themes from options and sends
them over the USB cable; the format below is for anyone who wants to write their own tools.

## Where it lives

| Item | Value |
|---|---|
| Flash area | `0xFB0000` to `0xFF0000` (256 KB, 255.99 KB usable) in the screen module's flash; the animation area ends at `0xFB0000`; the stock dial record at `0xFFA000` is never touched |
| Written by | the same upload commands as animations (`0x60`-`0x62`), with the target byte below; the magic word is written last, so a broken upload leaves no theme |
| Read by | the screen firmware at power-up and after an upload; it checks every offset and size (`th_valid`) and falls back to the built-in theme if anything is wrong |

Commands (see [screen-animation-format.md](screen-animation-format.md) for the common upload protocol):

| Command | Payload | Meaning |
|---|---|---|
| `0x60` begin | `00` total(4) `01` | start a **theme** upload (without the last byte, or `00`: an animation) |
| `0x63` control | `00` `04` | theme area size (answers status 1 on firmware before v5) |
| `0x63` control | `00` `03` | delete the stored theme |

## Image layout (little endian)

Header, 64 bytes:

| Offset | Size | Field |
|---|---|---|
| 0 | 4 | magic `OZT1` (written last) |
| 4 | 4 | total size of the image |
| 8 | 1 | format version, 1 |
| 9 | 1 | widget count, 0 to 24 |
| 10 | 1 | page after power-up: 0 status, 1 picture |
| 12 | 2 | background colour (RGB565) |
| 16 | 4 | offset of the widget list |
| 20, 24, 28, 32 | 4 each | offsets of fonts 1 to 4 (0 = none) |

Widget, 24 bytes: `type, font, scale, align` (1 byte each), `x, y, w, h` (2 each), `fg, bg, alt, alt2` colours (2 each),
`flags` (2), `text` (2: offset of a zero-terminated string in the image, 0 = none, at most 31 characters).

| Type | Shows | Notes |
|---|---|---|
| 1 text | the string | |
| 2 connection | `USB`, `2.4G`, `BT1`-`BT3`, `--` | string = prefix |
| 3 battery | `87%` or `--` | colour `alt` while charging, `alt2` at 15 % and below |
| 4 battery icon | 44 x 24 icon times `scale` | `fg` outline and level, `bg` inside, `alt` / `alt2` as above |
| 5 clock | `13:07:09` | flags: 1 seconds, 2 12-hour, 4 AM/PM (with 2) |
| 6 date | | flags 0-3: `2026-12-14`, `14.12.2026`, `12/14/2026`, `14 DEC` |
| 7 weekday | `MON` | |
| 8 layer | prefix + layer number | |
| 9 system | `WIN` / `MAC` | |
| 10 caps | the string (default `CAPS`) in `fg` on `alt`, only while Caps Lock is on | |
| 11 rectangle | filled `w` x `h` in `fg` | |

`font` 0 is the built-in 5 x 7 pixel font, drawn at `scale` 1 to 8 (a character cell is 6 x 8 pixels times the scale);
1 to 4 select the theme's fonts (scale multiplies them). `align`: 0 `x` is the left edge, 1 centre, 2 right edge.
Nothing is ever drawn outside the screen (320 x 172): a character that would not fit is left out.

Font block: `height, bits per pixel (1, 2 or 4), first character, count, spacing` (1 byte each) and 3 reserved bytes,
then `count` entries of `width` (1 byte), 3 reserved bytes and the bitmap offset (4 bytes, absolute in the image). A
bitmap is `height` rows of `ceil(width * bpp / 8)` bytes, most significant bits first, levels from 0 (background) to
`2^bpp - 1` (foreground); the firmware blends between the two colours. Height is 4 to 64, width up to 64.

## The PC app

The **Theme** page offers presets (Classic, Minimal, Big clock, Day planner, Night, Ocean, Terminal), eight colours,
12/24-hour clock, seconds and AM/PM, which items to show, the date format, an own text in place of the layer, the page after
power-up, and fonts: any installed TrueType/OpenType font (or a font file you pick) for the clock and for the other text,
with a line height of 8 to 64 pixels and 1, 2 or 4 bits per pixel. The preview is drawn by `openzoom_app/screentheme.py`,
which mirrors `firmware/screen/app/theme.h`; `tests/test_screentheme.py` compares both pixel for pixel. Settings can be
saved to and loaded from a file. No fonts are bundled: the fonts on your own PC are converted on your PC, and the result is
only sent to your own screen.

Sizes: the built-in font themes are a few hundred bytes. A 56-pixel anti-aliased font with 95 glyphs is about 70 KB at
4 bits per pixel, about 35 KB at 2 bits, about 18 KB at 1 bit.

## Limits and what is unverified

- Not yet run on the real screen. The firmware's drawing code is the same file the PC test compiles; what the screen adds
  is the display driver (already used by v4) and the flash write path (already used by animations).
- Changing only what changed: the screen redraws a widget only when its text or colours changed. The PC test checks that
  this gives the same picture as drawing everything.
- A font file's licence is the user's business; this project ships no fonts.
