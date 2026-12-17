// SPDX-License-Identifier: GPL-3.0-or-later
// Scene drawing for the double-buffer frame-buffer demo (docs/screen-psram.md section 8). The picture is the same as the one of
// psram_fb (planet, moon, stars, text), but it is built ROW BY ROW in a 640-byte line buffer in RAM and each finished row is
// copied into the PSRAM with 8-word bursts. So the PSRAM sees one burst write per row and no single-pixel stores at all, there
// is no separate clearing pass, and the DMA flush of the other buffer can be polled between rows (ROW_HOOK).
// Own code, own maths. No hardware access: the same file is compiled on the PC by host_render.c to look at the pictures and
// to compare them, pixel for pixel, with the drawing of psram_fb (host_compare_old.c).
//
// The includer provides, before including this file:
//   <stdint.h>, W, H, the 5 x 7 font (font_chars, font_rows)
//   TEX  : uint8_t volatile * the surface map (256 x 128 bytes, one palette index each; lives in the PSRAM on the module)
//   burst_copy(dst, src, blocks) and burst_fill(dst, pattern8, blocks): move / fill blocks of 8 words (32 bytes)
//   ROW_HOOK() (optional): called after every finished row
#pragma once
#include "../psram_fb2/psram_fb2_tables.h"

#define RFN static __attribute__((unused))

#ifndef ROW_HOOK
#define ROW_HOOK() ((void)0)
#endif

#define PL_CX 160 // planet centre and radius in pixels
#define PL_CY 86
#define PL_R 60
// Light direction (to the light), length 256: from the upper left, in front.
#define LIGHT_X (-110)
#define LIGHT_Y (-95)
#define LIGHT_Z 210
#define NSTARS 40
#define LINE_BLOCKS (W * 2 / 32) // one row = 640 bytes = 20 blocks of eight words

static uint16_t pal[256];                 // surface-map palette
static uint32_t rowbuf32[64];             // the part of one map row that is needed (copied out of the PSRAM)
// psram_3d_fast: TWO line buffers, so that the row just finished can be copied by DMA while the next row is drawn (the others in
// psram_fb2 had one). line32 is the pointer to the buffer being drawn; ROW_OUT() in p3d_scenes.h swaps it.
static uint32_t line_bufs[2][W / 2];
static uint32_t *line_cur; // set to line_bufs[0] by the start-up code and at the end of every frame (no initialised data: .data is discarded)
#define line32 line_cur
static const uint32_t zero8[8];           // eight zero words: clearing
static int8_t   asin_r[257];              // copies of the flash tables in RAM (one cycle a read instead of the flash cache)
static uint8_t  cosz_r[257];
static uint8_t  wtab[PL_R + 1];           // half chord of the planet at distance d from its centre row
static uint8_t  gtab[128];                // character -> index of its glyph
static uint8_t  st_head[H], st_next[NSTARS], st_y[NSTARS];
static uint16_t st_x[NSTARS], st_c[NSTARS];
#define rowbuf ((uint8_t *)rowbuf32)
#define rline ((uint16_t *)line_cur)

RFN uint16_t rgb565(uint32_t r, uint32_t g, uint32_t b) {
    return (uint16_t)(((r & 0xF8u) << 8) | ((g & 0xFCu) << 3) | (b >> 3));
}

// Brightness scale 0..32 of an RGB565 colour (32 = unchanged). One multiplication: green is spread into the upper half word so
// that red/blue and green cannot run into each other (the products stay below bit 32 and the fields stay apart). The result is
// exactly that of psram_fb's shade565 (checked for every colour and every scale by host_render.c).
RFN uint16_t shade565(uint16_t c, uint32_t a) {
    uint32_t v = (((uint32_t)c | ((uint32_t)c << 16)) & 0x07E0F81Fu) * a;
    v          = (v >> 5) & 0x07E0F81Fu;
    return (uint16_t)(v | (v >> 16));
}

RFN uint32_t isqrt_u(uint32_t n) { // floor(sqrt(n)), bit by bit (start-up only)
    uint32_t r = 0, b = 1u << 30;
    while (b > n) {
        b >>= 2;
    }
    while (b) {
        if (n >= r + b) {
            n -= r + b;
            r = (r >> 1) + b;
        } else {
            r >>= 1;
        }
        b >>= 2;
    }
    return r;
}

// ---------------------------------------------------------------- the surface map (generated once, stored in the PSRAM)

RFN uint32_t hash3(uint32_t x, uint32_t y, uint32_t o) {
    uint32_t h = x * 0x27D4EB2Du ^ y * 0x165667B1u ^ o * 0x9E3779B1u;
    h ^= h >> 15;
    h *= 0x85EBCA6Bu;
    h ^= h >> 13;
    h *= 0xC2B2AE35u;
    h ^= h >> 16;
    return h >> 24;
}

