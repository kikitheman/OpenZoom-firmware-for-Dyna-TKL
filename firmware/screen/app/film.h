// SPDX-License-Identifier: GPL-3.0-or-later
// Films (format OZF1, docs/screen-films.md) as the background of a theme page, with live parts on top: part of theme.h (TH_FILM), shared with the PC
// tests (test/film_host.c). tools/film/pack.c makes them.
//
// A picture is stored in the panel's own order (snap.h): line 0 is x = 319, 172 pixels a line; four lines are a strip, 43 blocks of 4 x 4. For every
// strip that changes a picture of the film says how each block comes about, in runs: a header byte, then what the run needs.
//
// What is kept in the PSRAM: the film's picture as it is now (FM_FILM); all other widgets of the page, drawn once on black and once on white
// (FM_BLACK, FM_WHITE); and what follows from those two, for each line the runs that are not see-through (FM_OVER). They are drawn again only when a
// widget changes. A step unpacks a strip in the RAM, keeps it, lays the moving dots and pictures over it, then the widgets, and sends it while the
// next one is made. It follows the refresh of the panel down the lines (FM_PACE), so nothing tears.
//
// Before including, define: PA_ST (a struct pa_state in slow memory), FM_PIC(i) (picture i as volatile uint16_t *, 0 to 2, 5 and 6), FM_OVER (320 x 176 words), FM_OK() (that memory works),
// FM_FAST / FM_TAB / FM_DATA (where the inner code, its tables and its buffers go), FM_NEED() (they are there), FM_INTO(i) and FM_INTO_END() (TH_FILL
// and TH_WINDOW draw into picture i only), FM_SPAN(a, b) (the columns a to b (exclusive) they reached since), FM_ASIDE() (drawing goes somewhere
// else than to the display), FM_BEGIN(), FM_LINE(l), FM_SEND(p), FM_END() (the display: a stream, where it goes on, a strip of 344 words),
// FM_PACE(l) (waits until line l may be written), FM_POLL(), and if the film shall go on while a changed widget is being drawn: FM_BETWEEN(), called often
// then, which calls fm_refresh when it is time (fm.between, fm.inside).
#pragma once
#define FM_MAGIC 0x31465A4FUL // "OZF1"
#define FM_ROW 172u
#define FM_STRIPS 80u
#define FM_BLOCKS 43u
#define FM_STRIP_WORDS 344u
#define FM_SLOT 176u       // words a line has in FM_OVER
#define FM_DOTS 64u
#define FM_PICS 8u
#define FM_HEAD 32u
#define FM_BOOK 1024u
#define FM_NEAR 88u  // as many as there is room for
#define FM_PARTS 6u
#define FM_FRAMES_MAX 9000u
#define FM_MASK 0x07E0F81Fu
#ifndef FM_SPENT
#define FM_SPENT(what, n) ((void)0) // the tests count pixels: 0 mixed, 1 stored, 2 moved or partly there, 3 strips of ground
#endif
#define FM_TICKS 60u       // steps a second of what moves on a page with a film
#ifndef FM_BETWEEN
#define FM_BETWEEN() ((void)0)
#endif
enum { FM_FILM, FM_BLACK, FM_WHITE, FM_STILL = 5, FM_BAKED }; // pictures, see FM_PIC (what is left between them is FM_OVER's)
enum { FK_KEPT, FK_STILL, FK_MOVED, FK_PLAIN, FK_NEWRAW, FK_NEWCODE, FK_OLDRAW, FK_OLDCODE, FK_OLDWIDE, FK_HALVES, FK_EXACT };

static struct {
    uint32_t strip[2][FM_STRIP_WORDS];
    uint32_t pair[256];
    uint32_t book[FM_NEAR]; // the first shapes of the book, the most used ones
} fmr FM_DATA;

// ---------------------------------------------------------------- checking

