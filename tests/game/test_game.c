// SPDX-License-Identifier: GPL-3.0-or-later
// PC test of game mode, a game's SOCD choice and smooth steering: the firmware's own files against a stand-in for QMK (inc/).
// Run from here: gcc -Wall -Iinc -I$K -DZD_STEER_EEPROM_ADDR=3504 -DZD_SOCD_EEPROM_ADDR=3736 -o t test_game.c $K/zd_game.c $K/zd_steer.c $K/zd_socd.c
//                with K=../../firmware/qmk/keyboards/meletrix/zoom_dyna, then ./t
#include <assert.h>
#include <stdio.h>
#include "quantum.h"
#include "eeprom.h"
#include "wireless.h"
#include "zd_game.h"
#include "zd_socd.h"
#include "zd_steer.h"
#include "zd_steer_core.h"
#include "zd_xpad.h"

typeof(g_led_config) g_led_config;
uint32_t          now_ms = 1000;
bool              swap_alt_gui, down[0x10000];
int               radio_told, combo_state = 1;
unsigned char     ee[4096], via_area[8];
static zd_pad_t   pad;
static bool       shown;
bool zd_xpad_ready(void) { return shown; }
void zd_xpad_task(const zd_pad_t *p) { pad = *p; }
void zd_xpad_refresh(void) { shown = zd_steer_wanted(); } // as if connected anew
static uint8_t    channel = ZW_CH_USB;

uint8_t  zw_selected_channel(void) { return channel; }
bool     zw_output_is_wireless(void) { return channel != ZW_CH_USB; }
void     radio_power_changed(void) { radio_told++; }
void     zw_status_changed_kb(void) {}
uint16_t zd_extras_tap_key(uint8_t i) { return i == 1 ? KC_S : 0; }

static void pass(uint32_t ms) {
    while (ms--) {
        now_ms++;
        zd_game_task();
        zd_steer_task();
    }
}
static void front(bool game, uint8_t socd, bool steer) {
    uint8_t in[3] = {game, socd, steer};
    assert(zd_game_set(1, in));
    pass(1);
}
static bool key(uint16_t k, bool p) { // the order of process_record_kb; true = QMK gets the key
    return zd_steer_process(k, p) && (k > 0xFF || zd_socd_process(k, p)) && zd_game_process(k, p);
}

