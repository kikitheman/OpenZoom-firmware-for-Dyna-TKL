// SPDX-License-Identifier: GPL-3.0-or-later
// Part of theme.h, only with TH_LOOKS: the looks Glass and Calm of the built-in pages. The PC app draws the same pixels: pc-app/openzoom_app/looks.py.
//
// A page in a look is a theme image like any other (lookimg.h, made by gen_sysimg.py). New in it: a backdrop the screen makes itself (TB_MADE), panels
// that belong to it (TW_PANEL), a ring (TW_RING), round bars (TF_SOFT) and the letters of lookfont.h in place of the system letters.
// The backdrop with its panels is made once a page, into the PSRAM, and only read after that. Glass is the status page out of focus (lk_blur).
//
// Before including theme.h, define: LK_BASE (address of 110,080 bytes for the backdrop), LK_GRID (address of 756 bytes), LK_OK() (both can be used),
// LK_PIX(x, y) (a pixel of the picture the status page was drawn into), LK_HOME_BEGIN() and LK_HOME_END() (around drawing it there: what is drawn then does
// not go to the display).
#define LK_GX 21u
#define LK_GY 12u

static uint8_t  lk_grid_n LK_BSS;              // how often the status page was put out of focus
static uint32_t lk_key LK_BSS, lk_lit LK_BSS; // what the backdrop in the PSRAM was made from; its lit panels, a bit each

TH_CODE static uint32_t lk_of(const uint8_t *img) { // the look of a page image, 0 = none
    const uint8_t *w = img + th_u32(img + 16);
    return img[8] == 2u && img[9] && w[0] == TW_BACKDROP && th_u16(w + 20) == TB_MADE ? th_u16(w + 8) : 0u;
}

// ---------------------------------------------------------------- shapes

LK_FAST static uint32_t lk_isqrt(uint32_t v) {
    uint32_t r = 0, bit = 1u << ((31 - __builtin_clz(v | 1u)) & ~1);
    for (; bit; bit >>= 2) {
        if (v >= r + bit) {
            v -= r + bit;
            r = (r >> 1) + bit;
        } else {
            r >>= 1;
        }
    }
    return r;
}
static inline __attribute__((always_inline)) uint32_t lk_root(uint32_t v) { // for the code that is not in the fast memory itself
    LK_NEED();
    return lk_isqrt(v);
}

TH_INLINE int32_t lk_abs(int32_t v) {
    return v < 0 ? -v : v;
}
TH_INLINE int32_t lk_cover(int32_t sd) { // 0 to 16: how much of a pixel lies inside
    return sd >= 8 ? 0 : sd <= -8 ? 16 : 8 - sd;
}
// How far the middle of a pixel lies outside a rounded box, in 1/16 pixel (less than 0: inside). qx, qy: lk_q of the pixel; r: 1/16 pixel.
TH_INLINE int32_t lk_q(int32_t at, int32_t from, int32_t len, int32_t r) {
    return lk_abs(2 * at + 1 - 2 * from - len) * 8 - (len * 8 - r);
}
TH_INLINE int32_t lk_sd(int32_t qx, int32_t qy, int32_t r) {
    return (qx > 0 && qy > 0 ? (int32_t)lk_root((uint32_t)(qx * qx + qy * qy)) : qx > qy ? qx : qy) - r;
}

// ---------------------------------------------------------------- the backdrop