TH_CODE static int fm_ok(const uint8_t *f, uint32_t size) { // the film's own offsets; what a picture says is checked while it is unpacked
    if (size < FM_HEAD || th_u32(f) != FM_MAGIC) {
        return 0;
    }
    uint32_t all = th_u32(f + 4), n = th_u16(f + 12), still = th_u32(f + 16), book = th_u32(f + 20), table = th_u32(f + 24);
    if (all > size || (all & 3u) || th_u16(f + 8) != TH_W || th_u16(f + 10) != TH_H || !n || n > FM_FRAMES_MAX || !f[14] || f[14] > 60u || ((still | book | table) & 3u) ||
        still < FM_HEAD || still > all || all - still < TH_PHOTO || book < FM_HEAD || book > all || all - book < FM_BOOK || table < FM_HEAD || table > all ||
        (all - table) / 4u < n + 2u) {
        return 0;
    }
    uint32_t was = FM_HEAD;
    for (uint32_t i = 0; i < n + 2u; i++) {
        uint32_t at = th_u32(f + table + 4u * i);
        if (at < was || at > all || (i && at - was < FM_BITS)) {
            return 0;
        }
        was = at;
    }
    return 1;
}

TH_CODE static const uint8_t *fm_of(uint8_t page) { // the film of a page of the theme, or 0. Of several: the one for this weather (alt, alt2: a bit each), else the first
    const uint8_t *film = 0;
    for (uint8_t i = th_page_at[page]; i < th_page_at[page + 1u] - 1u; i++) {
        const uint8_t *w = th_widget_at(i);
        if (w[0] == TW_BACKDROP) {
            if (th_u16(w + 20) != TB_FILM) {
                return film;
            }
            if (!film || (th_wsize == 32u && th_u32(w + 16) >> fm.sky & 1u)) {
                film = th_img + th_u32(w + 4);
            }
        }
    }
    return film;
}

// ---------------------------------------------------------------- unpacking

FM_FAST static void fm_copy(uint32_t *to, const volatile uint16_t *from, uint32_t words) { // to: at a word; from: at any pixel
#ifdef __arm__
    if (!((uint32_t)from & 2u)) {
        uint32_t m = words >> 3;
        words &= 7u;
        for (; m; m--) {
            __asm__ volatile("ldmia %[f]!, {r3-r6, r8-r10, r12}\n stmia %[t]!, {r3-r6, r8-r10, r12}\n"
                             : [t] "+l"(to), [f] "+l"(from)::"r3", "r4", "r5", "r6", "r8", "r9", "r10", "r12", "memory");
        }
        for (; words; words--, from += 2) {
            *to++ = *(const volatile uint32_t *)from;
        }
        return;
    }
#endif
    uint32_t w = *from++;
    for (; words > 1u; words--, from += 2) { // whole words, put together again
        uint32_t n = *(const volatile uint32_t *)(const volatile void *)from;
        *to++      = w | n << 16;
        w          = n >> 16;
    }
    *to = w | (uint32_t)*from << 16;
}

TH_INLINE void fm_four(uint32_t p, uint32_t *c) { // the colours of a pair: its two and two between them
    uint32_t a = p & 0xFFFFu, b = p >> 16, d;
    c[0] = a;
    c[3] = b;
    a    = (a | a << 16) & FM_MASK;
    b    = (b | b << 16) & FM_MASK;
    d    = (a * 5u + b * 3u) >> 3 & FM_MASK;
    c[1] = (d | d >> 16) & 0xFFFFu;
    d    = (a * 3u + b * 5u) >> 3 & FM_MASK;
    c[2] = (d | d >> 16) & 0xFFFFu;
}
#define FM_L (FM_ROW / 2u) // words of a line
TH_INLINE void fm_put(uint32_t *o, const uint32_t *c, uint32_t ix, uint32_t lines) { // two bits a pixel
    for (; lines; lines--, o += FM_L, ix >>= 8) {
        o[0] = c[ix & 3u] | c[ix >> 2 & 3u] << 16;
        o[1] = c[ix >> 4 & 3u] | c[ix >> 6 & 3u] << 16;
    }
}

static const uint8_t fm_kind[32] FM_TAB = {0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 4, 4, 4, 4, 5, 5, 6, 6, 6, 6, 7, 8, 9, 10}; // by the header's upper five bits
static const uint8_t fm_first[11] FM_TAB = {0x00, 0x30, 0x60, 0x80, 0x90, 0xB0, 0xC0, 0xE0, 0xE8, 0xF0, 0xF8};

