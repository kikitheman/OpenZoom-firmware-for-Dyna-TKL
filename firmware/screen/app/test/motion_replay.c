// SPDX-License-Identifier: GPL-3.0-or-later
// Replays a theme's moving page on the PC with the firmware's own drawing code (theme.h) and checks the incremental drawing:
//   - no pixel blinks (changes twice in one 50 ms step, or changes and comes back),
//   - every 2 s the screen equals a full redraw of the same moment,
//   - prints a hash of the whole picture after every step ("picture": the same for two builds that show the same thing, however they send it),
//   - prints a hash of everything sent to the display (windows, pixels, fills) and the pixel count: two builds of theme.h that
//     must draw the same thing give the same hash (docs/screen-power.md: how the drawing speed-ups were checked).
// Usage: motion_replay theme.ozt [seconds]          (default 40 s)
//        motion_replay --bench theme.ozt [seconds]  (no checks, no frame buffer: times the drawing code alone; default 120 s)
// Build: gcc -O1 -I firmware/screen/app firmware/screen/app/test/motion_replay.c -o motion_replay
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../font5x7.h"

static uint16_t fb[172][320], before[172][320];
static uint8_t  changes[172][320];
static uint32_t wx, wy, ww, wi;
static long     n_put, n_win, bench;
static uint64_t sh = 1469598103934665603ull, ph = 1469598103934665603ull;
#define MIX(v) (sh = (sh ^ (uint64_t)(v)) * 1099511628211ull)
static void one(uint32_t x, uint32_t y, uint16_t c) {
    if (bench || x >= 320 || y >= 172) {
        return;
    }
    if (fb[y][x] != c) {
        changes[y][x]++;
        fb[y][x] = c;
    }
}
static void host_fill(uint32_t x, uint32_t y, uint32_t w, uint32_t h, uint16_t c) {
    MIX(0xF111);
    MIX(x);
    MIX(y);
    MIX(w);
    MIX(h);
    MIX(c);
    for (uint32_t j = 0; j < h; j++)
        for (uint32_t i = 0; i < w; i++) one(x + i, y + j, c);
}
static void window(uint32_t x, uint32_t y, uint32_t w, uint32_t h) {
    n_win++;
    MIX(x);
    MIX(y << 9);
    MIX(w << 18);
    MIX(h << 27);
    wx = x, wy = y, ww = w, wi = 0;
}
static void put(uint16_t c) {
    n_put++;
    MIX(c);
    one(wx + wi % ww, wy + wi / ww, c);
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
    static uint8_t img[0x200000];
    int            a = 1;
    if (argc > 1 && !strcmp(argv[1], "--bench")) {
        bench = 1;
        a++;
    }
    if (argc <= a) {
        fprintf(stderr, "usage: motion_replay [--bench] theme.ozt [seconds]\n");
        return 2;
    }
    FILE *f = fopen(argv[a], "rb");
    if (!f) {
        return 2;
    }
    size_t n = fread(img, 1, sizeof img, f);
    fclose(f);
    if (!n) {
        return 2;
    }
    uint32_t secs = argc > a + 1 ? (uint32_t)atoi(argv[a + 1]) : bench ? 120u : 40u;
    th_use(img, sizeof img);
    static struct th_state s;
    s.sod     = 13 * 3600 + 7 * 60 + 9;
    s.year    = 2026;
    s.month   = 12;
    s.day     = 14;
    s.weekday = 1;
    s.battery = 87;
    s.ms      = 500;
    s.val[24] = 3;
    s.valid   = 1ull << 24;
    th_page_paint(0);
    th_draw(&s, 0, 1);
    long blinked = 0, steps = 0, worst = 0, wrong = 0;
    for (uint32_t ms = 500; ms < 500u + 1000u * secs; ms += 50) {
        s.ms  = ms;
        s.sod = 13 * 3600 + 7 * 60 + 9 + (int32_t)((ms - 500) / 1000);
        if (ms % 100 == 0) {
            th_draw(&s, 0, 0);
        }
        if (!bench) {
            memset(changes, 0, sizeof changes);
            memcpy(before, fb, sizeof fb);
        }
        th_motion(0, ms, 0);
        steps++;
        if (bench) {
            continue;
        }
        for (int y = 0; y < 172; y++) // the picture after every step
            for (int x = 0; x < 320; x++) ph = (ph ^ fb[y][x]) * 1099511628211ull;
        long k = 0;
        for (int y = 0; y < 172; y++)
            for (int x = 0; x < 320; x++) k += changes[y][x] > 1 || (changes[y][x] && fb[y][x] == before[y][x]);
        blinked += k;
        worst = k > worst ? k : worst;
        if (ms % 2000 == 1500) { // the screen against a full redraw of the same moment
            static uint16_t got[172][320];
            memcpy(got, fb, sizeof fb);
            th_page_paint(0);
            th_draw(&s, 0, 1);
            for (int y = 0; y < 172; y++)
                for (int x = 0; x < 320; x++) wrong += got[y][x] != fb[y][x];
            memcpy(fb, got, sizeof fb);
        }
    }
    printf("picture %016llx sent %016llx pixels %ld windows %ld steps %ld blinked %ld worst %ld unlike-full-redraw %ld\n", (unsigned long long)ph, (unsigned long long)sh, n_put, n_win,
           steps, blinked, worst, wrong);
    return bench ? 0 : (blinked || wrong);
}