// A picture out of focus: 21 x 12 colours, 16 pixels apart, each the mean of what lies around it; darker, so that white words stand out, and its colour made `strong` / 256 as strong.
// One that is nearly black gets a breath of blue from the top left. Three bytes each, column by column.
// deep is added everywhere, light fades in from the top left where the picture is dark: a page of glass has the blue below, the page menu the theme's colours.
static const uint8_t lk_deep[3] TH_DATA = {7, 9, 12}, lk_light[3] TH_DATA = {34, 52, 66};
TH_CODE static void lk_blur(volatile uint32_t *to, uint32_t plain, const uint8_t *deep, const uint8_t *light, int32_t strong, int32_t bright) {
    uint8_t g[LK_GX][LK_GY][3];
    for (uint32_t j = 0; j < LK_GX; j++) {
        for (uint32_t k = 0; k < LK_GY; k++) {
            uint32_t r = 0, gr = 0, b = 0;
            for (uint32_t i = 0; i < 16u && !plain; i++) {
                int32_t x = (int32_t)(16u * j + 4u * (i & 3u)) - 6, y = (int32_t)(16u * k + 4u * (i >> 2)) - 6;
                x          = x < 0 ? 0 : x > (int32_t)TH_W - 1 ? (int32_t)TH_W - 1 : x;
                y          = y < 0 ? 0 : y > (int32_t)TH_H - 1 ? (int32_t)TH_H - 1 : y;
                uint32_t c = LK_PIX((uint32_t)x, (uint32_t)y);
                r += c >> 11;
                gr += c >> 5 & 63u;
                b += c & 31u;
            }
            g[j][k][0] = (uint8_t)(r * 255u / 496u);
            g[j][k][1] = (uint8_t)(gr * 255u / 1008u);
            g[j][k][2] = (uint8_t)(b * 255u / 496u);
        }
        TH_POLL();
    }
    for (uint32_t n = 0; n < 2u * (LK_GX + LK_GY) * 3u; n++) { // 1 2 1 along every line, then every column, twice
        uint32_t c = n % 3u, l = n / 3u % (LK_GX + LK_GY), across = l < LK_GY, len = across ? LK_GX : LK_GY;
        uint8_t *p = across ? &g[0][l][c] : &g[l - LK_GY][0][c];
        uint32_t step = across ? 3u * LK_GY : 3u, was = p[0];
        for (uint32_t i = 0; i < len; i++, p += step) {
            uint32_t now = p[0], next = i + 1u < len ? p[step] : now;
            p[0] = (uint8_t)((was + 2u * now + next + 2u) / 4u);
            was  = now;
        }
    }
    uint32_t word = 0, n = 0;
    for (uint32_t j = 0; j < LK_GX; j++) {
        for (uint32_t k = 0; k < LK_GY; k++) {
            int32_t c[3] = {g[j][k][0], g[j][k][1], g[j][k][2]}, l = (c[0] * 77 + c[1] * 150 + c[2] * 29) >> 8;
            int32_t far = (int32_t)(j * j * 6u + (k + 2u) * (k + 2u) * 13u), glow = far < 2560 ? (2560 - far) / 10 : 0; // 0 to 251
            glow        = l < 60 ? glow * (60 - l) / 60 : 0;
            for (uint32_t i = 0; i < 3u; i++) {
                int32_t v = ((l + (c[i] - l) * strong / 256) * bright >> 8) + deep[i] + (light[i] * glow >> 8);
                word |= (uint32_t)(v < 0 ? 0 : v > 255 ? 255 : v) << (8u * (n & 3u));
                if ((++n & 3u) == 0) {
                    *to++ = word;
                    word  = 0;
                }
            }
        }
    }
}

// The status page out of focus, once for every theme. It is drawn as at a fixed moment, so it does not depend on when that is.
TH_CODE static void lk_grid(void) {
    if (lk_grid_ok) {
        return;
    }
    struct th_state        s;
    const struct th_state *now = th_state_now;
    uint32_t               off = th_motion_off;
    LK_HOME_BEGIN();
    th_state_basic(&s, 0, 87, 1, 5, 1, 0, 13 * 3600 + 7 * 60 + 9, 2026, 12, 14, 1);
    th_motion_off = 0;
#ifdef ML_BASE
    ml_apart = 1;
    __typeof__(ml) keep = ml; // the clock itself may be on the display
    uint8_t was = ml_on;
#endif
    th_page_paint(0);
    th_draw(&s, 0, 1);
#ifdef ML_BASE
    ml_apart = 0;
    if (ml_on == 1u) { // silver is too bright for white letters: half as bright behind the glass
        for (uint32_t x = 0; x < TH_W; x++) {
            for (uint32_t y = 0; y < TH_H; y++) {
                LK_PIX(x, y) = LK_PIX(x, y) >> 1 & 0x7BEFu;
            }
        }
    }
    ml = keep;
    ml_on = was;
    if (was) {
        ml_rest(0, 0, TH_W, TH_H);
    }
#endif
    th_motion_off = off;
    th_state_now  = now;
    lk_blur((volatile uint32_t *)LK_GRID, 0, lk_deep, lk_light, 346, 143);
    LK_HOME_END();
    lk_grid_ok = 1;
    lk_grid_n++;
}

