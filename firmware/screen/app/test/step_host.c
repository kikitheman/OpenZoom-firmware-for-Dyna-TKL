// SPDX-License-Identifier: GPL-3.0-or-later
// Host test: a page key ends a step of a moving theme early (TH_STOP, theme.h). At every possible place: th_motion says so, and the page drawn after
// it is the same as one that never saw the step. Also that the drawing polls often enough. argv: theme.ozt, seconds.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../font5x7.h"
static uint16_t fb[172][320];
static uint32_t wx, wy, ww, wh, at;
static long     unpolled, longest, polls, stop_at, after; // after: pixels sent since the key was there
static void     put(uint16_t c) {
    if (at < ww * wh) {
        fb[wy + at / ww][wx + at % ww] = c;
    }
    at++;
    unpolled++;
    after += stop_at && polls >= stop_at;
}
static void window(uint32_t x, uint32_t y, uint32_t w, uint32_t h) {
    wx = x, wy = y, ww = w, wh = h, at = 0;
}
static void solid(uint32_t x, uint32_t y, uint32_t w, uint32_t h, uint16_t c) {
    for (uint32_t r = y; r < y + h; r++)
        for (uint32_t k = x; k < x + w; k++) fb[r][k] = c;
}
static void poll(void) {
    longest  = unpolled > longest ? unpolled : longest;
    unpolled = 0;
    polls++;
}
#define TH_W 320u
#define TH_H 172u
#define TH_FILL(x, y, w, h, c) solid((uint32_t)(x), (uint32_t)(y), (uint32_t)(w), (uint32_t)(h), (uint16_t)(c))
#define TH_WINDOW(x, y, w, h) window((uint32_t)(x), (uint32_t)(y), (uint32_t)(w), (uint32_t)(h))
#define TH_PUT(c) put((uint16_t)(c))
#define TH_END() ((void)0)
#define TH_POLL() poll()
#define TH_STOP() (stop_at && polls >= stop_at)
#include "../theme.h"

static struct th_state s;
static void            page(void) { // as draw_status(1)
    th_page_paint(0);
    th_draw(&s, 0, 1);
}

int main(int argc, char **argv) {
    static uint8_t img[0x200000];
    FILE          *f = argc > 1 ? fopen(argv[1], "rb") : 0;
    size_t         n = f ? fread(img, 1, sizeof img, f) : 0;
    uint32_t       end = 500u + 1000u * (argc > 2 ? (uint32_t)atoi(argv[2]) : 3u);
    if (!n) return 2;
    fclose(f);
    th_use(img, sizeof img);
    s.sod = 47229, s.year = 2026, s.month = 12, s.day = 14, s.weekday = 1, s.battery = 87, s.ms = 500, s.val[24] = 3, s.valid = 1ull << 24;
    page();
    long tried = 0, early = 0, wrong = 0, most = 0, late = 0; // late: the most pixels sent after the key
    for (uint32_t ms = 550; ms < end; ms += 50) {
        static uint16_t was[172][320], whole[172][320];
        uint32_t        step = th_motion_at;
        uint8_t         cyc  = th_cyc_shown;
        s.ms = ms;
        memcpy(was, fb, sizeof fb);
        polls = unpolled = longest = th_unpolled = 0;
        stop_at = 0;
        wrong += th_motion(0, ms, 0) != 0;
        poll();
        most        = longest > most ? longest : most;
        long all    = polls; // one more than th_motion's own
        page(); // what the page must look like, whatever happened before
        memcpy(whole, fb, sizeof fb);
        for (long k = 1; k < all; k += all > 40 ? 7 : 1) {
            memcpy(fb, was, sizeof fb);
            th_motion_at = step;
            th_cyc_shown = cyc;
            th_unpolled  = 0;
            polls = after = 0;
            stop_at      = k;
            int stopped  = th_motion(0, ms, 0);
            tried++;
            early += stopped;
            late  = after > late ? after : late;
            stop_at = 0;
            page();
            wrong += memcmp(fb, whole, sizeof fb) != 0 || th_stopped || th_step;
        }
        wrong += th_motion(0, ms, 0) != 0; // the same step again: nothing to do
    }
    printf("tried %ld early %ld late %ld wrong %ld longest-unpolled %ld\n", tried, early, late, wrong, most);
    return wrong || late > 2500 || most > 1000 || early != tried;
}