RFN int smooth8(int f) { // 0..255 -> 0..256, smoothstep
    return (f * f * (768 - 2 * f)) >> 16;
}

// Value noise 0..255 at texel (x, y) of a 256 x 128 map; cells are (1 << sx) by (1 << sy) texels; wraps in x.
RFN int noise_oct(int x, int y, int sx, int sy, uint32_t oct) {
    int      ix = x >> sx, iy = y >> sy;
    int      fx = smooth8((x & ((1 << sx) - 1)) << (8 - sx)), fy = smooth8((y & ((1 << sy) - 1)) << (8 - sy));
    uint32_t mask = (256u >> sx) - 1u;
    int      v00 = (int)hash3((uint32_t)ix & mask, (uint32_t)iy, oct), v10 = (int)hash3((uint32_t)(ix + 1) & mask, (uint32_t)iy, oct);
    int      v01 = (int)hash3((uint32_t)ix & mask, (uint32_t)iy + 1u, oct), v11 = (int)hash3((uint32_t)(ix + 1) & mask, (uint32_t)iy + 1u, oct);
    int      a = v00 + (((v10 - v00) * fx) >> 8), b = v01 + (((v11 - v01) * fx) >> 8);
    return a + (((b - a) * fy) >> 8);
}

RFN void make_palette(void) {
    for (int i = 0; i < 256; i++) {
        uint32_t r, g, b;
        if (i < 124) { // sea, deep to shallow
            r = (uint32_t)(i * 10 / 123);
            g = (uint32_t)(10 + i * 70 / 123);
            b = (uint32_t)(60 + i * 110 / 123);
        } else if (i < 128) { // coast
            r = 90u + (uint32_t)(i - 124) * 40u;
            g = 170u + (uint32_t)(i - 124) * 10u;
            b = 150u - (uint32_t)(i - 124) * 4u;
        } else if (i < 171) { // lowland to hills
            r = 40u + (uint32_t)(i - 128) * 60u / 43u;
            g = 140u + (uint32_t)(i - 128) * 10u / 43u;
            b = 50u;
        } else if (i < 211) { // rock
            r = 110u + (uint32_t)(i - 171) * 30u / 40u;
            g = 90u + (uint32_t)(i - 171) * 40u / 40u;
            b = 60u + (uint32_t)(i - 171) * 60u / 40u;
        } else if (i < 255) { // snow line
            r = g = b = 200u + (uint32_t)(i - 211) * 55u / 44u;
        } else { // ice cap
            r = 240u;
            g = 248u;
            b = 255u;
        }
        pal[i] = rgb565(r, g, b);
    }
}

// One row (0..127) of the map into rowbuf; rows near the top and bottom get ice caps with a ragged edge.
RFN void make_map_row(int row) {
    uint8_t *p = rowbuf;
    int      pole = row < 64 ? row : 127 - row;
    for (int x = 0; x < 256; x++) {
        int n0 = noise_oct(x, row, 6, 5, 1), n1 = noise_oct(x, row, 5, 4, 2), n2 = noise_oct(x, row, 4, 3, 3);
        int h  = (n0 * 5 + n1 * 3 + n2 * 2) / 10;
        h      = 128 + ((h - 128) * 3) / 2;
        if (h < 0) {
            h = 0;
        }
        if (h > 254) {
            h = 254;
        }
        if (pole < 5 + (n2 >> 6)) {
            h = 255;
        }
        p[x] = (uint8_t)h;
    }
}

// Character -> glyph table of the text. Call once. (Split off render_init: psram_3d_fast builds without the planet scene, whose tables
// then are not compiled in, and still needs the text.)
RFN void font_init(void) {
    for (int c = 0; c < 128; c++) {
        int k = c;
        if (k >= 'a' && k <= 'z') {
            k = k - 'a' + 'A';
        }
        gtab[c] = 0; // an unknown character is the blank, as in psram_fb
        for (unsigned i = 0; i < sizeof(font_chars) - 1; i++) {
            if (font_chars[i] == k) {
                gtab[c] = (uint8_t)i;
                break;
            }
        }
    }
}

// Start-up tables in RAM of the planet. Call once, after make_palette().
RFN void render_init(void) {
    for (int i = 0; i < 257; i++) {
        asin_r[i] = asin_t[i];
        cosz_r[i] = cosz_t[i];
    }
    for (int d = 0; d <= PL_R; d++) {
        wtab[d] = (uint8_t)isqrt_u((uint32_t)(PL_R * PL_R - d * d));
    }
    font_init();
}

// ---------------------------------------------------------------- one row at a time

struct txt { // a text item: only the set pixels are written, the background stays as drawn
    int16_t     x, y;
    uint8_t     sc;
    uint16_t    col;
    const char *s;
};