TH_CODE static uint32_t lk_is_lit(const uint8_t *w) { // slot 1: while the layer is `dec`, 2: the link
    const struct th_state *s = th_state_now;
    return s && ((w[24] == 1u && s->layer == w[25]) || (w[24] == 2u && s->conn == w[25]));
}

TH_CODE static uint32_t lk_lits(uint8_t page) { // which panels are lit
    uint32_t lit = 0;
    for (uint32_t i = th_page_at[page], k = 0; i < th_page_at[page + 1u] - 1u; i++) {
        const uint8_t *w = th_widget_at((uint8_t)i);
        if (w[0] == TW_PANEL) {
            lit |= lk_is_lit(w) << (k++ & 31u);
        }
    }
    return lit;
}

#if defined(__arm__) // cut off at the largest value, in one instruction
#define LK_SAT(to, v, bits, shift) __asm__("usat %0, #" #bits ", %1, asr #" #shift : "=r"(to) : "r"(v))
#else
#define LK_SAT(to, v, bits, shift) ((to) = (v) >> (shift) < 1u << (bits) ? (v) >> (shift) : (1u << (bits)) - 1u)
#endif
TH_INLINE uint32_t lk_565(uint32_t r, uint32_t g, uint32_t b, uint32_t d) { // colours times 256; d: the dots, 0 to 15 times 64
    uint32_t x, y, z;
    LK_SAT(x, r + 2u * d, 5, 11);
    LK_SAT(y, g + d, 6, 10);
    LK_SAT(z, b + 2u * d, 5, 11);
    return x << 11 | y << 5 | z;
}

// What a panel does to a pixel: a shadow of s/256, then m/256 of its light.
struct lk_tone {
    int32_t s, m;
};
TH_INLINE void lk_tone(struct lk_tone *t, uint32_t look, uint32_t lit, int32_t a, int32_t sd, int32_t far) {
    int32_t cov = lk_cover(sd), s = look == 1u && cov < 16 ? 96 - (far > 0 ? far : 0) : 0, rim = cov - lk_cover(sd + 16);
    int32_t m = look == 1u ? (cov * (lit ? 67 : 33) + rim * a) >> 4 : lit ? (cov * 41 + rim * 190) >> 4 : rim * 33 >> 4;
    t->s      = s > 0 ? (66 * s * s / 9216) * (16 - cov) >> 4 : 0;
    t->m      = m > 256 ? 256 : m;
}
LK_FAST static void lk_mix(uint16_t *p, const uint16_t *end, const struct lk_tone *t, uint32_t red, uint32_t green, uint32_t blue) {
    int32_t s = t->s, m = t->m;
    for (uint16_t *q = p; s && q < end; q++) {
        *q = (uint16_t)(*q - ((int32_t)*q * s >> 8));
    }
    for (; m && p < end; p += 3) {
        int32_t r = p[0], g = p[1], b = p[2];
        p[0] = (uint16_t)(r + (((int32_t)red - r) * m >> 8));
        p[1] = (uint16_t)(g + (((int32_t)green - g) * m >> 8));
        p[2] = (uint16_t)(b + (((int32_t)blue - b) * m >> 8));
    }
}

