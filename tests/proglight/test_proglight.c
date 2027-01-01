// SPDX-License-Identifier: GPL-3.0-or-later
// PC test of zd_proglight.c: a lighting key during a program's lighting works on the user's own values.
// Run from here: gcc -Wall -Iinc -I$K -o t test_proglight.c && ./t    with K=../../firmware/qmk/keyboards/meletrix/zoom_dyna
#include <assert.h>
#include <stdio.h>
#include "quantum.h"
#include "../../firmware/qmk/keyboards/meletrix/zoom_dyna/zd_proglight.c"

static uint8_t h, s, v, mode;
static bool    on;
void rgb_matrix_sethsv_noeeprom(uint8_t a, uint8_t b, uint8_t c) { h = a, s = b, v = c; }
void rgb_matrix_mode_noeeprom(uint8_t m) { mode = m; }
void rgb_matrix_enable_noeeprom(void) { on = true; }
void rgb_matrix_disable_noeeprom(void) { on = false; }

static void program(void) { h = 200, s = 255, v = 50, mode = 1, on = true; }

int main(void) {
    const uint8_t own[] = {1, 5, 10, 20, 255}, dark[] = {1, 0, 10, 20, 100}, none[5] = {0};
    uint8_t       got;
    program();
    zd_proglight_key(); // nothing lent: nothing changes
    assert(h == 200);

    assert(zd_proglight_set(0, own) && zd_proglight_get(0, &got) && got == 1);
    zd_proglight_key();
    assert(h == 10 && s == 20 && v == 50 && mode == 5 && on);
    assert(zd_proglight_get(0, &got) && got == 0);
    h = 18;
    zd_proglight_key(); // the next press keeps what the key made of it
    assert(h == 18);

    program();
    assert(zd_proglight_set(0, dark));
    zd_proglight_key();
    assert(!on);

    program();
    assert(zd_proglight_set(0, own) && zd_proglight_set(0, none)); // the program left
    zd_proglight_key();
    assert(h == 200);
    assert(!zd_proglight_set(1, own) && !zd_proglight_get(1, &got));
    puts("proglight: ok");
    return 0;
}
