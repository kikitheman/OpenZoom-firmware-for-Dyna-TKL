// SPDX-License-Identifier: GPL-3.0-or-later
// See zd_proglight.h.
#include "quantum.h"
#include "zd_proglight.h"
#include <lib/lib8tion/lib8tion.h>

static bool    lent;
static uint8_t own[4]; // effect, hue, sat, brightness

bool zd_proglight_get(uint8_t sub, uint8_t *out) {
    if (sub != 0) return false;
    out[0] = lent;
    return true;
}

bool zd_proglight_set(uint8_t sub, const uint8_t *in) {
    if (sub != 0) return false;
    lent = in[0] != 0;
    for (uint8_t i = 0; i < sizeof own; i++) own[i] = in[1 + i];
    return true;
}

void zd_proglight_key(void) {
    if (!lent) return;
    lent = false;
    // as VIA sets these values (quantum/via.c): brightness 0..255 scaled to the board's limit
    rgb_matrix_sethsv_noeeprom(own[1], own[2], scale8(own[3], RGB_MATRIX_MAXIMUM_BRIGHTNESS));
    if (own[0] == 0) {
        rgb_matrix_disable_noeeprom();
    } else {
        rgb_matrix_enable_noeeprom();
        rgb_matrix_mode_noeeprom(own[0]);
    }
}
