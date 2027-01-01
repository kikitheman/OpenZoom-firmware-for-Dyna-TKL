// SPDX-License-Identifier: GPL-3.0-or-later
// Renders the status page with theme.h into a picture, as the screen firmware would draw it.
// Usage: theme_host out.rgb565 [theme.ozt] [charge battery os conn layer leds sod year month day weekday]
// Without a theme file the built-in theme is used. Output: 320 x 172 RGB565 little-endian pixels.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../font5x7.h"

static uint16_t fb[172][320];
static uint32_t wx, wy, ww, wh, wi;
static void host_fill(uint32_t x, uint32_t y, uint32_t w, uint32_t h, uint16_t c) {
    if (x + w > 320 || y + h > 172) {
        fprintf(stderr, "fill outside the screen: %u %u %u %u\n", x, y, w, h);
        exit(2);
    }
    for (uint32_t j = 0; j < h; j++)
        for (uint32_t i = 0; i < w; i++) fb[y + j][x + i] = c;
}
static void window(uint32_t x, uint32_t y, uint32_t w, uint32_t h) {
    if (x + w > 320 || y + h > 172) {
        fprintf(stderr, "window outside the screen\n");
        exit(2);
    }
    wx = x, wy = y, ww = w, wh = h, wi = 0;
}
static void put(uint16_t c) {
    if (wi >= ww * wh) {
        fprintf(stderr, "too many pixels for the window\n");
        exit(2);
    }
    fb[wy + wi / ww][wx + wi % ww] = c;
    wi++;
}
#define TH_W 320u
#define TH_H 172u
#define TH_FILL(x, y, w, h, c) host_fill((x), (y), (w), (h), (c))
#define TH_WINDOW(x, y, w, h) window((x), (y), (w), (h))
#define TH_PUT(c) put(c)
#define TH_END() ((void)0)
#define TH_POLL() ((void)0)
#define TH_LOOKS // the looks Glass and Calm of the built-in pages (looks.h)
static uint32_t lk_ram[320 * 172 / 2], lk_grid_ram[256];
#define LK_BASE ((uintptr_t)lk_ram)
#define LK_GRID ((uintptr_t)lk_grid_ram)
#define LK_OK() 1
#define LK_PIX(x, y) fb[y][x] // the page is painted over it at once
#define LK_HOME_BEGIN() ((void)0)
#define LK_HOME_END() ((void)0)
#include "../theme.h"

// Spectrum levels from the environment: "v,v,v" -> n values
static uint32_t parse_bands(const char *v, uint8_t *out) {
    uint32_t n = 0;
    while (*v && n < TH_BANDS_MAX) {
        char *end;
        out[n++] = (uint8_t)strtol(v, &end, 10);
        v        = *end == ',' ? end + 1 : end;
    }
    return n;
}
// Puts the levels on the screen state as they are (no fall-off), as if a frame had just arrived at time ms.
static void load_bands(const char *v, uint32_t ms) {
    uint8_t  b[TH_BANDS_MAX];
    uint32_t n = parse_bands(v, b);
    for (uint32_t i = 0; i < TH_BANDS_MAX; i++) th_band[i] = i < n ? b[i] : 0;
    th_band_at = (uint16_t)ms;
}

