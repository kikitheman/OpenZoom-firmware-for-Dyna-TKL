// SPDX-License-Identifier: GPL-3.0-or-later
// The simulator of the page menu (menu.h, snap.h, theme.h: the code of the test build) on the PC, at the panel's pixels and colours.
//   menu_host theme.ozt|- names        the menu's lines, as numbers of the names in menu_art.h
//   menu_host theme.ozt|- film out.rgb565 keys   keys: "ms:key ms:key ..." (0x39: 1 up, 2 down, 3 select, 4 back); every frame goes into the file
//   menu_host theme.ozt|- check seed count       random keys, with the checks named below; prints FAIL and returns 1 if one fails
// MN_PAGE the page shown first, MN_LAYOUT 0 list, 1 knob. Pictures and behaviour are the real code's. TIMES ARE NOT MEASURED: a made-up clock adds what the
// parts cost according to docs/ux-screen-menus.md, and a model of the panel's refresh (60 a second, from our right edge) says whether one shows two frames.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../font5x7.h"
#define TH_W 320u
#define TH_H 172u

static double   now_us = 1e6;                      // the made-up clock
static uint16_t fb[TH_H][TH_W];                    // what the display holds
static uint32_t psram[3][27520 + 64];                // the two pictures and the backdrop of a page in a look, with a guard behind each
static uint32_t wx, wy, ww, wi;
static int      fail;
#define CHECK(ok, what) do { if (!(ok) && fail < 20) { printf("FAIL %s (line %d)\n", what, __LINE__); fail++; } } while (0)

static void window(uint32_t x, uint32_t y, uint32_t w, uint32_t h) {
    CHECK(x + w <= TH_W && y + h <= TH_H, "window outside the screen");
    wx = x, wy = y, ww = w, wi = 0;
}
static void puts16(const uint16_t *p, uint32_t n) {
    now_us += .15 * n;
    for (; n; n--, wi++) fb[wy + wi / ww][wx + wi % ww] = *p++;
}
static void fill(uint32_t x, uint32_t y, uint32_t w, uint32_t h, uint16_t c) {
    now_us += .154 * w * h;
    for (uint32_t j = 0; j < h; j++)
        for (uint32_t i = 0; i < w; i++) fb[y + j][x + i] = c;
}
#define TH_CODE
#define TH_DATA
#define SN_BASE(i) ((uintptr_t)psram[i])
#define SN_LCD_WINDOW(x, y, w, h) window((x), (y), (w), (h))
#define SN_LCD_PUTS(p, n) puts16((p), (n))
#define SN_LCD_END() ((void)0)
#define SN_LCD_FILL(x, y, w, h, c) fill((x), (y), (w), (h), (c))
#include "../snap.h"
#define TH_FILL(x, y, w, h, c) sn_fill((uint16_t)(x), (uint16_t)(y), (uint16_t)(w), (uint16_t)(h), (uint16_t)(c))
#define TH_WINDOW(x, y, w, h) sn_window((uint16_t)(x), (uint16_t)(y), (uint16_t)(w), (uint16_t)(h))
#define TH_PUT(c) sn_put((uint16_t)(c))
#define TH_PUTS(p, n) (now_us += .23 * (n), sn_puts((p), (n)))
#define TH_END() sn_end()
static void key_poll(void);
#define TH_POLL() key_poll()
#define TH_LOOKS
#define LK_BASE SN_BASE(2)
#define LK_GRID (SN_BASE(1) + 1024u)
#define LK_OK() 1
#define LK_PIX(x, y) ((volatile uint16_t *)SN_BASE(0))[(TH_W - 1u - (x)) * SN_LINE + (y)]
#define LK_HOME_BEGIN() uint8_t lk_m = sn_mode, lk_p = sn_pic; sn_mode = SN_ONLY; sn_pic = 0
#define LK_HOME_END() (sn_mode = lk_m, sn_pic = lk_p)
#include "../theme.h"

// ---- the panel's refresh: every line shown at its time; what stood in the display's memory then
#define REFRESH 16667.0
#define BLANK 1000.0
#define LOG 400000
static struct { double t; uint16_t line; uint32_t frame; } wrote[LOG];
static uint32_t wrote_n, frame_no, shown_mixed, shown_all;
static double   dma_free, first_us, begin_us, worst_gap, worst_send, last_begin;
static uint32_t line_at, frames;
static int      free_run; // TE missing