// Unpacks strip s of the picture being read at p into out, and keeps it. -> where the next strip begins. Nothing in the bytes makes it write outside the
// strip or read outside the pictures.
TH_INLINE uint32_t fm_shape(const uint8_t *book, uint32_t i) {
    return i < FM_NEAR ? fmr.book[i] : th_load32(book + 4u * i);
}
FM_FAST static void fm_near(void) { // before the first strip of a picture
    fm_copy(fmr.book, (const volatile uint16_t *)(const void *)(fm.film + th_u32(fm.film + 20)), FM_NEAR);
}
FM_FAST static const uint8_t *fm_strip(const uint8_t *p, const uint8_t *end, uint32_t s, uint32_t *out, uint32_t *pairs) {
    const uint8_t           *film = fm.film, *book = film + th_u32(film + 20);
    const volatile uint16_t *still = FM_PIC(FM_STILL) + s * 4u * FM_ROW; // small pieces come from there sooner than from the flash
    volatile uint16_t       *now = FM_PIC(FM_FILM) + s * 4u * FM_ROW;
    uint32_t                 k = 0, last = 0, c[4], np = *pairs, parts = 0;
    uint8_t                  part[2u * FM_PARTS]; // from which block to which there is something new
    while (k < FM_BLOCKS) {
        uint32_t h = p < end ? *p++ : 0x2Fu, kind = fm_kind[h >> 3], n = h - fm_first[kind] + 1u, max = FM_BLOCKS - k;
        uint32_t *o = out + 2u * k;
        n           = n < max ? n : max;
        if (kind) {
            if (!parts || (k > last + 3u && parts < FM_PARTS)) { // a few that are kept in between are stored with the rest
                part[2u * parts++] = (uint8_t)k;
            }
        }
        switch (kind) {
            case FK_KEPT:
            case FK_STILL:
            case FK_MOVED: {
                const volatile uint16_t *from = (kind == FK_STILL ? still : now) + 4u * k;
                if (kind == FK_MOVED) {
                    int32_t l = (int8_t)p[0], y = (int8_t)p[1], L = (int32_t)(4u * s) + l, Y = (int32_t)(4u * k) + y;
                    p += 2;
                    if (L >= 0 && L <= (int32_t)TH_W - 4 && Y >= 0 && Y + 4 * (int32_t)n <= (int32_t)FM_ROW) {
                        from += l * (int32_t)FM_ROW + y;
                    }
                }
                for (uint32_t l = 0; l < 4u; l++, from += FM_ROW) {
                    fm_copy(o + l * FM_L, from, 2u * n);
                }
                k += n;
                if (kind) {
                    last                    = k;
                    part[2u * parts - 1u] = (uint8_t)k;
                }
                continue;
            }
            case FK_PLAIN:
                k += n;
                for (; n; n--, p += 2, o += 2) {
                    uint32_t v = th_u16(p);
                    v |= v << 16;
                    o[0] = o[1] = o[FM_L] = o[FM_L + 1u] = o[2u * FM_L] = o[2u * FM_L + 1u] = o[3u * FM_L] = o[3u * FM_L + 1u] = v;
                }
                break;
            case FK_NEWRAW:
            case FK_NEWCODE:
                k += n;
                for (; n; n--, o += 2) {
                    uint32_t v = th_load32(p), ix;
                    fmr.pair[np++ & 255u] = v;
                    fm_four(v, c);
                    if (kind == FK_NEWRAW) {
                        ix = th_load32(p + 4);
                        p += 8;
                    } else {
                        ix = fm_shape(book, p[4]);
                        p += 5;
                    }
                    fm_put(o, c, ix, 4);
                }
                break;
            case FK_OLDRAW:
            case FK_OLDCODE:
                k += n;
                for (; n; n--, o += 2) {
                    uint32_t ix;
                    fm_four(fmr.pair[p[0]], c);
                    if (kind == FK_OLDRAW) {
                        ix = th_load32(p + 1);
                        p += 5;
                    } else {
                        ix = fm_shape(book, p[1]);
                        p += 2;
                    }
                    fm_put(o, c, ix, 4);
                }
                break;
            case FK_OLDWIDE:
                n = 2u * n < max ? n : max / 2u;
                k += n ? 2u * n : 1u;
                for (; n; n--, o += 4, p += 3) {
                    fm_four(fmr.pair[p[0]], c);
                    fm_put(o, c, fm_shape(book, p[1]), 4);
                    fm_put(o + 2, c, fm_shape(book, p[2]), 4);
                }
                break;
            case FK_HALVES:
                k += n;
                for (; n; n--, o += 2, p += 12) {
                    uint32_t ix = th_load32(p + 8);
                    fm_four(th_load32(p), c);
                    fm_put(o, c, ix, 2);
                    fm_four(th_load32(p + 4), c);
                    fm_put(o + 2u * FM_L, c, ix >> 16, 2);
                }
                break;
            default: // FK_EXACT
                k += n;
                for (; n; n--, o += 2) {
                    for (uint32_t l = 0; l < 4u; l++, p += 8) {
                        o[l * FM_L]      = th_load32(p);
                        o[l * FM_L + 1u] = th_load32(p + 4);
                    }
                }
        }
        last                    = k;
        part[2u * parts - 1u] = (uint8_t)k;
    }
    *pairs = np;
    for (uint32_t i = 0; i < parts; i++) { // only now: a moved run may come from these very lines
        uint32_t a = part[2u * i], b = part[2u * i + 1u];
        for (uint32_t l = 0; l < 4u; l++) {
            fm_copy((uint32_t *)(uintptr_t)(now + l * FM_ROW + 4u * a), (const volatile uint16_t *)(out + l * FM_L + 2u * a), 2u * (b - a));
        }
    }
    return p;
}

