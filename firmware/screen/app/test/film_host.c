// SPDX-License-Identifier: GPL-3.0-or-later
// Plays the film of a theme's first page with the firmware's own code (film.h) and checks it:
//   - every picture of the film, the way back to the first one included, equals the PC's unpacking (--check FILE: raw RGB565, the panel's order),
//   - what the display shows after each step equals the page drawn in one go over the same picture (a level of difference where letters are mixed),
//   - nothing is sent twice in one step and no strip is left out.
// Usage: film_host theme.ozt [--check FILE] [--dump FILE] [--damage N]     (--dump: one loop as the display shows it, 60 a second, raw RGB565 in its order)
//     (--damage: N times with random bytes changed; only that nothing is written or read wrongly)
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../font5x7.h"

static uint16_t lcd[320][172], page_px[172][320], pic[7][320 * 172];
static uint32_t over[320 * 176], wx, wy, ww, wi, line, spans[2];
static int      into, sent[80], twice;
static void one(uint32_t x, uint32_t y, uint16_t c) {
    if (x >= 320 || y >= 172) { fprintf(stderr, "outside the screen\n"); exit(2); }
    if (into) { pic[into][(319 - x) * 172 + y] = c; spans[0] = x < spans[0] ? x : spans[0]; spans[1] = x + 1 > spans[1] ? x + 1 : spans[1]; } else page_px[y][x] = c;
}
static void host_fill(uint32_t x, uint32_t y, uint32_t w, uint32_t h, uint16_t c) { for (uint32_t j = 0; j < h; j++) for (uint32_t i = 0; i < w; i++) one(x + i, y + j, c); }
static void put(uint16_t c) { one(wx + wi % ww, wy + wi / ww, c); wi++; }
static void send_strip(const uint32_t *p) {
    if (line > 316 || (line & 3)) { fprintf(stderr, "a strip at line %u\n", line); exit(2); }
    memcpy(lcd[line], p, 1376);
    twice += sent[line / 4]++ != 0;
    line += 4;
}
#define TH_W 320u
#define TH_H 172u
#define TH_FILL(x, y, w, h, c) host_fill((x), (y), (w), (h), (c))
#define TH_WINDOW(x, y, w, h) (wx = (x), wy = (y), ww = (w), wi = 0)
#define TH_PUT(c) put(c)
#define TH_END() ((void)0)
#define TH_POLL() ((void)0)
#define TH_LOOKS
static uint32_t lk_ram[320 * 172 / 2], lk_grid_ram[256];
#define LK_BASE ((uintptr_t)lk_ram)
#define LK_GRID ((uintptr_t)lk_grid_ram)
#define LK_OK() 1
#define LK_PIX(x, y) page_px[y][x]
#define LK_HOME_BEGIN() ((void)0)
#define LK_HOME_END() ((void)0)
#define TH_FILM
#define FM_PIC(i) ((volatile uint16_t *)pic[i])
#define FM_OVER ((volatile uint32_t *)over)
#define FM_OK() 1
static uint32_t pa_mem[64]; // struct pa_state
#define PA_ST ((struct pa_state *)(void *)pa_mem)
#define FM_FAST
#define FM_TAB
#define FM_DATA
#define FM_NEED() ((void)0)
#define FM_INTO(i) (into = (i))
#define FM_INTO_END() (into = 0)
#define FM_SPAN(a, b) ((a) = spans[0], (b) = spans[1])
static int aside;
#define FM_ASIDE() aside
#define FM_BEGIN() ((void)0)
#define FM_LINE(l) (line = (l))
#define FM_SEND(p) send_strip(p)
#define FM_END() ((void)0)
#define FM_PACE(l) ((void)0)
#define FM_POLL() ((void)0)
#include "../theme.h"