// One panel over a row of the backdrop (from x0 to before x1; v: its colours times 256). Its left and right ends are mirrored, and between them every pixel
// gets the same.
LK_FAST static void lk_panel(const uint8_t *w, uint32_t look, uint32_t lit, int32_t x0, int32_t x1, int32_t y, uint16_t *v) {
    int32_t bx = th_u16(w + 4) - 6, by = th_u16(w + 6), wide = th_u16(w + 8) + 12, bh = th_u16(w + 10), r = 16 * w[20];
    if (y < by - 6 || y >= by + bh + 9 || bx >= x1 || bx + wide <= x0) {
        return;
    }
    int32_t        qy = lk_q(y, by, bh, r), qs = lk_q(y, by + 2, bh, r), d = (y - by) * 256 / bh, a, i = 0;
    uint32_t       red = 65280, green = 65280, blue = 65280;
    int32_t        ends = qy <= -40 ? 10 : w[20] + 9; // the pixels of an end; those after it lie 40 or more inside from the side
    struct lk_tone t;
    d = d < 0 ? 0 : d > 256 ? 256 : d;
    a = d < 115 ? 141 - 105 * d / 115 : 36 - 16 * (d - 115) / 141;
    if (look == 2u && lit) {
        red = 0x8F00, green = 0xCF00, blue = 0xBA00;
    }
#define LK_MIX(from, to) \
    do { \
        int32_t f_ = (from) > x0 ? (from) : x0, t_ = (to) < x1 ? (to) : x1; \
        if (f_ < t_ && (t.s || t.m)) { \
            lk_mix(v + 3 * (f_ - x0), v + 3 * (t_ - x0), &t, red, green, blue); \
        } \
    } while (0)
    for (; i < ends && 2 * i < wide; i++) {
        int32_t qx = lk_q(i, 6, wide - 12, r), other = wide - 1 - i;
        lk_tone(&t, look, lit, a, lk_sd(qx, qy, r), lk_sd(qx, qs, r));
        LK_MIX(bx + i, bx + i + 1);
        if (other != i) {
            LK_MIX(bx + other, bx + other + 1);
        }
    }
    if (2 * i < wide) {
        lk_tone(&t, look, lit, a, (qy > -40 ? qy : -40) - r, (qs > -40 ? qs : -40) - r);
        LK_MIX(bx + i, bx + wide - i);
    }
#undef LK_MIX
}

typedef uint32_t __attribute__((may_alias)) lk_word;
LK_FAST static void lk_copy(volatile uint32_t *to, const lk_word *from, uint32_t n) { // words; eight at a time is quicker for the PSRAM too
#ifdef __arm__
    for (; n >= 8u; n -= 8u) {
        __asm__ volatile("ldmia %[f]!, {r3-r6, r8-r10, r12}\n stmia %[t]!, {r3-r6, r8-r10, r12}\n"
                         : [t] "+l"(to), [f] "+l"(from)::"r3", "r4", "r5", "r6", "r8", "r9", "r10", "r12", "memory");
    }
#endif
    for (; n; n--) {
        *to++ = *from++;
    }
}