// ---------------------------------------------------------------- what moves on top

struct fm_dot { // a dot (or a picture's copy: w, f) and where on the screen it lies; cut to its widget's box
    int16_t        x, y, x0, y0, x1, y1;
    const uint8_t *w;
    uint16_t       col;
    uint8_t        dw, dh, lvl, f;
};
struct fm_live {
    struct fm_dot d[FM_DOTS];
    uint32_t      n;
};

TH_CODE static void fm_mark(uint32_t from, uint32_t to) { // panel lines from..to (exclusive) have to be sent
    for (uint32_t s = from / 4u; s < FM_STRIPS && s * 4u < to; s++) {
        fm.need[s >> 3] |= (uint8_t)(1u << (s & 7u));
    }
}

// Everything that moves on the page at step t; v = 0: only marks its strips.
TH_CODE static void fm_gather(uint8_t page, uint32_t t, struct fm_live *v) {
    uint32_t n = 0;
    for (uint32_t pass = 0; pass < 2u; pass++) { // the pictures lie over the dots
        for (uint8_t i = th_page_at[page]; i < th_page_at[page + 1u] - 1u; i++) {
            const uint8_t *w = th_widget_at(i);
            if (w[0] != (pass ? TW_SPRITE : TW_MOTION)) {
                continue;
            }
            int32_t  bx = th_u16(w + 4), by = th_u16(w + 6), ex = bx + th_u16(w + 8), ey = by + th_u16(w + 10);
            uint32_t most = pass ? FM_DOTS : FM_DOTS - FM_PICS;
            for (uint32_t k = 0; k < w[25] && n < most; k++) {
                struct fm_dot d;
                if (pass) {
                    struct th_spr s;
                    th_sprite_at(w, k, t, &s);
                    if (s.x == -10000) {
                        continue;
                    }
                    d.x  = (int16_t)(bx + s.x);
                    d.y  = (int16_t)(by + s.y);
                    d.dw = (uint8_t)th_u16(w + 12);
                    d.dh = (uint8_t)th_u16(w + 14);
                    d.f  = (uint8_t)s.f;
                    d.w  = w;
                } else {
                    struct th_dot s;
                    th_dot_at(w, k, t, &s);
                    if (!s.lvl) {
                        continue;
                    }
                    d.x   = (int16_t)(bx + s.x);
                    d.y   = (int16_t)(by + s.y);
                    d.dw  = (uint8_t)s.w;
                    d.dh  = (uint8_t)s.h;
                    d.lvl = (uint8_t)s.lvl;
                    d.col = th_u16(w + 16) && !((k + 1u) & 3u) ? th_u16(w + 16) : th_u16(w + 12);
                    d.w   = 0;
                }
                d.x0 = (int16_t)(d.x > bx ? d.x : bx);
                d.y0 = (int16_t)(d.y > by ? d.y : by);
                d.x1 = (int16_t)(d.x + d.dw < ex ? d.x + d.dw : ex);
                d.y1 = (int16_t)(d.y + d.dh < ey ? d.y + d.dh : ey);
                if (d.x0 >= d.x1 || d.y0 >= d.y1) {
                    continue;
                }
                fm_mark(TH_W - (uint32_t)d.x1, TH_W - (uint32_t)d.x0);
                if (v) {
                    v->d[n] = d;
                }
                n++;
            }
        }
    }
    if (v) {
        v->n = n;
    }
}

