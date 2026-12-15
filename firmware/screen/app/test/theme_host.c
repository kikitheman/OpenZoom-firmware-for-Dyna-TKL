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
#include "../theme.h"

int main(int argc, char **argv) {
    static uint8_t img[0x40000];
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
    if (argc > 2 && argv[2][0] == '-' && argv[2][1] == 'd') { // dump the built-in theme
        fwrite(th_default, 1, sizeof th_default, stdout);
        return 0;
    }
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
    th_page_paint(page);
    (void)th_start_page;
    if (getenv("TH_BEFORE")) { // draw another state first, then only the changes: must equal a fresh drawing
        struct th_state o;
        th_state_basic(&o, 2, 100, 2, 1, 4, 0, 9 * 3600 + 59 * 60 + 59, 2026, 1, 31, 6);
        th_draw(&o, page, 1);
        th_draw(&s, page, 0);
    } else {
        th_draw(&s, page, 1);
    }
    // a second state, drawn over the first, must look the same as drawing it fresh (only changes are drawn)
    FILE *o = fopen(argv[1], "wb");
    fwrite(fb, 2, 320 * 172, o);
    fclose(o);
    return 0;
}
