// SPDX-License-Identifier: GPL-3.0-or-later
// PC test of the modifiers that are held while the keyboard changes hosts: the new host gets them, and nothing else.
// Run from here: gcc -Wall -Iinc -I$K -o t test_held.c && ./t    with K=../../firmware/qmk/keyboards/meletrix/zoom_dyna
#include <assert.h>
#include <stdio.h>
#include "quantum.h"
#include "../../firmware/qmk/keyboards/meletrix/zoom_dyna/zd_held.c"

static uint32_t     now = 100000;
static matrix_row_t rows[MATRIX_ROWS];
static uint8_t      mods, host, last; // host: what the host sees; last: QMK's copy of its last report
static bool         locked, no_win;
uint32_t     timer_read32(void) { return now; }
matrix_row_t matrix_get_row(uint8_t row) { return rows[row]; }
uint16_t     keycode_config(uint16_t code) { return code; }
uint16_t     keymap_key_to_keycode(uint8_t layer, keypos_t key) {
    static const uint16_t map[2][8] = {{KC_LSFT, KC_A, KC_LCTL, KC_LGUI}, {KC_RALT}};
    (void)layer;
    return map[key.row][key.col];
}
uint8_t read_source_layers_cache(keypos_t key) { (void)key; return 0; }
bool    zd_appmap_replaces(const keyrecord_t *r) { (void)r; return false; }
bool    zd_cat_locked(void) { return locked; }
bool    zd_game_blocks_win(void) { return no_win; }
uint8_t get_mods(void) { return mods; }
void    add_mods(uint8_t m) { mods |= m; }
void    del_mods(uint8_t m) { mods &= ~m; }
void    send_keyboard_report(void) {
    if (mods != last) last = host = mods; // QMK sends only what differs from its last report
}

static void again(uint8_t expect) {
    zd_held_mods_again();
    assert(host == expect && mods == expect);
}

int main(void) {
    rows[0] = 1 | 2 | 4, rows[1] = 1; // Shift, A, Ctrl and right Alt held
    again(MOD_BIT(KC_LSFT) | MOD_BIT(KC_LCTL) | MOD_BIT(KC_RALT));

    // pressed while the link was coming up: QMK believes it was sent, the all-up frames after it took it back
    host = 0;
    again(MOD_BIT(KC_LSFT) | MOD_BIT(KC_LCTL) | MOD_BIT(KC_RALT));

    mods = host = last = 0, rows[0] = rows[1] = 0;
    again(0);
    rows[0] = 8, no_win = true; // game mode keeps the Windows key back
    again(0);
    no_win = false;
    again(MOD_BIT(KC_LGUI));

    mods = host = last = 0, rows[0] = 1;
    locked = true;
    again(0);
    locked = false, now = 1000; // the Shifts held at start-up
    again(0);
    puts("held: ok");
    return 0;
}