TH_INLINE uint32_t fm_mix(uint32_t under, uint32_t top, uint32_t l) { // l of 16 parts of top; as in th_layer_row
    top   = (top | top << 16) & FM_MASK;
    under = (under | under << 16) & FM_MASK;
    top   = (under * (16u - l) + top * l + 0x01004008u) >> 4 & FM_MASK;
    return (top | top >> 16) & 0xFFFFu;
}

FM_FAST static void fm_lay(const struct fm_live *v, uint32_t s, uint32_t *strip) { // over strip s
    int32_t right = (int32_t)(TH_W - 4u * s); // x of the strip's line 0 is right - 1
    for (const struct fm_dot *d = v->d, *e = d + v->n; d < e; d++) {
        int32_t a = d->x0 > right - 4 ? d->x0 : right - 4, b = d->x1 < right ? d->x1 : right;
        for (int32_t x = a; x < b; x++) {
            uint16_t *o  = (uint16_t *)(void *)strip + (uint32_t)(right - 1 - x) * FM_ROW;
            uint32_t  dx = (uint32_t)(x - d->x), edge = d->dw > 2u && (!dx || dx == d->dw - 1u);
            if (!d->w) {
                for (int32_t y = d->y0; y < d->y1; y++) {
                    uint32_t l = d->lvl;
                    if (edge && (y == d->y || y == d->y + d->dh - 1)) {
                        l >>= 2; // round corners
                    }
                    o[y] = (uint16_t)fm_mix(o[y], d->col, 2u * l);
                }
                continue;
            }
            const uint8_t *w = d->w, *pal = th_img + (th_u16(w + 16) | (uint32_t)th_u16(w + 18) << 16), *px = pal + TH_FINE_PAL + ((uint32_t)d->f * d->dh + (uint32_t)(d->y0 - d->y)) * d->dw;
            px += (th_u16(w + 20) & 15u) == TS_LEFT ? d->dw - 1u - dx : dx; // mirrored
            for (int32_t y = d->y0; y < d->y1; y++, px += d->dw) {
                if (*px) {
                    uint32_t c = th_load32(pal + 4u * *px), l = c >> 16 & 0xFFu;
                    o[y]       = (uint16_t)(l < 16u ? fm_mix(o[y], c & 0xFFFFu, l) : c);
                }
            }
        }
    }
}

TH_CODE static void fm_bytes(void *to, const void *from, uint32_t n) { // (there is no library)
    volatile uint8_t *d = to;
    const uint8_t    *s = from;
    for (; n; n--) {
        *d++ = *s++;
    }
}

#include "parts.h"

// ---------------------------------------------------------------- the widgets

// A line of FM_OVER: runs, each a word first pixel | pixels << 8 | kind << 16, then for kind 1 one word (the colour of all), for kind 2 a word a pixel: its colour
// times its strength in the places of FM_MASK, five bits up, and in the lowest five bits how much of 32 shows through. 0 ends the line.
// A part (parts.h) has kind 3 too: colours, two in a word.
FM_FAST static void fm_over(const volatile uint32_t *q, const volatile uint32_t *end, uint16_t *row) {
    uint32_t h;
    while (q < end && (h = *q++) != 0) {
        uint16_t *o = row + (h & 255u), *e = o + (h >> 8 & 255u);
        if (e > row + FM_ROW) {
            return; // damaged
        }
        FM_SPENT(h >> 16 != 2u, h >> 8 & 255u);
        if (h >> 16 == 3u) {
            for (; o + 1 < e; o += 2) {
                uint32_t v = *q++;
                __builtin_memcpy(o, &v, 4);
            }
            if (o < e) {
                *o = (uint16_t)*q++;
            }
            continue;
        }
        if (h >> 16 == 1u) {
            uint32_t c = *q++;
            while (o < e) {
                *o++ = (uint16_t)c;
            }
            continue;
        }
        while (o < e) {
            uint32_t some[8], n = (uint32_t)(e - o) < 8u ? (uint32_t)(e - o) : 8u;
            fm_copy(some, (const volatile uint16_t *)q, n);
            q += n;
            for (uint32_t i = 0; i < n; i++, o++) {
                uint32_t v = some[i], u = *o;
                u          = (((u | u << 16) & FM_MASK) * (v & 31u) + (v & ~31u)) >> 5 & FM_MASK;
                *o         = (uint16_t)(u | u >> 16);
            }
        }
    }
}