static int te(void) {
    now_us += .3;
    double at = now_us - REFRESH * (double)(int64_t)(now_us / REFRESH);
    return !free_run && at < BLANK;
}
static void refreshes(void) { // counts the refreshes that showed lines of two frames
    if (!wrote_n) return;
    uint32_t        k = 0;
    static uint32_t frame_of[TH_W];
    double t0 = wrote[0].t, t1 = wrote[wrote_n - 1u].t;
    for (int64_t r = (int64_t)(t0 / REFRESH); r * REFRESH < t1; r++) {
        uint32_t lo = 0xFFFFFFFFu, hi = 0;
        for (uint32_t g = 0; g < TH_W; g++) {
            double t = r * REFRESH + BLANK + g * (REFRESH - BLANK) / TH_W;
            for (; k < wrote_n && wrote[k].t <= t; k++) frame_of[wrote[k].line] = wrote[k].frame;
            lo = frame_of[g] < lo ? frame_of[g] : lo;
            hi = frame_of[g] > hi ? frame_of[g] : hi;
        }
        shown_mixed += lo != hi;
        shown_all++;
    }
    for (; k < wrote_n; k++) frame_of[wrote[k].line] = wrote[k].frame;
    wrote_n = 0;
}

static int begin(void) {
    now_us += 12;
    line_at  = 0;
    begin_us = now_us;
    if (frames) worst_gap = begin_us - last_begin > worst_gap ? begin_us - last_begin : worst_gap;
    last_begin = begin_us;
    dma_free   = now_us;
    frame_no++;
    return 1;
}
static int wait(void) {
    while (now_us < dma_free) {
        now_us += .2;
        if (dma_free - now_us > 20) key_poll();
    }
    return 1;
}
static uint32_t in_pic(const uint32_t *p) {
    return (p >= psram[0] && p < psram[0] + 27520) || (p >= psram[1] && p < psram[1] + 27520);
}
static int send(const uint32_t *p, uint32_t words) { // whole lines
    wait();
    now_us += 1.5;
    uint32_t direct = in_pic(p), px = words * 2u;
    CHECK(!direct || in_pic(p + words - 1u), "a run reads behind its picture");
    now_us += direct ? 0 : 24; // a column of the menu, made by the CPU (reckoned, see the document)
    double one = direct ? 45.0 : 14.3; // us a line; direct: the 14.3 ms of the 3D demo at 96 MHz (docs/screen-psram.md)
    const uint16_t *q = (const uint16_t *)p;
    static uint32_t rest; // a direct run is cut into blocks of 4000 words: not at a line's end
    for (uint32_t i = 0; i < px; i++, rest++) {
        if (rest == 172u) rest = 0, line_at++;
        CHECK(line_at < TH_W, "too many lines in a frame");
        if (line_at >= TH_W) return 0;
        fb[rest][sn_rev ? TH_W - 1u - line_at : line_at] = q[i];
        if (rest == 0 && wrote_n < LOG) {
            wrote[wrote_n].t     = now_us + one * i / 172.0;
            wrote[wrote_n].line  = (uint16_t)(sn_rev ? line_at : TH_W - 1u - line_at); // the panel is refreshed from our right edge
            wrote[wrote_n++].frame = frame_no;
        }
    }
    if (rest == 172u) rest = 0, line_at++;
    dma_free = now_us + one * words / 86.0;
    return 1;
}
static void done(void) {
    CHECK(line_at == TH_W, "a frame without all its lines");
    now_us += 6;
    worst_send = now_us - begin_us > worst_send ? now_us - begin_us : worst_send;
    if (!frames) first_us = now_us;
    frames++;
}
static void copy(uint32_t *to, const uint32_t *from) {
    CHECK(in_pic(from) && in_pic(from + 85), "a line outside the picture");
    memcpy(to, from, 344);
    now_us += 29.6;
}