// Makes a part of the backdrop (the ends exclusive) of the page in use, panels and all.
LK_FAST static void lk_make(uint8_t page, uint32_t look, int32_t x0, int32_t y0, int32_t x1, int32_t y1) {
    static const uint8_t bayer[16] TH_DATA = {0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5};
    uint32_t             grid[LK_GX * LK_GY * 3u / 4u];
    uint16_t             v[TH_W * 3u] __attribute__((aligned(4)));
    lk_word             *line = (lk_word *)v; // the row's pixels take the place of its colours: never ahead of what is still read
    const uint8_t       *g = (const uint8_t *)grid;
    x0 = x0 < 0 ? 0 : x0 & ~1; // whole words
    y0 = y0 < 0 ? 0 : y0;
    x1 = x1 > (int32_t)TH_W ? (int32_t)TH_W : (x1 + 1) & ~1;
    y1 = y1 > (int32_t)TH_H ? (int32_t)TH_H : y1;
    if (look == 1u) {
        lk_copy(grid, (const uint32_t *)LK_GRID, sizeof grid / 4u);
    }
    for (int32_t y = y0; y < y1; y++) {
        const uint8_t *dots = bayer + (y & 3) * 4;
        uint32_t       d0 = 64u * dots[x0 & 3], d1 = 64u * dots[(x0 & 3) + 1], d2 = 64u * dots[(x0 & 3) ^ 2], d3 = 64u * dots[((x0 & 3) ^ 2) + 1], any = 0;
        lk_word       *to = line;
        uint32_t       f  = (uint32_t)y & 15u;
        uint16_t      *p = v;
        for (uint32_t i = th_page_at[page]; i < th_page_at[page + 1u] - 1u && !any; i++) { // is there a panel in this row?
            const uint8_t *w = th_widget_at((uint8_t)i);
            any              = w[0] == TW_PANEL && y >= th_u16(w + 6) - 6 && y < th_u16(w + 6) + th_u16(w + 10) + 9;
        }
        if (look == 1u) {
            for (int32_t x = x0, end; x < x1; x = end) { // between four points of the grid
                const uint8_t *q = g + 3u * LK_GY * ((uint32_t)x >> 4) + 3u * ((uint32_t)y >> 4), *n = q + 3u * LK_GY;
                uint32_t       at = (uint32_t)x & 15u, c0, c1, c2, e0, e1, e2;
                c0 = q[0] * (16u - f) + q[3] * f, c1 = q[1] * (16u - f) + q[4] * f, c2 = q[2] * (16u - f) + q[5] * f;
                e0 = n[0] * (16u - f) + n[3] * f - c0, e1 = n[1] * (16u - f) + n[4] * f - c1, e2 = n[2] * (16u - f) + n[5] * f - c2;
                c0 = c0 * 16u + e0 * at, c1 = c1 * 16u + e1 * at, c2 = c2 * 16u + e2 * at;
                end = (x | 15) + 1;
                end = end < x1 ? end : x1;
                if (any) {
                    for (uint16_t *stop = p + 3 * (end - x); p < stop; p += 3) {
                        p[0] = (uint16_t)c0, p[1] = (uint16_t)c1, p[2] = (uint16_t)c2;
                        c0 += e0, c1 += e1, c2 += e2;
                    }
                    continue;
                }
                for (lk_word *stop = to + (end - x) / 2; to < stop;) {
                    uint32_t two = lk_565(c0, c1, c2, d0), t;
                    c0 += e0, c1 += e1, c2 += e2;
                    *to++ = two | lk_565(c0, c1, c2, d1) << 16;
                    c0 += e0, c1 += e1, c2 += e2;
                    t = d0, d0 = d2, d2 = t;
                    t = d1, d1 = d3, d3 = t;
                }
            }
        } else {
            uint32_t up = 171u - (uint32_t)y, dn = (uint32_t)y, c0 = (0x18u * up + 0x0Du * dn) * 256u / 171u, c1 = (0x1Bu * up + 0x0Fu * dn) * 256u / 171u,
                     c2 = (0x1Du * up + 0x10u * dn) * 256u / 171u;
            if (any) {
                for (uint16_t *stop = p + 3 * (x1 - x0); p < stop; p += 3) {
                    p[0] = (uint16_t)c0, p[1] = (uint16_t)c1, p[2] = (uint16_t)c2;
                }
            } else {
                uint32_t a = lk_565(c0, c1, c2, d0) | lk_565(c0, c1, c2, d1) << 16, b = lk_565(c0, c1, c2, d2) | lk_565(c0, c1, c2, d3) << 16;
                for (lk_word *stop = to + (x1 - x0) / 2; to < stop;) {
                    *to++ = a;
                    if (to < stop) {
                        *to++ = b;
                    }
                }
            }
        }
        if (any) {
            for (uint32_t i = th_page_at[page]; i < th_page_at[page + 1u] - 1u; i++) {
                const uint8_t *w = th_widget_at((uint8_t)i);
                if (w[0] == TW_PANEL) {
                    lk_panel(w, look, lk_is_lit(w), x0, x1, y, v);
                }
            }
            p = v;
            for (lk_word *stop = line + (x1 - x0) / 2; to < stop; p += 6) {
                uint32_t t = lk_565(p[0], p[1], p[2], d0) | lk_565(p[3], p[4], p[5], d1) << 16;
                *to++ = t;
                t = d0, d0 = d2, d2 = t;
                t = d1, d1 = d3, d3 = t;
            }
        }
        lk_copy((volatile uint32_t *)LK_AT(x0, y), line, (uint32_t)(x1 - x0) / 2u);
        TH_POLL();
    }
}

