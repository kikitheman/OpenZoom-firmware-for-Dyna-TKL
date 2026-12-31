// SPDX-License-Identifier: GPL-3.0-or-later
// Layer 1 (hold Fn):
//   Z/X/C = Bluetooth 1-3, V = 2.4 GHz (hold 3 s to pair), Space = USB
//   knob = the whole screen menu: turn = move, press = select, hold = back, hold on = home (zd_nav.h); Esc = back too
//   as stock: PgUp = menu 2 (down), PgDn = menu 1 (up), Enter = select, RShift+Enter = back (to be checked on hardware)
//   Backspace = screen menu back / exit submenu (nav 4, event 8; same as Esc; battery level is on Fn+Insert; the physical Backspace key is the matrix cell at row 3 col 12, so both cells are SCR_BACK)
//   RGB keys sit where stock has them.
//   Fn+F3 / Fn+F4 = keyboard screen backlight dimmer / brighter (steps of 5 %, repeats while held; OpenZoom screen firmware only; before: transparent, typed F3 / F4).
//   Fn+Left Shift + the RGB keys (Up/Down brightness, Left/Right speed, backslash on/off, ] mode, P/; hue, [/' saturation) = bottom light only
//   Fn+Win = Windows key lock on/off (saved). Fn+Q 5 s = Windows layout, Fn+W 5 s = Mac layout (Alt and GUI swapped, saved).
//   Fn+G = game mode, Fn+J = smooth steering (G / J flashes green = on, red = off).
//   Fn+A = auto-correct on/off (A flashes green / red).
//   Fn+B = lock the keyboard (cat mode; hold both Shift keys for a second to unlock). Fn+M = what was just typed becomes macro 15, Fn+comma = plays it.
//   Fn+N = NKRO on/off (default on; N key flashes green/red). Fn+Left Shift+R held 5 s = factory reset (R key flashes red). Fn+Insert = battery level.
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
        SCR_BACK, KC_BRID, KC_BRIU, ZD_SCRB_DN, ZD_SCRB_UP, ZD_TMR, ZD_POMO, KC_MPRV, KC_MPLY, KC_MNXT, KC_MUTE, KC_VOLD, KC_VOLU, _______, _______, _______,
        _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, SCR_BACK, ZD_BATT, ZD_TMRX,
        _______, ZD_WIN, ZD_MAC, _______, ZD_FRESET, _______, _______, _______, _______, _______, RM_HUEU, RM_SATU, RM_NEXT, RM_TOGG, SCR_TOG, _______,
        ZD_SLEEP, ZD_AC, _______, _______, _______, ZD_GAME, _______, ZD_STEER, _______, _______, RM_HUED, RM_SATD, SCR_BACK, SCR_ENT, _______, SCR_DOWN,
        _______, _______, ZW_BT1, ZW_BT2, ZW_BT3, ZW_24G, ZD_CAT, NK_TOGG, ZD_RETRO, QK_MACRO_15, _______, _______, MO(2), MO(2), RM_VALU, SCR_UP,
        _______, GU_TOGG, _______, ZW_USB, ZW_USB, ZW_USB, _______, SCR_ENT, _______, _______, RM_SPDD, RM_VALD, RM_SPDU
    ),
    [2] = LAYOUT_matrix(
        QK_REBOOT, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______,
        _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______,
        _______, _______, _______, _______, QK_REBOOT, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______, _______,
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

// QMK's introspection needs these symbols; the real tables are filled at run time by zd_extras.c.
combo_t key_combos[] = {};
tap_dance_action_t tap_dance_actions[] = {};
const key_override_t *key_overrides[] = {};