static uint8_t *img;
static int      level(uint16_t a, uint16_t b) { // the largest difference in one of the three colours
    int r = abs((a >> 11) - (b >> 11)), g = abs((a >> 5 & 63) - (b >> 5 & 63)) / 2, u = abs((a & 31) - (b & 31));
    return r > g ? (r > u ? r : u) : g > u ? g : u;
}
// film_host THEME --then NEXT STEPS OUT: NEXT takes the place of THEME after so many steps, and what the display shows then
static int then(const char *next, int steps, const char *to, uint32_t size) {
    struct th_state s;
    th_state_basic(&s, 0, 87, 1, 5, 1, 0, 36000, 2026, 12, 25, 5);
    th_use(img, size);
    th_page_paint(0);
    th_draw(&s, 0, 1);
    for (; steps; steps--) memset(sent, 0, sizeof sent), fm_refresh(&s, 0, 2, 16667, 0);
    FILE *f = fopen(next, "rb"), *out = fopen(to, "wb");
    size = (uint32_t)fread(img, 1, size, f); // not larger than the first
    if (!th_valid(img, size)) return 3;
    th_use(img, size);
    th_page_paint(0);
    th_draw(&s, 0, 1);
    for (int k = 0; k < 9; k++) memset(sent, 0, sizeof sent), fm_refresh(&s, 0, 2, 16667, 0), fwrite(lcd, sizeof lcd, 1, out);
    fclose(out);
    return 0;
}
int main(int argc, char **argv) {
    FILE *f = argc > 1 ? fopen(argv[1], "rb") : 0, *check = 0, *dump = 0;
    int   damage = 0;
    for (int i = 2; i + 1 < argc; i += 2) if (!strcmp(argv[i], "--check")) check = fopen(argv[i + 1], "rb"); else if (!strcmp(argv[i], "--dump")) dump = fopen(argv[i + 1], "wb"); else if (!strcmp(argv[i], "--damage")) damage = atoi(argv[i + 1]);
    if (!f) return 2;
    fseek(f, 0, SEEK_END);
    uint32_t size = (uint32_t)ftell(f);
    rewind(f);
    img = malloc(size);
    if (fread(img, 1, size, f) != size) return 2;
    fclose(f);
    if (!th_valid(img, size)) { printf("not a valid theme\n"); return 3; }
    if (argc > 5 && !strcmp(argv[2], "--then")) return then(argv[3], atoi(argv[4]), argv[5], size);
    th_use(img, size);
    struct th_state s;
    th_state_basic(&s, 0, 87, 1, 5, 1, 0, 10 * 3600 + 24 * 60 + 40, 2026, 12, 25, 5);
    const uint8_t *film = fm_of(0);
    if (!film) { printf("no film\n"); return 4; }
    uint32_t frames = th_u16(film + 12), at = (uint32_t)(film - img), all = th_u32(film + 4), bad = 0, most = 0, off = 0;
    if (damage) {
        uint8_t *good = malloc(all);
        memcpy(good, film, all);
        srand(5);
        for (int k = 0; k < damage; k++) {
            for (int j = 0; j < 40; j++) img[at + 32 + 110080 + (uint32_t)((((uint64_t)rand() << 15) ^ (uint64_t)rand()) % (all - 32 - 110080))] = (uint8_t)rand();
            if (th_valid(img, size)) { fm.film = 0; th_draw(&s, 0, 1); for (uint32_t i = 0; i < 60; i++) { memset(sent, 0, sizeof sent); fm_refresh(&s, 0, 2, 16633, 0); } off++; }
            memcpy(img + at, good, all);
        }
        printf("%u of %d damaged films were played\n", off, damage);
        return 0;
    }
    static uint16_t want[320 * 172];
    th_page_paint(0);
    th_draw(&s, 0, 1);
    if (dump) {
        for (uint32_t i = 0; i < frames * 60u / film[14]; i++) {
            s.ms = 1000 + i * 50 / 3;
            s.sod = 10 * 3600 + 24 * 60 + 52 + (int32_t)(i / 60);
            th_draw(&s, 0, 0);
            fm_refresh(&s, 0, 1, 16667, 0);
            fwrite(lcd, sizeof lcd, 1, dump);
        }
        fclose(dump);
        return 0;
    }
    for (uint32_t i = 0; i < 2 * frames + 5; i++) {
        memset(sent, 0, sizeof sent);
        s.ms += 33;
        if (i % 30 == 29) s.sod++;
        spans[0] = 320, spans[1] = 0;
        th_draw(&s, 0, 0);
        spans[0] = 320, spans[1] = 0;
        fm_refresh(&s, 0, 2, 1000000u / film[14] / 2 + 1, 0);
        if (check && i < frames) {
            fseek(check, (long)(fm.frame * sizeof want), SEEK_SET);
            if (fread(want, sizeof want, 1, check) != 1 || memcmp(want, pic[0], sizeof want)) { bad++; if (bad < 4) printf("picture %u is not the PC's\n", fm.frame); }
        }
        if (i % 7 == 0 || i < 4) { // the same moment in one go
            uint8_t  drawn[sizeof th_drawn];
            uint32_t motion = th_motion_at, bits[3];
            memcpy(drawn, th_drawn, sizeof drawn);
            memcpy(bits, fm.need, 10);
            aside = 1;
            th_page_paint(0);
            uint32_t ms = s.ms;
            s.ms = motion * 50 + th_motion_off;
            th_draw(&s, 0, 1);
            s.ms = ms;
            aside = 0;
            fm.stale = 0;
            memcpy(fm.need, bits, 10);
            memcpy(th_drawn, drawn, sizeof drawn);
            for (uint32_t x = 0; x < 320; x++) for (uint32_t y = 0; y < 172; y++) {
                uint32_t d = (uint32_t)level(lcd[319 - x][y], page_px[y][x]);
                if (d > most) { most = d; printf("step %u, %u,%u: %04X instead of %04X\n", i, x, y, lcd[319 - x][y], page_px[y][x]); }
                off += d > 1;
            }
        }
    }
    printf("%u pictures, %u not the PC's; largest difference to the page drawn in one go %u of 31, %u pixels more than one level; sent twice: %d\n", frames, bad, most, off, twice);
    return bad || twice || most > 3 || off > frames ? 1 : 0; // where two flakes meet, their order may differ by a shade
}