// The backdrop of the page about to be painted: made again only if it is another one.
TH_CODE static void lk_ready(uint8_t page) {
    uint32_t look = th_back.p, key = (2166136261u ^ look) * 16777619u, lit = lk_lits(page);
    key = look == 1u ? (key ^ lk_grid_n) * 16777619u : key;
    for (uint32_t i = th_page_at[page]; i < th_page_at[page + 1u] - 1u; i++) {
        const uint8_t *w = th_widget_at((uint8_t)i);
        for (uint32_t k = 4; w[0] == TW_PANEL && k < 26u; k++) {
            key = (key ^ w[k]) * 16777619u;
        }
    }
    key |= 1u;
    if (key != lk_key || lit != lk_lit) {
        LK_NEED();
        lk_make(page, look, 0, 0, TH_W, TH_H);
        lk_key = key;
        lk_lit = lit;
    }
}

// Another panel is lit now: these places of the backdrop anew, and whatever stands on them.
TH_CODE static void lk_relight(uint8_t page) {
    uint32_t lit = lk_lits(page), other = lit ^ lk_lit;
    lk_lit = lit;
    for (uint32_t i = th_page_at[page], k = 0; other && i < th_page_at[page + 1u] - 1u; i++) {
        const uint8_t *w = th_widget_at((uint8_t)i);
        if (w[0] != TW_PANEL || !(other >> (k++ & 31u) & 1u)) {
            continue;
        }
        uint32_t x = th_u16(w + 4), y = th_u16(w + 6), x1 = x + th_u16(w + 8) + 6u, y1 = y + th_u16(w + 10) + 9u;
        x = x > 6u ? x - 6u : 0u;
        y = y > 6u ? y - 6u : 0u;
        LK_NEED();
        lk_make(page, th_back.p, (int32_t)x, (int32_t)y, (int32_t)x1, (int32_t)y1);
        th_back_rect(x, y, x1 - x, y1 - y);
        for (uint32_t n = th_page_at[page]; n < th_page_at[page + 1u] - 1u; n++) {
            uint32_t b[4];
            if (th_taken_box((uint8_t)n, b) && x < b[0] + b[2] && b[0] < x1 && y < b[1] + b[3] && b[1] < y1) {
                th_drawn[n].hash = 0;
                th_drawn[n].w    = 0;
            }
        }
    }
}

// ---------------------------------------------------------------- what is drawn over it

TH_CODE static void lk_bar(const uint8_t *w, uint32_t pct, uint16_t col, uint16_t track) {
    int32_t  bx = th_u16(w + 4), by = th_u16(w + 6), bw = th_u16(w + 8), bh = th_u16(w + 10), r = 8 * bh, fill = pct ? bw * (int32_t)pct / 100 : 0;
    uint16_t row[TH_SPAN];
    fill = pct && fill < bh ? bh : fill;
    TH_WINDOW((uint32_t)bx, (uint32_t)by, (uint32_t)bw, (uint32_t)bh);
    for (int32_t y = by; y < by + bh; y++) {
        for (int32_t x = bx, n; x < bx + bw; x += n) {
            n = bx + bw - x < (int32_t)TH_SPAN ? bx + bw - x : (int32_t)TH_SPAN;
            th_back_row((uint32_t)x, (uint32_t)y, (uint32_t)n, row);
            for (int32_t k = 0; k < n; k++) {
                uint16_t c = th_blend(row[k], track, 3u * (uint32_t)lk_cover(lk_sd(lk_q(x + k, bx, bw, r), lk_q(y, by, bh, r), r)), 256u);
                row[k]     = fill ? th_blend(c, col, 16u * (uint32_t)lk_cover(lk_sd(lk_q(x + k, bx, fill, r), lk_q(y, by, bh, r), r)), 256u) : c;
            }
            TH_PUTS(row, (uint32_t)n);
        }
    }
    TH_END();
}