static struct th_state s;
static uint8_t         page;
#define home_page ((uint8_t)(page ? page - 1u : 0u))
static int             blackout;
static void home(int all) {
    s.ms  = (uint32_t)(now_us / 1000);
    s.sod = (int32_t)(36540 + (now_us - 1e6) / 1e6); // from 10:09:00
    if (page == 1u) { // the picture page: something to recognise
        if (all) TH_FILL(0, 0, TH_W, TH_H, 0x8410);
        return;
    }
    if (all) th_page_paint(home_page);
    th_draw(&s, home_page, all);
}
#define MN_NOW ((uint32_t)(now_us / 1000))
#define MN_CYC ((uint32_t)(uint64_t)(now_us * 96))
#define MN_MHZ 96u
#define MN_POLL() key_poll()
#define MN_TE() te()
#define MN_HOME(all) home(all)
#define MN_BLACKOUT() (blackout++)
#define MN_BEGIN() begin()
#define MN_SEND(p, n) send((p), (n))
#define MN_WAIT() wait()
#define MN_END() done()
#define MN_COPY(to, from) copy((to), (from))
#define MN_STATE (&s)
#define MN_PAGE page
#define MN_GOTO(p) (page = (uint8_t)(p))
#define MN_GRID ((uintptr_t)grid_ram)
#define MN_LAYOUT layout
#define MN_ART
#define MN_FAST
#define MN_FAST_DATA
#define MN_DATA
#define MN_LOAD() 1
static uint8_t layout;
static uint32_t grid_ram[256];
#include "../menu.h"

// ---- keys at given times
static struct { double at; uint8_t dir; } keys[32];
static uint32_t keys_n;
static int      in_key;
static void     key_poll(void) {
    now_us += .8;
    for (uint32_t i = 0; i < keys_n && !in_key; i++)
        if (keys[i].at && now_us >= keys[i].at) {
            keys[i].at = 0;
            in_key     = 1;
            mn_nav(keys[i].dir, 1);
            in_key = 0;
        }
}
static void key_in(double ms, uint8_t dir) {
    if (keys_n == 32u) keys_n = 0;
    keys[keys_n].at    = now_us + ms * 1000;
    keys[keys_n++].dir = dir;
}

static uint32_t drawn_at;
static int      moving;
static void     turn(void) { // one turn of the main loop, as in screen.c
    now_us += mn_state == MN_MOVE ? 5 : 900;
    key_poll();
    int all = blackout != 0;
    blackout = 0;
    if (mn_task(all && mn_state != MN_SHUT)) return;
    if (all) {
        mn_forget();
        home(1);
        drawn_at = MN_NOW;
        moving   = page != 1u && home_page < th_pages && th_has_motion(home_page);
        return;
    }
    moving = page != 1u && home_page < th_pages && th_has_motion(home_page);
    if (page == 1u) return;
    static uint32_t tick;
    if (MN_NOW / 100u != tick) {
        tick = MN_NOW / 100u;
        home(0);
    }
    th_motion(home_page, MN_NOW, 0);
    mn_page_rests(moving, drawn_at);
}

static uint16_t want[TH_H][TH_W];
static void     compare(const char *what) { // the display against the same screen drawn plainly
    static uint16_t was[TH_H][TH_W];
    struct th_state keep = s;
    uint8_t         m = sn_mode, pi = sn_pic;
    double          t = now_us;
    static uint8_t  drawn[sizeof th_drawn];
    memcpy(was, fb, sizeof fb);
    memcpy(drawn, th_drawn, sizeof th_drawn);
    sn_mode = SN_OFF;
    home(1);
    memcpy(want, fb, sizeof fb);
    memcpy(fb, was, sizeof fb);
    memcpy(th_drawn, drawn, sizeof th_drawn);
    now_us = t, s = keep, sn_mode = m, sn_pic = pi;
    uint32_t bad = 0;
    for (uint32_t i = 0; i < TH_W * TH_H; i++) bad += ((uint16_t *)fb)[i] != ((uint16_t *)want)[i];
    if (bad) printf("%u pixels differ: ", bad);
    CHECK(!bad, what);
}

