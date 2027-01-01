// SPDX-License-Identifier: GPL-3.0-or-later
// Status-page themes (format OZT1, docs/screen-themes.md), shared by the screen firmware and the PC test
// (test/theme_host.c, which checks the pixels against the PC app's preview). A theme is a list of widgets (text,
// connection, battery, clock, date, layer, Caps Lock, rectangles), each with its own place, colours, alignment and
// font; fonts are bitmaps with 1, 2 or 4 bits a pixel (the PC app draws them from any font installed on the PC).
// Without a theme in flash the built-in default below is used.
//
// Before including, define:
//   TH_FILL(x, y, w, h, colour)   fill a rectangle
//   TH_WINDOW(x, y, w, h)         start sending pixels for a rectangle, row by row
//   TH_PUT(colour)                one pixel;  TH_END() after the last one
//   TH_POLL()                     called between characters (the firmware reads the keyboard's bytes here)
//   TH_W, TH_H                    screen size
// and include font5x7.h (the built-in font). The caller provides the state (struct th_state).
// Optionally TH_CODE / TH_DATA: where the functions and tables go (the firmware: flash, read through the cache).
#include <stdint.h>

#ifndef TH_CODE
#define TH_CODE
#endif
#ifndef TH_DATA
#define TH_DATA
#endif
// What a step of a moving page runs through. The measuring build keeps it in one piece, in the flash and in the RAM, and can run either (perf.h);
// TH_VIA(f) is f in the copy in use, for the few places that enter it during a step. Everywhere else both are nothing of their own.
#ifndef TH_PATH
#define TH_PATH TH_CODE
#define TH_VIA(f) f
#define TH_OUT
#endif
#ifndef TH_HOLD // around what runs through the path (low_ram.h)
#define TH_HOLD() 0
#define TH_FREE(held) ((void)(held))
#endif
#ifndef TH_ROWS // memory for what th_rows_make keeps, TH_ROWS_SIZE bytes, or 0: none
#define TH_ROWS() ((volatile uint32_t *)0)
#endif
#define TH_ROWS_SIZE 0x80000u
#ifndef TH_OPT // the measuring build switches these off and on (perf.h)
#define TH_OPT(bit) 1
#define TH_WINDOW_COST 32 // pixels (estimate: the two ranges and the header, sent on one line, take about as long as 30 pixels on four)
#endif
enum { TO_CHANGED = 1, TO_SOLID = 2 };
static uint8_t th_rows_page; // the page TH_ROWS is for + 1; 0: nothing in it
#ifndef PERF_T0 // where the time goes (perf.h): empty in the PC tests
#define PERF_T0()
#define PERF_PART(part)
#define PERF_TEXT0()
#define PERF_TEXT()
#endif
// Tiny field readers: always inlined (as calls they cost more than they do, millions of times a second on moving themes).
#ifndef TH_INLINE
#define TH_INLINE static inline __attribute__((always_inline))
#endif
#ifndef TH_FAR // large tables that are read seldom
#define TH_FAR TH_DATA
#endif
#ifndef TH_BSS // where the spectrum's state goes (the firmware puts it last in the RAM, so it does not move the other variables)
#define TH_BSS
#endif

#define THEME_MAGIC 0x31545A4FUL // "OZT1"
#define THEME_HEADER 64u
#define TH_FONT_MAX 96u // letters: pixels high and wide at most
#define THEME_WIDGETS_MAX 48u
#define THEME_PAGES_MAX 8u
#define TH_VALUES 40u  // value slots (command 0x70 from the PC; some are set by the screen itself)
#define TH_STRINGS 6u  // string slots fed by the PC (command 0x71)
#define TH_BANDS_MAX 24u // spectrum bands (command 0x75)
#define THEME_FONTS 4u
#define TH_SYS_BODY 5u // font number of the body text of the system letters (sysfont.h)
#define TH_TEXT_MAX 31u
#define TF_TRANS 0x100u     // widget flag: the text has no background box, the page's backdrop shows through
#define TF_BACKERASE 0x200u // widget flag: the widget keeps its box, but what it leaves behind is the backdrop
#define TF_OUTLINE 0x400u   // widget flag: a dark edge round the letters of a theme font (the font leaves 2 px free round each)
#define TH_EDGE_COLOUR 0x0042u
// how th_face_for wants it: bit 0 see-through, bit 1 dark edge
#define TH_TEXT_HOW(flags) ((((flags) & TF_TRANS) ? 1u : 0u) | (((flags) & TF_OUTLINE) ? 2u : 0u))

#define TH_PICTURE (512u + TH_W * TH_H)
#define TH_PHOTO (2u * TH_W * TH_H)
enum { TB_SOLID, TB_VGRADIENT, TB_HGRADIENT, TB_SCANLINES, TB_CHECKER, TB_GRID, TB_DOTS, TB_DIAGONAL, TB_PICTURE, TB_PHOTO, TB_KINDS };
// Animations (widget byte 30; byte 31 = period in tenths of a second, 0 = 1 s):
enum { TA_NONE, TA_BLINK, TA_PULSE, TA_RAINBOW, TA_TYPE, TA_KINDS };

enum {
    TW_TEXT = 1,     // the text
    TW_CONN,         // USB, 2.4G, BT1-BT3, --   (text: optional prefix); dec 1 to 5: an indicator of that link (1-3 BT1-3, 4 2.4G, 5 USB): box alt while active, text alt2 while not
    TW_BATTERY,      // 87% or --; alt = colour while charging, alt2 = colour at 15 % and below
    TW_BATTERY_ICON, // 44 x 24 pixels times scale; fg outline, alt charging, alt2 low, bg inside; flag 1: a slim one, 29 x 14, see-through
    TW_TIME,         // flags: 1 seconds, 2 12-hour clock, 4 AM/PM after the time
    TW_DATE,         // flags & 3: 0 2026-12-14, 1 14.12.2026, 2 12/14/2026, 3 14 DEC; flags 4 only the day, 8 only the month (DEC), 16 only the year
    TW_WEEKDAY,      // MON ... SUN
    TW_LAYER,        // the active layer number (text: optional prefix, e.g. "LAYER ")
    TW_OS,           // WIN or MAC
    TW_CAPS,         // the text (default CAPS) in fg on alt while Caps Lock is on; nothing while it is off
    TW_RECT,         // a filled rectangle w x h in fg
    // version 2 widgets (32-byte widgets: slot, dec, warn, crit follow the 24 common bytes)
    TW_VALUE,        // value slot as a number (dec decimals) + text as unit; fg, alt from warn, alt2 from crit
    TW_BAR,          // value slot 0-100 as a bar w x h: fill in fg/alt/alt2 (thresholds), track in bg
    TW_STRING,       // string slot; longer than dec characters (0 = all) scrolls one character at a time
    TW_PAGE,         // starts the next page; fg = its background colour (widgets before the first one are page 0)
    TW_WEEK,         // ISO week number (text: prefix, e.g. "W")
    TW_BACKDROP,     // the page's background (first one on a page): flags = kind (TB_*), fg and bg = its two colours, w = period; TB_PICTURE: x, y = offset (low, high half) of 256 RGB565 colours, high byte first, and 320 x 172 bytes;
                     // TB_PHOTO: x, y = offset of 320 x 172 RGB565 colours, high byte first (no colour cycling)
    TW_TIMER,        // the screen's own timer: mm:ss (h:mm:ss from an hour); flags & 2: the mode's name instead
    TW_LOCK,         // dec: 0 NUM, 1 CAPS, 2 SCROLL, 3 WIN lock; shown while on, in a box of colour alt (text: label)
    TW_PET,          // a cat, 16 x 14 units of `scale` pixels: fg body, bg eyes, alt nose and paws; types with the WPM in `slot`
    TW_SPECTRUM,     // audio spectrum bars (command 0x75): `dec` bars in a w x h box, `scale` = gap, fg/alt/alt2 by height (warn, crit in %), bg behind
    TW_ICON,         // weather icon, 96 x 96: the value in `slot` is its number in wxicons.h from 1 (else only bg)
    TW_MOTION,       // moving dots over the background of a theme page: flags = kind (TM_*), box x y w h, `dec` dots of `scale` pixels,
                     // colour fg (every fourth alt, if not 0), aperiod = speed. They pass behind everything else on the page
    TW_PARA,         // rows of text, split by newlines (255 characters at most), each h pixels below the one before; left aligned
    TW_SPRITE,       // moving pictures (up to 8 copies) in a box x y w h: flags = path (TS_*) | TS_TRAIL, fg/bg = the picture's width/height, alt + alt2 << 16 =
                     // offset of its data (TS_FINE), `dec` copies, byte 26 = frames, byte 27 = trail row, crit = trail
                     // length, aperiod = speed, slot = steps a frame stays (0: 2); without a trail byte 27 = the frame to start with. Like TW_MOTION they pass behind everything else on the page
    TW_CYCLE,        // colour cycling of a page's picture background (a swirling accretion disk): box x y w h is where it is redrawn each step, fg = the first
                     // palette index of the cycling colours, bg = the length n of one ramp, alt = the number of ramps; index first + g * n + p is shown as
                     // first + g * n + (p + shift) mod n, shift = (step * aperiod / 32) mod n. At most one a page; every ramp must be periodic
    TW_TYPES
};
#define TW_SCENE 31u    // live 3D objects over the page's film (scene.h, docs/screen-scenes.md); x, y as TW_PARTS. Only with TH_SCENE
#define TW_PARTS 30u    // live parts over the page's film (parts.h, docs/screen-parts.md); x, y = offset (low, high half) of them. Only with TH_FILM
#ifdef TH_LOOKS // the looks of the built-in pages: looks.h
#define TB_MADE 10u     // backdrop: the screen makes it itself, with the page's panels on it; w = the look, 1 glass, 2 calm. In a theme it is a plain colour
#define TW_PANEL 27u    // a panel of such a backdrop, x y w h, flags & 255 = radius; lit while slot 1: the layer, 2: the link is `dec`
#define TW_RING 28u     // the timer's ring: x y = its middle, w = radius, h = how thick; fg the time left, bg the rest
#define TW_MILL 29u     // the whole page is Milled, the built-in clock (mill.h); never in a theme
#define TB_FILM 11u     // backdrop: a film (film.h, docs/screen-films.md); x, y = offset (low, high half) of it. Only with TH_FILM
#define TF_SOFT 0x800u  // widget flag: bars with round ends over the backdrop; names as words ("Focus", "December")
#define TH_SIGNS 6u     // font number of the big pictures (weather, cat)
#endif
enum { TM_FALL, TM_RISE, TM_TWINKLE, TM_DRIFT, TM_RAIN, TM_KINDS };
enum { TS_RIGHT, TS_LEFT, TS_FALL, TS_RISE, TS_STREAK, TS_BOB, TS_FLOAT, TS_INFALL, TS_BLINK, TS_PATROL, TS_SPIN, TS_KINDS };
#define TS_TRAIL 16u
#define TS_FINE 32u // always set: the form of the picture's data. 256 times colour (RGB565, little endian), strength (0 see-through to 16 solid), 0; then a
                    // byte a pixel, frames stacked. Entry 0 is see-through, entry 255 the trail's colour. (Themes made before had 16 colours and no such flag.)
#define TH_FINE_PAL 1024u
#define TH_SPRITES_MAX 8u
#define TH_SPRITE_SIZE 128u
#define TH_SPRITE_FRAMES 64u
#define TH_TRAIL_MAX 96u
#define TH_DOTS_MAX 32u
#define TH_MOTION_MS 50u // a step

typedef struct {
    uint8_t  type, font, scale, align; // font 0 = built-in 5 x 7, 1-4 = the theme's fonts; align 0 left, 1 centre, 2 right of x
    uint16_t x, y, w, h;
    uint16_t fg, bg, alt, alt2; // RGB565
    uint16_t flags, text;       // text: offset of a zero-terminated string in the theme image, 0 = none
} th_widget;                    // 24 bytes

typedef struct {
    uint8_t height, bpp, first, count, spacing, reserved[3];
} th_font_header; // followed by count entries: u8 width, 3 bytes 0, u32 bitmap offset in the theme image

// What the widgets show; filled in by the caller.
struct th_state {
    uint8_t  charge, battery, os, conn, layer, leds; // the keyboard's status frame
    int32_t  sod;                                    // seconds of the day, -1 = unknown
    uint16_t year;                                   // 0 = date unknown
    uint8_t  month, day, weekday;                    // weekday 0 = Sunday
    int16_t  val[TH_VALUES];                         // values from the PC; bit n of valid says slot n holds one
    uint64_t valid;
    char     str[TH_STRINGS][TH_TEXT_MAX + 1];       // strings from the PC
    uint32_t ms;                                     // milliseconds since start (the marquee)
    uint32_t tsecs;                                  // the timer: seconds to show
    uint8_t  tmode;                                  // 0 ready, 1 stopwatch, 2 countdown, 3 focus, 4 break
    uint8_t  flags;                                  // from the keyboard: bit 0 = Win lock on
#ifdef TH_LOOKS
    uint32_t ttotal;                                 // the timer: what a countdown, focus or break began with, in seconds
#endif
};

// Sets the status fields and clears the values and strings.
TH_CODE __attribute__((unused)) static void th_state_basic(struct th_state *s, uint8_t charge, uint8_t battery, uint8_t os, uint8_t conn,
                                   uint8_t layer, uint8_t leds, int32_t sod, uint16_t year, uint8_t month,
                                   uint8_t day, uint8_t weekday) {
    uint8_t *b = (uint8_t *)s;
    for (uint32_t i = 0; i < sizeof *s; i++) {
        b[i] = 0;
    }
    s->charge  = charge;
    s->battery = battery;
    s->os      = os;
    s->conn    = conn;
    s->layer   = layer;
    s->leds    = leds;
    s->sod     = sod;
    s->year    = year;
    s->month   = month;
    s->day     = day;
    s->weekday = weekday;
}

static const uint8_t *th_img;   // the theme in use
static uint32_t       th_size;  // its length
static uint8_t        th_count; // widgets (page markers included)
static uint8_t        th_wsize = 24; // bytes a widget takes: 24 (version 1) or 32 (version 2)
static uint8_t        th_pages = 1;
static uint8_t        th_page_at[THEME_PAGES_MAX + 1]; // index of each page's first widget; the last entry = th_count
static uint16_t       th_bg;
static struct {
    uint32_t hash; // of what was drawn last (0 = nothing)
    uint32_t x : 9, w : 9, h : 8; // the box it covered: x <= 319, w <= 320, h <= 172 (8 bytes a widget instead of 12)
} th_drawn[THEME_WIDGETS_MAX];

