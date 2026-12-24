# Screen themes (OZT1)

Status: **built and tested on the PC** (the screen firmware's drawing code runs on the PC and is compared pixel for pixel
with the app's preview). **Not yet tested on the keyboard's screen** until the first theme upload there.

The keyboard screen's status page (connection, battery, clock, layer, Caps Lock, system) is drawn by the OpenZoom screen
firmware (v5 and later) from a *theme*. Without a stored theme the built-in one is used (the v4 look). A theme can change
colours, positions, sizes, which items appear, and the fonts. The PC app's **Theme** page makes themes from options and sends
them over the USB cable; the format below is for anyone who wants to write their own tools.

## Rule for new themes: any frame rate up to 60 [decided 2026-12-24, not built yet]
A theme adapts by itself to the speed of the screen, up to 60 pictures a second. It is never made again only because the screen became faster or slower.

1. **Movement is given in time**, not in steps: a loop lasts so many milliseconds, a path runs so many pixels a second.
2. **Rendered art holds 60 pictures a second** of its loop, and the file says how long the loop lasts.
3. **The screen picks the picture by its clock.** If it is slower (a heavy page, battery, another display), it leaves pictures out. The speed of the movement stays the same.
4. **Leaving out must be cheap.** Where only changes are stored, every second picture (30 a second) can be shown without reading the ones between; those are a separate layer.
5. **Render scripts take the rate as a parameter** and stay available.
6. **The PC app's preview** follows the same clock, and says so if a theme holds fewer than 60 pictures a second.

Today's format does not do this: steps of 50 ms, at most 64 pictures. Themes made so far keep working as they are; the ones with rendered art have to be made again once to profit. The work is step 4.6 of [screen-mcu-optimization-prompt.md](screen-mcu-optimization-prompt.md).

## Where it lives

| Item | Value |
|---|---|
| Flash area | `0x6B0000` to `0xFF0000` (9.25 MB, 8 bytes less usable) in the screen module's flash, right after the animation area [on the owner's screen since 2026-12-24; a theme over 2 MB not sent yet]. Firmware before that: `0xDF0000`, 2 MB; a theme stored there is still shown until a new one comes; the stock dial record at `0xFFA000` is never touched |
| Written by | the same upload commands as animations (`0x60`-`0x62`), with the target byte below; the magic word is written last, so a broken upload leaves no theme |
| Read by | the screen firmware at power-up and after an upload; it checks every offset and size (`th_valid`) and falls back to the built-in theme if anything is wrong |

Commands (see [screen-animation-format.md](screen-animation-format.md) for the common upload protocol):

| Command | Payload | Meaning |
|---|---|---|
| `0x60` begin | `00` total(4) `01` | start a **theme** upload (without the last byte, or `00`: an animation) |
| `0x63` control | `00` `04` | theme area size (answers status 1 on firmware before v5) |
| `0x63` control | `00` `03` | delete the stored theme |

Brightness (`0x77`, `00 level`, percent 5 to 100; `00 FF` asks, answer status 0 and the percent) is described in [screen-brightness.md](screen-brightness.md). Display speed switches (`0x78`: quad SPI, DMA fills, receive interrupt; also page-draw timings) are described in [screen-speed.md](screen-speed.md).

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

## Version 2: pages, live values, backgrounds, animations

Screen firmware v5 with the theme renderer of this repository reads both versions. Version 2 (header byte 8 = 2) has
**32-byte widgets**: the 24 bytes above, then `slot` (u8), `dec` (u8), `warn` (i16), `crit` (i16), `anim` (u8),
`aperiod` (u8). A version 1 image keeps working unchanged.

New widget types:

| Type | Widget | Notes |
|---|---|---|
| 12 | value | value `slot` as a number, `dec` decimals, text = unit; colour fg, then `alt` from `warn`, `alt2` from `crit` |
| 13 | bar | value `slot` 0-100 as a bar `w` x `h`, fill in fg/alt/alt2 (same thresholds), track in bg |
| 14 | string | string slot `slot` (0-3); longer than `dec` characters scrolls one character at a time |
| 15 | page | starts the next page (up to 8); fg = its background. Widgets before the first marker are page 0 |
| 16 | week | ISO week number, text = prefix |
| 17 | background | first one on a page: flags = kind, fg and bg = its two colours, `w` = pattern size |

A clock widget's `warn` is its time zone offset in minutes (a world clock is a second clock widget).

**Pages.** Fn+knob (or Fn+PgUp/PgDn) cycles status page, picture page, then the theme's extra pages.

