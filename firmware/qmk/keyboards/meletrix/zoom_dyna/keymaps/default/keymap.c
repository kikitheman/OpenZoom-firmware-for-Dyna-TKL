// SPDX-License-Identifier: GPL-3.0-or-later
// Layer 1 (hold Fn):
//   Z/X/C = Bluetooth 1-3, V = 2.4 GHz (hold 3 s to pair), Space = USB
//   knob turn/press = screen menu move/select, Esc = screen menu back
//   as stock: PgUp = menu 2 (down), PgDn = menu 1 (up), Enter = select, RShift+Enter = back (to be checked on hardware)
//   RGB keys sit where stock has them.
// LAYOUT_matrix is a row/column grid, not the physical key shape.
#include QMK_KEYBOARD_H
#include "wireless.h"
#include "zoom_dyna.h"

const uint16_t PROGMEM keymaps[][MATRIX_ROWS][MATRIX_COLS] = {
    [0] = LAYOUT_matrix(
        KC_ESC, KC_F1, KC_F2, KC_F3, KC_F4, KC_F5, KC_F6, KC_F7, KC_F8, KC_F9, KC_F10, KC_F11, KC_F12, KC_F13, KC_PSCR, KC_SCRL,
        KC_GRV, KC_1, KC_2, KC_3, KC_4, KC_5, KC_6, KC_7, KC_8, KC_9, KC_0, KC_MINS, KC_EQL, KC_BSPC, KC_INS, KC_HOME,
        KC_TAB, KC_Q, KC_W, KC_E, KC_R, KC_T, KC_Y, KC_U, KC_I, KC_O, KC_P, KC_LBRC, KC_RBRC, KC_BSLS, KC_DEL, KC_END,
        KC_CAPS, KC_A, KC_S, KC_D, KC_F, KC_G, KC_H, KC_J, KC_K, KC_L, KC_SCLN, KC_QUOT, KC_BSPC, KC_ENT, KC_PAUS, KC_PGUP,
        KC_LSFT, KC_LSFT, KC_Z, KC_X, KC_C, KC_V, KC_B, KC_N, KC_M, KC_COMM, KC_DOT, KC_SLSH, KC_RSFT, KC_RSFT, KC_UP, KC_PGDN,
        KC_LCTL, KC_LGUI, KC_LALT, KC_SPC, KC_SPC, KC_SPC, KC_RALT, KC_MPLY, MO(1), KC_RCTL, KC_LEFT, KC_DOWN, KC_RGHT
    ),
    [1] = LAYOUT_matrix(
        SCR_BACK, KC_BRID, KC_BRIU, _______, _______, _______, _______, KC_MPRV, KC_MPLY, KC_MNXT, KC_MUTE, KC_VOLD, KC_VOLU, _______, _______, _______,
        _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, ZD_BATT, _______, _______,
        _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, UG_HUEU, UG_SATU, UG_NEXT, UG_TOGG, SCR_TOG, _______,
        ZD_SLEEP, _______, _______, _______, _______, _______, _______, _______, _______, _______, UG_HUED, UG_SATD, ZD_BATT, SCR_ENT, _______, SCR_DOWN,
        _______, _______, ZW_BT1, ZW_BT2, ZW_BT3, ZW_24G, _______, _______, _______, _______, _______, _______, MO(2), MO(2), UG_VALU, SCR_UP,
        _______, _______, _______, ZW_USB, ZW_USB, ZW_USB, _______, SCR_ENT, _______, _______, UG_SPDD, UG_VALD, UG_SPDU
    ),
    [2] = LAYOUT_matrix(
        QK_REBOOT, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______,
        _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______,
        _______, _______, _______, _______, QK_BOOT, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______,
        _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, SCR_BACK, _______, _______,
        _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, MO(2), MO(2), _______, _______,
        _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______
    )
};

#if defined(ENCODER_MAP_ENABLE)
const uint16_t PROGMEM encoder_map[][NUM_ENCODERS][NUM_DIRECTIONS] = {
    [0] = {ENCODER_CCW_CW(KC_VOLD, KC_VOLU)},
    [1] = {ENCODER_CCW_CW(SCR_UP, SCR_DOWN)},
    [2] = {ENCODER_CCW_CW(_______, _______)},
};
#endif