RFN uint32_t light_scale(int dot) { // dot of normal and light, -256..256 -> brightness 3..32
    if (dot <= 0) {
        return 3;
    }
    uint32_t a = 3u + (uint32_t)((dot * 29) >> 8);
    return a > 32u ? 32u : a;
}

// The twinkling stars, in the order psram_fb draws them (a later one wins on the same pixel), sorted into a list per row.
RFN void stars_build(uint32_t t_ms) {
    for (int y = 0; y < H; y++) {
        st_head[y] = 0xFF;
    }
    uint32_t s = 0x1B873593u;
    for (int i = 0; i < NSTARS; i++) {
        s ^= s << 13;
        s ^= s >> 17;
        s ^= s << 5;
        st_x[i]      = (uint16_t)(s % (uint32_t)W);
        st_y[i]      = (uint8_t)(26u + (s >> 12) % 120u);
        uint32_t ph  = ((s >> 24) + (t_ms >> 4) * (1u + (s & 3u))) & 255u; // twinkle: triangle wave
        uint32_t v   = ph < 128u ? ph : 255u - ph;
        v            = 70u + v;
        st_c[i]      = rgb565(v, v, v);
    }
    for (int i = NSTARS - 1; i >= 0; i--) { // inserted last to first, so each list runs first to last
        st_next[i]       = st_head[st_y[i]];
        st_head[st_y[i]] = (uint8_t)i;
    }
}

// Planet: orthographic sphere. For each row the latitude is fixed, along the row the longitude is the arc sine of the
// position over the half chord, so the map is read at (longitude + spin, latitude); light is a dot product per pixel.
// Same arithmetic as psram_fb, with these differences in the work done: the 16-bit position t is stepped by adding instead
// of multiplying (the same numbers), the tables are read from RAM, one multiplication shades a pixel, only the 160 map
// bytes that this row can show (the map half facing us, 129 texels, widened to whole 32-byte blocks) are read from the PSRAM.
RFN void planet_row(int y, uint32_t spin) {
    const int rinv = 65536 / PL_R;
    int       dy   = y - PL_CY;
    int       ad   = dy < 0 ? -dy : dy;
    if (ad > PL_R) {
        return;
    }
    int w = wtab[ad];
    if (w < 1) {
        return;
    }
    int ty   = ((dy + PL_R) * 256) / (2 * PL_R);
    int trow = asin_r[ty] + 64;
    if (trow > 127) {
        trow = 127;
    }
    uint32_t blk0 = (((spin - 64u) & 255u) >> 5);
    for (uint32_t b = 0; b < 5; b++) { // 5 x 32 bytes cover (spin - 64) .. (spin + 64) wherever it starts inside a block
        uint32_t k = (blk0 + b) & 7u;
        burst_copy(rowbuf32 + 8u * k, (const volatile uint32_t *)(TEX + trow * 256 + 32u * k), 1);
    }
    const uint32_t rcp  = (256u << 16) / (2u * (uint32_t)w);
    const int      doty = (LIGHT_Y * dy * rinv) >> 16;
    uint16_t      *p    = rline + PL_CX - w;
    uint32_t       acc  = 0; // (x + w) * rcp, stepped
    int            lx   = LIGHT_X * -w;
    for (int n = 2 * w + 1; n; n--) {
        uint32_t t   = acc >> 16; // at most 256: 2 w * rcp <= 2^24
        int      z   = (w * cosz_r[t]) >> 8;
        int      dot = (((lx + LIGHT_Z * z) * rinv) >> 16) + doty;
        uint32_t u   = (uint32_t)(asin_r[t] + (int)spin) & 255u;
        *p++         = shade565(pal[rowbuf[u]], light_scale(dot));
        acc += rcp;
        lx += LIGHT_X;
    }
}

// A plain lit ball (the moon), grey with a few darker patches.
RFN void ball_row(int y, int cx, int cy, int r) {
    int dy = y - cy;
    if (dy < -r || dy > r) {
        return;
    }
    for (int dx = -r; dx <= r; dx++) {
        int d2 = dx * dx + dy * dy;
        if (d2 > r * r || (unsigned)(cx + dx) >= (unsigned)W) {
            continue;
        }
        int      nz  = isqrt_t[r * r - d2]; // r <= 14: the index is below 197
        int      dot = (LIGHT_X * dx + LIGHT_Y * dy + LIGHT_Z * nz) / r;
        uint16_t c   = rgb565(200, 200, 205);
        if ((((dx + 40) * 7 + (dy + 40) * 13) & 31) < 4 && ((dx * dy) & 3) != 1) { // sparse darker patches
            c = rgb565(150, 150, 158);
        }
        rline[cx + dx] = shade565(c, light_scale(dot));
    }
}