int main(void) {
    uint8_t o[32];
    zd_game_load();
    zd_steer_load();
    zd_socd_load();

    // ---- game mode: Windows key, combos, tap dance
    assert(key(KC_LGUI, true) && combo_state == 1);
    key(KC_LGUI, false);
    front(true, 0, false);
    assert(zd_game_on() && combo_state == 0 && zd_game_blocks_win());
    assert(!key(KC_LGUI, true) && !key(KC_RGUI, true) && key(KC_LGUI, false) && key(KC_LALT, true));
    swap_alt_gui = true; // Mac layout: the other key is the Windows key now
    assert(!key(KC_LALT, true) && key(KC_LGUI, true));
    swap_alt_gui = false;
    assert(!key(0x5701, true) && down[KC_S]); // tap dance 1: its tap key, held as long as it is held
    front(false, 0, false);
    assert(combo_state == 1 && down[KC_S] && !key(0x5701, false) && !down[KC_S]); // the game left meanwhile: still let go
    assert(key(0x5701, true));
    front(true, 0, false);
    assert(key(0x5701, false)); // pressed as a tap dance: ends as one

    // The key overrides the app until the program in front changes.
    zd_game_key();
    pass(1);
    assert(!zd_game_on() && combo_state == 1);
    front(true, 0, false); // the app repeats itself: the key still counts
    assert(!zd_game_on());
    front(false, 0, false);
    assert(!zd_game_on());
    zd_game_key();
    assert(zd_game_on());
    front(false, 0, false);
    assert(zd_game_on());
    front(true, 0, false);
    front(false, 0, false);
    assert(!zd_game_on());

    // The link stays awake on 2.4 GHz only, and the radio is told on every change.
    channel = ZW_CH_BT1;
    front(true, 0, false);
    assert(!zd_game_awake() && radio_told == 0);
    channel = ZW_CH_24G;
    pass(1);
    assert(zd_game_awake() && radio_told == 1);
    front(false, 0, false);
    assert(!zd_game_awake() && radio_told == 2);
    channel = ZW_CH_USB;

    // Options: saved, bad ones refused.
    uint8_t opt = ZD_GAME_AWAKE, bad = 8;
    assert(zd_game_set(2, &opt) && !zd_game_set(2, &bad));
    front(true, 0, false);
    assert(!zd_game_blocks_win() && combo_state == 1 && key(KC_LGUI, true));
    zd_game_save();
    opt = ZD_GAME_ALL;
    zd_game_set(2, &opt);
    zd_game_load();
    assert(zd_game_get(2, o) && o[0] == ZD_GAME_AWAKE);
    zd_game_set(2, &opt);
    front(false, 0, false);

    // ---- SOCD per game
    uint8_t pair[2] = {KC_A, KC_D}, off[2] = {0, 0};
    assert(zd_socd_set(1, pair) && zd_socd_set(0, off) && key(KC_A, true) && key(KC_A, false)); // off: plain keys
    front(true, 1, false);
    assert(!key(KC_A, true) && !key(KC_D, true) && !down[KC_A] && down[KC_D]);
    front(true, 2, false); // the next game forbids it: nothing stays pressed
    assert(!down[KC_A] && !down[KC_D] && key(KC_A, true));
    zd_socd_get(0, o);
    assert(o[1] == 0); // the saved setting was never touched
    uint8_t on[2] = {1, 1};
    zd_socd_set(0, on);
    assert(key(KC_D, true) && zd_socd_forced() == 2);
    front(false, 0, false);
    assert(!key(KC_D, true) && down[KC_D] && !key(KC_D, false) && !down[KC_D]);
    zd_socd_set(0, off);

    // ---- steering
    uint8_t set[ZS_COUNT], keys[ZD_PAD_BUTTONS], live[8];
    zd_steer_get(0, set);
    zd_steer_get(2, keys);
    set[ZS_CURVE] = 0;
    front(true, 0, true);
    assert(zd_steer_on() && !zd_steer_present() && key(KC_A, true) && key(KC_A, false)); // no controller on USB: keys stay keys
    set[ZS_PAD] = 1;
    assert(zd_steer_set(0, set) && !zd_steer_present());
    zd_steer_save();
    assert(zd_steer_present());
    pass(2);
    assert(!key(KC_A, true) && !down[KC_A]);
    pass(125);
    assert(pad.wheel < -15000 && pad.wheel > -17500 && !pad.gas && !pad.brake);
    assert(!key(KC_D, true)); // both held: the newer one steers, at the catch speed
    pass(155);
    assert(pad.wheel >= 32700);
    assert(!key(KC_D, false));
    pass(500);
    assert(pad.wheel <= -32700); // back to the one still held
    assert(!key(KC_LSFT, true)); // precision: down to half and stays there
    pass(500);
    assert(pad.wheel < -16300 && pad.wheel > -16500);
    assert(!key(KC_LSFT, false) && !key(KC_A, false) && !key(KC_W, true) && !key(KC_SPC, true) && !key(KC_LEFT, true));
    pass(50);
    assert(pad.gas > 120 && pad.gas < 136 && pad.buttons == (0x1000 | 0x0004));
    assert(!key(KC_LCTL, true));
    pass(1);
    assert(pad.gas == 255 && pad.brake == 0);
    assert(!key(KC_LCTL, false) && !key(KC_W, false) && !key(KC_SPC, false) && !key(KC_LEFT, false));
    pass(200);
    assert(pad.wheel == 0 && pad.gas == 0 && pad.buttons == 0 && key(10, true)); // G has no job: stays a key

    // The app's speed limit holds for a second after its last report.
    uint8_t slow = 30;
    assert(zd_steer_set(3, &slow) && !key(KC_D, true));
    pass(900);
    assert(pad.wheel > 9700 && pad.wheel < 9900);
    pass(500);
    assert(pad.wheel >= 32700);
    slow = 5;
    assert(!zd_steer_set(3, &slow));

    // A game with its own settings: other keys count, the saved ones stay as they are.
    uint8_t mine[ZS_COUNT], mykeys[ZD_PAD_BUTTONS] = {KC_A};
    memcpy(mine, set, sizeof mine);
    mine[ZS_LEFT] = KC_LEFT, mine[ZS_RIGHT] = KC_RGHT, mine[ZS_PAD] = 0;
    assert(zd_steer_set(5, mykeys) && zd_steer_set(4, mine) && zd_steer_present());
    pass(500);
    assert(pad.wheel == 0 && !key(KC_LEFT, true) && !key(KC_A, true) && key(KC_D, false));
    pass(300);
    assert(pad.wheel <= -32700 && pad.buttons == 0x1000);
    zd_steer_save();
    zd_steer_get(0, o);
    assert(!memcmp(o, set, sizeof set) && zd_steer_present());
    assert(zd_steer_set(6, set));
    pass(300);
    assert(pad.wheel == 0 && pad.buttons == 0 && !key(KC_D, true));
    pass(300);
    zd_steer_get(1, live);
    assert((int16_t)(live[0] | live[1] << 8) >= 32700 && live[6] && live[7]);

    front(false, 0, false); // the game left with the key still down
    assert(pad.wheel == 0 && key(KC_D, false) && key(KC_D, true) && key(KC_D, false));
    channel = ZW_CH_24G; // over the air there is no controller
    front(true, 0, true);
    assert(key(KC_A, true));
    channel = ZW_CH_USB;

    // Saved and read back; bad ones refused.
    set[ZS_MAX] = 5;
    assert(!zd_steer_set(0, set));
    set[ZS_MAX] = 50;
    assert(zd_steer_set(0, set));
    zd_steer_load();
    zd_steer_get(0, o);
    assert(o[ZS_MAX] == 100 && o[ZS_GAS] == KC_W);
    keys[1] = keys[0];
    assert(!zd_steer_set(2, keys));
    puts("game: all tests passed");
    return 0;
}
