// SPDX-License-Identifier: GPL-3.0-or-later
// Per-LED colours: one RGB value per LED, painted by the custom RGB Matrix effect ZD_PERKEY
// (rgb_matrix_kb.inc) and edited from the PC app over raw HID (report 0x2A, see zd_perkey.c).
#pragma once
#include <stdint.h>
#include <stdbool.h>

#define ZD_PERKEY_LEDS 100 // RGB_MATRIX_LED_COUNT: 0..91 keys, 92..99 underglow (keyboard.json)
#define ZD_PERKEY_HID_ID 0x2A

// Raw colour of one LED (full range, the effect scales it by the RGB brightness). Out of range -> black.
void zd_perkey_get(uint8_t led, uint8_t *r, uint8_t *g, uint8_t *b);
// Raw HID handler, called from via_command_kb. Returns true if the report was ours (reply sent).
bool zd_perkey_hid(uint8_t *data, uint8_t length);
