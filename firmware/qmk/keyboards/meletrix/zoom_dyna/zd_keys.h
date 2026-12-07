// SPDX-License-Identifier: GPL-3.0-or-later
// Stock-style key behaviours: bottom light (underglow) controls, Win/Mac layout, factory reset, NKRO lock.
#pragma once

#include "quantum.h"

bool     zd_keys_process_record(uint16_t keycode, keyrecord_t *record); // false = key consumed
void     zd_keys_task(void);                                           // housekeeping, every pass
void     zd_keys_indicators(uint8_t led_min, uint8_t led_max);         // draws the bottom light and the reset warning
bool     zd_is_mac(void);                                              // Mac layout selected (Alt and GUI swapped)