// One bar of the spectrum, from old pixels high to high: only the rows that change.
TH_CODE static void lk_band(int32_t bx, int32_t bw, int32_t foot, int32_t old, int32_t high, uint32_t s1, uint32_t s2, uint32_t h, const uint16_t *col) {
    int32_t  most = old > high ? old : high, least = old > high ? high : old, r = 8 * (bw < high ? bw : high);
    int32_t  end = least >= 2 * bw ? foot - least + bw : foot;
    uint16_t row[TH_SPAN];
    TH_WINDOW((uint32_t)bx, (uint32_t)(foot - most), (uint32_t)bw, (uint32_t)(end - foot + most));
    for (int32_t y = foot - most; y < end; y++) {
        uint32_t up = (uint32_t)(foot - 1 - y);
        uint16_t c  = up < s1 ? col[0] : up < s2 ? th_blend(col[0], col[1], up - s1, s2 - s1) : th_blend(col[1], col[2], up - s2, h - s2);
        th_back_row((uint32_t)bx, (uint32_t)y, (uint32_t)bw, row);
        for (int32_t k = 0; k < bw && y >= foot - high; k++) {
            row[k] = th_blend(row[k], c, 16u * (uint32_t)lk_cover(lk_sd(lk_q(bx + k, bx, bw, r), lk_q(y, foot - high, high, r), r)), 256u);
        }
        TH_PUTS(row, (uint32_t)bw);
    }
    TH_END();
}

// The ring of the timer: x, y its middle, w its radius, h how thick; lit: the time left, or the seconds of a stopwatch.
TH_CODE static void lk_ring(const uint8_t *w, const struct th_state *s, int hash_only, uint32_t *hash) {
    int32_t  cx = th_u16(w + 4), cy = th_u16(w + 6), r = 16 * th_u16(w + 8), t = 8 * th_u16(w + 10), out = th_u16(w + 8) + th_u16(w + 10) / 2 + 2;
    uint16_t fg = th_u16(w + 12), track = th_u16(w + 14), row[TH_SPAN];
    int32_t  part = 0;
    if (s->tmode == 1u) {
        part = (int32_t)(s->tsecs % 60u * 256u / 60u);
    } else if (s->tmode && s->ttotal) {
        part = s->tsecs >= s->ttotal ? 256 : (int32_t)(s->tsecs * 256u / s->ttotal);
    }
    *hash = th_hash("", fg | (uint32_t)track << 16, (uint32_t)part);
    if (hash_only) {
        return;
    }
    int32_t  ex = r * th_sin256((uint32_t)part & 255u) / 127, ey = -(r * th_sin256((uint32_t)(part + 64) & 255u) / 127);
    uint32_t lo = (uint32_t)((r - t - 24) * (r - t - 24)), hi = (uint32_t)((r + t + 24) * (r + t + 24));
    lo          = r > t + 24 ? lo : 0u;
    for (int32_t y = cy - out; y <= cy + out; y++) {
        int32_t py = 16 * (y - cy), n = 0, from = 0;
        for (int32_t x = cx - out; x <= cx + out + 1; x++) {
            int32_t  px = 16 * (x - cx);
            uint32_t q  = (uint32_t)(px * px + py * py);
            if (x > cx + out || q < lo || q > hi || n == (int32_t)TH_SPAN) { // the run of pixels ends
                if (n) {
                    TH_WINDOW((uint32_t)from, (uint32_t)y, (uint32_t)n, 1u);
                    TH_PUTS(row, (uint32_t)n);
                    TH_END();
                    n = 0;
                }
                if (x > cx + out || q < lo || q > hi) {
                    continue;
                }
            }
            if (!n) {
                from = x;
            }
            int32_t  cov = lk_cover(lk_abs((int32_t)lk_root(q) - r) - t), on = 0;
            uint16_t c   = th_blend(th_back_at((uint32_t)x, (uint32_t)y), track, 3u * (uint32_t)cov, 256u);
            if (part) {
                int right = px >= 0, past = ex * py - ey * px > 0; // past: clockwise behind the end
                if (part >= 256 || (part <= 128 ? right && !past : right || !past)) {
                    on = cov;
                }
                if (on != 16 && part < 256) { // the round ends
                    int32_t a = lk_cover((int32_t)lk_root((uint32_t)(px * px + (py + r) * (py + r))) - t);
                    int32_t b = lk_cover((int32_t)lk_root((uint32_t)((px - ex) * (px - ex) + (py - ey) * (py - ey))) - t);
                    on        = on > a ? on : a;
                    on        = on > b ? on : b;
                }
                c = th_blend(c, fg, 16u * (uint32_t)on, 256u);
            }
            row[n++] = c;
        }
        TH_POLL();
    }
}