int main(int argc, char **argv) {
    static uint8_t img[0x200000];
    if (argc < 5 && !(argc == 3 && !strcmp(argv[2], "names"))) return 2;
    const uint8_t *theme = 0;
    if (argv[1][0] != '-') {
        FILE *f = fopen(argv[1], "rb");
        if (!f || !fread(img, 1, sizeof img, f)) return 2;
        fclose(f);
        theme = img;
    }
    for (int i = 0; i < 2; i++) memset(psram[i] + 27520, 0xA5, 256);
    memset(grid_ram + 190, 0xA5, 4 * 66);
    th_use(theme, sizeof img);
    th_state_basic(&s, 0, 64, 1, 5, 0, 0, 36540, 2026, 12, 24, 4);
    s.val[24] = 4, s.val[0] = 54, s.val[30] = 3, s.valid = 1ull << 24 | 1ull << 0 | 1ull << 30;
    strcpy(s.str[1], "Berlin"), strcpy(s.str[0], "Night Owl - Open Road");
    if (getenv("MN_PAGE")) page = (uint8_t)atoi(getenv("MN_PAGE"));
    if (getenv("MN_LOOK")) th_look = (uint8_t)atoi(getenv("MN_LOOK"));
    if (getenv("MN_LAYOUT")) layout = (uint8_t)atoi(getenv("MN_LAYOUT"));
    free_run = getenv("MN_NOTE") != 0;
    home(1);
    drawn_at = MN_NOW;
    if (!strcmp(argv[2], "names")) { // which name and sign each line of the menu has (mn_item)
        for (uint32_t i = 0; i < mn_pages(); i++) printf("%u ", (unsigned)mn_item(i));
        return 0;
    }
    if (!strcmp(argv[2], "film")) { // every frame, before it 8 bytes: ms after the start, the state
        FILE *o = fopen(argv[3], "wb");
        if (!o) return 2;
        for (int i = 0; i < 600; i++) turn();
        double t0 = now_us, last = 0;
        for (char *q = strtok(argv[4], " "); q; q = strtok(0, " ")) {
            char *e;
            last = strtod(q, &e);
            key_in(last, (uint8_t)atoi(e + 1));
        }
        frames = wrote_n = 0, worst_gap = worst_send = 0, shown_mixed = shown_all = 0;
        uint32_t seen = 0, open_frames = 0;
        while (now_us < t0 + last * 1000 + 700000) {
            uint8_t was = mn_state;
            turn();
            if (frames != seen) {
                seen = frames;
                uint32_t head[2] = {(uint32_t)((now_us - t0) / 1000), mn_state};
                fwrite(head, 4, 2, o);
                fwrite(fb, 2, TH_W * TH_H, o);
            }
            open_frames += was == MN_OPEN;
            if (mn_state == MN_OPEN) frames = seen = 0; // a rest is not a gap
        }
        refreshes();
        printf("longest gap %.1f, longest frame %.1f, refreshes with two frames %u of %u, page %u, state %u\n", worst_gap / 1000, worst_send / 1000, shown_mixed, shown_all, page, mn_state);
        fclose(o);
        return fail != 0;
    }
    srand((unsigned)atoi(argv[3]));
    uint32_t count = (uint32_t)atoi(argv[4]), opened = 0, shut = 0, seen_pages = 0;
    for (uint32_t i = 0; i < count && !fail; i++) {
        uint32_t r = (uint32_t)rand();
        key_in(1 + r % 97u, (uint8_t)(1u + r / 128u % 4u));
        for (uint32_t k = (uint32_t)rand() % 60u; k; k--) {
            int32_t p = mn_pos;
            uint32_t f = frames, was = mn_state;
            turn();
            CHECK(mn_pos > -(1 << 15) && mn_pos < (int32_t)((mn_pages() - 1u) << MN_FP) + (1 << 15), "the list left its ends far behind");
            CHECK(mn_sel < mn_pages(), "a page that does not exist");
            if (frames == f + 1u && was != MN_SHUT) CHECK(mn_abs(mn_pos - p) < 3u << MN_FP, "a jump");
            wrote_n = 0;
        }
        if (!(i % 7u)) { // let it come to rest and look
            keys_n = 0;
            memset(keys, 0, sizeof keys);
            for (uint32_t k = 0; k < 3000u && (mn_state == MN_MOVE || k < 400u); k++) turn();
            CHECK(mn_state != MN_MOVE, "it never comes to rest");
            CHECK((mn_state == MN_OPEN) == mn_go, "it rests at the wrong end");
            opened += mn_state == MN_OPEN, shut += mn_state == MN_SHUT;
            wrote_n = 0;
            if (mn_state == MN_SHUT) {
                CHECK(page < mn_pages() && (!mn_used || page == mn_to_page), "the wrong page");
                seen_pages |= 1u << page;
                if (page != 1u) home(0);
                compare("at rest the display is not the page");
            } else {
                CHECK(mn_pos == (int32_t)mn_sel << MN_FP, "it stands between two pages");
            }
        }
        for (int g = 0; g < 2; g++)
            for (uint32_t k = 0; k < 64u; k++) CHECK(psram[g][27520 + k] == 0xA5A5A5A5u, "written behind a picture");
        for (uint32_t k = 190; k < 256u; k++) CHECK(grid_ram[k] == 0xA5A5A5A5u, "written behind the grid");
    }
    printf("%u keys, %u times at rest in the menu, %u on a page, pages seen %x%s\n", count, opened, shut, seen_pages, fail ? "" : ", all right");
    return fail != 0;
}