TH_INLINE uint16_t th_u16(const uint8_t *p) {
    return (uint16_t)(p[0] | p[1] << 8);
}
TH_INLINE uint32_t th_u32(const uint8_t *p) {
    return p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

// ---------------------------------------------------------------- the built-in theme (the v4 layout)

#define TH_RGB(r, g, b) (uint16_t)(((r) >> 3) << 11 | ((g) >> 2) << 5 | (b) >> 3)
#define TH_U16(v) (uint8_t)((v)&0xFF), (uint8_t)((v) >> 8)
#define TH_U32(v) TH_U16((v)&0xFFFF), TH_U16((uint32_t)(v) >> 16)
#define TH_WIDGET(type, font, scale, align, x, y, w, h, fg, bg, alt, alt2, flags, text) \
    type, font, scale, align, TH_U16(x), TH_U16(y), TH_U16(w), TH_U16(h), TH_U16(fg), TH_U16(bg), TH_U16(alt), \
        TH_U16(alt2), TH_U16(flags), TH_U16(text)
#define TH_DEFAULT_WIDGETS 7u
#define TH_DEFAULT_TEXT (THEME_HEADER + 24u * TH_DEFAULT_WIDGETS)
#define TH_DEFAULT_SIZE (TH_DEFAULT_TEXT + 12u)

static const uint8_t th_default[TH_DEFAULT_SIZE] TH_DATA = {
    TH_U32(THEME_MAGIC), TH_U32(TH_DEFAULT_SIZE), 1, TH_DEFAULT_WIDGETS, 0, 0, TH_U16(0x0000), TH_U16(0),
    TH_U32(THEME_HEADER), TH_U32(0), TH_U32(0), TH_U32(0), TH_U32(0), // widgets, fonts
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    TH_WIDGET(TW_CONN, 0, 4, 0, 8, 8, 0, 0, 0x07FF, 0x0000, 0, 0, 0, 0),
    TH_WIDGET(TW_BATTERY, 0, 3, 2, 260, 12, 0, 0, 0xFFFF, 0x0000, 0x07E0, 0xF800, 0, 0),
    TH_WIDGET(TW_BATTERY_ICON, 0, 1, 0, 268, 12, 0, 0, 0xFFFF, 0x0000, 0x07E0, 0xF800, 0, 0),
    TH_WIDGET(TW_TIME, 0, 6, 1, 160, 64, 0, 0, 0xFFE0, 0x0000, 0, 0, 1, 0),
    TH_WIDGET(TW_LAYER, 0, 3, 0, 8, 140, 0, 0, 0x8410, 0x0000, 0, 0, 0, TH_DEFAULT_TEXT),
    TH_WIDGET(TW_CAPS, 0, 3, 0, 136, 140, 0, 0, 0x0000, 0x0000, 0xFFE0, 0, 0, 0),
    TH_WIDGET(TW_OS, 0, 3, 2, 312, 140, 0, 0, 0x8410, 0x0000, 0, 0, 0, 0),
    'L', 'A', 'Y', 'E', 'R', ' ', 0, 0, 0, 0, 0, 0,
};

// ---------------------------------------------------------------- checking a theme

TH_INLINE const uint8_t *th_widget_at(uint8_t i) {
    return th_img + th_u32(th_img + 16) + (uint32_t)th_wsize * i;
}

TH_INLINE int32_t th_i16(const uint8_t *p) {
    return (int16_t)(p[0] | p[1] << 8);
}

// Version 2 fields of a widget; a version 1 theme has none (0).
TH_CODE static uint8_t th_slot(const uint8_t *w) {
    return th_wsize >= 32 ? w[24] : 0;
}
TH_CODE static uint8_t th_dec(const uint8_t *w) {
    return th_wsize >= 32 ? w[25] : 0;
}
TH_CODE static int32_t th_warn(const uint8_t *w) {
    return th_wsize >= 32 ? th_i16(w + 26) : 0;
}
TH_CODE static int32_t th_crit(const uint8_t *w) {
    return th_wsize >= 32 ? th_i16(w + 28) : 0;
}

TH_CODE static int th_font_ok(const uint8_t *img, uint32_t size, uint32_t off) {
    if (off == 0) {
        return 1;
    }
    if (off > size || size - off < 8u) {
        return 0;
    }
    const uint8_t *f = img + off;
    uint8_t height = f[0], bpp = f[1], count = f[3];
    if (height == 0 || height > TH_FONT_MAX || (bpp != 1 && bpp != 2 && bpp != 4) || count == 0 ||
        (uint32_t)f[2] + count > 256u || f[4] > 16 || size - off - 8u < 8u * count) {
        return 0;
    }
    for (uint32_t i = 0; i < count; i++) {
        const uint8_t *e    = f + 8 + 8 * i;
        uint32_t       row  = ((uint32_t)e[0] * bpp + 7u) / 8u;
        uint32_t       goff = th_u32(e + 4);
        if (e[0] > TH_FONT_MAX || goff > size || size - goff < row * height) {
            return 0;
        }
    }
    return 1;
}

// The system letters: all text in font 0 (by scale) and TH_SYS_BODY. A set is 9 offsets from its start (scale 1 to 8, body text;
// 0 = none) and fonts as in a theme, glyph offsets from the start of the set. The firmware's own is made from the Ubuntu font
// (sysfont.h, under the Ubuntu Font Licence); a theme may bring another one: offset at 36, 1 = the 5 x 7 pixel letters.
#include "sysfont.h"
#define TH_SYS_AT 36u
#define TH_SYS_K 9u
static const uint8_t *th_sys = th_sysfont; // 0 = pixel letters

TH_CODE static int th_sys_ok(const uint8_t *img, uint32_t size, uint32_t off) {
    if (off < 2u) {
        return 1;
    }
    if (off < THEME_HEADER || off > size || size - off < 4u * TH_SYS_K) {
        return 0;
    }
    for (uint32_t i = 0; i < TH_SYS_K; i++) {
        uint32_t f = th_u32(img + off + 4u * i);
        if (!th_font_ok(img + off, size - off, f) || (f && (img[off + f + 2u] > 32u || img[off + f + 2u] + img[off + f + 3u] < 33u))) {
            return 0; // every font has a space, the stand-in for what it lacks
        }
    }
    return 1;
}

// Checks every offset and size a theme uses, so drawing never reads outside it. The upload already checked
// the CRC; the magic word is written last.
// The fields of a colour cycling (TW_CYCLE); Python: screentheme._cycle_ok.
static int th_cycle_ok(const uint8_t *w) {
    uint32_t first = th_u16(w + 12), n = th_u16(w + 14), g = th_u16(w + 16);
    return n >= 1 && n <= 255 && g >= 1 && first + n * g <= 256u && th_u16(w + 8) && th_u16(w + 10) && (uint32_t)th_u16(w + 4) + th_u16(w + 8) <= TH_W &&
           (uint32_t)th_u16(w + 6) + th_u16(w + 10) <= TH_H;
}

// The fields of a moving picture (TW_SPRITE); Python: screentheme._sprite_ok.
static int th_sprite_ok(const uint8_t *w, uint32_t size) {
    uint32_t flags = th_u16(w + 20), kind = flags & 15u, sw = th_u16(w + 12), sh = th_u16(w + 14), frames = w[26], tl = th_u16(w + 28);
    uint32_t at = th_u16(w + 16) | (uint32_t)th_u16(w + 18) << 16;
    return w[25] >= 1 && w[25] <= TH_SPRITES_MAX && kind < TS_KINDS && (flags & ~(15u | TS_TRAIL)) == TS_FINE && sw >= 1 && sw <= TH_SPRITE_SIZE && sh >= 1 &&
           sh <= TH_SPRITE_SIZE && frames >= 1 && frames <= TH_SPRITE_FRAMES && (!tl || w[27] + 2u <= sh) && tl <= TH_TRAIL_MAX && (!tl || kind <= TS_LEFT) &&
           th_u16(w + 8) && th_u16(w + 10) && (uint32_t)th_u16(w + 4) + th_u16(w + 8) <= TH_W && (uint32_t)th_u16(w + 6) + th_u16(w + 10) <= TH_H &&
           at >= THEME_HEADER && at <= size && size - at >= TH_FINE_PAL + frames * sh * sw;
}

#ifdef TH_LOOKS
#ifdef TH_FILM
#define TH_KINDS_ALL (TB_FILM + 1u)
#else
#define TH_KINDS_ALL (TB_MADE + 1u)
#endif
#define TH_TYPES_ALL (TW_RING + 1u)
#define TH_OWN_FONT(w) ((w)[1] < TH_SYS_BODY)
#define TH_HAS_SIGNS(w) ((w)[0] == TW_ICON || (w)[0] == TW_PET)
TH_CODE static int lk_widget_ok(const uint8_t *p) { // Python: screentheme.parse
    uint32_t x = th_u16(p + 4), y = th_u16(p + 6), w = th_u16(p + 8), h = th_u16(p + 10), r = th_u16(p + 20) & 255u, out = w + h / 2u + 2u;
    if (p[0] == TW_BACKDROP) {
        return th_u16(p + 20) != TB_MADE || w == 1u || w == 2u;
    }
    if (p[0] == TW_PANEL) {
        return w >= 16u && h >= 16u && x + w <= TH_W && y + h <= TH_H && 2u * r <= w && 2u * r <= h;
    }
    return p[0] != TW_RING || (w >= 8u && w <= 80u && h >= 1u && h <= 16u && x >= out && x + out < TH_W && y >= out && y + out < TH_H);
}
#else
#define TH_KINDS_ALL TB_KINDS
#define TH_TYPES_ALL TW_TYPES
#define TH_HAS_SIGNS(w) 0
#define TH_OWN_FONT(w) ((w)[1] != TH_SYS_BODY)
#define lk_widget_ok(w) 1
#endif

#ifdef TH_FILM
#ifndef PA_CODE
#define PA_CODE TH_CODE
#endif
TH_CODE static int fm_ok(const uint8_t *f, uint32_t size);
TH_CODE static const uint8_t *fm_of(uint8_t page);
TH_CODE static void fm_open(const uint8_t *film);
PA_CODE static int pa_ok(const uint8_t *b, uint32_t size);
#define TH_IS_PARTS(w) ((w)[0] == TW_PARTS && wsize == 32u)
#else
#define TH_IS_PARTS(w) 0
#endif
#ifdef TH_SCENE
static int sc_ok(const uint8_t *b, uint32_t size);
#define TH_IS_SCENE(w) ((w)[0] == TW_SCENE && wsize == 32u)
#else
#define TH_IS_SCENE(w) 0
#endif
TH_CODE static int th_valid(const uint8_t *img, uint32_t area) {
    if (th_u32(img) != THEME_MAGIC) {
        return 0;
    }
    uint32_t size = th_u32(img + 4), woff = th_u32(img + 16);
    uint8_t  count = img[9];
    uint32_t wsize = img[8] == 1 ? 24u : img[8] == 2 ? 32u : 0u;
    if (size < THEME_HEADER || size > area || !wsize || count > THEME_WIDGETS_MAX || woff < THEME_HEADER ||
        woff > size || (size - woff) / wsize < count) {
        return 0;
    }
    uint32_t markers = 0, late = 0; // late: a page already has moving pictures, which must come after its dots
    if (!th_sys_ok(img, size, th_u32(img + TH_SYS_AT))) {
        return 0;
    }
    for (uint32_t i = 0; i < THEME_FONTS; i++) {
        if (!th_font_ok(img, size, th_u32(img + 20 + 4 * i))) {
            return 0;
        }
    }
    for (uint32_t i = 0; i < count; i++) {
        const uint8_t *w = img + woff + wsize * i;
        markers += w[0] == TW_PAGE;
        late = w[0] == TW_PAGE ? 0u : late | (w[0] == TW_SPRITE);
        if (markers >= THEME_PAGES_MAX || (w[0] >= TW_VALUE && wsize < 32u) ||
            ((w[0] == TW_VALUE || w[0] == TW_BAR || w[0] == TW_STRING || w[0] == TW_PET || w[0] == TW_ICON) && w[24] >= TH_VALUES) ||
            (w[0] == TW_MOTION && (w[25] == 0 || w[25] > TH_DOTS_MAX || th_u16(w + 20) >= TM_KINDS || !th_u16(w + 8) || !th_u16(w + 10) ||
                                   (uint32_t)th_u16(w + 4) + th_u16(w + 8) > TH_W || (uint32_t)th_u16(w + 6) + th_u16(w + 10) > TH_H)) ||
            (w[0] == TW_SPECTRUM && (w[25] == 0 || w[25] > TH_BANDS_MAX)) || (w[0] == TW_CYCLE && !th_cycle_ok(w)) || (w[0] == TW_SPRITE && !th_sprite_ok(w, size)) || (w[0] == TW_MOTION && late) ||
            w[0] == 0 || (w[0] >= TH_TYPES_ALL && !TH_IS_PARTS(w) && !TH_IS_SCENE(w)) || !lk_widget_ok(w) || w[1] > TH_SYS_BODY + TH_HAS_SIGNS(w) || (w[1] && TH_OWN_FONT(w) && th_u32(img + 16 + 4 * w[1]) == 0) ||
            (w[0] == TW_BACKDROP && th_u16(w + 20) >= TH_KINDS_ALL) ||
            (w[0] == TW_BACKDROP && th_u16(w + 20) == TB_PHOTO &&
             (size < THEME_HEADER + TH_PHOTO || th_u32(w + 4) < THEME_HEADER || th_u32(w + 4) > size - TH_PHOTO)) ||
            (w[0] == TW_BACKDROP && th_u16(w + 20) == TB_PICTURE &&
             (size < THEME_HEADER + TH_PICTURE || th_u32(w + 4) < THEME_HEADER || th_u32(w + 4) > size - TH_PICTURE)) || (wsize == 32u && w[30] >= TA_KINDS) ||
            w[2] == 0 || w[2] > 8 || w[3] > 2 || th_u16(w + 22) >= size) {
            return 0;
        }
#ifdef TH_FILM
        if (TH_IS_PARTS(w) && (th_u32(w + 4) < THEME_HEADER || th_u32(w + 4) > size || (th_u32(w + 4) & 3u) || !pa_ok(img + th_u32(w + 4), size - th_u32(w + 4)))) {
            return 0;
        }
#ifdef TH_SCENE
        if (TH_IS_SCENE(w) && (th_u32(w + 4) < THEME_HEADER || th_u32(w + 4) > size || (th_u32(w + 4) & 3u) || !sc_ok(img + th_u32(w + 4), size - th_u32(w + 4)))) {
            return 0;
        }
#endif
        if (w[0] == TW_BACKDROP && th_u16(w + 20) == TB_FILM) {
            uint32_t at = th_u32(w + 4);
            if (at < THEME_HEADER || at > size || (at & 3u) || !fm_ok(img + at, size - at)) {
                return 0;
            }
        }
#endif
    }
    return 1;
}

// The built-in system monitor page (an image of its own, generated from the PC app's layout). It is appended after the
// pages of any theme that shows no live values itself, so every theme gets it.
#include "wxicons.h"
#include "sysimg.h" // th_bimg[TH_BUILTIN_COUNT]: system, weather, notifications, media, timer
static uint16_t th_bmask = 0x3Fu; // which built-in pages are enabled (command 0x74); bit 6, the spectrum, is off until the PC asks
static uint8_t th_own_values;    // a page after the first shows live values: the theme brings its own system page
static const uint8_t *th_pc_img[2] TH_BSS; // pages from the PC, 0 = the built-in one: notifications (command 0x7B), now playing (0x7A)
static uint8_t th_nb;            // enabled built-in pages, which come after the theme's own
static uint8_t th_bk[TH_BUILTIN_COUNT];

#ifdef TH_LOOKS
#ifndef LK_BSS // where the looks' few variables go
#define LK_BSS TH_BSS
#endif
#include "lookimg.h"
static uint8_t th_look LK_BSS; // of the built-in pages: 0 classic, 1 glass, 2 calm (command 0x74)
#endif
TH_CODE static const uint8_t *th_builtin_img(uint8_t k) {
#ifdef TH_LOOKS
    if (th_look && LK_OK() && !((k == 2u || k == 3u) && th_pc_img[k - 2u])) {
        return th_limg[th_look - 1u][k];
    }
#endif
    return (k == 2u || k == 3u) && th_pc_img[k - 2u] ? th_pc_img[k - 2u] : th_bimg[k];
}

TH_CODE static void th_builtin_rebuild(void) {
    th_nb = 0;
    for (uint8_t k = 0; k < TH_BUILTIN_COUNT; k++) {
        if (((th_bmask >> k) & 1u) && !(k == 0 && th_own_values)) {
            th_bk[th_nb++] = k;
        }
    }
}

// The moving dots of one page at one step, as th_dot_at gives them (th_layer_gather): every repaint of a step needs all of them, and
// a step repaints each moving dot twice. Emptied whenever the theme in use changes.
#ifndef TH_DOTC // (a test may make it smaller, to run the fallback)
#define TH_DOTC 64u
#endif
static struct {
    const uint8_t *img;
    uint32_t       t;
    uint8_t        page, ok; // ok: 0 empty, 1 filled, 2 the page has more dots than it holds
    struct {
        int16_t  x, y;
        uint16_t h;
        uint8_t  w, lvl;
    } d[TH_DOTC];
} th_dotc;

// Makes img the theme whose widgets are drawn (it must be valid). Does not touch what th_draw remembers.
TH_CODE static void th_ctx_load(const uint8_t *img) {
    th_dotc.ok = 0;
    th_img   = img;
    th_size  = th_u32(img + 4);
    th_count = img[9];
    th_bg    = th_u16(img + 12);
    th_wsize = img[8] == 2 ? 32 : 24;
    th_pages = 1;
    th_page_at[0] = 0;
    for (uint8_t i = 0; i < th_count; i++) {
        if (th_widget_at(i)[0] == TW_PAGE && th_pages < THEME_PAGES_MAX) {
            th_page_at[th_pages++] = (uint8_t)(i + 1u); // a page's widgets follow its marker
        }
    }
    th_page_at[th_pages] = (uint8_t)(th_count + 1u);
}

struct th_ctx {
    const uint8_t *img;
    uint32_t       size;
    uint16_t       bg;
    uint8_t        count, wsize, pages, page_at[THEME_PAGES_MAX + 1u];
};
TH_CODE static void th_ctx_save(struct th_ctx *c) {
    c->img = th_img;
    c->size = th_size;
    c->bg = th_bg;
    c->count = th_count;
    c->wsize = th_wsize;
    c->pages = th_pages;
    for (uint32_t i = 0; i <= THEME_PAGES_MAX; i++) {
        c->page_at[i] = th_page_at[i];
    }
}
TH_CODE static void th_ctx_restore(const struct th_ctx *c) {
    th_dotc.ok = 0;
    th_img = c->img;
    th_size = c->size;
    th_bg = c->bg;
    th_count = c->count;
    th_wsize = c->wsize;
    th_pages = c->pages;
    for (uint32_t i = 0; i <= THEME_PAGES_MAX; i++) {
        th_page_at[i] = c->page_at[i];
    }
}

#ifdef TH_LOOKS
static uint8_t lk_grid_ok LK_BSS; // the status page out of focus is there
#ifdef ML_BASE
static uint8_t ml_apart LK_BSS; // the status page is drawn for something else (lk_grid)
static uint8_t ml_on LK_BSS;    // whose picture is in ML_BASE: metal + 1, 0 = none (any other page may use that memory)
static const uint8_t ml_img[2][THEME_HEADER + 24u] TH_FAR = { // to the rest of the firmware it is a theme with one widget
#define ML_IMG(bg) \
    {TH_U32(THEME_MAGIC), TH_U32(THEME_HEADER + 24u), 1, 1, 0, 0, TH_U16(bg), TH_U16(0), TH_U32(THEME_HEADER), 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, \
     0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, TW_MILL}
    ML_IMG(0x9CF4), ML_IMG(0x2146)};

TH_CODE static int ml_is(uint32_t page) { // the page is this clock
    return !page && (th_img == ml_img[0] || th_img == ml_img[1]);
}
#endif
#endif
#ifdef TH_FILM
static void fm_forget(void);
#endif
// Uses img if it is a valid theme, else the built-in one. Everything is drawn again at the next th_draw.
TH_CODE static void th_use(const uint8_t *img, uint32_t area) {
    if (!img || !th_valid(img, area)) {
        img = th_default;
#ifdef ML_BASE
        img = th_look && LK_OK() ? ml_img[th_look - 1u] : img;
#endif
    }
    th_ctx_load(img);
    th_rows_page  = 0;
    uint32_t sys  = th_u32(img + TH_SYS_AT);
    th_sys        = sys > 1u ? img + sys : sys ? 0 : th_sysfont;
    th_own_values = 0;
    for (uint8_t i = th_pages > 1u ? th_page_at[1] : th_count; i < th_count; i++) { // not the first page: that is the status page
        uint8_t t = th_widget_at(i)[0];
        if (t == TW_VALUE || t == TW_BAR) {
            th_own_values = 1; // the theme has its own live page
        }
    }
    th_builtin_rebuild();
#ifdef TH_LOOKS
    for (uint8_t k = th_pages; k-- > 1u;) {
        for (uint8_t i = th_page_at[k]; i < th_page_at[k + 1u] - 1u; i++) {
            uint8_t t = th_widget_at(i)[0];
            th_own_values = t == TW_VALUE || t == TW_BAR ? k : th_own_values; // which page it is, for the menu's names: the first one
        }
    }
    lk_grid_ok = 0; // another status page behind the glass
#endif
    for (uint32_t i = 0; i < THEME_WIDGETS_MAX; i++) {
        th_drawn[i].hash = 0;
        th_drawn[i].w    = 0;
    }
#ifdef TH_FILM
    fm_forget();
#endif
}

// Pages of the theme in use, the built-in system page included.
TH_CODE __attribute__((unused)) static uint8_t th_page_total(void) {
    return (uint8_t)(th_pages + th_nb);
}

TH_CODE static uint8_t th_start_page(void) {
    return th_img[10] == 1 ? 1 : 0;
}

// ---------------------------------------------------------------- text

TH_PATH static uint16_t th_blend(uint16_t bg, uint16_t fg, uint32_t level, uint32_t top) { // level 0..top
    uint32_t r = ((bg >> 11) * (top - level) + (fg >> 11) * level + top / 2) / top;
    uint32_t g = (((bg >> 5) & 63u) * (top - level) + ((fg >> 5) & 63u) * level + top / 2) / top;
    uint32_t b = ((bg & 31u) * (top - level) + (fg & 31u) * level + top / 2) / top;
    return (uint16_t)(r << 11 | g << 5 | b);
}

// The backdrop of the page being drawn (set by th_set_page).
static struct {
    uint8_t  kind;
    uint16_t p;
    union {
        struct {
            uint16_t c1, c2;
        };
        const uint8_t *pic; // TB_PICTURE: 256 colours, then a byte a pixel; TB_PHOTO: two bytes a pixel
    };
} th_back;
static uint8_t th_cyc_first, th_cyc_n, th_cyc_g, th_cyc_shift; // the page's colour cycling (TW_CYCLE); th_cyc_n = 0: none
static uint8_t th_cyc_shown; // the shift that is on the screen

// A gradient colour at position pos of 0..max, dithered with a 4 x 4 ordered pattern: the screen has 32 red and blue
// and 64 green levels, so without it a long gradient shows bands.
TH_CODE TH_OUT static uint16_t th_grad(uint16_t c1, uint16_t c2, uint32_t pos, uint32_t max, uint32_t x, uint32_t y) {
    static const uint8_t bayer[16] TH_DATA = {0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5};
    uint32_t             d = bayer[(y & 3u) * 4u + (x & 3u)] * max;
    uint32_t r = ((c1 >> 11) * (max - pos) + (c2 >> 11) * pos) * 16u + d;
    uint32_t g = (((c1 >> 5) & 63u) * (max - pos) + ((c2 >> 5) & 63u) * pos) * 16u + d;
    uint32_t b = ((c1 & 31u) * (max - pos) + (c2 & 31u) * pos) * 16u + d;
    return (uint16_t)((r / (16u * max)) << 11 | (g / (16u * max)) << 5 | b / (16u * max));
}

#ifdef TH_LOOKS
#define LK_AT(x, y) ((const volatile uint16_t *)LK_BASE + (uint32_t)(y) * TH_W + (uint32_t)(x))
#endif
// The backdrop's colour at a pixel.
TH_PATH static uint16_t th_back_at(uint32_t x, uint32_t y) {
    uint32_t p = th_back.p;
    switch (th_back.kind) {
#ifdef TH_LOOKS
        case TB_MADE:
            return *LK_AT(x, y);
#endif
        case TB_VGRADIENT:
            return th_grad(th_back.c1, th_back.c2, y, TH_H - 1u, x, y);
        case TB_HGRADIENT:
            return th_grad(th_back.c1, th_back.c2, x, TH_W - 1u, x, y);
        case TB_SCANLINES:
            return (y / p) & 1u ? th_back.c2 : th_back.c1;
        case TB_CHECKER:
            return (x / p + y / p) & 1u ? th_back.c2 : th_back.c1;
        case TB_GRID:
            return (x % p == 0 || y % p == 0) ? th_back.c2 : th_back.c1;
        case TB_DOTS:
            return (x % p < 2u && y % p < 2u) ? th_back.c2 : th_back.c1;
        case TB_DIAGONAL:
            return ((x + y) / p) & 1u ? th_back.c2 : th_back.c1;
        case TB_PICTURE: {
            uint32_t       i = th_back.pic[512u + y * TH_W + x];
            if (th_cyc_n && i >= th_cyc_first && i < (uint32_t)th_cyc_first + (uint32_t)th_cyc_n * th_cyc_g) {
                uint32_t p = (i - th_cyc_first) % th_cyc_n, q = p + th_cyc_shift;
                q          = q < th_cyc_n ? q : q - th_cyc_n < th_cyc_n ? q - th_cyc_n : q % th_cyc_n; // (p + shift) mod n, mostly without a division
                i          = i - p + q; // the colours go round
            }
            const uint8_t *c = th_back.pic + 2u * i;
            return (uint16_t)(c[0] << 8 | c[1]);
        }
#ifdef TH_FILM
        case TB_FILM:
            return FM_PIC(0)[(TH_W - 1u - x) * TH_H + y];
#endif
        case TB_PHOTO: {
            const uint8_t *c = th_back.pic + 2u * (y * TH_W + x);
            return (uint16_t)(c[0] << 8 | c[1]);
        }
        default:
            return th_back.c1;
    }
}

// Rows are mixed in pieces of TH_SPAN pixels, layer over layer, and then sent: what is the same for a whole piece (the kind of backdrop,
// which pictures reach it, their rows) is worked out once and not for every pixel. The colours of the backdrop are those of th_back_at.
#define TH_SPAN 64u
// While a step of what moves is drawn: TH_STOP() != 0 ends it early (the caller then draws the whole page), and TH_POLL is called about every
// TH_POLL_PIXELS pixels.
#ifndef TH_STOP
#define TH_STOP() 0
#endif
#define TH_POLL_PIXELS 256u
#ifndef TH_ROW_POLL // after each row of a letter with a dark edge (they take long)
#define TH_ROW_POLL() ((void)0)
#endif
#ifndef TH_HOT // the loops that run once per pixel: worth the space
#define TH_HOT TH_CODE __attribute__((optimize("O2")))
#endif
#ifndef TH_PATH_HOT
#define TH_PATH_HOT TH_HOT
#endif
#ifndef TH_PIX // the two that mix every pixel: in RAM where there is room, so the pictures read from flash cannot push them out of the cache
#define TH_PIX TH_HOT
#define TH_PIX2 TH_HOT
#define TH_PIX_MORE TH_HOT
#endif
#ifndef TH_PUTS
#define TH_PUTS(p, n)                                                                                                                                \
    for (uint32_t th_k = 0; th_k < (n); th_k++) {                                                                                                    \
        TH_PUT((p)[th_k]);                                                                                                                           \
    }
#endif

#ifdef TH_LOOKS
#ifndef LK_NEED // before that code is called: it is there
#define LK_NEED()
#endif
#ifndef LK_FAST // code that works on every pixel (the firmware: RAM)
#define LK_FAST TH_HOT
#endif
LK_FAST static void lk_row(uint32_t x, uint32_t y, uint32_t n, uint16_t *out) { // two pixels at a time: a read of the PSRAM takes as long for one
    const volatile uint16_t *p = LK_AT(x, y);
    uint32_t                 k = 0;
    if (x & 1u && n) {
        out[k++] = *p;
    }
#ifdef __arm__
    if (!((uintptr_t)(out + k) & 3u)) { // 16 at a time where it can be
        uint32_t        m = (n - k) >> 4;
        const uint16_t *f = (const uint16_t *)(p + k);
        uint16_t       *t = out + k;
        k += m << 4;
        for (; m; m--) {
            __asm__ volatile("ldmia %[f]!, {r3-r6, r8-r10, r12}\n stmia %[t]!, {r3-r6, r8-r10, r12}\n"
                             : [t] "+l"(t), [f] "+l"(f)::"r3", "r4", "r5", "r6", "r8", "r9", "r10", "r12", "memory");
        }
    }
#endif
    for (; k + 2u <= n; k += 2) {
        uint32_t two = *(const volatile uint32_t *)(p + k);
        out[k]       = (uint16_t)two;
        out[k + 1u]  = (uint16_t)(two >> 16);
    }
    if (k < n) {
        out[k] = p[k];
    }
}
#endif

TH_PIX2 TH_OUT static void th_back_row(uint32_t x, uint32_t y, uint32_t n, uint16_t *out) { // n pixels of the backdrop, inside the screen
#ifdef TH_LOOKS
    if (th_back.kind == TB_MADE) {
        LK_NEED();
        lk_row(x, y, n, out);
        return;
    }
#endif
#ifdef TH_FILM
    if (th_back.kind == TB_FILM) {
        const volatile uint16_t *f = FM_PIC(0) + (TH_W - 1u - x) * TH_H + y;
        for (; n; n--, f -= TH_H) {
            *out++ = *f;
        }
        return;
    }
#endif
    if (th_back.kind == TB_PHOTO) {
        const uint8_t *c = th_back.pic + 2u * (y * TH_W + x);
        for (uint32_t k = 0; k < n; k++, c += 2) {
            out[k] = (uint16_t)(c[0] << 8 | c[1]);
        }
        return;
    }
    if (th_back.kind == TB_PICTURE) {
        const uint8_t *pal = th_back.pic, *px = pal + 512u + y * TH_W + x;
        uint32_t       first = th_cyc_first, ramp = th_cyc_n, all = ramp * th_cyc_g, shift = th_cyc_shift;
        for (uint32_t k = 0; k < n; k++) {
            uint32_t i = px[k], r = i - first;
            if (r < all) { // the colours go round (all = 0: none)
                uint32_t p = r % ramp, q = p + shift;
                q          = q < ramp ? q : q - ramp < ramp ? q - ramp : q % ramp;
                i          = i - p + q;
            }
            const uint8_t *c = pal + 2u * i;
            out[k]           = (uint16_t)(c[0] << 8 | c[1]);
        }
        return;
    }
    uint32_t k = 0, every = th_back.kind == TB_SOLID || th_back.kind == TB_SCANLINES ? 1u : th_back.kind == TB_VGRADIENT ? 4u : n; // the row repeats
    for (; k < every && k < n; k++) {
        out[k] = TH_VIA(th_back_at)(x + k, y);
    }
    for (; k < n; k++) {
        out[k] = out[k - every];
    }
}

// Paints the backdrop in a rectangle (clipped to the screen).
TH_CODE static void th_back_rect(uint32_t x, uint32_t y, uint32_t w, uint32_t h) {
    if (x >= TH_W || y >= TH_H || !w || !h) {
        return;
    }
    w = x + w > TH_W ? TH_W - x : w;
    h = y + h > TH_H ? TH_H - y : h;
    if (th_back.kind == TB_SOLID) {
        TH_FILL(x, y, w, h, th_back.c1);
        return;
    }
    if (th_back.kind == TB_SCANLINES) { // one colour a row
        for (uint32_t r = 0; r < h; r++) {
            TH_FILL(x, y + r, w, 1, th_back_at(x, y + r));
        }
        return;
    }
    TH_WINDOW(x, y, w, h);
    for (uint32_t r = 0; r < h; r++) {
        uint16_t row[TH_SPAN];
        for (uint32_t c = 0, n; c < w; c += n) {
            n = w - c < TH_SPAN ? w - c : TH_SPAN;
            th_back_row(x + c, y + r, n, row);
            TH_PUTS(row, n);
        }
        TH_POLL();
    }
    TH_END();
}

// The page's own background colour (no backdrop widget on it).
TH_CODE static uint16_t th_page_bg(uint8_t page);

#ifdef TH_LOOKS
static uint8_t lk_page LK_BSS; // a page in a look is being drawn: the only place where TB_MADE counts
static uint8_t lk_on LK_BSS;   // the look of the page painted last, 0 = none
TH_CODE static uint32_t lk_of(const uint8_t *img);
TH_CODE static void lk_grid(void);
TH_CODE static void lk_ready(uint8_t page);
TH_CODE static void lk_relight(uint8_t page);
#include "lookfont.h"
#endif

#ifdef TH_FILM
#define FM_BITS 10u // bytes that say which strips a picture changes
#ifndef FM_BSS
#define FM_BSS
#endif
static struct {
    const uint8_t *film;     // whose picture is in FM_FILM, 0: none
    uint16_t       frame;    // which one
    uint8_t        face;     // the widgets are being drawn on black (1) or white (2)
    uint8_t        stale;    // they have to be drawn there again
    uint8_t        need[FM_BITS]; // strips the display does not show as they are
    uint8_t        sky;      // the weather's number: which of the page's films
    uint32_t       t, acc;   // steps of what moves; time towards the film's next picture, in us times its rate
    uint32_t       tacc;     // time what moves has not gone on by, in us
    uint16_t       work, dots;  // the last step with a new picture and the last without, in 0.01 ms, without waiting for the refresh
    uint16_t       worst;       // the longest one
    uint8_t        was_new;     // the last step had a new picture
    uint8_t        between;  // page + 1 while changed widgets are being drawn there: the film goes on meanwhile (FM_BETWEEN)
    uint8_t        inside;   // such a step runs
    uint16_t       one;      // how long a step with one new picture takes, as work; 0: not known yet
    uint8_t        news;     // new pictures in the last step
} fm FM_BSS;
#endif

// Chooses the page whose backdrop th_back_at/th_back_rect paint.
TH_CODE static void th_set_page(uint8_t page) {
    th_back.kind = TB_SOLID;
    th_back.c1   = th_page_bg(page);
    th_back.p    = 2;
    th_cyc_n     = 0;
    for (uint8_t i = th_page_at[page]; i < th_page_at[page + 1u] - 1u; i++) {
        const uint8_t *w = th_widget_at(i);
        if (w[0] == TW_CYCLE) {
            th_cyc_first = (uint8_t)th_u16(w + 12);
            th_cyc_n     = (uint8_t)th_u16(w + 14);
            th_cyc_g     = (uint8_t)th_u16(w + 16);
            th_cyc_shift = 0;
        }
    }
    for (uint8_t i = th_page_at[page]; i < th_page_at[page + 1u] - 1u; i++) {
        const uint8_t *w = th_widget_at(i);
        if (w[0] == TW_BACKDROP) {
            th_back.kind = (uint8_t)th_u16(w + 20);
            th_back.c1   = th_u16(w + 12);
            th_back.c2   = th_u16(w + 14);
            th_back.p    = th_u16(w + 8) < 2u ? 2u : th_u16(w + 8);
#ifdef TH_LOOKS
            if (th_back.kind == TB_MADE) {
                th_back.kind = lk_page && LK_OK() ? TB_MADE : TB_SOLID;
                th_back.p    = th_u16(w + 8);
                return;
            }
#endif
#ifdef TH_FILM
            if (th_back.kind == TB_FILM) {
                if (fm.face) { // the widgets alone, on black or white
                    th_back.kind = TB_SOLID;
                    th_back.c1   = fm.face == 1u ? 0x0000u : 0xFFFFu;
                } else if (FM_OK()) {
                    fm_open(fm_of(page));
                } else {
                    th_back.kind = TB_SOLID;
                }
                return;
            }
#endif
            if (th_back.kind >= TB_PICTURE) {
                th_back.pic = th_img + th_u32(w + 4); // in range: th_valid
            }
            return;
        }
    }
}

// Paints the whole page background (backdrop included).
TH_CODE static void th_page_paint(uint8_t page) {
    if (page >= th_pages && page - th_pages < th_nb) { // a built-in page: its own image
        struct th_ctx c;
        uint8_t       nb = th_nb;
#ifdef TH_LOOKS
        const uint8_t *sys  = th_sys, *own = th_builtin_img(th_bk[page - th_pages]);
        uint32_t       look = lk_of(own);
        if (look == 1u && LK_OK()) {
            lk_grid();
        }
        if (look) {
            th_sys  = th_lookfont;
            lk_page = 1;
        }
#endif
        th_ctx_save(&c);
        th_ctx_load(th_builtin_img(th_bk[page - th_pages]));
        th_nb = 0;
        th_page_paint(0);
        th_nb = nb;
        th_ctx_restore(&c);
#ifdef TH_LOOKS
        th_sys  = sys;
        lk_page = 0;
        lk_on   = (uint8_t)(LK_OK() ? look : 0u);
#endif
        return;
    }
    if (page >= th_pages) {
        page = 0;
    }
    th_set_page(page);
#ifdef ML_BASE
    if (ml_is(page)) {
        lk_on = 0;
        return; // th_draw does it all
    }
    ml_on = 0;
#endif
#ifdef TH_LOOKS
    lk_on = 0;
    if (th_back.kind == TB_MADE) {
        lk_ready(page);
    }
#endif
    th_back_rect(0, 0, TH_W, TH_H);
}

typedef struct {
    const uint8_t *font; // NULL = pixel letters
    const uint8_t *base; // what the glyph offsets count from
    uint8_t        scale;
    uint8_t        trans; // 1: pixels without ink show the backdrop instead of the widget's background
    uint8_t        edge;  // 1: a dark edge round the letters
} th_face;

TH_CODE TH_OUT static const uint8_t *th_builtin_glyph(char c) {
    if (c >= 'a' && c <= 'z') {
        c = (char)(c - 'a' + 'A');
    }
    for (unsigned i = 0; i < sizeof(font_chars) - 1; i++) {
        if (font_chars[i] == c) {
            return font_rows[i];
        }
    }
    return font_rows[0];
}

TH_PATH static const uint8_t *th_entry(const uint8_t *f, char c) { // NULL if the font has neither c nor a space
    uint8_t u = (uint8_t)c;
    if (u >= f[2] && u - f[2] < f[3]) {
        return f + 8 + 8u * (u - f[2]);
    }
    if (' ' >= f[2] && ' ' - f[2] < f[3]) {
        return f + 8 + 8u * (' ' - f[2]);
    }
    return 0;
}

TH_PATH static uint32_t th_char_width(th_face *face, char c) {
    if (!face->font) {
        return 6u * face->scale;
    }
    const uint8_t *e = th_entry(face->font, c);
    return e && e[0] ? (uint32_t)(e[0] + face->font[4]) * face->scale : 0u;
}

// The face for a text: a font of the theme, or system letters, enlarged if the size asked for lacks one of them.
TH_CODE TH_OUT static void th_face_for(th_face *face, uint32_t font, uint32_t scale, uint32_t trans, const char *s) {
    static const uint8_t place[4] TH_DATA = {9, 3, 3, 4}; // instead of scale 5 to 8: twice the size of these
    face->scale = (uint8_t)scale;
    face->trans = (uint8_t)(trans & 1u);
    face->edge  = (uint8_t)(trans >> 1 & 1u);
    face->base  = th_img;
    if (font && font != TH_SYS_BODY) {
        face->font = th_img + th_u32(th_img + 16 + 4u * font);
        return;
    }
    face->base = th_sys;
    for (uint32_t k = font ? TH_SYS_K : scale; th_sys && k; k = k == 7u ? 6u : 0u) {
        uint32_t f = th_u32(th_sys + 4u * (k - 1u));
        if (f) {
            const char *c = s;
            face->font    = th_sys + f;
            face->scale   = 1;
            while (*c && th_char_width(face, *c)) {
                c++;
            }
            if (!*c) {
                return;
            }
        }
    }
    uint32_t f = th_sys && !font && scale > 4u ? th_u32(th_sys + 4u * (place[scale - 5u] - 1u)) : 0;
    face->font  = f ? th_sys + f : 0;
    face->scale = (uint8_t)(f || font ? 2u : scale);
}

TH_PATH static uint32_t th_text_width(th_face *face, const char *s) {
    uint32_t w = 0;
    for (; *s; s++) {
        w += th_char_width(face, *s);
    }
    return w;
}

TH_PATH static uint32_t th_text_height(th_face *face) {
    return (uint32_t)(face->font ? face->font[0] : 8u) * face->scale;
}

// Text on a page with moving pictures is drawn over what moves behind it, and may be asked to draw only a part (a rectangle) of itself.
struct th_lctx;
TH_PATH static void th_under_row(uint32_t x, uint32_t y, uint32_t n, uint16_t *out); // what is beneath the text: the backdrop, or all the layers of the page
static uint32_t th_clip_x0, th_clip_y0 = 0, th_clip_x1 = 0xFFFFu, th_clip_y1 = 0xFFFFu;

// How much of the dark edge a letter has at pixel px, py of its glyph: the most ink within two pixels (without the far corners).
TH_PATH static uint32_t th_edge(const uint8_t *bits, uint32_t rowbytes, uint32_t bpp, int32_t gw, int32_t gh, int32_t px, int32_t py) {
    uint32_t most = 0, mask = (1u << bpp) - 1u;
    for (int32_t y = py - 2; y <= py + 2; y++) {
        if (y < 0 || y >= gh) {
            continue;
        }
        int32_t reach = y == py - 2 || y == py + 2 ? 1 : 2;
        for (int32_t x = px - reach; x <= px + reach; x++) {
            if (x < 0 || x >= gw) {
                continue;
            }
            uint32_t bit = (uint32_t)x * bpp;
            uint32_t v   = (bits[(uint32_t)y * rowbytes + (bit >> 3)] >> (8u - bpp - (bit & 7u))) & mask;
            if (v == mask) {
                return v; // no more than that: beside a letter this comes early
            }
            most = v > most ? v : most;
        }
    }
    return most;
}

TH_PATH static void th_char(th_face *face, uint32_t x, uint32_t y, char c, uint16_t fg, uint16_t bg, const uint16_t *shade) {
    uint32_t trans = face->trans;
    uint32_t cw = th_char_width(face, c), ch = th_text_height(face), sc = face->scale;
    if (!cw || x >= TH_W || y >= TH_H || x + cw > TH_W || y + ch > TH_H) {
        return; // never outside the screen: a theme cannot make the display wrap around
    }
    uint32_t x0 = x > th_clip_x0 ? x : th_clip_x0, y0 = y > th_clip_y0 ? y : th_clip_y0;
    uint32_t x1 = x + cw < th_clip_x1 ? x + cw : th_clip_x1, y1 = y + ch < th_clip_y1 ? y + ch : th_clip_y1;
    if (x0 >= x1 || y0 >= y1) {
        return;
    }
    uint16_t span[TH_SPAN];
    TH_WINDOW(x0, y0, x1 - x0, y1 - y0);
    if (!face->font) {
        const uint8_t *g = th_builtin_glyph(c);
        for (uint32_t row = y0 - y; row < y1 - y; row++) {
            uint8_t bits = row / sc < 7u ? g[row / sc] : 0;
            for (uint32_t from = x0 - x, n; from < x1 - x; from += n) {
                n = x1 - x - from < TH_SPAN ? x1 - x - from : TH_SPAN;
                if (trans) {
                    th_under_row(x + from, y + row, n, span);
                }
                for (uint32_t k = 0; k < n; k++) {
                    uint32_t px = (from + k) / sc;
                    if (px < 5u && (bits & (0x10u >> px))) {
                        span[k] = fg;
                    } else if (!trans) {
                        span[k] = bg;
                    }
                }
                TH_PUTS(span, n);
            }
        }
    } else {
        const uint8_t *f = face->font, *e = th_entry(f, c);
        uint32_t       bpp = f[1], gw = e[0], rowbytes = (gw * bpp + 7u) / 8u, mask = (1u << bpp) - 1u;
        const uint8_t *bits = face->base + th_u32(e + 4);
        for (uint32_t row = y0 - y; row < y1 - y; row++) {
            const uint8_t *r = bits + (row / sc) * rowbytes;
            for (uint32_t from = x0 - x, n; from < x1 - x; from += n) {
                n = x1 - x - from < TH_SPAN ? x1 - x - from : TH_SPAN;
                if (trans) {
                    th_under_row(x + from, y + row, n, span);
                }
                for (uint32_t k = 0; k < n; k++) {
                    uint32_t px = sc == 1u ? from + k : (from + k) / sc, v = 0;
                    if (px < gw) {
                        uint32_t bit = px * bpp;
                        v            = (r[bit >> 3] >> (8u - bpp - (bit & 7u))) & mask;
                    }
                    if (face->edge && v != mask) {
                        uint32_t e    = th_edge(bits, rowbytes, bpp, (int32_t)gw, (int32_t)f[0], (int32_t)px, (int32_t)(row / sc));
                        uint16_t base = trans ? span[k] : bg;
                        base          = e ? th_blend(base, TH_EDGE_COLOUR, e, mask) : base;
                        span[k]       = v ? th_blend(base, fg, v, mask) : base;
                    } else if (!trans || v == mask) {
                        span[k] = shade[v];
                    } else if (v) {
                        span[k] = th_blend(span[k], fg, v, mask);
                    }
                }
                TH_PUTS(span, n);
            }
            if (face->edge) {
                TH_ROW_POLL();
            }
        }
    }
    TH_END();
    TH_POLL();
}

TH_PATH static void th_shades(th_face *face, uint16_t fg, uint16_t bg, uint16_t *shade) {
    if (face->font) {
        uint32_t top = (1u << face->font[1]) - 1u;
        for (uint32_t v = 0; v <= top; v++) {
            shade[v] = th_blend(bg, fg, v, top);
        }
    }
}

// One row of text with its left edge at x.
TH_CODE static void th_print(uint32_t x, uint32_t y, uint32_t font, uint32_t scale, uint32_t trans, const char *s, uint16_t fg, uint16_t bg) {
    th_face  face;
    uint16_t shade[16];
    th_face_for(&face, font, scale, trans, s);
    th_shades(&face, fg, bg, shade);
    for (; *s; s++) {
        th_char(&face, x, y, *s, fg, bg, shade);
        x += th_char_width(&face, *s);
    }
}

TH_CODE static void th_para(const uint8_t *w) {
    const char *s = (const char *)th_img + th_u16(w + 22), *end = (const char *)th_img + th_size;
    uint32_t    y = th_u16(w + 6), left = 255;
    if (!th_u16(w + 22)) {
        return;
    }
    while (s < end && *s && left) {
        char     row[48]; // Python: screentheme._ROW_MAX + 1
        uint32_t n = 0;
        for (; s < end && *s && *s != '\n' && left; s++, left--) {
            if (n < sizeof row - 1u) {
                row[n++] = *s;
            }
        }
        row[n] = 0;
        th_print(th_u16(w + 4), y, w[1], w[2], TH_TEXT_HOW(th_u16(w + 20)), row, th_u16(w + 12), th_u16(w + 14));
        y += th_u16(w + 10);
        if (s < end && *s == '\n' && left) {
            s++;
            left--;
        }
    }
}

#ifdef TH_LOOKS
#ifdef TH_FAR_CODE // the first 192 KB of the screen's flash are full
#define TH_COLD TH_FAR_CODE
#else
#define TH_COLD TH_CODE
#endif
// The banner in the looks Glass and Calm: a card with round ends and a light upper edge, as the panels of those pages, with their letters.
TH_COLD static void th_toast_card(const char *text) {
    static const uint8_t inset[10] TH_DATA = {10, 7, 5, 4, 3, 2, 1, 1, 0, 0}; // of the rows at a corner
    uint32_t glass = th_look == 1u;
    uint16_t back = glass ? TH_RGB(16, 24, 28) : TH_RGB(18, 21, 22), card = glass ? TH_RGB(40, 51, 60) : TH_RGB(28, 33, 35),
             edge = glass ? TH_RGB(116, 132, 142) : TH_RGB(58, 68, 70);
    TH_FILL(0, 128, TH_W, 44, back);
    for (uint32_t row = 0; row < 38u; row++) {
        uint32_t end = row < 19u ? row : 37u - row, in = 6u + (end < 10u ? inset[end] : 0u);
        TH_FILL(in, 131u + row, TH_W - 2u * in, 1, row ? card : edge);
    }
    const uint8_t *sys = th_sys;
    th_face        face;
    th_sys = th_lookfont;
    th_face_for(&face, TH_SYS_BODY, 1, 0, text);
    uint32_t tw = th_text_width(&face, text), h = th_text_height(&face);
    th_print(tw < TH_W ? (TH_W - tw) / 2u : 0u, 131u + (h < 38u ? (38u - h) / 2u : 0u), TH_SYS_BODY, 1, 0, text, 0xFFFF, card);
    th_sys = sys;
}
#endif

// A banner over the bottom of the screen (toasts): the text in the middle.
TH_CODE __attribute__((unused)) static void th_toast(const char *text) {
#ifdef TH_LOOKS
    if (th_look && LK_OK()) {
        th_toast_card(text);
        return;
    }
#endif
    th_face face;
    th_face_for(&face, TH_SYS_BODY, 1, 0, text);
    uint32_t tw = th_text_width(&face, text);
    TH_FILL(0, 128, TH_W, 44, 0x2124);
    TH_FILL(0, 128, TH_W, 2, 0x07FF);
    th_print(tw < TH_W ? (TH_W - tw) / 2u : 0u, 141, TH_SYS_BODY, 1, 0, text, 0xFFFF, 0x2124);
}

// ---------------------------------------------------------------- widgets

static const char th_months[] TH_DATA = "JANFEBMARAPRMAYJUNJULAUGSEPOCTNOVDEC";
static const char th_days[] TH_DATA   = "SUNMONTUEWEDTHUFRISAT";

TH_CODE static char *th_num(char *p, uint32_t v, int width) { // decimal, zero-padded to width
    char b[10];
    int  n = 0;
    do {
        b[n++] = (char)('0' + v % 10u);
        v /= 10u;
    } while (v && n < 10);
    while (n < width) {
        b[n++] = '0';
    }
    while (n) {
        *p++ = b[--n];
    }
    *p = 0;
    return p;
}

TH_CODE static char *th_cat(char *p, const char *s, const char *end) {
    while (*s && p < end) {
        *p++ = *s++;
    }
    *p = 0;
    return p;
}

TH_CODE static char *th_copy3(char *p, const char *s) {
    p[0] = s[0];
    p[1] = s[1];
    p[2] = s[2];
    p[3] = 0;
    return p + 3;
}

TH_CODE static uint32_t th_leap(uint32_t y) {
    return (y % 4u == 0 && y % 100u != 0) || y % 400u == 0;
}

// ISO 8601 week number (weeks start on Monday; week 1 holds the first Thursday); weekday 0 = Sunday.
TH_CODE static uint32_t th_iso_weeks(uint32_t y) {
    uint32_t p  = (y + y / 4u - y / 100u + y / 400u) % 7u, q = (y - 1u + (y - 1u) / 4u - (y - 1u) / 100u + (y - 1u) / 400u) % 7u;
    return 52u + (p == 4u || q == 3u);
}
TH_CODE static uint32_t th_iso_week(uint32_t y, uint32_t m, uint32_t d, uint32_t wd) {
    static const uint16_t before[12] = {0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334};
    uint32_t doy = before[m - 1u] + d + (m > 2u && th_leap(y));
    int32_t  w   = (int32_t)(doy + 10u - (wd ? wd : 7u)) / 7;
    if (w < 1) {
        return th_iso_weeks(y - 1u);
    }
    return (uint32_t)w > th_iso_weeks(y) ? 1u : (uint32_t)w;
}

// ---- animations: everything derives from s->ms, in whole steps, so a still moment hashes the same
TH_CODE static uint32_t th_aperiod(const uint8_t *w) { // milliseconds
    return th_wsize >= 32 && w[31] ? w[31] * 100u : 1000u;
}
TH_CODE static uint32_t th_anim(const uint8_t *w) {
    return th_wsize >= 32 ? w[30] : 0;
}
// Triangle wave 0..8..0 over one period (16 steps).
TH_CODE static uint32_t th_tri(uint32_t ms, uint32_t period) {
    uint32_t k = ms % period * 16u / period;
    return k < 8u ? k : 16u - k;
}
// A colour of the rainbow, 768 positions.
TH_CODE static uint16_t th_rainbow(uint32_t pos) {
    uint32_t seg = pos >> 7, f = (pos & 127u) * 2u, r, g, b;
    switch (seg) {
        case 0: r = 255; g = f; b = 0; break;
        case 1: r = 255 - f; g = 255; b = 0; break;
        case 2: r = 0; g = 255; b = f; break;
        case 3: r = 0; g = 255 - f; b = 255; break;
        case 4: r = f; g = 0; b = 255; break;
        default: r = 255; g = 0; b = 255 - f; break;
    }
    return (uint16_t)((r >> 3) << 11 | (g >> 2) << 5 | b >> 3);
}
// Applies a widget's animation to its colour; returns 0 when the widget is hidden in this step (blink).
TH_CODE static int th_animate(const uint8_t *w, uint32_t ms, uint16_t *fg) {
    uint32_t period = th_aperiod(w);
    switch (th_anim(w)) {
        case TA_BLINK:
            return (ms % period) < period / 2u;
        case TA_PULSE:
            *fg = th_blend(*fg, th_u16(w + 16), th_tri(ms, period), 8u);
            return 1;
        case TA_RAINBOW:
            *fg = th_rainbow(ms % period * 768u / period);
            return 1;
        default:
            return 1;
    }
}

// The widget's text (at most TH_TEXT_MAX characters) and colours. Returns 0 if it shows nothing now.
TH_CODE TH_OUT static int th_content(const uint8_t *w, const struct th_state *s, char *out, uint16_t *fg, uint16_t *bg) {
    char       *p = out, *end = out + TH_TEXT_MAX;
    char        label[TH_TEXT_MAX + 1];
    uint16_t    flags = th_u16(w + 20), toff = th_u16(w + 22);
    const char *conn;
    *fg      = th_u16(w + 12);
    *bg      = th_u16(w + 14);
    label[0] = 0;
    if (toff) {
        uint32_t i = 0;
        for (; i < TH_TEXT_MAX && toff + i < th_size && th_img[toff + i]; i++) {
            label[i] = (char)th_img[toff + i];
        }
        label[i] = 0;
    }
    *p = 0;
    switch (w[0]) {
        case TW_TEXT:
            th_cat(p, label, end);
            break;
        case TW_CONN: { // dec 1 to 5: an indicator of that link (BT1 BT2 BT3 2.4G USB): its name in box alt while it is the active one, else in alt2
            uint32_t ind = th_dec(w), c = ind ? ind : s->conn;
#ifdef TH_LOOKS
            if (flags & TF_SOFT) {
                conn = c == 5 ? (ind ? "USB" : "USB cable") : c == 4 ? (ind ? "2.4 G" : "2.4 GHz") : c == 1 ? (ind ? "BT 1" : "Bluetooth 1") : c == 2 ? (ind ? "BT 2" : "Bluetooth 2") :
                       c == 3 ? (ind ? "BT 3" : "Bluetooth 3") : "--";
            } else
#endif
            conn = c == 5 ? "USB" : c == 4 ? "2.4G" : c == 1 ? "BT1" : c == 2 ? "BT2" : c == 3 ? "BT3" : "--";
            th_cat(th_cat(p, label, end), conn, end);
            if (ind) {
                if (s->conn == ind) {
                    *bg = th_u16(w + 16);
                } else {
                    *fg = th_u16(w + 18);
                }
            }
            break;
        }
        case TW_BATTERY:
            if (s->battery) {
                p    = th_num(p, s->battery > 100 ? 100u : s->battery, 1);
                *p++ = '%';
                *p   = 0;
            } else {
                th_cat(p, "--", end);
            }
            *fg = s->charge == 2 ? th_u16(w + 16) : (s->battery && s->battery <= 15) ? th_u16(w + 18) : *fg;
            break;
        case TW_TIME:
            if (s->sod < 0) {
                th_cat(p, flags & 1u ? "--:--:--" : "--:--", end);
            } else {
                int32_t  t0 = (s->sod + th_warn(w) * 60) % 86400; // th_warn: time zone offset in minutes (version 2)
                uint32_t t = (uint32_t)(t0 < 0 ? t0 + 86400 : t0), hour = t / 3600u;
                uint32_t shown = (flags & 2u) ? (hour % 12u ? hour % 12u : 12u) : hour;
                p    = th_num(p, shown, (flags & 2u) ? 1 : 2);
                *p++ = ':';
                p    = th_num(p, t / 60u % 60u, 2);
                if (flags & 1u) {
                    *p++ = ':';
                    p    = th_num(p, t % 60u, 2);
                }
                if ((flags & 6u) == 6u) {
                    th_cat(p, hour < 12u ? " AM" : " PM", end);
                }
            }
            break;
        case TW_DATE:
            if (!s->year || s->month < 1 || s->month > 12) {
                th_cat(p, "--", end);
            } else if (flags & 4u) { // only the day of the month
                th_num(p, s->day, 1);
#ifdef TH_LOOKS
            } else if ((flags & (8u | TF_SOFT)) == (8u | TF_SOFT)) { // in full
                static const char months[12][10] TH_DATA = {"January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"};
                th_cat(p, months[s->month - 1u], end);
#endif
            } else if (flags & 8u) { // only the month, three letters
                th_copy3(p, th_months + 3u * (s->month - 1u));
            } else if (flags & 16u) { // only the year
                th_num(p, s->year, 4);
            } else if ((flags & 3u) == 0) {
                p    = th_num(p, s->year, 4);
                *p++ = '-';
                p    = th_num(p, s->month, 2);
                *p++ = '-';
                th_num(p, s->day, 2);
            } else if ((flags & 3u) == 1) {
                p    = th_num(p, s->day, 2);
                *p++ = '.';
                p    = th_num(p, s->month, 2);
                *p++ = '.';
                th_num(p, s->year, 4);
            } else if ((flags & 3u) == 2) {
                p    = th_num(p, s->month, 2);
                *p++ = '/';
                p    = th_num(p, s->day, 2);
                *p++ = '/';
                th_num(p, s->year, 4);
            } else {
                p    = th_num(p, s->day, 1);
                *p++ = ' ';
                th_copy3(p, th_months + 3u * (s->month - 1u));
            }
            break;
        case TW_WEEKDAY:
            if (s->year && s->weekday < 7) {
                th_copy3(p, th_days + 3u * s->weekday);
#ifdef TH_LOOKS
                if (flags & TF_SOFT) { // Thu
                    p[1] = (char)(p[1] + 32);
                    p[2] = (char)(p[2] + 32);
                }
#endif
            } else {
                th_cat(p, "---", end);
            }
            break;
        case TW_LAYER:
            if (th_dec(w)) { // dec n (1 to 8): an indicator of layer n - 1, in box alt while it is the active one, else in alt2
                th_num(th_cat(p, label, end - 3), th_dec(w) - 1u, 1);
                if (s->layer == th_dec(w)) {
                    *bg = th_u16(w + 16);
                } else {
                    *fg = th_u16(w + 18);
                }
                break;
            }
            if (flags & 1u) { // the text is a list of layer names: BASE|GAME|FN
                uint32_t    want = s->layer ? s->layer - 1u : 0u;
                const char *q    = label;
                while (want && *q) {
                    want -= *q == '|';
                    q++;
                }
                for (; *q && *q != '|' && p < end; q++) {
                    *p++ = *q;
                }
                *p = 0;
                if (p != out) {
                    break;
                }
            }
            th_num(th_cat(p, label, end - 3), s->layer ? s->layer - 1u : 0u, 1);
            break;
        case TW_LOCK: {
            uint32_t which = th_dec(w);
            uint32_t on    = which == 3u ? (s->flags & 1u) : ((s->leds >> which) & 1u);
            if (!on) {
                return 0;
            }
            th_cat(p, toff ? label : which == 0 ? "NUM" : which == 1 ? "CAPS" : which == 2 ? "SCR" : "WIN", end);
            *bg = th_u16(w + 16);
            break;
        }
        case TW_TIMER:
#ifdef TH_LOOKS
            if (flags & 4u) { // what it counts from
                if (!s->tmode) {
                    th_cat(p, "Start it in the app", end);
                } else if (s->tmode != 1u && s->ttotal) {
                    uint32_t secs = s->ttotal % 60u;
                    th_cat(th_num(th_cat(p, "of ", end), secs ? s->ttotal : s->ttotal / 60u, 1), secs ? " s" : " min", end);
                }
                break;
            }
            if (flags & TF_SOFT) {
                th_cat(p, s->tmode == 1 ? "Stopwatch" : s->tmode == 2 ? "Countdown" : s->tmode == 3 ? "Focus" : s->tmode == 4 ? "Break" : "Ready", end);
                break;
            }
#endif
            if (flags & 2u) {
                th_cat(p, s->tmode == 1 ? "STOPWATCH" : s->tmode == 2 ? "COUNTDOWN" : s->tmode == 3 ? "FOCUS" : s->tmode == 4 ? "BREAK" : "READY", end);
            } else if (s->tsecs >= 3600u) {
                p    = th_num(p, s->tsecs / 3600u, 1);
                *p++ = ':';
                p    = th_num(p, s->tsecs / 60u % 60u, 2);
                *p++ = ':';
                th_num(p, s->tsecs % 60u, 2);
            } else {
                p    = th_num(p, s->tsecs / 60u, 2);
                *p++ = ':';
                th_num(p, s->tsecs % 60u, 2);
            }
            break;
        case TW_OS:
            th_cat(p, s->os == 2 ? "MAC" : "WIN", end);
            break;
        case TW_CAPS:
            if (!(s->leds & 0x02u)) {
                return 0;
            }
            th_cat(p, toff ? label : "CAPS", end);
            *bg = th_u16(w + 16);
            break;
        case TW_VALUE: {
            uint32_t slot = th_slot(w), dec = th_dec(w), div = 1;
            if ((flags & 2u) && (!((s->valid >> slot) & 1u) || !s->val[slot])) {
                break; // nothing for none
            }
            if (!((s->valid >> slot) & 1u)) {
                th_cat(p, "--", end);
                break;
            }
            int32_t v = s->val[slot], a = v < 0 ? -v : v;
            if (flags & 1u) { // a number of seconds as m:ss
                if (v < 0) {
                    *p++ = '-';
                }
                p    = th_num(p, (uint32_t)a / 60u, 1);
                *p++ = ':';
                th_num(p, (uint32_t)a % 60u, 2);
                break;
            }
            for (uint32_t i = 0; i < dec && i < 3u; i++) {
                div *= 10u;
            }
            if (v < 0) {
                *p++ = '-';
            }
            p = th_num(p, (uint32_t)a / div, 1);
            if (div > 1u) {
                *p++ = '.';
                p    = th_num(p, (uint32_t)a % div, (int)(div == 10u ? 1 : div == 100u ? 2 : 3));
            }
            th_cat(p, label, end);
            if (th_crit(w) && v >= th_crit(w)) {
                *fg = th_u16(w + 18);
            } else if (th_warn(w) && v >= th_warn(w)) {
                *fg = th_u16(w + 16);
            }
            break;
        }
        case TW_STRING: {
            const char *str = s->str[th_slot(w) % TH_STRINGS];
            uint32_t    len = 0, maxc = th_dec(w), off = 0;
            while (len < TH_TEXT_MAX && str[len]) {
                len++;
            }
            if (!maxc || maxc > TH_TEXT_MAX) {
                maxc = TH_TEXT_MAX;
            }
            if (len > maxc) {
                uint32_t steps = len - maxc, phase = (s->ms / 300u) % (steps + 8u); // pause, scroll, pause
                off            = phase < 4u ? 0u : phase < 4u + steps ? phase - 4u : steps;
                len            = maxc;
            }
            for (uint32_t i = 0; i < len; i++) {
                p[i] = str[off + i];
            }
            p[len] = 0;
            break;
        }
        case TW_WEEK:
            if (!s->year || s->month < 1 || s->month > 12 || s->day < 1) {
                th_cat(th_cat(p, label, end - 2), "--", end);
            } else {
                th_num(th_cat(p, label, end - 2), th_iso_week(s->year, s->month, s->day, s->weekday), 2);
            }
            break;
        default:
            break;
    }
    if (!th_animate(w, s->ms, fg)) {
        return 0;
    }
    if (th_anim(w) == TA_TYPE) { // the text appears one character at a time, then waits, then starts over
        uint32_t len = 0, period = th_aperiod(w);
        while (out[len]) {
            len++;
        }
        uint32_t shown = (s->ms % period) * (len + 4u) / period;
        out[shown < len ? shown : len] = 0;
    }
    return 1;
}

TH_CODE TH_OUT static uint32_t th_hash(const char *s, uint32_t a, uint32_t b) {
    uint32_t h = 2166136261u ^ a ^ (b << 16);
    for (; *s; s++) {
        h = (h ^ (uint8_t)*s) * 16777619u;
    }
    return h | 1u; // never 0 (0 = nothing drawn)
}

#ifdef TH_LOOKS
TH_CODE static void lk_signs(uint32_t x, uint32_t y, uint32_t a, uint16_t ca, uint32_t b, uint16_t cb);
TH_CODE static void lk_bar(const uint8_t *w, uint32_t pct, uint16_t col, uint16_t track);
TH_CODE static void lk_band(int32_t bx, int32_t bw, int32_t foot, int32_t old, int32_t high, uint32_t s1, uint32_t s2, uint32_t h, const uint16_t *col);
#endif

// The pet: rectangles {x, y, w, h, colour 0 body / 1 eyes / 2 accent} in units. Python's screentheme.PET is the same table.
static const uint8_t th_pet_common[][5] TH_DATA = {{1, 0, 2, 2, 0}, {13, 0, 2, 2, 0}, {1, 2, 14, 8, 0}, {7, 7, 2, 1, 2}, {3, 10, 10, 2, 0}};
static const uint8_t th_pet_open[][5] TH_DATA   = {{4, 4, 2, 3, 1}, {10, 4, 2, 3, 1}};
static const uint8_t th_pet_blink[][5] TH_DATA  = {{4, 6, 2, 1, 1}, {10, 6, 2, 1, 1}};
static const uint8_t th_pet_down[][5] TH_DATA   = {{2, 12, 4, 2, 2}, {10, 12, 4, 2, 2}};
static const uint8_t th_pet_lup[][5] TH_DATA    = {{2, 10, 4, 2, 2}, {10, 12, 4, 2, 2}};
static const uint8_t th_pet_rup[][5] TH_DATA    = {{2, 12, 4, 2, 2}, {10, 10, 4, 2, 2}};

// 0 resting, 1 blinking (every 3.2 s while resting), 2 and 3 typing: the paws alternate faster the more words per minute.
TH_CODE static uint32_t th_pet_frame(const uint8_t *w, const struct th_state *s) {
    uint32_t slot = th_slot(w), wpm = ((s->valid >> slot) & 1u) && s->val[slot] > 0 ? (uint32_t)s->val[slot] : 0u;
    if (!wpm) {
        return s->ms % 3200u < 160u ? 1u : 0u;
    }
    return 2u + ((s->ms / (500u - (wpm > 100u ? 100u : wpm) * 4u)) & 1u);
}

TH_CODE static void th_pet(const uint8_t *w, const struct th_state *s, uint32_t hash_only, uint32_t *hash) {
    uint32_t       f = th_pet_frame(w, s), k = w[2], x = th_u16(w + 4), y = th_u16(w + 6);
    uint16_t       col[3] = {th_u16(w + 12), th_u16(w + 14), th_u16(w + 16)};
    *hash = th_hash("", col[0] | (uint32_t)col[1] << 16, f | 0x40u);
#ifdef TH_LOOKS
    if (w[1] == TH_SIGNS) { // the calm cat: its tail tells the typing
        if (!hash_only) {
            lk_signs(x, y, f > 1u ? f : 1u, col[0], f == 1u ? 0u : 4u, col[1]);
        }
        return;
    }
#endif
    if (hash_only || x + 16u * k > TH_W || y + 14u * k > TH_H) {
        return;
    }
    th_back_rect(x, y, 16u * k, 14u * k);
    const uint8_t(*sets[3])[5] = {th_pet_common, f == 1u ? th_pet_blink : th_pet_open, f == 2u ? th_pet_lup : f == 3u ? th_pet_rup : th_pet_down};
    static const uint8_t n[3] = {5, 2, 2};
    for (uint32_t g = 0; g < 3; g++) {
        for (uint32_t i = 0; i < n[g]; i++) {
            const uint8_t *r = sets[g][i];
            TH_FILL(x + r[0] * k, y + r[1] * k, r[2] * k, r[3] * k, col[r[4]]);
        }
    }
}

TH_CODE static void th_icon(const uint8_t *w, const struct th_state *s, uint32_t hash_only, uint32_t *hash) {
    uint32_t slot = th_slot(w), n = ((s->valid >> slot) & 1u) && s->val[slot] > 0 && s->val[slot] <= (int32_t)TH_ICONS ? (uint32_t)s->val[slot] : 0u;
    uint32_t x = th_u16(w + 4), y = th_u16(w + 6);
    uint16_t bg = th_u16(w + 14);
    *hash       = th_hash("", bg, n | 0x100u);
    if (hash_only || x + TH_ICON_SIZE > TH_W || y + TH_ICON_SIZE > TH_H) {
        return;
    }
#ifdef TH_LOOKS
    if (w[1] == TH_SIGNS) {
        if (n) {
            lk_signs(x, y, 4u + n, th_u16(w + 12), 0, 0);
        } else {
            th_back_rect(x, y, TH_ICON_SIZE, TH_ICON_SIZE);
        }
        return;
    }
#endif
    if (!n) {
        TH_FILL(x, y, TH_ICON_SIZE, TH_ICON_SIZE, bg);
        return;
    }
    const uint8_t *pal = th_icons[n - 1u] + 1, *d = pal + 2u * pal[-1];
    TH_WINDOW(x, y, TH_ICON_SIZE, TH_ICON_SIZE);
    for (uint32_t left = TH_ICON_SIZE * TH_ICON_SIZE; left;) {
        uint32_t c = *d++, run = c ? 1u : *d++;
        uint16_t col = c ? th_u16(pal + 2u * (c - 1u)) : bg;
        for (left -= run; run; run--) {
            TH_PUT(col);
        }
    }
    TH_END();
}

// ---- audio spectrum (command 0x75, docs/screen-spectrum.md). th_band: what the bars show, 0-255; th_band_px: the
// height in pixels that is on the screen now, so a frame redraws only the bars that changed. A rise is instant, a fall
// closes a quarter of the gap per frame; with no frame for 200 ms the bars sink on their own. Python: screentheme.BandState.
static uint8_t  th_band[TH_BANDS_MAX] TH_BSS;
static uint8_t  th_band_px[TH_BANDS_MAX] TH_BSS;
static uint16_t th_sp_col[3] TH_BSS; // the built-in page's colours from the PC (command 0x74): low, middle, top; all 0 = its own
static uint16_t th_band_at TH_BSS; // low 16 bits of the ms of the last frame

TH_CODE static void th_bands_feed(const uint8_t *v, uint32_t n, uint32_t ms) {
    for (uint32_t i = 0; i < n && i < TH_BANDS_MAX; i++) {
        uint32_t cur = th_band[i], nv = v[i];
        th_band[i]   = (uint8_t)(nv >= cur ? nv : cur - ((cur - nv + 3u) >> 2));
    }
    th_band_at = (uint16_t)ms;
}

// Is theme page tp (as draw_status numbers them) the built-in spectrum page?
TH_CODE __attribute__((unused)) static uint8_t th_page_is_spectrum(uint8_t tp) {
    return tp >= th_pages && (uint8_t)(tp - th_pages) < th_nb && th_bk[tp - th_pages] == 6u;
}

// Fills rows lo..hi-1 (counted up from the bottom ybot) of one bar in the colour of their height zone.
TH_CODE static void th_sp_rows(uint32_t bx, uint32_t bw, uint32_t ybot, uint32_t lo, uint32_t hi, uint32_t s1, uint32_t s2, const uint16_t *col) {
    const uint32_t from[3] = {0u, s1, s2}, to[3] = {s1, s2, 0xFFFFFFFFu};
    for (uint32_t z = 0; z < 3u; z++) {
        uint32_t a = lo > from[z] ? lo : from[z], b = hi < to[z] ? hi : to[z];
        if (a < b) {
            TH_FILL(bx, ybot - b, bw, b - a, col[z]);
        }
    }
}

TH_CODE static void th_spectrum(const uint8_t *w, uint8_t idx, uint32_t ms) {
    uint32_t n = th_dec(w), gap = w[2], x = th_u16(w + 4), y = th_u16(w + 6), bw_all = th_u16(w + 8), h = th_u16(w + 10);
    uint16_t col[3] = {th_u16(w + 12), th_u16(w + 16), th_u16(w + 18)};
    uint16_t bg     = th_u16(w + 14);
#ifdef TH_LOOKS
    uint32_t soft = th_u16(w + 20) & TF_SOFT;
    if ((th_img == th_bimg[6] || (soft && lk_page)) && (th_sp_col[0] | th_sp_col[1] | th_sp_col[2])) {
#else
    if (th_img == th_bimg[6] && (th_sp_col[0] | th_sp_col[1] | th_sp_col[2])) {
#endif
        for (uint32_t k = 0; k < 3u; k++) {
            col[k] = th_sp_col[k];
        }
    }
    if (!n || n > TH_BANDS_MAX || !h || x + bw_all > TH_W || y + h > TH_H || bw_all < gap * (n - 1u) + n) {
        return;
    }
    uint32_t bw = (bw_all - gap * (n - 1u)) / n, off = (bw_all - (bw * n + gap * (n - 1u))) / 2u;
    if (th_drawn[idx].w == 0) { // first time, or after a full redraw: clear the box, nothing of the bars is on the screen
#ifdef TH_LOOKS
        if (!soft)
#endif
        TH_FILL(x, y, bw_all, h, bg);
        for (uint32_t k = 0; k < TH_BANDS_MAX; k++) {
            th_band_px[k] = 0;
        }
        th_drawn[idx].w = 1;
    }
    if ((uint16_t)(ms - th_band_at) > 200u && (th_drawn[idx].hash == 0 || ms - th_drawn[idx].hash >= 50u)) {
        for (uint32_t k = 0; k < TH_BANDS_MAX; k++) { // no frames: the bars sink
            th_band[k] = (uint8_t)(th_band[k] ? th_band[k] - ((th_band[k] >> 3) + 1u) : 0u);
        }
        th_drawn[idx].hash = ms | 1u;
    }
    int32_t  warn = th_warn(w), crit = th_crit(w);
    uint32_t s2 = crit > 0 ? h * (uint32_t)crit / 100u : 0xFFFFFFFFu, t1 = warn > 0 ? h * (uint32_t)warn / 100u : 0xFFFFFFFFu;
    uint32_t s1 = warn > 0 ? (t1 < s2 ? t1 : s2) : s2;
    for (uint32_t k = 0; k < n; k++) {
        uint32_t px = th_band[k] * h / 255u, old = th_band_px[k], bx = x + off + k * (bw + gap);
#ifdef TH_LOOKS
        if (soft) {
            px = px < 3u ? 3u : px;
            if (px != old && bw <= TH_SPAN && s1 < s2 && s2 < h) {
                lk_band((int32_t)bx, (int32_t)bw, (int32_t)(y + h), (int32_t)old, (int32_t)px, s1, s2, h, col);
                th_band_px[k] = (uint8_t)px;
                TH_POLL();
            }
            continue;
        }
#endif
        if (px == old) {
            continue;
        }
        if (px > old) {
            th_sp_rows(bx, bw, y + h, old, px, s1, s2, col);
        } else {
            TH_FILL(bx, y + h - old, bw, old - px, bg);
        }
        th_band_px[k] = (uint8_t)px;
        TH_POLL();
    }
}

TH_CODE static void th_battery_icon(const uint8_t *w, const struct th_state *s, uint32_t hash_only, uint32_t *hash) {
    uint32_t level = s->battery > 100 ? 100u : s->battery;
    uint16_t col   = s->charge == 2 ? th_u16(w + 16) : (s->battery && level <= 15u) ? th_u16(w + 18) : th_u16(w + 12);
    uint16_t bg    = th_u16(w + 14);
    uint32_t k = w[2], x = th_u16(w + 4), y = th_u16(w + 6), fill = 31u * level / 100u;
    if (th_u16(w + 20) & 1u) {
        fill  = (23u * level + 99u) / 100u;
        *hash = th_hash("", col, 64u + fill);
        if (hash_only || x + 29u > TH_W || y + 14u > TH_H) {
            return;
        }
        TH_WINDOW(x, y, 29, 14);
        for (uint32_t r = 0; r < 14u; r++) {
            for (uint32_t c = 0; c < 29u; c++) {
                uint32_t ends = r == 0 || r == 13u, sides = c == 0 || c == 26u, l = 0;
                if (c > 26u) {
                    l = r >= 4u && r < 10u ? 6u : 0u;
                } else if (ends || sides) {
                    l = ends && sides ? 2u : 8u;
                } else if (r >= 2u && r < 12u && c >= 2u && c < 2u + fill) {
                    l = 8;
                }
                TH_PUT(l ? th_blend(th_back_at(x + c, y + r), col, l, 8u) : th_back_at(x + c, y + r));
            }
        }
        TH_END();
        return;
    }
    *hash = th_hash("", col | (uint32_t)bg << 16, fill);
    if (hash_only || x + 44u * k > TH_W || y + 24u * k > TH_H) {
        return;
    }
    TH_FILL(x, y, 40 * k, 3 * k, col);
    TH_FILL(x, y + 21 * k, 40 * k, 3 * k, col);
    TH_FILL(x, y + 3 * k, 3 * k, 18 * k, col);
    TH_FILL(x + 37 * k, y + 3 * k, 3 * k, 18 * k, col);
    TH_FILL(x + 40 * k, y + 7 * k, 4 * k, 10 * k, col);
    TH_FILL(x + 3 * k, y + 3 * k, 34 * k, 2 * k, bg);
    TH_FILL(x + 3 * k, y + 19 * k, 34 * k, 2 * k, bg);
    TH_FILL(x + 3 * k, y + 5 * k, 2 * k, 14 * k, bg);
    TH_FILL(x + 36 * k, y + 5 * k, 1 * k, 14 * k, bg);
    if (fill) {
        TH_FILL(x + 5 * k, y + 5 * k, fill * k, 14 * k, col);
    }
    if (fill < 31u) {
        TH_FILL(x + (5 + fill) * k, y + 5 * k, (31 - fill) * k, 14 * k, bg);
    }
}

TH_CODE static void th_bar(const uint8_t *w, const struct th_state *s, int hash_only, uint32_t *hash) {
    uint32_t slot = th_slot(w) % TH_VALUES, bw = th_u16(w + 8), bh = th_u16(w + 10), x = th_u16(w + 4), y = th_u16(w + 6);
    int32_t  v   = ((s->valid >> slot) & 1u) ? s->val[slot] : -1;
    uint32_t pct = v < 0 ? 0u : v > 100 ? 100u : (uint32_t)v;
    uint16_t col = th_u16(w + 12), track = th_u16(w + 14);
    if (v >= 0 && th_crit(w) && v >= th_crit(w)) {
        col = th_u16(w + 18);
    } else if (v >= 0 && th_warn(w) && v >= th_warn(w)) {
        col = th_u16(w + 16);
    }
    uint32_t fill = bw * pct / 100u;
    *hash         = th_hash("", col | (uint32_t)track << 16, fill);
    if (hash_only || !bw || !bh || x + bw > TH_W || y + bh > TH_H) {
        return;
    }
#ifdef TH_LOOKS
    if (th_u16(w + 20) & TF_SOFT) {
        lk_bar(w, pct, col, track);
        return;
    }
#endif
    if (fill) {
        TH_FILL(x, y, fill, bh, col);
    }
    if (fill < bw) {
        TH_FILL(x + fill, y, bw - fill, bh, track);
    }
}

TH_CODE static uint16_t th_page_bg(uint8_t page) {
    return page == 0 || page >= th_pages ? th_bg : th_u16(th_widget_at((uint8_t)(th_page_at[page] - 1u)) + 12);
}

// ---------------------------------------------------------------- moving dots (TW_MOTION)

// Where dot i is at a step is a pure function of the two, so nothing about it is kept; Python: screentheme._dot.
struct th_dot {
    int32_t  x, y;      // top left, from the box's corner
    uint32_t w, h, lvl; // lvl 0..8: how solid
};
TH_PATH static void th_dot_at(const uint8_t *w, uint32_t i, uint32_t t, struct th_dot *d) {
    uint32_t bw = th_u16(w + 8), bh = th_u16(w + 10), sz = w[2], kind = th_u16(w + 20);
    uint32_t r = (i + 1u) * 2654435761u, q;
    r ^= r >> 15;
    q = r * 2246822507u;
    q ^= q >> 13;
    uint32_t a = r & 0xFFFFu, b = r >> 16, go = t * ((8u + (q & 7u)) * (w[31] ? w[31] : 1u)), ph = (t + (q >> 8)) & 63u;
    uint32_t tri = ph < 32u ? ph : 64u - ph; // 0..32
    d->w = d->h = sz;
    d->lvl      = 4u + (q >> 4) % 5u;
    if (kind == TM_TWINKLE) {
        d->x   = (int32_t)(a % bw);
        d->y   = (int32_t)(b % bh);
        d->lvl = tri >> 2;
    } else if (kind == TM_DRIFT) {
        d->x   = (int32_t)((a + (go >> 10)) % bw);
        d->y   = (int32_t)((b + tri / 3u) % bh);
        d->lvl = tri >> 2;
    } else {
        if (kind == TM_RAIN) {
            go *= 6u;
            d->w = 1;
            d->h = 5u * sz;
        }
        uint32_t span = bh + d->h, p = (b + (go >> 8)) % span;
        d->x = (int32_t)((a + (kind == TM_RAIN ? 0u : tri >> 2)) % bw);
        d->y = kind == TM_RISE ? (int32_t)bh - (int32_t)p : (int32_t)p - (int32_t)d->h;
    }
}

// 1 if any pixel of the box belongs to a widget that draws itself.
static uint8_t th_skip_text; // set while th_taken should not count see-through text (its letters are drawn with the layers beneath)
TH_PATH static int th_is_seethrough(const uint8_t *w);
// The box widget i draws itself in (x, y, w, h); 0 if it draws nothing of its own there (th_taken, th_holes_find).
TH_PATH static int th_taken_box(uint8_t i, uint32_t *b) {
    const uint8_t *v  = th_widget_at(i);
    uint32_t       vx = th_u16(v + 4), vy = th_u16(v + 6), vw = th_u16(v + 8), vh = th_u16(v + 10);
    switch (v[0]) {
        case TW_BACKDROP:
        case TW_MOTION:
        case TW_SPRITE:
        case TW_CYCLE:
            return 0;
#ifdef TH_LOOKS
        case TW_PANEL:
            return 0;
        case TW_RING:
            vx -= vw + vh / 2u + 2u;
            vy -= vw + vh / 2u + 2u;
            vw = vh = 2u * (vw + vh / 2u + 2u) + 1u;
            break;
#endif
        case TW_RECT:
        case TW_BAR:
        case TW_SPECTRUM:
            break;
        case TW_BATTERY_ICON:
            vw = th_u16(v + 20) & 1u ? 29u : 44u * v[2];
            vh = th_u16(v + 20) & 1u ? 14u : 24u * v[2];
            break;
        case TW_ICON:
            vw = vh = TH_ICON_SIZE;
            break;
        case TW_PET:
            vw = 16u * v[2];
            vh = 14u * v[2];
            break;
        default:
            if (th_skip_text && th_is_seethrough(v)) {
                return 0; // its letters are drawn over the layers
            }
            vx = th_drawn[i].x;
            vw = th_drawn[i].w;
            vh = th_drawn[i].h;
    }
    b[0] = vx;
    b[1] = vy;
    b[2] = vw;
    b[3] = vh;
    return 1;
}
TH_PATH static int th_taken(uint8_t page, uint32_t x, uint32_t y, uint32_t w, uint32_t h) {
    for (uint8_t i = th_page_at[page]; i < th_page_at[page + 1u] - 1u; i++) {
        uint32_t b[4];
        if (th_taken_box(i, b) && x < b[0] + b[2] && b[0] < x + w && y < b[1] + b[3] && b[1] < y + h) {
            return 1;
        }
    }
    return 0;
}

// ---------------------------------------------------------------- moving pictures (TW_SPRITE)

// Where copy i of a moving picture is at a step is a pure function of the two; Python: screentheme._sprite_at.
struct th_spr {
    int32_t  x, y; // top left, from the box's corner; x = -10000: not there
    uint32_t f;    // the frame
};
static const uint8_t th_sin_q[65] TH_DATA = {0, 3, 6, 9, 12, 16, 19, 22, 25, 28, 31, 34, 37, 40, 43, 46, 49, 51, 54, 57, 60, 63, 65, 68, 71, 73, 76, 78, 81, 83, 85, 88, 90, 92, 94, 96, 98, 100, 102, 104, 106, 107, 109, 111, 112, 113, 115, 116, 117, 118, 120, 121, 122, 122, 123, 124, 125, 125, 126, 126, 126, 127, 127, 127, 127};
TH_PATH static int32_t th_sin256(uint32_t a) { // 127 * sin of a / 256 turns
    uint32_t q = (a >> 6) & 3u, i = a & 63u;
    int32_t  v = th_sin_q[q == 0 || q == 2 ? i : 64u - i];
    return q < 2u ? v : -v;
}
TH_PATH static uint32_t th_along(uint32_t b, uint32_t span, uint32_t t, uint32_t sp) {
    return ((((b % span) << 4) + t * sp) % (span << 4)) >> 4;
}
TH_PATH static void th_sprite_at(const uint8_t *w, uint32_t i, uint32_t t, struct th_spr *d) {
    uint32_t bw = th_u16(w + 8), bh = th_u16(w + 10), sw = th_u16(w + 12), sh = th_u16(w + 14), flags = th_u16(w + 20), kind = flags & 15u;
    uint32_t tl = flags & TS_TRAIL ? th_u16(w + 28) : 0u, sp = w[31] ? w[31] : 1u, frames = w[26];
    uint32_t r = (i + 1u) * 2654435761u, q;
    r ^= r >> 15;
    q = r * 2246822507u;
    q ^= q >> 13;
    uint32_t a = r & 0xFFFFu, b = r >> 16, ph = ((kind == TS_FLOAT ? t >> 2 : t) + (q >> 8)) & 63u, tri = ph < 32u ? ph : 64u - ph;
    int32_t  sway = (int32_t)(tri * 3u >> 3) - 6;
    uint32_t lane = bh >= sh ? a % (bh - sh + 1u) : 0u, col = bw >= sw ? a % (bw - sw + 1u) : 0u;
    d->f = (t / (w[24] ? w[24] : 2u) + (q & 7u) + (tl ? 0u : w[27])) % frames;
    d->x = -10000;
    d->y = 0;
    if (kind == TS_SPIN) { // plays its frames at the box's corner, never moves (a planet that turns)
        d->x = 0;
        return;
    }
    if (kind == TS_BLINK) { // frame 0 = closed lid, then the rest; Python: screentheme._sprite_at
        uint32_t period = 4000u / sp < 24u ? 24u : 4000u / sp, ph2 = (t + (b >> 2)) % period;
        if (ph2 >= 3u + 4u * (frames - 1u)) {
            return;
        }
        d->x = 0;
        d->y = 0;
        d->f = ph2 < 3u ? 0u : 1u + (ph2 - 3u) / 4u;
        return;
    }
    if (kind == TS_INFALL) { // spirals in from the box's edge to its centre; Python: screentheme._sprite_at
        uint32_t period = 2400u / sp < 8u ? 8u : 2400u / sp, p = (((t + (b >> 2)) % period) << 8) / period;
        if (p >= 250u) {
            return;
        }
        uint32_t r = 256u - (p * p >> 8), ang = (a & 255u) + p + (p * p >> 8);
        d->x = (int32_t)(bw / 2u) + (int32_t)(((bw / 2u) * r >> 8) * 1u) * th_sin256(ang + 64u) / 127 - (int32_t)(sw / 2u);
        d->y = (int32_t)(bh / 2u) + (int32_t)(((bh / 2u) * r >> 8) * 1u) * th_sin256(ang) / 127 - (int32_t)(sh / 2u);
        d->f = p * frames >> 8;
        return;
    }
    if (kind == TS_PATROL) { // sweeps from side to side inside the box, never cut at its edges; Python: screentheme._sprite_at
        uint32_t ang = (t * sp >> 5) + (b & 255u), span = bw >= sw ? bw - sw : 0u;
        d->x = (int32_t)(span * (uint32_t)(127 + th_sin256(ang)) / 254u);
        d->y = (int32_t)lane + th_sin256(ang * 3u) * 5 / 127;
        return;
    }
    if (kind == TS_RIGHT || kind == TS_LEFT || kind == TS_FLOAT) {
        int32_t p = (int32_t)th_along(b, bw + sw + tl, t, sp);
        d->x      = kind == TS_LEFT ? (int32_t)bw - p : p - (int32_t)sw;
        d->y      = (int32_t)lane + (kind == TS_FLOAT ? sway : 0);
    } else if (kind == TS_FALL || kind == TS_RISE) {
        int32_t p = (int32_t)th_along(b, bh + sh, t, sp);
        d->x      = (int32_t)col + sway;
        d->y      = kind == TS_RISE ? (int32_t)bh - p : p - (int32_t)sh;
    } else if (kind == TS_STREAK) {
        uint32_t run = bw + sw, p = th_along(b, run * 3u, t, sp);
        if (p < run) {
            d->x = (int32_t)bw - (int32_t)p;
            d->y = (int32_t)(p * bh / run) - (int32_t)sh;
        }
    } else {
        d->x = (int32_t)col;
        d->y = (int32_t)lane + (int32_t)(tri >> 3) - 2;
    }
}

// The box a copy covers (the trail included) -> x0, y0, x1, y1 (exclusive) from the widget's corner; 0 if it is not there.
TH_PATH static int th_sprite_box(const uint8_t *w, const struct th_spr *s, int32_t *b) {
    uint32_t flags = th_u16(w + 20), kind = flags & 15u, tl = flags & TS_TRAIL ? th_u16(w + 28) : 0u;
    if (s->x == -10000) {
        return 0;
    }
    b[0] = s->x - (kind == TS_RIGHT ? (int32_t)tl : 0);
    b[1] = s->y;
    b[2] = s->x + (int32_t)th_u16(w + 12) + (kind == TS_LEFT ? (int32_t)tl : 0);
    b[3] = s->y + (int32_t)th_u16(w + 14);
    return 1;
}

// A page with moving pictures is drawn layer by layer in one place: the background, then all dots (in the order of their widgets), then the
// pictures (in the order of theirs; a picture's trail fades over what is beneath it). Every change repaints the pixels it touches that way,
// so dots and pictures never cut holes in each other. Python: screentheme._motion and _sprite, drawn in that order.
#define TH_LAYER_MAX 24u
struct th_ld { // a dot that may touch the rectangle: its box on the screen, clipped to its widget's box
    int16_t  x, y, cx0, cy0, cx1, cy1;
    uint8_t  w, h, lvl;
    uint16_t col;
};
struct th_ls { // a picture copy that may touch it
    const uint8_t *w;
    int16_t        sx, sy;
    int16_t        x0, y0, x1, y1; // the only screen pixels it can change: its box (trail included) inside its widget's box
    uint8_t        sf;
};
struct th_lctx { // everything that moves and may touch a rectangle, at one step
    struct th_ld dl[TH_LAYER_MAX];
    struct th_ls sl[TH_LAYER_MAX];
    uint32_t     nd, ns;
};
static struct th_lctx        th_lbuf;     // the one in use (never two at once)
static const struct th_lctx *th_lc;       // set while text is drawn over the layers

static inline __attribute__((always_inline)) uint32_t th_load32(const uint8_t *p) { // at any address: the processor can
    uint32_t v;
    __builtin_memcpy(&v, p, 4);
    return v;
}
static inline __attribute__((always_inline)) uint32_t th_photo_at(const uint8_t *p) {
    uint16_t v;
    __builtin_memcpy(&v, p, 2);
    return __builtin_bswap16(v);
}

// Pixels from..to of row y: the photo of the backdrop with picture copy s on it. Nearly all of its pixels are solid (counted: 97 to 100 %), and the photo
// is not read beneath those. -> 0: not for this one (its trail is in this row).
TH_PATH_HOT static int th_row_solid(const struct th_ls *s, int32_t from, int32_t to, int32_t y, uint16_t *out) {
    const uint8_t *w  = s->w;
    uint32_t       sw = th_u16(w + 12), flags = th_u16(w + 20);
    const uint8_t *pal  = th_img + (th_u16(w + 16) | (uint32_t)th_u16(w + 18) << 16), *back = th_back.pic + 2u * ((uint32_t)y * TH_W + (uint32_t)from);
    int32_t        left = (int32_t)th_u16(w + 4) + s->sx, dy = y - (int32_t)th_u16(w + 6) - s->sy;
    if (flags & TS_TRAIL && (uint32_t)dy - w[27] < 2u) {
        return 0;
    }
    int32_t a = s->x0 > left ? s->x0 : left, b = s->x1 < left + (int32_t)sw ? s->x1 : left + (int32_t)sw;
    a = a > from ? a : from;
    b = b < to ? b : to;
    if (a >= b) {
        return 0;
    }
    const uint8_t *px = pal + TH_FINE_PAL + ((uint32_t)s->sf * th_u16(w + 14) + (uint32_t)dy) * sw + (uint32_t)(a - left);
    int32_t        way = 1;
    if ((flags & 15u) == TS_LEFT) { // mirrored
        px  = px - (a - left) + ((int32_t)sw - 1 - (a - left));
        way = -1;
    }
    for (int32_t x = from; x < a; x++, back += 2) {
        *out++ = (uint16_t)th_photo_at(back);
    }
    for (int32_t x = a; x < b; x++, px += way, back += 2, out++) {
        uint32_t i = *px;
        if (!i) {
            *out = (uint16_t)th_photo_at(back);
            continue;
        }
        uint32_t c = th_load32(pal + 4u * i), l = c >> 16 & 0xFFu;
        if (l < 16u) { // as in th_layer_row
            uint32_t under = th_photo_at(back);
            c     = (c << 16 | (c & 0xFFFFu)) & 0x07E0F81Fu;
            under = (under | under << 16) & 0x07E0F81Fu;
            c     = (under * (16u - l) + c * l + 0x01004008u) >> 4 & 0x07E0F81Fu;
            c |= c >> 16;
        }
        *out = (uint16_t)c;
    }
    for (int32_t x = b; x < to; x++, back += 2) {
        *out++ = (uint16_t)th_photo_at(back);
    }
    return 1;
}

TH_PIX_MORE TH_OUT static void th_layer_row(const struct th_lctx *lc, uint32_t X, uint32_t Y, uint32_t len, uint16_t *out) { // len pixels of all the layers
    int32_t             from = (int32_t)X, to = from + (int32_t)len, y = (int32_t)Y;
    const struct th_ls *s = lc->sl, *last = s + lc->ns;
    int                 solid = th_back.kind == TB_PHOTO && TH_OPT(TO_SOLID); // read the photo only where the lowest picture lets it through
    for (const struct th_ld *d = lc->dl, *end = d + lc->nd; solid && d < end; d++) { // the dots lie between them: apart
        int32_t a = d->x > d->cx0 ? d->x : d->cx0, b = d->x + d->w < d->cx1 ? d->x + d->w : d->cx1;
        if (y < d->cy0 || y >= d->cy1 || y < d->y || y >= d->y + d->h || a >= to || b <= from || a >= b) {
            continue;
        }
        int32_t cut = a > from ? a : b;
        if (cut < to) {
            th_layer_row(lc, X, Y, (uint32_t)(cut - from), out);
            th_layer_row(lc, (uint32_t)cut, Y, (uint32_t)(to - cut), out + (cut - from));
            return;
        }
        solid = 0;
    }
    if (solid) {
        while (s < last && (y < s->y0 || y >= s->y1 || s->x0 >= to || s->x1 <= from)) {
            s++;
        }
        if (s < last && TH_VIA(th_row_solid)(s, from, to, y, out)) {
            s++;
        } else {
            solid = 0;
        }
    }
    if (!solid) {
        s = lc->sl;
        th_back_row(X, Y, len, out);
    }
    for (const struct th_ld *d = lc->dl, *end = d + (solid ? 0u : lc->nd); d < end; d++) {
        int32_t a = d->x > d->cx0 ? d->x : d->cx0, b = d->x + d->w < d->cx1 ? d->x + d->w : d->cx1, dy = y - d->y;
        if (y < d->cy0 || y >= d->cy1 || dy < 0 || dy >= d->h) {
            continue;
        }
        a = a > from ? a : from;
        b = b < to ? b : to;
        for (; a < b; a++) {
            int32_t  dx = a - d->x;
            uint32_t l  = d->lvl;
            if (d->w > 2u && (dx == 0 || dx == d->w - 1) && (dy == 0 || dy == d->h - 1)) {
                l >>= 2;
            }
            if (l) { // a dot lies on the backdrop, not on the dots before it
                out[a - from] = TH_VIA(th_blend)(lc->nd > 1u ? TH_VIA(th_back_at)((uint32_t)a, Y) : out[a - from], d->col, l, 8u);
            }
        }
    }
    for (; s < last; s++) {
        int32_t a = s->x0 > from ? s->x0 : from, b = s->x1 < to ? s->x1 : to;
        if (y < s->y0 || y >= s->y1 || a >= b) {
            continue;
        }
        const uint8_t *w  = s->w;
        uint32_t       sw = th_u16(w + 12), flags = th_u16(w + 20), kind = flags & 15u, tl = flags & TS_TRAIL ? th_u16(w + 28) : 0u;
        const uint8_t *pic  = th_img + (th_u16(w + 16) | (uint32_t)th_u16(w + 18) << 16);
        int32_t        left = (int32_t)th_u16(w + 4) + s->sx, dy = y - (int32_t)th_u16(w + 6) - s->sy; // dy is inside the picture: th_sprite_box
        const uint8_t *px = pic + TH_FINE_PAL + ((uint32_t)s->sf * th_u16(w + 14) + (uint32_t)dy) * sw;
        if (tl && (uint32_t)dy - w[27] < 2u) { // the trail, beside the picture
            uint16_t glow = th_u16(pic + TH_FINE_PAL - 4u);
            for (int32_t k = a; k < b; k++) {
                int32_t d = kind == TS_RIGHT ? left - k : k - left - ((int32_t)sw - 1);
                if (d >= 1 && d <= (int32_t)tl) {
                    out[k - from] = TH_VIA(th_blend)(out[k - from], glow, 8u - (uint32_t)(d - 1) * 8u / tl, 8u);
                }
            }
        }
        a = a > left ? a : left;
        b = b < left + (int32_t)sw ? b : left + (int32_t)sw;
        uint32_t  sx = (uint32_t)(a - left);
        uint16_t *o  = out + (a - from), *oe = out + (b - from);
        int32_t   way = 1;
        if (kind == TS_LEFT) { // mirrored
            sx  = sw - 1u - sx;
            way = -1;
        }
        for (px += sx; o < oe; o++, px += way) {
            if (!*px) {
                continue;
            }
            const uint8_t *c   = pic + 4u * *px;
            uint32_t       top = c[0] | (uint32_t)c[1] << 8, l = c[2];
            if (l < 16u) { // th_blend(*o, top, l, 16), the three colours at once: green goes to the upper half, so none runs into the next
                uint32_t under = *o;
                top   = (top | top << 16) & 0x07E0F81Fu;
                under = (under | under << 16) & 0x07E0F81Fu;
                top   = (under * (16u - l) + top * l + 0x01004008u) >> 4 & 0x07E0F81Fu;
                top |= top >> 16;
            }
            *o = (uint16_t)top;
        }
    }
}

static uint32_t th_motion_at; // the step that is on the screen
static uint32_t th_motion_off; // milliseconds that do not count for the motion: the display was off (th_motion_resume)
TH_CODE __attribute__((unused)) static void th_motion_resume(uint32_t ms) { // go on from the step that is on the screen
    th_motion_off = ms - th_motion_at * TH_MOTION_MS;
}

TH_PATH static void th_under_row(uint32_t x, uint32_t y, uint32_t n, uint16_t *out) {
    if (th_lc) {
        th_layer_row(th_lc, x, y, n, out);
    } else {
        th_back_row(x, y, n, out);
    }
}

// Draws a text widget's text (see-through or not) with the left edge placed by its alignment; gives back where and how large it is.
TH_PATH static void th_layer_gather(uint8_t page, uint32_t t, int32_t x0, int32_t y0, int32_t x1, int32_t y1);

// The clock's characters on the screen. A tick sends only those that changed: the others are not touched, so nothing over a moving
// picture is mixed and sent again for them. th_same is set only for that one paint.
static char        th_clock[12];
static uint32_t    th_clock_key; // widget index + 1 and colours of th_clock, 0 = none
static const char *th_same;

TH_PATH static void th_text_paint(const uint8_t *w, const char *text, uint16_t fg, uint16_t bg, uint32_t trans, int layer_page, uint32_t *ox, uint32_t *otw, uint32_t *oth) {
    th_face face;
    th_face_for(&face, w[1], w[2], trans, text);
    uint32_t tw = th_text_width(&face, text), th = th_text_height(&face), x = th_u16(w + 4), y = th_u16(w + 6);
    if (w[3] == 1) {
        x = x > tw / 2u ? x - tw / 2u : 0u;
    } else if (w[3] == 2) {
        x = x > tw ? x - tw : 0u;
    }
    uint16_t shade[16];
    th_shades(&face, fg, bg, shade);
    if (layer_page >= 0) { // drawn over whatever moves behind it
        th_lc = &th_lbuf;
    }
    const char *old = th_same && th_text_width(&face, th_same) == tw ? th_same : 0; // another width: everything moved
    uint32_t    cx = x, was = x;
    for (const char *c = text; *c; c++) {
        if (!(old && *old == *c && was == cx)) {
            if (layer_page >= 0) { // letter by letter: a whole line can have more behind it than the list holds
                th_layer_gather((uint8_t)layer_page, th_motion_at, (int32_t)cx, (int32_t)y, (int32_t)(cx + th_char_width(&face, *c)), (int32_t)(y + th));
            }
            th_char(&face, cx, y, *c, fg, bg, shade);
        }
        if (old && *old) {
            was += th_char_width(&face, *old++);
        }
        cx += th_char_width(&face, *c);
    }
    if (layer_page >= 0) {
        th_lc = 0;
    }
    *ox  = x;
    *otw = tw;
    *oth = th;
}

// A see-through text widget (one that is drawn over the layers on a page with moving pictures).
TH_PATH static int th_is_seethrough(const uint8_t *w) {
    switch (w[0]) {
        case TW_RECT:
        case TW_BAR:
        case TW_BATTERY_ICON:
        case TW_ICON:
        case TW_PET:
        case TW_SPECTRUM:
        case TW_PARA:
        case TW_PAGE:
        case TW_BACKDROP:
        case TW_MOTION:
        case TW_SPRITE:
        case TW_CYCLE:
            return 0;
        default:
            return (th_u16(w + 20) & TF_TRANS) != 0;
    }
}

static const struct th_state *th_state_now; // the state th_draw drew last: what to write again over a repainted place

// Fills th_lbuf with what moves in the screen rectangle x0, y0, x1, y1 (exclusive) of a page at step t.
TH_PATH static void th_layer_gather(uint8_t page, uint32_t t, int32_t x0, int32_t y0, int32_t x1, int32_t y1) {
    uint32_t nd = 0, ns = 0, c = 0;
    if (!(th_dotc.ok && th_dotc.img == th_img && th_dotc.page == page && th_dotc.t == t)) { // all the dots of the page at this step, once (if they fit)
        uint32_t n = 0;
        for (uint8_t i = th_page_at[page]; i < th_page_at[page + 1u] - 1u && n <= TH_DOTC; i++) {
            const uint8_t *w = th_widget_at(i);
            for (uint32_t k = 0; w[0] == TW_MOTION && k < w[25] && n < TH_DOTC + 1u; k++, n++) {
                struct th_dot d;
                if (n < TH_DOTC) {
                    th_dot_at(w, k, t, &d);
                    th_dotc.d[n].x   = (int16_t)d.x;
                    th_dotc.d[n].y   = (int16_t)d.y;
                    th_dotc.d[n].h   = (uint16_t)d.h;
                    th_dotc.d[n].w   = (uint8_t)d.w;
                    th_dotc.d[n].lvl = (uint8_t)d.lvl;
                }
            }
        }
        th_dotc.ok   = n <= TH_DOTC ? 1u : 2u; // 2: too many, worked out one by one (not tried again at this step)
        th_dotc.img  = th_img;
        th_dotc.page = page;
        th_dotc.t    = t;
    }
    uint32_t cached = th_dotc.ok == 1u;
    for (uint8_t i = th_page_at[page]; i < th_page_at[page + 1u] - 1u; i++) {
        const uint8_t *w = th_widget_at(i);
        int32_t        bx = th_u16(w + 4), by = th_u16(w + 6), bw = th_u16(w + 8), bh = th_u16(w + 10);
        if (w[0] == TW_MOTION) {
            for (uint32_t k = 0; k < w[25] && nd < TH_LAYER_MAX; k++, c++) {
                struct th_dot d;
                if (cached) {
                    d.x   = th_dotc.d[c].x;
                    d.y   = th_dotc.d[c].y;
                    d.w   = th_dotc.d[c].w;
                    d.h   = th_dotc.d[c].h;
                    d.lvl = th_dotc.d[c].lvl;
                } else {
                    th_dot_at(w, k, t, &d);
                }
                int32_t ax = bx + d.x, ay = by + d.y;
                if (ax < x1 && ay < y1 && ax + (int32_t)d.w > x0 && ay + (int32_t)d.h > y0) {
                    th_lbuf.dl[nd] = (struct th_ld){(int16_t)ax, (int16_t)ay, (int16_t)bx, (int16_t)by, (int16_t)(bx + bw), (int16_t)(by + bh), (uint8_t)d.w, (uint8_t)d.h, (uint8_t)d.lvl, th_u16(w + ((k & 3u) == 3u && th_u16(w + 16) ? 16 : 12))};
                    nd++;
                }
            }
        } else if (w[0] == TW_SPRITE) {
            for (uint32_t k = 0; k < w[25] && ns < TH_LAYER_MAX; k++) {
                struct th_spr s;
                int32_t       b[4];
                th_sprite_at(w, k, t, &s);
                if (th_sprite_box(w, &s, b) && bx + b[0] < x1 && by + b[1] < y1 && bx + b[2] > x0 && by + b[3] > y0) {
                    th_lbuf.sl[ns].w = w;
                    th_lbuf.sl[ns].sx = (int16_t)s.x;
                    th_lbuf.sl[ns].sy = (int16_t)s.y;
                    th_lbuf.sl[ns].sf = (uint8_t)s.f;
                    th_lbuf.sl[ns].x0 = (int16_t)(b[0] > 0 ? bx + b[0] : bx);
                    th_lbuf.sl[ns].y0 = (int16_t)(b[1] > 0 ? by + b[1] : by);
                    th_lbuf.sl[ns].x1 = (int16_t)(b[2] < bw ? bx + b[2] : bx + bw);
                    th_lbuf.sl[ns].y1 = (int16_t)(b[3] < bh ? by + b[3] : by + bh);
                    ns++;
                }
            }
        }
    }
    th_lbuf.nd = nd;
    th_lbuf.ns = ns;
}

// The see-through texts on the screen that a repaint of the rectangle reaches. Their pixels are left out of the repaint and
// written by th_layer_ink alone, letters and background in one go: painting the background first made the letters blink.
#define TH_INKS 12u
struct th_inks {
    uint32_t n;
    uint8_t  widget[TH_INKS];
};

TH_PATH static void th_inks_find(struct th_inks *k, uint8_t page, int32_t x0, int32_t y0, int32_t x1, int32_t y1) {
    k->n = 0;
    if (!th_state_now) {
        return;
    }
    for (uint8_t i = th_page_at[page]; i < th_page_at[page + 1u] - 1u && k->n < TH_INKS; i++) {
        const uint8_t *w = th_widget_at(i);
        // one that reaches the screen's edge is not left out: a letter cut off there is not drawn at all
        if (!th_is_seethrough(w) || !th_drawn[i].w || (uint32_t)th_drawn[i].x + th_drawn[i].w >= TH_W || (uint32_t)th_u16(w + 6) + th_drawn[i].h > TH_H ||
            (int32_t)th_drawn[i].x >= x1 || (int32_t)(th_drawn[i].x + th_drawn[i].w) <= x0 || (int32_t)th_u16(w + 6) >= y1 ||
            (int32_t)(th_u16(w + 6) + th_drawn[i].h) <= y0) {
            continue;
        }
        char     text[TH_TEXT_MAX + 1];
        uint16_t fg, bg;
        if (!th_content(w, th_state_now, text, &fg, &bg)) {
            text[0] = 0;
        }
        if (th_hash(text, fg, bg) == th_drawn[i].hash) { // else it changed since it was drawn: th_draw writes it anew
            k->widget[k->n++] = i;
        }
    }
}

TH_PATH static int th_inked(const struct th_inks *k, int32_t x, int32_t y) {
    for (uint32_t n = 0; n < k->n; n++) {
        uint32_t i = k->widget[n];
        if ((uint32_t)x - th_drawn[i].x < th_drawn[i].w && (uint32_t)y - th_u16(th_widget_at((uint8_t)i) + 6) < th_drawn[i].h) {
            return 1;
        }
    }
    return 0;
}

// Writes those texts again, only inside the rectangle (th_lbuf holds the layers for it).
TH_PATH static void th_layer_ink(const struct th_inks *k, int32_t x0, int32_t y0, int32_t x1, int32_t y1) {
    for (uint32_t n = 0; n < k->n; n++) {
        const uint8_t *w = th_widget_at(k->widget[n]);
        char           text[TH_TEXT_MAX + 1];
        uint16_t       fg, bg;
        if (!th_content(w, th_state_now, text, &fg, &bg)) {
            text[0] = 0;
        }
        uint32_t x, tw, th;
        th_clip_x0 = (uint32_t)x0;
        th_clip_y0 = (uint32_t)y0;
        th_clip_x1 = (uint32_t)x1;
        th_clip_y1 = (uint32_t)y1;
        th_lc      = &th_lbuf;
        th_text_paint(w, text, fg, bg, 1u | TH_TEXT_HOW(th_u16(w + 20)), -1, &x, &tw, &th);
        th_lc      = 0;
        th_clip_x0 = th_clip_y0 = 0;
        th_clip_x1 = th_clip_y1 = 0xFFFFu;
    }
}

// The pixels of a repaint that th_inked or th_taken leave out, as boxes clipped to the rectangle: found once per repaint instead of
// pixel by pixel (that went through every widget of the page for every pixel). The runs drawn are exactly the same.
#ifndef TH_HOLES // (a test may make it smaller, to run the fallback)
#define TH_HOLES 16u
#endif
static struct {
    uint32_t n;
    int16_t  b[TH_HOLES][4]; // x0, y0, x1, y1 (exclusive)
} th_holes;

TH_PATH static int th_hole_add(int32_t bx0, int32_t by0, int32_t bx1, int32_t by1, int32_t x0, int32_t y0, int32_t x1, int32_t y1) {
    bx0 = bx0 > x0 ? bx0 : x0;
    by0 = by0 > y0 ? by0 : y0;
    bx1 = bx1 < x1 ? bx1 : x1;
    by1 = by1 < y1 ? by1 : y1;
    if (bx0 >= bx1 || by0 >= by1) {
        return 1;
    }
    if (th_holes.n >= TH_HOLES) {
        return 0; // too many: the caller goes pixel by pixel
    }
    int16_t *h = th_holes.b[th_holes.n++];
    h[0]       = (int16_t)bx0;
    h[1]       = (int16_t)by0;
    h[2]       = (int16_t)bx1;
    h[3]       = (int16_t)by1;
    return 1;
}

TH_PATH static int th_holes_find(const struct th_inks *k, uint8_t page, int32_t x0, int32_t y0, int32_t x1, int32_t y1) {
    th_holes.n = 0;
    for (uint32_t n = 0; n < k->n; n++) { // th_inked
        uint32_t i = k->widget[n], wy = th_u16(th_widget_at((uint8_t)i) + 6);
        if (!th_hole_add(th_drawn[i].x, (int32_t)wy, (int32_t)(th_drawn[i].x + th_drawn[i].w), (int32_t)(wy + th_drawn[i].h), x0, y0, x1, y1)) {
            return 0;
        }
    }
    for (uint8_t i = th_page_at[page]; i < th_page_at[page + 1u] - 1u; i++) { // th_taken, one pixel at a time
        uint32_t b[4];
        if (th_taken_box(i, b) && !th_hole_add((int32_t)b[0], (int32_t)b[1], (int32_t)(b[0] + b[2]), (int32_t)(b[1] + b[3]), x0, y0, x1, y1)) {
            return 0;
        }
    }
    return 1;
}

// What th_layer_move is repainting for: one moving picture on its way from one place or frame to the next, or the colour cycling. Pixels that it
// cannot have changed are on the screen already (whatever else moved there repaints them itself) and are not sent again.
static struct {
    const uint8_t *w;    // its widget; 0: repaint everything
    const int16_t *rows; // a moving picture: the first changed pixel of every row of the screen and the one after the last (th_rows_make)
} th_trim;

// Which pixels of a row a moving picture changes is the same every time round, so it is worked out once and kept (TH_ROWS): for one that stays in its
// place the pixels in which a frame differs from the one before, for the others the first and the last solid pixel of a frame.
// The memory: for each widget of the page ten words (where its rows are, or 0; a bit for each frame that is in there), then a word for each row.
#define TH_ROWS_HEAD 10u

TH_CODE TH_OUT static void th_rows_new(uint8_t page) { // forget everything: the page is drawn anew
    volatile uint32_t *m = TH_ROWS();
    uint32_t           n = th_page_at[page + 1u] - th_page_at[page], at = n * TH_ROWS_HEAD;
    th_rows_page         = 0;
    if (!m) {
        return;
    }
    for (uint32_t i = 0; i < n; i++) {
        const uint8_t *w    = th_widget_at((uint8_t)(th_page_at[page] + i));
        uint32_t       need = w[0] == TW_SPRITE ? (uint32_t)w[26] * th_u16(w + 14) : 0u, fits = need && at + need <= TH_ROWS_SIZE / 4u;
        for (uint32_t k = 0; k < TH_ROWS_HEAD; k++) {
            m[i * TH_ROWS_HEAD + k] = 0;
        }
        m[i * TH_ROWS_HEAD] = fits ? at : 0u;
        at += fits ? need : 0u;
    }
    th_rows_page = (uint8_t)(page + 1u);
}

// One row of a frame: first pixel | the one after the last << 16; none: both 0. q: the same row of another frame, to find what differs; 0: what is solid.
TH_HOT static uint32_t th_row_find(const uint8_t *p, const uint8_t *q, uint32_t n) {
    uint32_t a = 0, b = n;
    if (q) {
        while (a < b && p[a] == q[a]) {
            a++;
        }
        while (b > a && p[b - 1u] == q[b - 1u]) {
            b--;
        }
    } else {
        while (a < b && !p[a]) {
            a++;
        }
        while (b > a && !p[b - 1u]) {
            b--;
        }
    }
    return a < b ? a | b << 16 : 0u;
}

// Adds to rows what copy s of moving picture w (widget i) changes: its solid pixels and its trail, or, from = the frame before it in the same place, what differs.
TH_HOT static void th_rows_add(uint32_t i, const uint8_t *w, const struct th_spr *s, const struct th_spr *from, int16_t *rows) {
    uint32_t       sw = th_u16(w + 12), sh = th_u16(w + 14), flags = th_u16(w + 20), kind = flags & 15u, still = kind == TS_SPIN || kind == TS_BLINK;
    int32_t        bx = th_u16(w + 4), be = bx + (int32_t)th_u16(w + 8), left = bx + s->x, top = (int32_t)th_u16(w + 6) + s->y;
    uint32_t       tl = flags & TS_TRAIL ? th_u16(w + 28) : 0u, bit = 1u << (s->f & 31u);
    const uint8_t *pic  = th_img + (th_u16(w + 16) | (uint32_t)th_u16(w + 18) << 16) + TH_FINE_PAL, *px = pic + s->f * sh * sw;
    const uint8_t *old  = from ? pic + from->f * sh * sw : 0;
    volatile uint32_t *m = th_rows_page ? TH_ROWS() : 0, *head = 0;
    // kept is: a frame that follows the one before in its place, or the solid pixels of one that moves
    if (m && m[i * TH_ROWS_HEAD] && (from ? still && (from->f + 1u) % w[26] == s->f : !still)) {
        head = m + i * TH_ROWS_HEAD + 1u + s->f / 32u;
        m += m[i * TH_ROWS_HEAD] + s->f * sh;
    }
    int have = head && (*head & bit);
    for (int32_t dy = 0; dy < (int32_t)sh; dy++) {
        uint32_t r;
        if (have) {
            r = m[dy];
        } else {
            r = th_row_find(px + (uint32_t)dy * sw, old ? old + (uint32_t)dy * sw : 0, sw);
            if (head) {
                m[dy] = r;
            }
        }
        int32_t y = top + dy;
        if (y < 0 || y >= (int32_t)TH_H) {
            continue;
        }
        int32_t  a = (int32_t)(r & 0xFFFFu), b = (int32_t)(r >> 16), lo = rows[2 * y], hi = rows[2 * y + 1];
        if (r) {
            int32_t l = left + (kind == TS_LEFT ? (int32_t)sw - b : a), e = l + b - a;
            lo = l < lo ? l : lo;
            hi = e > hi ? e : hi;
        }
        if (tl && !from && (uint32_t)dy - w[27] < 2u) {
            int32_t l = kind == TS_LEFT ? left + (int32_t)sw : left - (int32_t)tl, e = l + (int32_t)tl;
            lo = l < lo ? l : lo;
            hi = e > hi ? e : hi;
        }
        rows[2 * y]     = (int16_t)(lo > bx ? lo : bx);
        rows[2 * y + 1] = (int16_t)(hi < be ? hi : be);
    }
    if (head && !have) {
        *head |= bit;
    }
}

// What copy n of moving picture w (widget i of the page) changes when it was o before; 0: it is or was not on the page.
TH_CODE TH_OUT static void th_rows_make(uint32_t i, const uint8_t *w, const struct th_spr *o, const struct th_spr *n, int16_t *rows) {
    for (uint32_t y = 0; y < TH_H; y++) {
        ((volatile int16_t *)rows)[2u * y] = (int16_t)TH_W;
        ((volatile int16_t *)rows)[2u * y + 1u] = 0;
    }
    if (o && n && o->x == n->x && o->y == n->y && TH_OPT(TO_CHANGED)) {
        th_rows_add(i, w, n, o, rows);
        return;
    }
    if (o) {
        th_rows_add(i, w, o, 0, rows);
    }
    if (n) {
        th_rows_add(i, w, n, 0, rows);
    }
}

// Narrows a..b to the pixels of row y that may have changed (th_trim); 0: none.
TH_PATH_HOT static int th_trim_row(int32_t y, int32_t *a, int32_t *b) {
    const uint8_t *w = th_trim.w;
    int32_t        lo, hi;
    if (!w) {
        return *b > *a;
    }
    if (w[0] == TW_CYCLE) {
        if (th_back.kind != TB_PICTURE) {
            return 0;
        }
        const uint8_t *px = th_back.pic + 512u + (uint32_t)y * TH_W;
        uint32_t       first = th_cyc_first, all = (uint32_t)th_cyc_n * th_cyc_g;
        lo = *a;
        hi = *b;
        while (lo < hi && px[lo] - first >= all) {
            lo++;
        }
        while (hi > lo && px[hi - 1] - first >= all) {
            hi--;
        }
    } else {
        lo = th_trim.rows[2 * y];
        hi = th_trim.rows[2 * y + 1];
    }
    *a = lo > *a ? lo : *a;
    *b = hi < *b ? hi : *b;
    return *a < *b;
}

// Sends a rectangle without holes. With th_trim: only what may have changed, as bands of rows; a band goes on as long as that sends
// fewer needless pixels than a new window costs.
static uint8_t  th_step, th_stopped; // 1: a step that may end early is being drawn; it did
static uint16_t th_unpolled;
TH_PATH_HOT static void th_rect_paint(int32_t x0, int32_t y0, int32_t x1, int32_t y1) {
    for (int32_t y = y0; y < y1 && !th_stopped;) {
        int32_t a = x0, b = x1, e = y + 1;
        PERF_T0();
        if (!th_trim.w) {
            e = y1;
        } else if (!th_trim_row(y, &a, &b)) {
            y++;
            PERF_PART(PP_SEARCH);
            continue;
        } else {
            for (; e < y1; e++) {
                int32_t c = x0, d = x1;
                if (!th_trim_row(e, &c, &d)) {
                    break;
                }
                int32_t na = c < a ? c : a, nb = d > b ? d : b;
                if (((nb - na) - (b - a)) * (e - y) + (nb - na) - (d - c) > TH_WINDOW_COST) {
                    break;
                }
                a = na;
                b = nb;
            }
        }
        PERF_PART(PP_SEARCH);
        TH_WINDOW((uint32_t)a, (uint32_t)y, (uint32_t)(b - a), (uint32_t)(e - y));
        for (; y < e && !th_stopped; y++) {
            uint16_t row[TH_SPAN];
            for (int32_t x = a, n; x < b; x += n) {
                n = b - x < (int32_t)TH_SPAN ? b - x : (int32_t)TH_SPAN;
                PERF_T0();
                th_layer_row(&th_lbuf, (uint32_t)x, (uint32_t)y, (uint32_t)n, row);
                PERF_PART(PP_MIX);
                TH_PUTS(row, (uint32_t)n);
            }
            th_unpolled = (uint16_t)(th_unpolled + (uint32_t)(b - a));
            if (th_unpolled >= TH_POLL_PIXELS) {
                th_unpolled = 0;
                TH_POLL();
                th_stopped = th_step && TH_STOP();
            }
        }
        TH_END();
    }
}

// The rectangle outside every hole. Between the rows where a hole starts or ends the same runs stay free, so each run is one rectangle.
TH_PATH static void th_holes_paint(int32_t x0, int32_t y0, int32_t x1, int32_t y1) {
    for (int32_t y = y0, ye; y < y1; y = ye) {
        ye = y1;
        for (uint32_t n = 0; n < th_holes.n; n++) {
            const int16_t *h = th_holes.b[n];
            ye = h[1] > y && h[1] < ye ? h[1] : ye;
            ye = h[3] > y && h[3] < ye ? h[3] : ye;
        }
        int32_t x = x0;
        while (x < x1) {
            for (uint32_t moved = 1; moved;) { // past the holes that hold x (one may end inside another)
                moved = 0;
                for (uint32_t n = 0; n < th_holes.n; n++) {
                    const int16_t *h = th_holes.b[n];
                    if (y >= h[1] && y < h[3] && x >= h[0] && x < h[2]) {
                        x     = h[2];
                        moved = 1;
                    }
                }
            }
            if (x >= x1) {
                break;
            }
            int32_t end = x1; // up to the nearest hole that starts after x on these rows
            for (uint32_t n = 0; n < th_holes.n; n++) {
                const int16_t *h = th_holes.b[n];
                if (y >= h[1] && y < h[3] && h[0] > x && h[0] < end) {
                    end = h[0];
                }
            }
            th_rect_paint(x, y, end, ye);
            x = end;
        }
    }
}

// Repaints the screen rectangle x0, y0, x1, y1 (exclusive) of a page with moving pictures as it is at step t, except where other widgets draw.
TH_PATH static void th_layer_paint(uint8_t page, uint32_t t, int32_t x0, int32_t y0, int32_t x1, int32_t y1) {
    x0 = x0 < 0 ? 0 : x0;
    y0 = y0 < 0 ? 0 : y0;
    x1 = x1 > (int32_t)TH_W ? (int32_t)TH_W : x1;
    y1 = y1 > (int32_t)TH_H ? (int32_t)TH_H : y1;
    if (x0 >= x1 || y0 >= y1 || th_stopped) {
        return;
    }
    if (th_trim.w) { // the box around what may have changed
        PERF_T0();
        int32_t lo = x1, hi = x0, top = y1, bottom = y0;
        for (int32_t y = y0; y < y1; y++) {
            int32_t a = x0, b = x1;
            if (th_trim_row(y, &a, &b)) {
                lo     = a < lo ? a : lo;
                hi     = b > hi ? b : hi;
                top    = y < top ? y : top;
                bottom = y + 1;
            }
        }
        PERF_PART(PP_SEARCH);
        if (lo >= hi) {
            return;
        }
        x0 = lo;
        x1 = hi;
        y0 = top;
        y1 = bottom;
    }
    PERF_T0();
    th_layer_gather(page, t, x0, y0, x1, y1);
    th_skip_text = 1;
    int taken    = th_taken(page, (uint32_t)x0, (uint32_t)y0, (uint32_t)(x1 - x0), (uint32_t)(y1 - y0));
    struct th_inks inks;
    th_inks_find(&inks, page, x0, y0, x1, y1);
    PERF_PART(PP_COLLECT);
    if (!taken && !inks.n) {
        th_rect_paint(x0, y0, x1, y1);
    } else if (th_holes_find(&inks, page, x0, y0, x1, y1)) {
        th_holes_paint(x0, y0, x1, y1);
    } else {
        for (int32_t y = y0; y < y1; y++) { // runs of pixels that no other widget draws over
            int32_t x = x0;
            while (x < x1) {
                while (x < x1 && (th_inked(&inks, x, y) || th_taken(page, (uint32_t)x, (uint32_t)y, 1, 1))) {
                    x++;
                }
                int32_t from = x;
                while (x < x1 && !th_inked(&inks, x, y) && !th_taken(page, (uint32_t)x, (uint32_t)y, 1, 1)) {
                    x++;
                }
                if (x > from) {
                    th_rect_paint(from, y, x, y + 1);
                }
            }
        }
    }
    th_skip_text = 0;
    if (!th_stopped) {
        PERF_TEXT0();
        th_layer_ink(&inks, x0, y0, x1, y1);
        PERF_TEXT();
    }
}

// Moves everything that moves on a page with moving pictures from step was to step t (fresh = 1: nothing of it is on the screen yet).
TH_PATH static void th_layer_move(uint8_t page, uint32_t t, uint32_t was, int fresh) {
    int16_t rows[2u * TH_H];
    if (fresh) {
        th_rows_new(page);
    }
    th_trim.rows = rows;
    for (uint8_t i = th_page_at[page]; i < th_page_at[page + 1u] - 1u; i++) { // the colours go round first: everything else is drawn with them
        const uint8_t *w = th_widget_at(i);
        if (w[0] == TW_CYCLE) {
            uint8_t sh = (uint8_t)(((t * w[31]) >> 5) % th_u16(w + 14));
            th_cyc_shift = sh; // th_set_page has just put it to 0
            if (fresh || sh != th_cyc_shown) {
                th_cyc_shown = sh;
                th_trim.w    = fresh ? 0 : w;
                th_layer_paint(page, t, th_u16(w + 4), th_u16(w + 6), (int32_t)(th_u16(w + 4) + th_u16(w + 8)), (int32_t)(th_u16(w + 6) + th_u16(w + 10)));
                th_trim.w = 0;
            }
        }
    }
    for (uint8_t i = th_page_at[page]; i < th_page_at[page + 1u] - 1u; i++) {
        const uint8_t *w = th_widget_at(i);
        int32_t        bx = th_u16(w + 4), by = th_u16(w + 6);
        if (w[0] == TW_MOTION) {
            for (uint32_t k = 0; k < w[25]; k++) {
                struct th_dot n, o;
                th_dot_at(w, k, t, &n);
                th_dot_at(w, k, was, &o);
                if (fresh) {
                    th_layer_paint(page, t, bx + n.x, by + n.y, bx + n.x + (int32_t)n.w, by + n.y + (int32_t)n.h);
                } else if (o.x != n.x || o.y != n.y || o.lvl != n.lvl) {
                    th_layer_paint(page, t, bx + o.x, by + o.y, bx + o.x + (int32_t)o.w, by + o.y + (int32_t)o.h);
                    th_layer_paint(page, t, bx + n.x, by + n.y, bx + n.x + (int32_t)n.w, by + n.y + (int32_t)n.h);
                }
            }
        } else if (w[0] == TW_SPRITE) {
            for (uint32_t k = 0; k < w[25]; k++) {
                struct th_spr n, o;
                int32_t       bn[4], bo[4];
                th_sprite_at(w, k, t, &n);
                th_sprite_at(w, k, was, &o);
                int hn = th_sprite_box(w, &n, bn), ho = !fresh && th_sprite_box(w, &o, bo);
                if (!fresh && o.x == n.x && o.y == n.y && o.f == n.f) {
                    continue;
                }
                th_trim.w  = fresh ? 0 : w;
                if (!fresh) {
                    th_rows_make(i - th_page_at[page], w, ho ? &o : 0, hn ? &n : 0, rows);
                }
                if (hn && ho && bn[0] - bo[2] < 8 && bo[0] - bn[2] < 8 && bn[1] - bo[3] < 8 && bo[1] - bn[3] < 8) { // near: one repaint of both places
                    th_layer_paint(page, t, bx + (bn[0] < bo[0] ? bn[0] : bo[0]), by + (bn[1] < bo[1] ? bn[1] : bo[1]), bx + (bn[2] > bo[2] ? bn[2] : bo[2]),
                                   by + (bn[3] > bo[3] ? bn[3] : bo[3]));
                    th_trim.w = 0;
                    continue;
                }
                if (ho) {
                    th_layer_paint(page, t, bx + bo[0], by + bo[1], bx + bo[2], by + bo[3]);
                }
                if (hn) {
                    th_layer_paint(page, t, bx + bn[0], by + bn[1], bx + bn[2], by + bn[3]);
                }
                th_trim.w = 0;
            }
        }
        TH_POLL();
        if (th_step && (th_stopped || TH_STOP())) {
            th_stopped = 1;
            break;
        }
    }
    th_trim.rows = 0;
}

// Whether anything moves on a page (dots, pictures or colours): then its see-through text is mixed with what is behind it.
TH_CODE static int th_has_motion(uint8_t page) {
#ifdef TH_FILM
    if (fm.face) {
        return 0; // the widgets alone
    }
#endif
    for (uint8_t i = th_page_at[page]; i < th_page_at[page + 1u] - 1u; i++) {
        uint8_t t = th_widget_at(i)[0];
        if (t == TW_MOTION || t == TW_SPRITE || t == TW_CYCLE) {
            return 1;
        }
    }
    return 0;
}

// Moves what moves on a theme page on to time ms (fresh = 1: none is on the screen yet). -> 1: TH_STOP ended it early, the page must be drawn anew.
TH_CODE static int th_motion(uint8_t page, uint32_t ms, int fresh) {
    uint32_t t = (ms - th_motion_off) / TH_MOTION_MS, was = th_motion_at;
    if (page >= th_pages || (!fresh && t == was)) {
        return 0;
    }
#ifdef TH_FILM
    if (FM_OK() && fm_of(page) && (fm.face || !FM_ASIDE())) {
        return 0; // fm_refresh does it all
    }
#endif
    th_motion_at = t;
    int stopped  = 0;
    if (th_has_motion(page)) {
        th_set_page(page);
        th_step = !fresh;
        uint8_t held = TH_HOLD();
        TH_VIA(th_layer_move)(page, t, fresh ? t : was, fresh);
        TH_FREE(held);
        stopped = th_stopped;
        th_step = th_stopped = 0;
    }
    return stopped;
}

#ifdef TH_LOOKS
TH_CODE static void th_draw(const struct th_state *s, uint8_t page, int all);
#ifdef ML_BASE
#include "mill.h"
#endif
#include "looks.h"
#endif
#ifdef TH_FILM
#include "film.h"
#endif

// Draws the widgets whose content changed (all of them after th_use or with all = 1). The caller fills the
// screen with the theme's background first when all = 1.
TH_CODE static void th_draw(const struct th_state *s, uint8_t page, int all) {
    if (page >= th_pages && page - th_pages < th_nb) { // a built-in page: draw page 0 of its own image
        struct th_ctx c;
        uint8_t       nb = th_nb;
#ifdef TH_LOOKS
        const uint8_t *sys  = th_sys, *own = th_builtin_img(th_bk[page - th_pages]);
        uint32_t       look = lk_of(own);
        if (look) {
            th_sys  = th_lookfont;
            lk_page = 1;
        }
#endif
        th_ctx_save(&c);
        th_ctx_load(th_builtin_img(th_bk[page - th_pages]));
        th_nb = 0;
        th_draw(s, 0, all);
        th_nb = nb;
        th_ctx_restore(&c);
#ifdef TH_LOOKS
        th_sys  = sys;
        lk_page = 0;
#endif
        return;
    }
    if (page >= th_pages) {
        page = 0;
    }
#ifdef ML_BASE
    if (ml_is(page)) {
        uint8_t held = ML_HOLD();
        ml_draw(s, all);
        ML_FREE(held);
        return;
    }
#endif
#ifdef TH_FILM
    if (!fm.face && FM_OK() && fm_of(page)) {
        if (all || FM_ASIDE()) { // drawn as on any page, over the film as it is; the next step brings the rest
            fm.stale = 1;
            fm_all();
        } else {
            if (!fm.stale) {
                fm_widgets(s, page, 0);
            }
            return;
        }
    }
#endif
    th_set_page(page);
    th_state_now = s;
#ifdef TH_LOOKS
    if (th_back.kind == TB_MADE && lk_lits(page) != lk_lit) {
        lk_relight(page);
    }
#endif
    if (all) {
        th_motion_at = (s->ms - th_motion_off) / TH_MOTION_MS; // the text is drawn over what moves at this step
    }
    if (th_cyc_n) { // and over the colours of that step
        for (uint8_t i = th_page_at[page]; i < th_page_at[page + 1u] - 1u; i++) {
            const uint8_t *cw = th_widget_at(i);
            if (cw[0] == TW_CYCLE) {
                th_cyc_shift = (uint8_t)(((th_motion_at * cw[31]) >> 5) % th_u16(cw + 14));
            }
        }
    }
    for (uint8_t i = th_page_at[page]; i < th_page_at[page + 1u] - 1u; i++) {
        const uint8_t *w = th_widget_at(i);
        uint32_t       hash;
        if (all) {
            th_drawn[i].hash = 0;
            th_drawn[i].w    = 0;
        }
        if (w[0] == TW_BACKDROP || w[0] == TW_MOTION || w[0] == TW_SPRITE || w[0] == TW_CYCLE || w[0] == TW_PARTS || w[0] == TW_SCENE) {
            continue;
        }
#ifdef TH_LOOKS
        if (w[0] == TW_PANEL) {
            continue; // it is part of the backdrop
        }
        if (w[0] == TW_RING) {
            lk_ring(w, s, 1, &hash);
            if (hash != th_drawn[i].hash) {
                lk_ring(w, s, 0, &hash);
                th_drawn[i].hash = hash;
            }
            continue;
        }
#endif
        if (w[0] == TW_RECT) {
            uint16_t col = th_u16(w + 12);
            int      vis = th_animate(w, s->ms, &col);
            hash         = (uint32_t)col << 1 | (uint32_t)vis | 0x10000u;
            if (hash != th_drawn[i].hash) {
                uint32_t x = th_u16(w + 4), y = th_u16(w + 6), rw = th_u16(w + 8), rh = th_u16(w + 10);
                if (x < TH_W && y < TH_H) {
                    if (vis) {
                        TH_FILL(x, y, x + rw > TH_W ? TH_W - x : rw, y + rh > TH_H ? TH_H - y : rh, col);
                    } else {
                        th_back_rect(x, y, rw, rh);
                    }
                }
                th_drawn[i].hash = hash;
            }
            continue;
        }
        if (w[0] == TW_PARA) {
            if (all) {
                th_para(w); // it never changes
            }
            continue;
        }
        if (w[0] == TW_SPECTRUM) {
            th_spectrum(w, i, s->ms);
            continue;
        }
        if (w[0] == TW_BAR) {
            th_bar(w, s, 1, &hash);
            if (hash != th_drawn[i].hash) {
                th_bar(w, s, 0, &hash);
                th_drawn[i].hash = hash;
            }
            continue;
        }
        if (w[0] == TW_PET) {
            th_pet(w, s, 1, &hash);
            if (hash != th_drawn[i].hash) {
                th_pet(w, s, 0, &hash);
                th_drawn[i].hash = hash;
            }
            continue;
        }
        if (w[0] == TW_ICON) {
            th_icon(w, s, 1, &hash);
            if (hash != th_drawn[i].hash) {
                th_icon(w, s, 0, &hash);
                th_drawn[i].hash = hash;
            }
            continue;
        }
        if (w[0] == TW_BATTERY_ICON) {
            th_battery_icon(w, s, 1, &hash);
            if (hash != th_drawn[i].hash) {
                th_battery_icon(w, s, 0, &hash);
                th_drawn[i].hash = hash;
            }
            continue;
        }
        char     text[TH_TEXT_MAX + 1];
        uint16_t fg, bg;
        int      shown = th_content(w, s, text, &fg, &bg);
        if (!shown) {
            text[0] = 0;
        }
        hash = th_hash(text, fg, bg);
        if (hash == th_drawn[i].hash) {
            continue;
        }
        uint32_t trans = (th_u16(w + 20) & TF_TRANS) != 0, x, tw, th, y = th_u16(w + 6);
        int      layered = trans && th_has_motion(page) ? (int)page : -1; // over what moves: drawn with them beneath
        uint32_t key = (uint32_t)(i + 1u) << 24 ^ (uint32_t)fg << 8 ^ bg;
        th_same      = w[0] == TW_TIME && th_drawn[i].hash && key == th_clock_key ? th_clock : 0; // hash 0: not on the screen
        th_text_paint(w, text, fg, bg, TH_TEXT_HOW(th_u16(w + 20)), layered, &x, &tw, &th);
        th_same = 0;
        if (w[0] == TW_TIME) {
            uint32_t n = 0;
            while (n < sizeof th_clock - 1u && text[n]) {
                th_clock[n] = text[n];
                n++;
            }
            th_clock[n]  = 0;
            th_clock_key = text[n] ? 0 : key;
        }
        // What the old text covered and the new one does not: the widget's background.
        uint32_t ox = th_drawn[i].x, ow = th_drawn[i].w, oh = th_drawn[i].h;
        uint16_t clear = th_u16(w + 14);
        if (ow) {
        uint32_t back_erase = (th_u16(w + 20) & (TF_TRANS | TF_BACKERASE)) != 0;
#define TH_CLEAR(cx, cy, cw, ch) (layered >= 0 ? th_layer_paint(page, th_motion_at, (int32_t)(cx), (int32_t)(cy), (int32_t)((cx) + (cw)), (int32_t)((cy) + (ch))) : back_erase ? th_back_rect((cx), (cy), (cw), (ch)) : TH_FILL((cx), (cy), (cw), (ch), clear))
            if (ox < x) {
                uint32_t e = ox + ow < x ? ox + ow : x;
                TH_CLEAR(ox, y, e - ox, oh);
            }
            if (ox + ow > x + tw) {
                uint32_t b = ox > x + tw ? ox : x + tw;
                TH_CLEAR(b, y, ox + ow - b, oh);
            }
            if (oh > th && tw && x < TH_W) {
                uint32_t e = x + tw > TH_W ? TH_W - x : tw; // a text may be longer than the screen is wide
                TH_CLEAR(x, y + th, e, oh - th);
            }
        }
        if (x + tw > TH_W) {
            tw = x < TH_W ? TH_W - x : 0u;
        }
        th_drawn[i].x    = (uint16_t)x;
        th_drawn[i].w    = (uint16_t)tw;
        th_drawn[i].h    = (uint16_t)(y + th > TH_H ? (y < TH_H ? TH_H - y : 0u) : th);
        th_drawn[i].hash = hash;
    }
    if (all) {
        th_motion(page, s->ms, 1);
    }
}
