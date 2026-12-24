// SPDX-License-Identifier: GPL-3.0-or-later
// Cat mode, see zd_cat.h and zd_cat_core.h.
#include "quantum.h"
#include "dynamic_keymap.h"
#include "zd_cat.h"
#include "zd_cat_core.h"
#include "zd_game.h"
#include "zd_smart.h"
#include "zoom_dyna.h"

#define UNLOCK_MS 1000

static bool         locked, lights_forced;
static matrix_row_t eaten[MATRIX_ROWS]; // keys pressed while locked: their release is swallowed too, also after the unlock
static uint32_t     shifts_at;          // both Shift keys alone are down since, 0 = they are not

bool zd_cat_locked(void) {
    return locked;
}

void zd_cat_lock(bool on) {
    if (on == locked) return;
    locked    = on;
    shifts_at = 0;
    if (on) {
        clear_keyboard();
        if (!rgb_matrix_is_enabled()) { // the red light has to show
            rgb_matrix_enable_noeeprom();
            lights_forced = true;
        }
    } else if (lights_forced) {
        rgb_matrix_disable_noeeprom();
        lights_forced = false;
    }
}

static bool paw(void) {
    zc_key_t k[ZC_KEYS_MAX];
    uint8_t  n = 0;
    for (uint8_t r = 0; r < MATRIX_ROWS; r++) {
        matrix_row_t row = matrix_get_row(r);
        for (uint8_t c = 0; row; c++, row >>= 1) {
            if (!(row & 1) || n >= ZC_KEYS_MAX) continue;
            uint8_t  led = g_led_config.matrix_co[r][c];
            uint16_t kc  = dynamic_keymap_get_keycode(0, r, c);
            if (led == NO_LED || IS_MODIFIER_KEYCODE(kc) || IS_QK_MOMENTARY(kc)) continue;
            k[n++] = (zc_key_t){g_led_config.point[led].x, g_led_config.point[led].y};
        }
    }
    return zc_paw(k, n, 7 - zd_smart.cat);
}

bool zd_cat_event(keyrecord_t *record) {
    keyevent_t e = record->event;
    if (e.type != KEY_EVENT) return !locked; // the knob
    matrix_row_t bit = (matrix_row_t)1 << e.key.col;
    if (e.key.row >= MATRIX_ROWS) return true;
    if (!e.pressed) {
        bool mine = eaten[e.key.row] & bit;
        eaten[e.key.row] &= ~bit;
        return !mine;
    }
    if (!locked && zd_smart.cat && !zd_game_on() && paw()) zd_cat_lock(true);
    if (locked) eaten[e.key.row] |= bit;
    return !locked;
}

void zd_cat_task(void) {
    if (!locked) return;
    uint8_t down = 0;
    for (uint8_t r = 0; r < MATRIX_ROWS; r++) down += __builtin_popcount(matrix_get_row(r));
    if (down != 2 || !zd_shifts_held()) shifts_at = 0;
    else if (!shifts_at) shifts_at = timer_read32() | 1;
    else if (timer_elapsed32(shifts_at) >= UNLOCK_MS && timer_elapsed32(shifts_at) < 0x80000000) zd_cat_lock(false);
}

void zd_cat_indicators(uint8_t led_min, uint8_t led_max) {
    if (!locked) return;
    for (uint8_t i = led_min; i < led_max; i++) rgb_matrix_set_color(i, RGB_MATRIX_MAXIMUM_BRIGHTNESS / 3, 0, 0);
    static const uint8_t shifts[] = {0, 1, 12, 13}; // row 4: the cells zd_shifts_held() looks at
    for (uint8_t i = 0; i < sizeof shifts; i++) {
        uint8_t led = g_led_config.matrix_co[4][shifts[i]];
        if (led != NO_LED && led >= led_min && led < led_max) rgb_matrix_set_color(led, RGB_MATRIX_MAXIMUM_BRIGHTNESS, RGB_MATRIX_MAXIMUM_BRIGHTNESS, RGB_MATRIX_MAXIMUM_BRIGHTNESS);
    }
}
