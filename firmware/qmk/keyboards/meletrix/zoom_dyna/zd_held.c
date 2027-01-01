// SPDX-License-Identifier: GPL-3.0-or-later
// A change of hosts lets go of every key. Ctrl, Shift, Alt and the Windows key that are still down are given to the new host;
// other keys stay released until pressed again, so that nothing types or repeats by itself on a host it was not meant for.
#include "quantum.h"
#include "zd_held.h"
#include "zd_appmap.h"
#include "zd_cat.h"
#include "zd_game.h"

#define BOOT_MS 5000 // keys held at start-up (the Shifts of the flash mode shortcut) are not given to anybody

void zd_held_mods_again(void) {
    if (timer_read32() < BOOT_MS || zd_cat_locked()) return;
    uint8_t mods = get_mods(); // pressed again while the new host was not ready yet
    for (uint8_t row = 0; row < MATRIX_ROWS; row++) {
        for (uint8_t col = 0; col < MATRIX_COLS; col++) {
            if (!(matrix_get_row(row) & ((matrix_row_t)1 << col))) continue;
            keypos_t    pos    = {.row = row, .col = col};
            keyrecord_t record = {.event = {.key = pos, .type = KEY_EVENT, .pressed = true}};
            if (zd_appmap_replaces(&record)) continue;
            uint16_t code = keycode_config(keymap_key_to_keycode(read_source_layers_cache(pos), pos));
            if (code < KC_LCTL || code > KC_RGUI) continue;
            if ((code == KC_LGUI || code == KC_RGUI) && zd_game_blocks_win()) continue;
            mods |= MOD_BIT(code);
        }
    }
    if (!mods) return;
    // The all-keys-up frames went past QMK, which only sends a report that differs from its last one: take the
    // modifiers out first, so that the report with them is sent in any case.
    del_mods(mods);
    send_keyboard_report();
    add_mods(mods);
    send_keyboard_report();
}