int main(int argc, char **argv) {
    static uint8_t img[0x200000];
    const uint8_t *theme = 0;
    if (argc > 2 && argv[2][0] && argv[2][0] != '-') {
        FILE *f = fopen(argv[2], "rb");
        if (!f) return 1;
        size_t n = fread(img, 1, sizeof img, f);
        fclose(f);
        (void)n;
        theme = img;
    }
    th_use(theme, sizeof img);
    if (getenv("TH_BMASK")) { // which built-in pages exist (command 0x74)
        th_bmask = (uint16_t)atoi(getenv("TH_BMASK"));
        th_builtin_rebuild();
    }
    static const char *const pc_page[2] = {"TH_NOTIF", "TH_MEDIA"}; // pages from the PC (commands 0x7B, 0x7A)
    for (int k = 0; k < 2; k++) {
        static uint8_t page_img[2][448];
        FILE          *f = getenv(pc_page[k]) ? fopen(getenv(pc_page[k]), "rb") : 0;
        if (!f) continue;
        size_t n = fread(page_img[k], 1, sizeof page_img[k], f);
        fclose(f);
        if (!th_valid(page_img[k], (uint32_t)n)) {
            fprintf(stderr, "the page from the PC is not valid\n");
            return 3;
        }
        th_pc_img[k] = page_img[k];
    }
    if (argc > 2 && argv[2][0] == '-' && argv[2][1] == 'd') { // dump the built-in theme
        fwrite(th_default, 1, sizeof th_default, stdout);
        return 0;
    }
    if (getenv("TH_SPCOL")) { // the spectrum page's colours (command 0x74): "low,middle,top"
        char *v = getenv("TH_SPCOL");
        for (int i = 0; i < 3; i++) th_sp_col[i] = (uint16_t)strtol(v, &v, 10), v += *v == ',';
    }
    th_look = getenv("TH_LOOK") ? (uint8_t)atoi(getenv("TH_LOOK")) : 0;
    struct th_state s;
    th_state_basic(&s, 0, 87, 1, 5, 1, 2, 13 * 3600 + 7 * 60 + 9, 2026, 12, 14, 1);
    if (argc >= 14) {
        int v[11];
        for (int i = 0; i < 11; i++) v[i] = atoi(argv[3 + i]);
        th_state_basic(&s, (uint8_t)v[0], (uint8_t)v[1], (uint8_t)v[2], (uint8_t)v[3], (uint8_t)v[4], (uint8_t)v[5], v[6],
                       (uint16_t)v[7], (uint8_t)v[8], (uint8_t)v[9], (uint8_t)v[10]);
    }
    for (int y = 0; y < 172; y++)
        for (int x = 0; x < 320; x++) fb[y][x] = 0x1234; // never drawn: shows up in the comparison
    // optional extras from the environment: TH_PAGE, TH_MS, TH_VALUES="slot=value,..." TH_STR="slot=text;slot=text"
    uint8_t page = getenv("TH_PAGE") ? (uint8_t)atoi(getenv("TH_PAGE")) : 0;
    if (getenv("TH_MS")) s.ms = (uint32_t)strtoul(getenv("TH_MS"), 0, 10);
    if (getenv("TH_VALUES")) {
        char *v = getenv("TH_VALUES"), *end;
        while (*v) {
            long slot = strtol(v, &end, 10);
            long val  = strtol(end + 1, &end, 10);
            s.val[slot] = (int16_t)val;
            s.valid |= 1ull << slot;
            v = *end == ',' ? end + 1 : end;
        }
    }
    if (getenv("TH_TIMER")) { // "mode,seconds"
        s.tmode  = (uint8_t)atoi(getenv("TH_TIMER"));
        s.tsecs = (uint32_t)atoi(strchr(getenv("TH_TIMER"), ',') + 1);
        if (getenv("TH_TOTAL")) s.ttotal = (uint32_t)atoi(getenv("TH_TOTAL"));
    }
    if (getenv("TH_FLAGS")) s.flags = (uint8_t)atoi(getenv("TH_FLAGS"));
    if (getenv("TH_STR")) {
        char *v = getenv("TH_STR"), *end;
        while (*v) {
            long slot = strtol(v, &end, 10);
            char *t   = end + 1, *semi = strchr(t, ';');
            size_t n  = semi ? (size_t)(semi - t) : strlen(t);
            memcpy(s.str[slot], t, n > 31 ? 31 : n);
            v = semi ? semi + 1 : t + n;
        }
    }
    if (getenv("TH_EXTRA")) { // "0,1": a page of lk_extra, first with another state, then only the changes
        struct th_state o;
        th_state_basic(&o, 0, 0, 0, 0, 0, 0, -1, 0, 0, 0, 0);
        int which = atoi(getenv("TH_EXTRA")), more = atoi(strchr(getenv("TH_EXTRA"), ',') + 1);
        if (th_look == 1 && !getenv("TH_NOGRID")) lk_grid();
        if (more) {
            o.val[32] = 7, o.valid = 1ull << 32, strcpy(o.str[5], "Uploading theme");
            if (!lk_extra((uint32_t)which, &o, 1)) return 4;
        }
        if (!lk_extra((uint32_t)which, &s, !more)) return 4;
        FILE *o2 = fopen(argv[1], "wb");
        fwrite(fb, 2, 320 * 172, o2);
        fclose(o2);
        return 0;
    }
    th_page_paint(page);
    (void)th_start_page;
    if (getenv("TH_BANDS_SEQ")) { // TH_BANDS_SEQ="a,b;c,d": frames fed 100 ms apart (with the screen's fall-off), drawn after each;
        char *v = getenv("TH_BANDS_SEQ"); // then TH_BANDS_STEPS="ms,ms": redraws at those times (the bars sink when no frame comes)
        for (uint32_t k = 0; *v; k++) {
            uint8_t  b[TH_BANDS_MAX];
            char    *semi = strchr(v, ';');
            uint32_t n    = parse_bands(v, b);
            th_bands_feed(b, n, 100u * k);
            s.ms = 100u * k;
            th_draw(&s, page, k == 0);
            v = semi ? semi + 1 : v + strlen(v);
        }
        if (getenv("TH_BANDS_STEPS")) {
            for (const char *t = getenv("TH_BANDS_STEPS"); *t;) {
                char *end;
                s.ms = (uint32_t)strtoul(t, &end, 10);
                th_draw(&s, page, 0);
                t = *end == ',' ? end + 1 : end;
            }
        }
    } else if (getenv("TH_BEFORE")) { // draw another state first, then only the changes: must equal a fresh drawing
        struct th_state o;
        th_state_basic(&o, 2, 100, 2, 1, 4, 0, 9 * 3600 + 59 * 60 + 59, 2026, 1, 31, 6);
        if (getenv("TH_STR_BEFORE")) strncpy(o.str[0], getenv("TH_STR_BEFORE"), TH_TEXT_MAX); // another string 0 first
        if (getenv("TH_BANDS_BEFORE")) { // another spectrum first
            o.ms = s.ms;
            load_bands(getenv("TH_BANDS_BEFORE"), s.ms);
        }
        th_draw(&o, page, 1);
        if (getenv("TH_BANDS")) load_bands(getenv("TH_BANDS"), s.ms);
        th_draw(&s, page, 0);
    } else {
        if (getenv("TH_BANDS")) load_bands(getenv("TH_BANDS"), s.ms);
        th_draw(&s, page, 1);
    }
    if (getenv("TH_MOTION_TO")) { // the moving dots, step by step from TH_MS to this time
        for (uint32_t ms = s.ms; ms <= (uint32_t)atoi(getenv("TH_MOTION_TO")); ms += TH_MOTION_MS) th_motion(page, ms, 0);
    }
    // a second state, drawn over the first, must look the same as drawing it fresh (only changes are drawn)
    FILE *o = fopen(argv[1], "wb");
    fwrite(fb, 2, 320 * 172, o);
    fclose(o);
    return 0;
}