RFN void text_row(int y, const struct txt *it) {
    int sc = it->sc, ly = y - it->y;
    if (ly < 0 || ly >= 7 * sc) {
        return;
    }
    int gr = ly / sc, x = it->x;
    for (const char *s = it->s; *s; s++, x += 6 * sc) {
        unsigned c = (unsigned char)*s;
        uint32_t g = font_rows[gtab[c & 127u]][gr];
        for (int cb = 0; cb < 5; cb++) {
            if (g & (0x10u >> cb)) {
                for (int i = 0; i < sc; i++) {
                    int px = x + cb * sc + i;
                    if ((unsigned)px < (unsigned)W) {
                        rline[px] = it->col;
                    }
                }
            }
        }
    }
}

// Whole scene plus text, into the frame buffer at dst (320 x 172 RGB565, row after row). t_ms: time since the start of the demo.
// The order of drawing is the one of psram_fb: black, stars, moon (if behind), planet, moon (if in front), text.
RFN void render_frame(uint32_t t_ms, volatile uint32_t *dst, const struct txt *items, int n_items) {
    uint32_t spin = (t_ms / 55u) & 255u;                                   // one turn in 14 s
    uint32_t phi  = (t_ms / 35u) & 255u;                                   // moon: one orbit in 9 s
    int      ms   = sin256[phi], mc = sin256[(phi + 64u) & 255u];          // mc > 0: the moon is on this side of the planet
    int      mx   = PL_CX + ((ms * 118) >> 8), my = PL_CY - 6 + ((mc * 14) >> 8), mr = 11 + ((mc * 3) >> 8);
    stars_build(t_ms);
    for (int y = 0; y < H; y++) {
        burst_fill((volatile uint32_t *)line32, zero8, LINE_BLOCKS);
        for (uint32_t s = st_head[y]; s != 0xFFu; s = st_next[s]) {
            rline[st_x[s]] = st_c[s];
        }
        if (mc <= 0) {
            ball_row(y, mx, my, mr); // behind: the planet covers it
        }
        planet_row(y, spin);
        if (mc > 0) {
            ball_row(y, mx, my, mr); // in front
        }
        for (int i = 0; i < n_items; i++) {
            text_row(y, &items[i]);
        }
        burst_copy(dst + (uint32_t)y * (W / 2), line32, LINE_BLOCKS);
        ROW_HOOK();
    }
}

// ---------------------------------------------------------------- the test card (same picture as psram_fb's)

RFN void card_row(int y, int label_rows_y0) {
    static const uint16_t bars[8] = {0xFFFF, 0xFFE0, 0x07FF, 0x07E0, 0xF81F, 0xF800, 0x001F, 0x0000};
    for (int x = 0; x < W; x++) {
        uint16_t c;
        if (y < 90) {
            c = bars[x / 40];
        } else if (y < 110) {
            uint32_t g = (uint32_t)x * 255u / 319u;
            c          = rgb565(g, g, g);
        } else if (y < 125) {
            c = rgb565((uint32_t)x * 255u / 319u, 0, 0);
        } else if (y < 140) {
            c = rgb565(0, (uint32_t)x * 255u / 319u, 0);
        } else if (y < 155) {
            c = rgb565(0, 0, (uint32_t)x * 255u / 319u);
        } else {
            c = ((x >> 3) + (y >> 3)) & 1 ? 0xFFFF : 0x0000;
        }
        if (x == 0 || y == 0 || x == W - 1 || y == H - 1) {
            c = 0xFFFF;
        }
        // corner marks: wrong rotation, mirroring or a shifted start show here
        if (y >= 1 && y <= 10) {
            if (x >= 1 && x <= 10) {
                c = 0xF800;
            } else if (x >= W - 11 && x <= W - 2) {
                c = 0x07E0;
            }
        }
        if (y >= H - 11 && y <= H - 2) {
            if (x >= 1 && x <= 10) {
                c = 0x001F;
            } else if (x >= W - 11 && x <= W - 2) {
                c = 0xFFFF;
            }
        }
        // black boxes behind the three text lines (title, test result, which buffer)
        if (x >= 20 && x < 300 && ((y >= 28 && y < 50) || (y >= 54 && y < 72) || (y >= label_rows_y0 && y < label_rows_y0 + 18))) {
            c = 0x0000;
        }
        rline[x] = c;
    }
}

RFN void render_card(volatile uint32_t *dst, const struct txt *items, int n_items) {
    for (int y = 0; y < H; y++) {
        card_row(y, 76);
        for (int i = 0; i < n_items; i++) {
            text_row(y, &items[i]);
        }
        burst_copy(dst + (uint32_t)y * (W / 2), line32, LINE_BLOCKS);
        ROW_HOOK();
    }
}
