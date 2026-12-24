// SPDX-License-Identifier: GPL-3.0-or-later
// PC test of switch health, macros after the fact, cat mode and self-tuning Mod-Tap:
//   K=../../firmware/qmk/keyboards/meletrix/zoom_dyna; gcc -Wall -Wextra -I../debounce -I$K -o test_smart test_smart.c $K/zd_debounce.c && ./test_smart
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include "debounce.h"
#include "timer.h"
#include "zd_cat_core.h"
#include "zd_health.h"
#include "zd_health_core.h"
#include "zd_retro_core.h"
#include "zd_taphold_core.h"
#include "zd_tune.h"

fast_timer_t fake_now = 1000;

// ---------------------------------------------------------------- switch health, with the real debounce code

static zh_key_t health[MATRIX_ROWS][MATRIX_COLS];

uint8_t zd_health_filter(uint8_t r, uint8_t c) { return health[r][c].filter; }
void    zd_health_edge(uint8_t r, uint8_t c, bool pressed, bool bounces, uint8_t late) { zh_edge(&health[r][c], pressed, fake_now - late, bounces, true); }
void    zd_health_late(uint8_t r, uint8_t c, uint32_t ms) { zh_late(&health[r][c], ms); }

static matrix_row_t raw[MATRIX_ROWS], cooked[MATRIX_ROWS];
static int          pressed_n; // presses the PC sees on key 2,3

static void scan(bool contact, int ms) {
    if (contact) raw[2] |= 1 << 3;
    else raw[2] &= ~(1 << 3);
    for (int i = 0; i < ms * 8; i++) { // 8 scans per ms
        if (i % 8 == 0) fake_now++;
        bool was = cooked[2] >> 3 & 1;
        debounce(raw, cooked, true);
        if (!was && (cooked[2] >> 3 & 1)) pressed_n++;
    }
}

static void start(int mode) {
    memset(raw, 0, sizeof raw);
    memset(cooked, 0, sizeof cooked);
    memset(health, 0, sizeof health);
    pressed_n = 0;
    zd_debounce_set(mode, 5);
    debounce_init();
}

static void test_health(void) {
    zh_key_t *k = &health[2][3];
    for (int mode = ZD_DEBOUNCE_EAGER; mode <= ZD_DEBOUNCE_DEFER; mode++) {
        start(mode);
        for (int i = 0; i < 200; i++) { // a good switch, fast fingers
            scan(true, 1);
            scan(false, 1);
            scan(true, 40);
            scan(false, 60);
        }
        assert(pressed_n == 200 && k->presses == 200 && !k->doubles && !k->filter && !k->slow);

        start(mode);
        for (int i = 0; i < 20; i++) { // the contact breaks for 9 ms in the middle of every press
            scan(true, 40);
            scan(false, 9);
            scan(true, 40);
            scan(false, 100);
        }
        assert(k->doubles == ZH_RAISE_AT && k->filter >= 9);
        assert(pressed_n == 20 + ZH_RAISE_AT); // typed double until the filter came, never after
        assert(k->presses == 20);
        for (int i = 0; i < 3; i++) { // a double tap of the finger still is two presses
            scan(true, 30);
            scan(false, 40);
        }
        assert(pressed_n == 20 + ZH_RAISE_AT + 3);
    }
    // the filter adds nothing to a press
    start(ZD_DEBOUNCE_EAGER);
    k->filter = 25;
    raw[2]    = 1 << 3;
    debounce(raw, cooked, true);
    assert(cooked[2] == 1 << 3);
    scan(true, 30);
    raw[2] = 0;
    scan(false, 24);
    assert(cooked[2]); // the release waits
    scan(false, 2);
    assert(!cooked[2]);
    scan(true, 2); // the release bounces: no new press
    assert(!cooked[2]);
    scan(false, 10);
    raw[2] = 1 << 3;
    debounce(raw, cooked, true);
    assert(cooked[2]); // and the next press is instant again

    start(ZD_DEBOUNCE_EAGER); // a filtered key with clean presses: none of them counts as a bounce
    k->filter = 15;
    for (int i = 0; i < 50; i++) {
        scan(true, 40);
        scan(false, 100);
    }
    assert(pressed_n == 50 && !k->slow && !k->recent && !k->doubles);

    start(ZD_DEBOUNCE_EAGER); // a bad switch: both the touch and the release bounce for up to 13 ms
    srand(5);
    for (int i = 0; i < 2000; i++) {
        for (int side = 1; side >= 0; side--) {
            for (int left = 13, v = side; left > 0; v = !v) {
                int len = 1 + rand() % 9;
                if (len > left) len = left;
                scan(v, len);
                left -= len;
            }
            scan(side, side ? 40 : 100);
        }
    }
    assert(pressed_n - 2000 <= 4 && k->filter >= ZH_FILTER_MIN); // double only until the filter is long enough

    start(ZD_DEBOUNCE_EAGER); // long bounces: 3 ms after the touch
    for (int i = 0; i < 100; i++) {
        scan(true, 3);
        scan(false, 1);
        scan(true, 40);
        scan(false, 100);
    }
    assert(k->slow == 100 && k->recent > 200 && !k->doubles && pressed_n == 100);
    for (int i = 0; i < 300; i++) {
        scan(true, 40);
        scan(false, 100);
    }
    assert(k->recent < 5 && k->slow == 100);

    start(ZD_DEBOUNCE_NONE); // no debounce: bounces are not held against the switch
    for (int i = 0; i < 10; i++) {
        scan(true, 1);
        scan(false, 1);
    }
    assert(!k->doubles && !k->filter);

    zh_key_t a = {.presses = 0x123456, .slow = 777, .doubles = 3, .recent = 9, .filter = 17}, b;
    uint8_t  cell[ZH_CELL];
    zh_pack(&a, cell);
    zh_unpack(&b, cell);
    assert(b.presses == a.presses && b.slow == a.slow && b.doubles == 3 && b.recent == 9 && b.filter == 17);
    cell[7] = 8; // from an older version
    zh_unpack(&b, cell);
    assert(b.filter == ZH_FILTER_MIN);
}

