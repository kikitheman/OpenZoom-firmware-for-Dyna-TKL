// SPDX-License-Identifier: GPL-3.0-or-later
// Scene drawing for the frame-buffer demo (docs/screen-psram.md section 7): a spinning, lit planet with a procedural surface
// map, an orbiting moon and a few stars, drawn with the CPU into one 320 x 172 RGB565 frame buffer. Own code, own maths.
// It has no hardware access of its own, so the same file is compiled on the PC by host_render.c to look at the pictures.
//
// The includer provides, before including this file:
//   <stdint.h>, W, H, the 5 x 7 font (font_chars, font_rows),
//   FB   : uint16_t volatile * the frame buffer (W * H pixels)
//   TEX  : uint8_t volatile * the surface map (256 x 128 bytes, one palette index each; lives in the PSRAM on the module)
//   burst_copy(dst, src, blocks) and burst_fill(dst, pattern8, blocks): move / fill blocks of 8 words (32 bytes)
#pragma once
#include "psram_fb_tables.h"

#define RFN static __attribute__((unused))

#define PL_CX 160 // planet centre and radius in pixels
#define PL_CY 86
#define PL_R 60
// Light direction (to the light), length 256: from the upper left, in front.
#define LIGHT_X (-110)
#define LIGHT_Y (-95)
#define LIGHT_Z 210

static uint16_t pal[256];                                         // surface-map palette
static uint32_t rowbuf32[64];                                     // one map row (256 bytes) copied out of the PSRAM
static const uint32_t zero8[8];                                   // eight zero words: clearing
#define rowbuf ((uint8_t *)rowbuf32)

RFN uint16_t rgb565(uint32_t r, uint32_t g, uint32_t b) {
    return (uint16_t)(((r & 0xF8u) << 8) | ((g & 0xFCu) << 3) | (b >> 3));
}

// Brightness scale 0..32 of an RGB565 colour (32 = unchanged): red and blue together, green on its own.
RFN uint16_t shade565(uint16_t c, uint32_t a) {
    uint32_t rb = (((uint32_t)(c & 0xF81Fu) * a) >> 5) & 0xF81Fu;
    uint32_t g  = (((uint32_t)(c & 0x07E0u) * a) >> 5) & 0x07E0u;
    return (uint16_t)(rb | g);
}

