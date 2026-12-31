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

static void key(uint8_t k, bool pressed) { // what zd_socd_process() leaves to QMK, QMK does
    if (zd_socd_process(k, pressed)) pressed ? register_code(k) : unregister_code(k);
}

int main(void) {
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