TH_CODE static void fm_over_make(uint32_t from, uint32_t to) { // lines from..to (exclusive), out of the two pictures
    for (uint32_t l = from; l < to; l++) {
        uint32_t        slot[FM_SLOT], n = 0, y = 0;
        const uint16_t *b = (const uint16_t *)(const void *)fmr.strip[0], *w = (const uint16_t *)(const void *)fmr.strip[1];
        fm_copy(fmr.strip[0], FM_PIC(FM_BLACK) + l * FM_ROW, FM_L);
        fm_copy(fmr.strip[1], FM_PIC(FM_WHITE) + l * FM_ROW, FM_L);
        while (y < FM_ROW) {
            uint32_t at = y;
            if (!b[y] && w[y] == 0xFFFFu) { // see-through
                y++;
                continue;
            }
            while (y < FM_ROW && b[y] == w[y] && b[y] == b[at]) {
                y++;
            }
            if (y - at >= 3u) {
                slot[n++] = at | (y - at) << 8 | 1u << 16;
                slot[n++] = b[at];
                continue;
            }
            y            = at;
            uint32_t top = n++;
            while (y < FM_ROW && (b[y] || w[y] != 0xFFFFu) && !(y + 2u < FM_ROW && b[y] == w[y] && b[y + 1u] == b[y] && w[y + 1u] == b[y] && b[y + 2u] == b[y] && w[y + 2u] == b[y])) {
                uint32_t r = (uint32_t)(w[y] >> 11) - (b[y] >> 11), g = (uint32_t)(w[y] >> 5 & 63u) - (b[y] >> 5 & 63u), u = (uint32_t)(w[y] & 31u) - (b[y] & 31u), c = b[y];
                r = r > 31u ? 0u : r * 32u / 31u; // how much of the white came through, by each colour; the least, so that no sum runs over
                g = g > 63u ? 0u : g * 32u / 63u;
                u = u > 31u ? 0u : u * 32u / 31u;
                r = r < g ? r : g;
                r = r < u ? r : u;
                slot[n++] = ((c | c << 16) & FM_MASK) << 5 | (r > 31u ? 31u : r);
                y++;
            }
            slot[top] = at | (y - at) << 8 | 2u << 16;
        }
        slot[n++] = 0;
        volatile uint32_t *q = FM_OVER + l * FM_SLOT;
        for (uint32_t i = 0; i < n; i++) {
            q[i] = slot[i];
        }
        if (!(l & 7u)) {
            FM_POLL();
        }
    }
}

#ifndef TH_LOOKS
TH_CODE static void th_draw(const struct th_state *s, uint8_t page, int all);
#endif

// The widgets of the page: those that changed (all = 1: every one), on black and on white, and what follows from it.
TH_CODE static void fm_widgets(const struct th_state *s, uint8_t page, int all) {
    uint8_t  was[sizeof th_drawn];
    char     clock[sizeof th_clock];
    uint32_t key = th_clock_key, a = 0, b = 0;
    fm_bytes(was, th_drawn, sizeof was);
    fm_bytes(clock, th_clock, sizeof clock);
    fm.between = all ? 0u : (uint8_t)(page + 1u);
    for (uint8_t face = 1; face <= 2u; face++) {
        if (face == 2u) { // the same again
            FM_SPAN(a, b);
            if (a >= b) {
                break; // nothing changed
            }
            fm_bytes(th_drawn, was, sizeof was);
            fm_bytes(th_clock, clock, sizeof clock);
            th_clock_key = key;
        }
        fm.face = face;
        FM_INTO(face);
        if (all) {
            TH_FILL(0, 0, TH_W, TH_H, face == 1u ? 0x0000u : 0xFFFFu);
        }
        th_draw(s, page, all);
        FM_INTO_END();
        fm.face = 0;
        FM_BETWEEN();
    }
    if (a < b) {
        FM_NEED();
        for (uint32_t l = TH_W - b; l < TH_W - a; l += 8u) {
            fm_over_make(l, l + 8u < TH_W - a ? l + 8u : TH_W - a);
            FM_BETWEEN();
        }
        fm_mark(TH_W - b, TH_W - a);
    }
    fm.between = 0;
    if (all) {
        fm.stale = 0;
    }
}