static void test_store(void) {
    static uint8_t area[ZH_PLACES * ZH_PLACE], copy[ZH_PLACE];
    memset(area, 0xFF, sizeof area);
    assert(zh_newest(area) < 0);
    uint32_t good = 0;
    for (uint32_t i = 1; i < 3000; i++) {
        int8_t   now    = zh_newest(area);
        uint32_t number = now < 0 ? 1 : zh_u32(area + now * ZH_PLACE + 4) + 1;
        assert(number == good + 1);
        bool    erase;
        uint8_t p = zh_next(area, now, &erase);
        assert(p != now);
        if (erase) {
            assert(now < 0 || now / 2 != p / 2); // never the newest copy
            memset(area + p / 2 * ZH_SECTOR, 0xFF, ZH_SECTOR);
        }
        assert(zh_blank(area + p * ZH_PLACE, ZH_PLACE));
        memset(copy, i & 0x7F, sizeof copy);
        zh_seal(copy, number);
        uint32_t n = rand() % 4 ? ZH_PLACE : rand() % ZH_PLACE / 4 * 4; // sometimes the power goes in the middle
        memcpy(area + p * ZH_PLACE, copy, n);
        if (n == ZH_PLACE) good = number;
        assert(good == 0 || zh_u32(area + zh_newest(area) * ZH_PLACE + 4) == good);
    }
}

// ---------------------------------------------------------------- macros