**Live values.** The PC fills 32 value slots with frame `0x70` (`00 first count`, then `count` x i16 little endian,
`0x8000` = no value) and 4 string slots with `0x71` (`00 slot length text`). A value the PC does not send, or stops
sending for 10 seconds, shows `--`. The slot map is `screentheme.SLOTS`; `screenfeed.py` fills it.

**Backgrounds** (flags of a background widget): 0 plain, 1 gradient down, 2 gradient across, 3 scan lines, 4 checkerboard,
5 grid, 6 dots, 7 diagonal stripes. Widgets with flag `0x100` have no box: the background shows through the text and
is restored when the text changes. Flag `0x200`: the widget keeps its own box but leaves the background behind.

**Animations** (`anim`, with `aperiod` = cycle length in tenths of a second, 0 = 1 s), computed on the screen from its
own clock, in whole steps so only what changed is redrawn: 1 blink, 2 pulse towards `alt`, 3 rainbow, 4 typewriter
(text only). Rectangles take blink, pulse and rainbow too (the edge bars of the Neon and Arcade presets).

Verified: the PC preview and the screen's own drawing code (compiled for the PC) give the same pixels for every preset at
several moments of its animations, drawn fresh and drawn over another state. **Not yet verified on the screen itself**:
the new widget types, pages, backgrounds and animations (the screen firmware has not been written with this version).
Presets with their own fonts use fonts installed on the PC (none are shipped); without them they use the built-in font.

### Pictures and moving dots (later v5 builds)

- **Picture background**, kind 8 of widget 17: 256 RGB565 colours (512 bytes), then 320 x 172 bytes, one per pixel. The
  widget's fg and bg hold the offset of the picture in the theme instead of two colours. A picture used on several pages is stored once.
- **Moving dots**, widget 23: kind (fall, rise, twinkle, drift, rain), number (up to 32), size, speed, area and two colours.
  The positions follow from the time, so nothing is kept in RAM. Dots pass behind text. Only the dots are redrawn; a whole
  picture takes about 0.15 s, so full-screen video behind live text is not possible this way.
- **Moving pictures**, widget 25: small own pictures (up to 128 x 128 pixels, 254 colours with soft edges, up to 64 frames that play in
  turn) that travel inside a box: right or left (a light cycle, with a trail of light that fades behind it, up to 96 pixels),
  fall or rise (they sway as they go), a shooting star that crosses now and then, a bob in place, a bird drifting across, or turning at the box's corner without moving (path 10, since 2026-12-18).
  Up to 8 copies per widget. Fields: flags = path | 16 for a trail, fg and bg = the picture's width and height, alt + alt2 << 16 =
  the offset of its data in the theme: a 1024 byte palette (256 times colour as little endian RGB565, strength 0 see-through to
  16 solid, 0; entry 0 see-through, entry 255 the trail colour), then a byte a pixel, frames stacked. dec = copies, warn = frames | trail row << 8
  (without a trail: the frame to start with), crit = trail length, aperiod = speed, slot = steps of 50 ms a frame stays (0: 2). Flag 32 is
  always set: the 16 colour form used before 2026-12-18 had no such flag and is refused, by the screen and by the app. A page is drawn in layers: background, all dots, then the pictures; so on a page the dots come
  before the pictures (the screen refuses a theme that does otherwise). Moving things never cut holes in each other and pass
  behind live text. Positions follow from the time, so nothing is kept in RAM.
- **Spiral fall**, path 7 of a moving picture: the picture spirals in from the edge of its box to the centre, faster and faster, and is gone
  there (a ship falling into a black hole). Its frames are the picture at each stage of the fall (use shrinking and reddening copies on one
  canvas); the picture is centred on the path; aperiod sets how long a fall takes (about 2400 / aperiod steps of 50 ms).
- **Photo background**, background kind 9: x | y << 16 = offset of 320 x 172 RGB565 colours, high byte first. Every pixel has its own colour. The
  designs use it for all pictures that do not cycle colours; kind 8 (256 colours) remains for those that do, and for themes made before.
- **Colour cycling**, widget 26: a page with a picture background comes alive by rotating colours. Box x y w h = where it is redrawn each step,
  fg = the first palette index that cycles, bg = the length n of one ramp, alt = the number of ramps, aperiod = speed. Index first + g * n + p is
  shown as first + g * n + (p + shift) mod n, with shift = (step * aperiod >> 5) mod n. Every ramp must be periodic. This is how a picture
  rendered on the PC in any quality (ray traced, 3D) can swirl while the screen needs no maths and no extra RAM for it. (The theme code is linked
  into only 9 KB of the chip's 56 KB SRAM, a conservative window; more RAM is available but unused, see docs/screen-ram-clock.md. Real-time 3D on
  the screen is not done yet; pre-rendered 3D is.) At most one a page.