// ---------------------------------------------------------------- playing

TH_CODE static const uint8_t *fm_entry(uint32_t i, const uint8_t **end) { // the bytes of picture i; i = the number of pictures: from the last back to the first
    const uint8_t *t = fm.film + th_u32(fm.film + 24) + 4u * i;
    *end             = fm.film + th_u32(t + 4);
    return fm.film + th_u32(t);
}

TH_CODE static void fm_unpack(uint32_t i) { // into FM_FILM only
    const uint8_t *end, *bits = fm_entry(i, &end), *p = bits + FM_BITS;
    uint32_t       pairs = 0;
    fm_near();
    for (uint32_t s = 0; s < FM_STRIPS; s++) {
        if (bits[s >> 3] >> (s & 7u) & 1u) {
            p = fm_strip(p, end, s, fmr.strip[0], &pairs);
            FM_POLL();
        }
        if (!(s & 7u)) {
            fm.need[s >> 3] |= bits[s >> 3];
        }
    }
    fm.frame = (uint16_t)(i == th_u16(fm.film + 12) ? 0u : i);
}

TH_CODE static void fm_all(void) { // the display shows something else
    for (uint32_t i = 0; i < FM_BITS; i++) {
        fm.need[i] = 0xFF;
    }
}

// Another theme, perhaps at the same address: its film begins at the first picture. The number of the old one's may be beyond its end.
TH_CODE static void fm_forget(void) {
    fm.film = 0;
#ifdef TH_SCENE
    sc.b = 0;
#endif
}

TH_CODE static void fm_open(const uint8_t *film) { // its picture is in the memory
    if (fm.film == film) {
        return;
    }
    FM_NEED();
    fm.film = film;
    fm.acc = fm.t = fm.tacc = 0;
    volatile uint32_t *q = (volatile uint32_t *)(volatile void *)FM_PIC(FM_FILM); // the first picture may keep nothing, but a damaged one could
    for (uint32_t i = 0; i < TH_PHOTO / 4u; i++) {
        q[i] = 0;
    }
    fm_copy((uint32_t *)(uintptr_t)FM_PIC(FM_STILL), (const volatile uint16_t *)(const void *)(film + th_u32(film + 16)), TH_PHOTO / 4u);
    fm_unpack(0);
    fm.stale = 1;
    PA_ST->first = 1;
    fm_all();
}

// The film goes on by n pictures, what moves to step t, and every strip that is no longer right is made and sent: to the display, or (to != 0) all of them
// into a picture in the panel's order.
FM_FAST static void fm_show(uint8_t page, uint32_t n, uint32_t t, volatile uint16_t *to) {
    const uint8_t *end = 0, *bits = 0, *p = 0;
    uint32_t       frames = th_u16(fm.film + 12), pairs = 0, next = FM_STRIPS, turn = 0;
    struct fm_live live;
    struct pa_show parts;
    uint32_t       ground = pa_gather(page, &parts);
    for (; n > 1u; n--) {
        fm_unpack(fm.frame + 1u); // too late for this one: only kept
    }
    if (n) {
        p    = bits = fm_entry(fm.frame + 1u, &end);
        p   += FM_BITS;
        fm_near();
        fm.frame = (uint16_t)(fm.frame + 1u == frames ? 0u : fm.frame + 1u);
    }
    if (t != fm.t) {
        fm_gather(page, fm.t, 0); // where they were
    }
    fm_gather(page, t, &live);
    fm.t = t;
    for (uint32_t s = 0; s < FM_STRIPS; s++) {
        uint32_t *o = fmr.strip[turn], bit = 1u << (s & 7u);
        if (bits && bits[s >> 3] & bit) {
            p = fm_strip(p, end, s, o, &pairs);
        } else if (to || fm.need[s >> 3] & bit) {
            fm_copy(o, FM_PIC(ground) + s * 4u * FM_ROW, FM_STRIP_WORDS);
        } else {
            continue;
        }
        fm.need[s >> 3] &= (uint8_t)~bit;
        if (parts.n) {
            pa_lay(&parts, s, o);
        }
        if (live.n) {
            fm_lay(&live, s, o);
        }
        for (uint32_t l = 0; l < 4u; l++) {
            const volatile uint32_t *q = FM_OVER + (4u * s + l) * FM_SLOT;
            fm_over(q, q + FM_SLOT, (uint16_t *)(void *)o + l * FM_ROW);
        }
        if (to) {
            fm_copy((uint32_t *)(uintptr_t)(to + s * 4u * FM_ROW), (const volatile uint16_t *)o, FM_STRIP_WORDS);
            continue;
        }
        FM_PACE(4u * s + 3u);
        if (next == FM_STRIPS) {
            FM_BEGIN();
        }
        if (next != s) {
            FM_LINE(4u * s);
        }
        FM_SEND(o);
        next = s + 1u;
        turn ^= 1u;
        FM_POLL();
    }
    if (next != FM_STRIPS || turn) {
        FM_END();
    }
}