static void test_retro(void) {
    zr_log_t l;
    uint8_t  m[ZR_MACRO_MAX];
    zr_forget(&l);
    assert(zr_macro(&l, m) == 0);
    zr_event(&l, 0xE1, true, 0); // Shift + h, i, !
    zr_event(&l, 0x0B, true, 0x02);
    zr_event(&l, 0x0B, false, 0x02);
    zr_event(&l, 0xE1, false, 0);
    zr_event(&l, 0x0C, true, 0);
    zr_event(&l, 0x1E, true, 0x20);
    zr_event(&l, 0x2C, true, 0);
    uint16_t n = zr_macro(&l, m);
    assert(n == 4 && !memcmp(m, "Hi! ", 4));

    zr_forget(&l);
    zr_event(&l, 0xE0, true, 0); // Ctrl held: a, c. Then Enter, then the Windows key alone
    zr_event(&l, 0x04, true, 0x01);
    zr_event(&l, 0x06, true, 0x01);
    zr_event(&l, 0xE0, false, 0);
    zr_event(&l, 0x28, true, 0);
    zr_event(&l, 0xE3, true, 0);
    zr_event(&l, 0xE3, false, 0);
    n                      = zr_macro(&l, m);
    const uint8_t expect[] = {1, 2, 0xE0, 1, 1, 0x04, 1, 1, 0x06, 1, 3, 0xE0, 1, 1, 0x28, 1, 1, 0xE3};
    assert(n == sizeof expect && !memcmp(m, expect, n));

    zr_forget(&l); // the oldest fall out, and the worst case fits
    for (int i = 0; i < 300; i++) zr_event(&l, 0x3A + i % 12, true, i & 1 ? 0xDD : 0);
    n = zr_macro(&l, m);
    assert(l.n == ZR_STROKES && n <= ZR_MACRO_MAX && n > 0);

    uint8_t img[32] = "ab\0cd\0\0ef"; // macros: ab, cd, -, ef
    assert(zr_replace(img, sizeof img, 1, (const uint8_t *)"XYZ", 3) && !memcmp(img, "ab\0XYZ\0\0ef\0\0", 12));
    assert(zr_replace(img, sizeof img, 2, (const uint8_t *)"q", 1) && !memcmp(img, "ab\0XYZ\0q\0ef\0\0", 13));
    assert(zr_replace(img, sizeof img, 1, (const uint8_t *)"", 0) && !memcmp(img, "ab\0\0q\0ef\0\0\0\0\0", 13));
    assert(zr_replace(img, sizeof img, 15, (const uint8_t *)"last", 4) && !memcmp(img, "ab\0\0q\0ef\0\0\0\0\0\0\0\0\0\0\0\0last\0", 25));
    uint8_t old[32];
    memcpy(old, img, 32);
    assert(!zr_replace(img, sizeof img, 0, (const uint8_t *)"0123456789", 10) && !memcmp(old, img, 32)); // no room: nothing changes
    assert(zr_replace(img, sizeof img, 0, (const uint8_t *)"01234567", 8) && img[31] == 0 && !memcmp(img + 26, "last", 4));
    assert(!zr_replace(img, 32, 40, (const uint8_t *)"x", 1));
}

// ---------------------------------------------------------------- cat mode

static void test_cat(void) {
    zc_key_t paw[] = {{35, 51}, {48, 51}, {32, 38}, {45, 38}, {42, 64}}; // S D W E X
    assert(zc_paw(paw, 5, 5) && !zc_paw(paw, 5, 6) && zc_paw(paw, 5, 4) && !zc_paw(paw, 3, 4));
    zc_key_t row[] = {{22, 51}, {35, 51}, {48, 51}, {61, 51}, {74, 51}}; // a hand resting on A S D F G
    assert(!zc_paw(row, 5, 5));
    zc_key_t hands[] = {{22, 51}, {35, 51}, {45, 38}, {113, 51}, {126, 51}, {110, 38}}; // two hands
    assert(!zc_paw(hands, 6, 4));
    assert(!zc_paw(paw, 0, 4));
}

// ---------------------------------------------------------------- Mod-Tap

static int around(int mean, int spread) {
    return mean + (rand() % (2 * spread + 1)) - spread;
}

static void test_taphold(void) {
    zt_key_t k;
    zt_new(&k, 0x2204);
    assert(zt_term(&k) == 190 && zt_nested(&k) > 100 && zt_nested(&k) < 160);
    // a quick typist: the wait gets shorter; a slow one: longer. Taps stay below the limit, holds above.
    for (int i = 0; i < 400; i++) zt_tap(&k, around(65, 15), 16), zt_hold(&k, around(170, 30), 16);
    assert(zt_term(&k) < 150 && zt_nested(&k) > 80 && zt_nested(&k) < 140);
    for (int i = 0; i < 400; i++) zt_tap(&k, around(140, 30), 16), zt_hold(&k, around(300, 50), 16);
    assert(zt_term(&k) > 185 && zt_nested(&k) > 170 && zt_nested(&k) < 250);
    for (int i = 0; i < 5000; i++) zt_tap(&k, 65535, 16), zt_hold(&k, 1, 16); // nonsense can not push it out of bounds
    assert(zt_term(&k) <= 300 && zt_nested(&k) >= 50 && zt_nested(&k) <= 400 && k.hold > k.tap);
    k.taps = 0xFFFE;
    k.misses = 100;
    zt_count(&k, &k.taps);
    assert(k.taps == 0x7FFF && k.misses == 50);
    uint8_t  b[ZT_CELL];
    zt_key_t c;
    zt_pack(&k, b);
    zt_unpack(&c, b);
    assert(c.code == 0x2204 && c.taps == k.taps && abs((int)zt_term(&c) - (int)zt_term(&k)) <= 10);
}

int main(void) {
    test_health();
    test_store();
    test_retro();
    test_cat();
    test_taphold();
    puts("smart tests passed");
    return 0;
}
