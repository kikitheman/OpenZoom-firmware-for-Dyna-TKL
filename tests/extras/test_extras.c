// SPDX-License-Identifier: GPL-3.0-or-later
// PC test of the advanced keys and the per-program replacements: a combo_down combo is let go before its table is written over (BUGS.md B7),
// a damaged block is noticed (B10), and no replacement gives the Windows key in a game (B11).
// Run from here: gcc -Wall -Iinc -I$K -DZD_EXTRAS_EEPROM_ADDR=3560 -o t test_extras.c && ./t    with K=../../firmware/qmk/keyboards/meletrix/zoom_dyna
#include <assert.h>
#include <stdio.h>
#include "zd_extras.c"
#include "zd_appmap.c"

uint8_t  fake_eeprom[4096];
uint32_t layer_state;
static int  combo_down, released, pressed16, override_down, override_let_go;
static bool blocked, combos_on = true, overrides_on = true;
bool key_override_is_enabled(void) { return overrides_on; }
void key_override_on(void) { overrides_on = true; }
void key_override_off(void) { // QMK lets go of what key_override_get() says now
    if (override_down) override_let_go = key_override_get(0)->replacement, override_down = 0;
    overrides_on = false;
}
bool zd_game_blocks_win(void) { return blocked; }
void register_code16(uint16_t k) { pressed16 = k; }
void unregister_code16(uint16_t k) { (void)k; }
void process_record(keyrecord_t *r) { if (!r->event.pressed) released = r->keycode, combo_down = 0; }
void action_tapping_process(keyrecord_t r) { process_record(&r); }
bool is_combo_enabled(void) { return combos_on; }
void combo_enable(void) { combos_on = true; }
void combo_disable(void) { combos_on = false; }

int main(void) {
    const uint8_t combo[4] = {4, 5, 0x29, 0}, other[4] = {6, 7, 0x2A, 0};
    zd_extras_load();
    assert(zd_blocks_bad == 0); // nothing saved yet is not damage
    assert(zd_extras_set(ZD_X_COMBO << 4, combo) && combo_count() == 1);
    combo_get(0)->active = true, combo_down = 0x29;
    assert(zd_extras_set(ZD_X_COMBO << 4, combo) && combo_down); // the same again: the combo_down combo stays
    assert(zd_extras_set((ZD_X_COMBO << 4) | 1, other));
    assert(!combo_down && released == 0x29 && combos_on);
    // another table changes: the held combo is not forgotten
    const uint8_t dance[8] = {8, 0, 9, 0}, over[4] = {2, 10, 0x2B, 0}, over2[4] = {2, 10, 0x2C, 0};
    combo_get(0)->active = true, combo_down = 0x29;
    assert(zd_extras_set(ZD_X_TAPDANCE << 4, dance) && zd_extras_set(ZD_X_OVERRIDE << 4, over));
    assert(combo_get(0)->active && combo_down);
    combo_get(0)->active = false, combo_down = 0;
    // a key override that is held is let go before its entry is written over, and overrides stay on
    override_down = 0x2B, override_let_go = 0;
    assert(zd_extras_set(ZD_X_OVERRIDE << 4, over2) && override_let_go == 0x2B && overrides_on);
    overrides_on = false; // switched off by the owner: stays off
    assert(zd_extras_set(ZD_X_OVERRIDE << 4, over) && !overrides_on);

    zd_extras_save();
    zd_extras_load();
    assert(zd_blocks_bad == 0);
    fake_eeprom[3560 + 10] ^= 1; // power was lost while saving
    zd_extras_load();
    assert(zd_blocks_bad == ZD_BAD_EXTRAS);

    const uint8_t gui[4] = {2, 3, KC_LGUI, 0};
    keyrecord_t   press  = {.event = {KEY_EVENT, true, {2, 3}}};
    assert(zd_appmap_set(1, gui));
    blocked = true;
    assert(zd_appmap_process(&press) && pressed16 == 0);
    blocked = false;
    assert(zd_appmap_process(&press) && pressed16 == KC_LGUI);
    puts("extras: ok");
    return 0;
}
