// SPDX-License-Identifier: GPL-3.0-or-later
// Renders the status page with theme.h into a picture, as the screen firmware would draw it.
// Usage: theme_host out.rgb565 [theme.ozt] [charge battery os conn layer leds sod year month day weekday]
// Without a theme file the built-in theme is used. Output: 320 x 172 RGB565 little-endian pixels.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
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
    struct th_state s = {0, 87, 1, 5, 1, 2, 13 * 3600 + 7 * 60 + 9, 2026, 12, 14, 1};
    if (argc >= 14) {
        int v[11];
        for (int i = 0; i < 11; i++) v[i] = atoi(argv[3 + i]);
        struct th_state t = {v[0], v[1], v[2], v[3], v[4], v[5], v[6], v[7], v[8], v[9], v[10]};
        s = t;
    }
    for (int y = 0; y < 172; y++)
        for (int x = 0; x < 320; x++) fb[y][x] = 0x1234; // never drawn: shows up in the comparison
    host_fill(0, 0, 320, 172, th_bg);
    (void)th_start_page;
    if (getenv("TH_BEFORE")) { // draw another state first, then only the changes: must equal a fresh drawing
        struct th_state o = {2, 100, 2, 1, 4, 0, 9 * 3600 + 59 * 60 + 59, 2026, 1, 31, 6};
        th_draw(&o, 1);
        th_draw(&s, 0);
    } else {
        th_draw(&s, 1);
    }
    // a second state, drawn over the first, must look the same as drawing it fresh (only changes are drawn)
    FILE *o = fopen(argv[1], "wb");
    fwrite(fb, 2, 320 * 172, o);
    fclose(o);
    return 0;
}