RFN uint32_t isqrt_u(uint32_t n) { // floor(sqrt(n)), bit by bit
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

// ---------------------------------------------------------------- drawing

RFN void fb_px(int x, int y, uint16_t c) {
    if ((unsigned)x < (unsigned)W && (unsigned)y < (unsigned)H) {
        FB[y * W + x] = c;
    }
}

RFN uint32_t light_scale(int dot) { // dot of normal and light, -256..256 -> brightness 3..32
    if (dot <= 0) {
        return 3;
    }
    uint32_t a = 3u + (uint32_t)((dot * 29) >> 8);
    return a > 32u ? 32u : a;
}

// Planet: orthographic sphere. For each row the latitude is fixed, along the row the longitude is the arc sine of the
// position over the half chord, so the map is read at (longitude + spin, latitude); light is a dot product per pixel.
RFN void draw_planet(uint32_t spin) {
    const int rinv = 65536 / PL_R;
    for (int dy = -PL_R; dy <= PL_R; dy++) {
        int w = (int)isqrt_u((uint32_t)(PL_R * PL_R - dy * dy));
        if (w < 1) {
            continue;
        }
        int ty   = ((dy + PL_R) * 256) / (2 * PL_R);
        int trow = asin_t[ty] + 64;
        if (trow > 127) {
            trow = 127;
        }
        burst_copy(rowbuf32, (const volatile uint32_t *)(TEX + trow * 256), 8);
        uint32_t         rcp  = (256u << 16) / (2u * (uint32_t)w);
        int              doty = (LIGHT_Y * dy * rinv) >> 16;
        volatile uint16_t *row = FB + (PL_CY + dy) * W + PL_CX;
        for (int x = -w; x <= w; x++) {
            uint32_t t = ((uint32_t)(x + w) * rcp) >> 16;
            if (t > 256u) {
                t = 256u;
            }
            int      z   = (w * cosz_t[t]) >> 8;
            int      dot = (((LIGHT_X * x + LIGHT_Z * z) * rinv) >> 16) + doty;
            uint32_t u   = (uint32_t)(asin_t[t] + (int)spin) & 255u;
            row[x]       = shade565(pal[rowbuf[u]], light_scale(dot));
        }
    }
}

// A plain lit ball (the moon), grey with a few darker patches.
RFN void draw_ball(int cx, int cy, int r) {
    for (int dy = -r; dy <= r; dy++) {
        for (int dx = -r; dx <= r; dx++) {
            int d2 = dx * dx + dy * dy;
            if (d2 > r * r) {
                continue;
            }
            int      nz  = (int)isqrt_u((uint32_t)(r * r - d2));
            int      dot = (LIGHT_X * dx + LIGHT_Y * dy + LIGHT_Z * nz) / r;
            uint16_t c   = rgb565(200, 200, 205);
            if ((((dx + 40) * 7 + (dy + 40) * 13) & 31) < 4 && ((dx * dy) & 3) != 1) { // sparse darker patches
                c = rgb565(150, 150, 158);
            }
            fb_px(cx + dx, cy + dy, shade565(c, light_scale(dot)));
        }
    }
}

RFN void draw_stars(uint32_t t_ms) {
    uint32_t s = 0x1B873593u;
    for (int i = 0; i < 40; i++) {
        s ^= s << 13;
        s ^= s >> 17;
        s ^= s << 5;
        int      x = (int)(s % (uint32_t)W), y = 26 + (int)((s >> 12) % 120u);
        uint32_t ph = ((s >> 24) + (t_ms >> 4) * (1u + (s & 3u))) & 255u; // twinkle: triangle wave
        uint32_t v  = ph < 128u ? ph : 255u - ph;
        v           = 70u + v;
        fb_px(x, y, rgb565(v, v, v));
    }
}

RFN void clear_fb(void) {
    burst_fill((volatile uint32_t *)FB, zero8, (W * H / 2) / 8);
}

// Whole scene without text. t_ms: time since the start of the demo.
RFN void draw_scene(uint32_t t_ms) {
    clear_fb();
    draw_stars(t_ms);
    uint32_t spin = (t_ms / 55u) & 255u;      // one turn in 14 s
    uint32_t phi  = (t_ms / 35u) & 255u;      // moon: one orbit in 9 s
    int      ms   = sin256[phi], mc = sin256[(phi + 64u) & 255u]; // mc > 0: the moon is on this side of the planet
    int      mx   = PL_CX + ((ms * 118) >> 8), my = PL_CY - 6 + ((mc * 14) >> 8), mr = 11 + ((mc * 3) >> 8);
    if (mc <= 0) {
        draw_ball(mx, my, mr); // behind: the planet covers it
    }
    draw_planet(spin);
    if (mc > 0) {
        draw_ball(mx, my, mr); // in front
    }
}

// ---------------------------------------------------------------- text into the frame buffer

RFN const uint8_t *fb_glyph(char c) {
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

// Character cell 6 x 8 pixels times sc; only the set pixels are written (the background stays as drawn).
RFN void fb_text(int x, int y, const char *s, uint16_t col, int sc) {
    for (; *s; s++, x += 6 * sc) {
        const uint8_t *g = fb_glyph(*s);
        for (int row = 0; row < 7; row++) {
            for (int cb = 0; cb < 5; cb++) {
                if (g[row] & (0x10 >> cb)) {
                    for (int j = 0; j < sc; j++) {
                        for (int i = 0; i < sc; i++) {
                            fb_px(x + cb * sc + i, y + row * sc + j, col);
                        }
                    }
                }
            }
        }
    }
}
