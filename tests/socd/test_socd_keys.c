// SPDX-License-Identifier: GPL-3.0-or-later
// zd_socd.c itself, with a pretended QMK: whatever switches cleaning on or off while keys are held, no key stays down on the PC.
// Run: gcc -Wall -Iinc -I../../firmware/qmk/keyboards/meletrix/zoom_dyna test_socd_keys.c -o t && ./t
#include <assert.h>
#include <stdio.h>
#include "quantum.h"
#define ZD_SOCD_EEPROM_ADDR 0
#include "zd_socd.c"

static bool down[256], caps_word;
void register_code(uint8_t k) { down[k] = true; }
void unregister_code(uint8_t k) { down[k] = false; }
bool is_caps_word_on(void) { return caps_word; }
static bool win_blocked;
bool zd_game_blocks_win(void) { return win_blocked; }

static void key(uint8_t k, bool pressed) { // what zd_socd_process() leaves to QMK, QMK does
    if (zd_socd_process(k, pressed)) pressed ? register_code(k) : unregister_code(k);
}

static void restart(void) {
    release_all();
    memset(pairs, 0, sizeof pairs);
    mode = forced = 0, enabled = false;
    zd_socd_load();
}

// The SOCD key and "On in this game" work on a keyboard that was never set up in the app.
static void never_set_up(void) {
    const uint8_t off[] = {ZD_SOCD_OFF, 0}, none[] = {0, 0}, own[] = {KC_W, KC_D};
    for (int kind = 0; kind < 3; kind++) {
        memset(fake_eeprom, 0, sizeof fake_eeprom); // new
        if (kind) {                                 // what 1.1.0 saved along with other settings; 2: after its SOCD key was pressed
            memset(pairs, 0, sizeof pairs);
            mode = ZD_SOCD_OFF, enabled = kind == 2;
            zd_socd_save();
        }
        restart();
        assert(!zd_socd_active());
        key(KC_A, true), key(KC_D, true);
        assert(down[KC_A] && down[KC_D]);
        key(KC_A, false), key(KC_D, false);
        if (kind == 1) zd_socd_force(1);
        else zd_socd_toggle();
        assert(zd_socd_active());
        key(KC_A, true), key(KC_D, true), key(KC_W, true), key(KC_S, true);
        assert(!down[KC_A] && down[KC_D] && !down[KC_W] && down[KC_S]);
        key(KC_D, false), key(KC_S, false);
        assert(down[KC_A] && down[KC_W]);
        key(KC_A, false), key(KC_W, false);
        zd_socd_force(0);
        if (kind != 1) restart(), assert(zd_socd_active()); // the key's choice is kept
    }
    assert(zd_socd_set(0, off) && zd_socd_set(1, own) && zd_socd_set(2, none)); // pairs of one's own stay, whatever the mode was
    zd_socd_toggle();
    assert(zd_socd_active() && pairs[0].a == KC_W && pairs[1].a == 0);
    restart();
    assert(zd_socd_active() && pairs[0].a == KC_W && pairs[1].a == 0);
    zd_socd_toggle();
    memset(pairs, 0, sizeof pairs);
}

// Game mode: a Windows key in a pair is left to game mode, which blocks it (BUGS.md B11).
static void gui_in_game(void) {
    restart();
    mode = ZD_SOCD_LAST, enabled = true;
    pairs[0].a = KC_LGUI, pairs[0].b = KC_D;
    win_blocked = true;
    assert(zd_socd_process(KC_LGUI, true)); // passed on, to where game mode drops it
    assert(zd_socd_process(KC_LGUI, false));
    assert(!down[KC_LGUI]);
    win_blocked = false;
}

int main(void) {
    gui_in_game();
    never_set_up();
    const uint8_t pair[] = {KC_A, KC_D}, on[] = {ZD_SOCD_NEUTRAL, 1};
    assert(zd_socd_set(1, pair));

    key(KC_A, true); // held by QMK, then cleaning comes on (its key, the app, a game)
    assert(zd_socd_set(0, on));
    key(KC_A, false);
    assert(!down[KC_A]);
    key(KC_D, true);
    assert(down[KC_D]); // and A does not count as held
    key(KC_D, false);

    key(KC_A, true); // held as a cleaned key, then Caps Word comes on
    caps_word = true;
    key(KC_A, false);
    caps_word = false;
    assert(!down[KC_A]);
    key(KC_D, true);
    assert(down[KC_D]);
    key(KC_D, false);

    key(KC_A, true); // held as a cleaned key, then cleaning goes off and on again
    zd_socd_force(2);
    assert(!down[KC_A]);
    zd_socd_force(0);
    key(KC_A, false);
    assert(!down[KC_A]);

    key(KC_A, true); // and the plain case still cleans
    key(KC_D, true);
    assert(!down[KC_A] && !down[KC_D]);
    key(KC_A, false);
    assert(down[KC_D]);
    key(KC_D, false);
    assert(!down[KC_A] && !down[KC_D]);
    puts("socd keys: all tests passed");
    return 0;
}