// Up to two of the big pictures (place 8 of the letters) over each other: a in the colour ca, b (0: none) in cb.
TH_CODE static void lk_signs(uint32_t x, uint32_t y, uint32_t a, uint16_t ca, uint32_t b, uint16_t cb) {
    const uint8_t *f = th_lookfont + th_u32(th_lookfont + 28), *ea = f + 8 + 8u * a, *eb = f + 8 + 8u * b;
    uint32_t       gw = ea[0], gh = f[0], line = (gw + 1u) / 2u;
    if (x + gw > TH_W || y + gh > TH_H) {
        return;
    }
    TH_WINDOW(x, y, gw, gh);
    for (uint32_t r = 0; r < gh; r++) {
        const uint8_t *pa = th_lookfont + th_u32(ea + 4) + r * line, *pb = th_lookfont + th_u32(eb + 4) + r * line;
        uint16_t       row[TH_SPAN];
        for (uint32_t from = 0, n; from < gw; from += n) {
            n = gw - from < TH_SPAN ? gw - from : TH_SPAN;
            th_back_row(x + from, y + r, n, row);
            for (uint32_t k = 0; k < n; k++) {
                uint32_t at = from + k, v = pa[at >> 1] >> (at & 1u ? 0 : 4) & 15u;
                row[k]     = v ? th_blend(row[k], ca, v, 15u) : row[k];
                v          = b ? pb[at >> 1] >> (at & 1u ? 0 : 4) & 15u : 0u;
                row[k]     = v ? th_blend(row[k], cb, v, 15u) : row[k];
            }
            TH_PUTS(row, n);
        }
        TH_POLL();
    }
    TH_END();
}

// The album cover's round corners: a pixel of it (from its corner) over the backdrop; n = its size.
TH_CODE __attribute__((unused)) static uint16_t lk_corner(uint16_t c, int32_t x, int32_t y, uint32_t left, uint32_t top, int32_t n) {
    if ((x >= 12 && x < n - 12) || (y >= 12 && y < n - 12)) {
        return c;
    }
    return th_blend(*LK_AT(left + (uint32_t)x, top + (uint32_t)y), c, (uint32_t)lk_cover(lk_sd(lk_q(x, 0, n, 192), lk_q(y, 0, n, 192), 192)), 16u);
}

// ---------------------------------------------------------------- pages that no menu lists

#define LK_UPLOAD 0u  // string 5: what comes in, value 32: how much of it in per cent
#define LK_INSTALL 2u // a new firmware goes into place
#define LK_NOTHING 1u // the picture page without a picture
// -> 0: no look is chosen, or it cannot be drawn: the caller draws the plain page. The status page may be half erased here, so Glass needs its ground from
// before (lk_grid); without it the page is Calm.
TH_CODE static int lk_extra(uint32_t which, const struct th_state *s, int all) {
    if (all) {
        lk_on = (uint8_t)(LK_OK() ? th_look : 0u);
        lk_on = lk_on == 1u && !lk_grid_ok ? 2u : lk_on;
    }
    uint8_t look = lk_on;
    if (!look) {
        return 0;
    }
    struct th_ctx  c;
    const uint8_t *sys = th_sys;
    uint8_t        nb  = th_nb;
    th_ctx_save(&c);
    th_ctx_load(th_lextra[look - 1u][which]);
    th_nb   = 0;
    th_sys  = th_lookfont;
    lk_page = 1;
    if (all) {
        th_page_paint(0);
    }
    th_draw(s, 0, all);
    lk_page = 0;
    th_sys  = sys;
    th_nb   = nb;
    th_ctx_restore(&c);
    lk_on = look;
    return 1;
}
