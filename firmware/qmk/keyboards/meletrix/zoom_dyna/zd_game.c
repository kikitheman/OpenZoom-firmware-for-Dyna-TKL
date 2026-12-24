// SPDX-License-Identifier: GPL-3.0-or-later
// Game mode, see zd_game.h.
#include "zd_game.h"
#include "zd_extras.h"
#include "zd_socd.h"
#include "zd_steer.h"
#include "wireless.h"
#include "wireless_radio.h"
#include "via.h"

#define OPT_OFFSET 6 // byte of the VIA custom area (0..3 tool settings, 4 keymap version, 5 deep sleep): 0xA0 | options
#define OPT_MARK 0xA0
#define FLASH_MS 500

static zd_switch_t sw;
static uint8_t     options = ZD_GAME_ALL;
static bool        applied, applied_awake; // what the last pass put into effect
static bool        combos_paused;
static uint16_t    dance_sent[ZD_X_COUNT]; // tap dance keys sent as plain keys, until they are released

static uint32_t flash_at; // 0 = none
static uint8_t  flash_row, flash_col;
static bool     flash_on;

void zd_game_load(void) {
    uint8_t v = 0;
    via_read_custom_config(&v, OPT_OFFSET, 1);
    if ((v & 0xF8) == OPT_MARK) options = v & ZD_GAME_ALL;
}

void zd_game_save(void) {
    uint8_t v = OPT_MARK | options;
    via_update_custom_config(&v, OPT_OFFSET, 1);
}

bool zd_game_on(void) {
    return zd_switch_on(&sw);
}

bool zd_game_awake(void) {
    return zd_game_on() && (options & ZD_GAME_AWAKE) && zw_selected_channel() == ZW_CH_24G;
}

bool zd_game_blocks_win(void) {
    return zd_game_on() && (options & ZD_GAME_WIN);
}

void zd_game_key(void) {
    zd_switch_key(&sw);
    zd_game_flash(5, zd_game_on()); // G
}

// Here and not where the switch is flipped: pausing the combos replays the keys they are holding back.
void zd_game_task(void) {
    bool plain = zd_game_on() && (options & ZD_GAME_PLAIN);
    if (plain != combos_paused) {
        combos_paused = plain;
        if (plain) combo_disable();
        else combo_enable();
    }
    bool on = zd_game_on(), awake = zd_game_awake();
    if (awake != applied_awake) {
        applied_awake = awake;
        radio_power_changed(); // sends the radio's own idle setting again
    }
    if (on != applied) {
        applied = on;
        zw_status_changed_kb();
    }
}

bool zd_game_process(uint16_t keycode, bool pressed) {
    if (IS_QK_TAP_DANCE(keycode)) {
        uint8_t i = QK_TAP_DANCE_GET_INDEX(keycode);
        if (i >= ZD_X_COUNT) return true;
        if (!pressed) {
            if (!dance_sent[i]) return true; // pressed before game mode came on: the tap dance ends normally
            unregister_code16(dance_sent[i]);
            dance_sent[i] = 0;
            return false;
        }
        if (!zd_game_on() || !(options & ZD_GAME_PLAIN)) return true;
        dance_sent[i] = zd_extras_tap_key(i);
        if (dance_sent[i]) register_code16(dance_sent[i]);
        return false;
    }
    if (pressed && zd_game_blocks_win()) {
        uint16_t kc = keycode_config(keycode); // after the Windows / Mac layout swap
        if (kc == KC_LGUI || kc == KC_RGUI) return false;
    }
    return true;
}

void zd_game_flash(uint8_t col, bool on) {
    zd_game_flash_at(3, col, on);
}

void zd_game_flash_at(uint8_t row, uint8_t col, bool on) {
    flash_at  = timer_read32() | 1;
    flash_row = row;
    flash_col = col;
    flash_on  = on;
}

void zd_game_indicators(uint8_t led_min, uint8_t led_max) {
    if (!flash_at) return;
    if (timer_elapsed32(flash_at) >= FLASH_MS) {
        flash_at = 0;
        return;
    }
    uint8_t led = g_led_config.matrix_co[flash_row][flash_col];
    if (led == NO_LED || led < led_min || led >= led_max) return;
    rgb_matrix_set_color(led, flash_on ? 0 : RGB_MATRIX_MAXIMUM_BRIGHTNESS, flash_on ? RGB_MATRIX_MAXIMUM_BRIGHTNESS : 0, 0);
}

bool zd_game_get(uint8_t sub, uint8_t *out) {
    if (sub == 0) {
        out[0] = zd_game_on();
        out[1] = sw.app;
        out[2] = sw.user;
        out[3] = zd_socd_forced();
        out[4] = zd_steer_on();
        out[5] = zd_steer_present();
        return true;
    }
    if (sub == 2) {
        out[0] = options;
        return true;
    }
    return false;
}

bool zd_game_set(uint8_t sub, const uint8_t *in) {
    if (sub == 1) {
        if (in[1] > 2) return false;
        zd_switch_app(&sw, in[0] != 0);
        zd_socd_force(in[1]);
        zd_steer_app(in[2] != 0);
        return true;
    }
    if (sub == 2) {
        if (in[0] > ZD_GAME_ALL) return false;
        options = in[0];
        return true;
    }
    return false;
}