- **See-through text over moving things.** On a page with moving pictures or colour cycling the letters of see-through text (the clock and
  rows of the designs) are drawn over whatever moves behind them, so pictures pass behind the digits. Order of the layers: backdrop (with its
  colour cycling), all dots, all pictures, text. Dots come before pictures on a page. Text with a box of its own still hides what is behind it.
  At most 10 dots and 10 picture copies are considered for one repainted rectangle.
- **Battery symbol** with flag 1: 29 x 14 pixels, see-through, instead of 44 x 24.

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


## Built-in pages, banners and the timer (screen firmware v5, later build)

After a theme's own pages the firmware adds up to five built-in pages (their images are generated from
`screentheme._builtin_widgets` into `firmware/screen/app/sysimg.h`): 0 system monitor (only when the theme has no live
values on a page after its first; before `main1`: on any page), 1 weather, 2 notifications, 3 now playing, 4 timer. Command `0x74` (`00 pagemask toastflags`) picks
which exist (default all) and which banners show by themselves (bit 0 layer change, bit 1 low battery).

| Command | Payload | Meaning |
|---|---|---|
| `0x70` | `00 first count` + i16 values | 40 slots now; 24-31 weather/notification/player, 35 WPM, 36 feels-like |
| `0x71` | `00 slot len text` | strings: 0 now playing, 1 weather, 2 latest notification, 3 summary |
| `0x72` | `00 seconds text` | banner over the bottom of the page (not over a picture) |
| `0x73` | `00 op a b` | timer: 0 reset, 1 stopwatch, 2 pause/resume, 3 countdown (a:b seconds), 4 Pomodoro (a/b minutes) |
| `0x74` | `00 mask toastflags [c1 c2 c3 [high [look]]]` (high and look: [ux-screen-menus.md](ux-screen-menus.md)) | c1 to c3: spectrum page colours low, middle, top (RGB565, high byte first; all 0 = the page's own); a repeat without a change draws nothing; built-in pages and automatic banners (mask bit 5 = typing pet, bit 6 = the audio spectrum page, off by default) |
| `0x76` | `00 x(2) y(2) w h` + w*h RGB565 | album art: drawn straight to the display, only while the now-playing page shows (only for screen firmware before `cover1`: 64 x 64 at x 248, y 40, resent every 6 s) |
| `0x79` | `00 first(2) words...` | album cover into the screen's RAM (0x11005D50, after the self-test found it good): 256 RGB565 colours, then 154 x 154 bytes (156 x 156 before `main1`), two a word; high byte first |
| `0x78` | `00 F9 sum(4)` / `00 F8` / `00 FA` | cover: accept if the sum is right (status 4 if not) and show it at x 160, y 9 (158, 8 before `main1`) / remove / which one is in place (0 = none). Status 1: this screen cannot keep one |
| `0x7A` | `00 image` / `00` | the now-playing page as a one-page OZT1 image of at most 448 bytes (416 before `main1`), checked like a theme, in place of the built-in one / which one is in place. Answer: its sum (0 = built-in); status 1 cannot keep one, 4 not valid. Dropped with the cover when the PC is silent for 10 s |
| `0x7B` | `00 image` / `00` | the same for the notifications page (from `main1`) |
| `0x75` | `00 n b0 .. b(n-1)` | audio spectrum levels, n = 1 to 24 bytes of 0-255; no answer. [screen-spectrum.md](screen-spectrum.md) |

Quick settings menu: removed from the screen firmware (the PC app sets all of it); Fn+Enter (nav 3) only opens notifications.

Strings 4 and 5 are the artist and the title on their own, slot 31 the time left (negative seconds).
Slots 0-23 and 31-34 show `--` ten seconds after the PC stops sending; the rest stay. Keyboard status frame `0x35`:
byte 19 = WPM, byte 20 bit 0 = Windows key locked (OpenZoom keyboard firmware only).
New widgets: `T_TIMER` (18, flags 2 = mode name), `T_LOCK` (19, `dec` 0 Num / 1 Caps / 2 Scroll / 3 Win), `T_PET` (20, a 16 x 14 unit cat, WPM in `slot`; the page mask gained bit 5 "typing pet"), `T_LAYER` flag 1
(names list `BASE|GAME|FN`), `T_VALUE` flag 1 (seconds as m:ss), `T_SPECTRUM` (21, `dec` bars in a w x h box, `scale` = gap, colours by height; see [screen-spectrum.md](screen-spectrum.md)),
`T_ICON` (22, weather icon 96 x 96; the value in `slot` is its number from 1 in `screentheme.WX_ICONS`). The built-in weather
page uses slot 29 (`wx_code`) for it, set by the PC from the weather code and day or night; string 1 is the city only.

## RAM

The module has 9216 bytes of RAM for the firmware (code that runs from RAM plus variables), below a 2 KB stack.
Code that must never read flash, the upload and flash routines in `oza_upload.h` and everything they call, runs from
RAM, and so does the hot drawing path (display transfer, keyboard receive, animation decoder). Theme code, the
start-up (clock, pins, display set-up and its command table), the 5 x 7 font, the upload progress page and the picture
page's checks run from flash through the cache (`TH_CODE` / `TH_DATA`, `noinline` so the compiler cannot pull them back
into RAM code). The flash routines are `noinline` too, so they stay separate RAM functions.