// The page as it is now into a picture (the menu's home picture).
TH_CODE __attribute__((unused)) static void fm_home(const struct th_state *s, uint8_t page, volatile uint16_t *to) {
    fm_open(fm_of(page));
    fm_widgets(s, page, fm.stale);
    FM_NEED();
    pa_step(s, page, 0);
    fm_show(page, 0, fm.t, to);
    fm_all(); // the display has not had it
}

// The display has been refreshed `gone` times, one of us, since the last call. slow: on battery, few pictures are shown (every one is still unpacked).
TH_CODE static void fm_refresh(const struct th_state *s, uint8_t page, uint32_t gone, uint32_t us, int slow) {
    fm.sky = pa_value(s, PT_SKY, 0);
    if (!fm.film || fm.film != fm_of(page)) {
        fm_open(fm_of(page));
    }
    if (!fm.stale && !fm.inside) {
        FM_NEED();
        pa_step(s, page, 0);
    }
    uint32_t rate = fm.film[14], n, t, still = th_u16(fm.film + 12) <= 2u, due;
    gone          = gone > 8u ? 1u : gone; // it stood still for a while: go on from there
    us            = us > 16500u && us < 16834u ? 16667u : us; // 60.1 a second counts as 60, or a refresh would be left out now and then
    fm.acc += gone * us * rate;
    fm.tacc += gone * us;
    n = fm.acc / 1000000u;
    if (n > 4u) {
        n      = 4u;
        fm.acc = 0;
    }
    if (n > 1u && !slow && fm.one * 10u * rate < 1000000u) {
        n      = 1; // late once. Two pictures at a time take so long that the next refresh is missed as well, and so on: rather go on from here
        fm.acc = 1000000u + fm.acc % 1000000u;
    } else if (n > 1u) {
        fm.one -= fm.one / 32u; // no time for every picture: try again some time
    }
    n   = still ? 0u : n; // a picture that stands still
    due = 0;
    for (uint32_t i = 0; i < FM_BITS; i++) {
        due |= fm.need[i];
    }
    if (slow && !(still && due) && fm.tacc < 60000u) {
        return;
    }
    fm.acc -= n * 1000000u < fm.acc ? n * 1000000u : fm.acc;
    t = fm.tacc * FM_TICKS / 1000u; // in thousandths
    if (!n && !due) { // only the dots would move: is there time for that between two pictures?
        uint32_t turns = (1000000u + rate * us / 2u) / (rate * us);
        if (slow || fm.inside || !turns || (fm.work + (turns - 1u) * fm.dots) * 10u > turns * us * 9u / 10u) {
            fm.dots -= fm.dots / 32u; // it may have been one long step: try again some time
            return;
        }
    }
    fm.tacc -= t / 1000u * 1000000u / FM_TICKS < fm.tacc ? t / 1000u * 1000000u / FM_TICKS : fm.tacc;
    fm.news    = (uint8_t)n;
    fm.was_new = fm.stale ? 2u : n != 0; // 2: does not say how long a step takes
    if (fm.stale) {
        fm_widgets(s, page, 1);
        FM_NEED();
        pa_step(s, page, 1);
    }
    FM_NEED();
    fm_show(page, n, fm.t + t / 1000u, 0);
    th_motion_at = fm.t;
}