| Build | `.ram` | `.bss` | Used of 9216 | Free |
|---|---|---|---|---|
| Before (spectrum merge) | 6772 | 2432 | 9204 | 12 |
| Cold code moved to flash (2026-12-15) | 5252 | 2432 | 7684 | 1532 |
| Quad SPI, DMA fills, receive interrupt and ring (2026-12-15) | 5808 (+ 128 vectors) | 2960 | 8896 | 320 |

Checked on the disassembly: every function that holds a flash or cache ROM address, and everything it calls, is in
RAM and calls no flash code. Not yet run on the module: start-up, uploads and the picture page need checking there.


## System letters, the Screen font and rows of text (design3 firmware and later) [built; not yet on the screen]
Text in **font 0** (the old "built-in 5 x 7 font" of widgets) is now drawn with a *system set* of smooth bitmap letters, chosen by the widget's
scale (1 to 8): scales 2, 3 and 4 have every letter and figure of ASCII, 6 and 8 only what clocks and values need (figures, ":", ".", "-",
"%", the degree sign, C, F, A, M, P); 5 and 7 borrow the next smaller set. A text that lacks a letter of its size is drawn at twice a smaller
size, or with the old pixel letters if there is none. **Font number 5** is the *body text* (20 pixels high, every letter): the built-in
pages, the menu, banners and the pages the PC makes use it.
- The set: 9 offsets (u32, from the start of the set; scale 1 to 8, then the body text; 0 = none) and fonts as in a theme, glyph offsets
  counted from the start of the set. The firmware has its own (`sysfont.h`, "Ubuntu derivative OpenZoom").
- A theme can bring a set of its own: u32 at header offset 36 = offset of the set; 1 = the old 5 x 7 pixel letters; 0 = the firmware's.
  An invalid set makes the whole theme invalid (the firmware then shows its built-in look). App option `screen_font`: "" Ubuntu, "own" each
  look keeps its own fonts, "pixel", or the path of a TrueType / OpenType file (made into a set by `sysfont.from_file`).
- New widget type **TW_PARA (24)**: rows of text split by newlines in the text (255 characters in all, 47 a row), `h` = pixels from row to row, left
  aligned. Drawn once with the page. Used by the notifications pages.
- Font number 5 and font 0 are allowed in widgets of any theme; fonts 1 to 4 are the theme's own as before. TH_FONT_MAX is 96 pixels.

## Sharing themes

On the page Screen theme (Theme file), **Export...** writes the theme as shown to one `.ozt` file: the built theme, with its pictures, letters and animation. **Import...** checks a file and copies it to the folder `OpenZoom themes` in your home folder, and it appears under Preset as `My: <name>`. A theme file is data only; the app never runs anything from it, and the screen firmware checks it again before storing it. Its settings cannot be edited after import. "Save theme to file" is different: it keeps your settings (`.json`), not the finished theme.

A theme carries the pictures inside it. Share only artwork you are allowed to share.

## Show-items switches

A "Show items" switch the user has set holds for every preset (option `x_items`), and an imported `My:` theme stays selected after a restart (`x_theme`). On an imported theme a switch can hide an item or show one the file holds; it cannot add one the file was built without.

Clock ticks: the screen sends only the clock characters that changed (theme.h, `th_clock`). Reported flash of the whole clock over moving layers (Frost Knight; Classic was smooth): with this change the owner sees no flash (hardware, 2026-12-18).
