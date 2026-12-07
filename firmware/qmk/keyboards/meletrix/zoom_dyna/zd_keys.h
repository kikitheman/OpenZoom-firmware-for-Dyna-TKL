// SPDX-License-Identifier: GPL-3.0-or-later
// Stock-style key behaviours: bottom light (underglow) controls, Win/Mac layout, sleep-time keys, factory reset, NKRO lock.
#pragma once

#include "quantum.h"

bool     zd_keys_process_record(uint16_t keycode, keyrecord_t *record); // false = key consumed
void     zd_keys_task(void);                                           // housekeeping, every pass
void     zd_keys_indicators(uint8_t led_min, uint8_t led_max);         // draws the bottom light and the reset warning
bool     zd_is_mac(void);                                              // Mac layout selected (Alt and GUI swapped)
uint32_t zd_sleep_ms(uint32_t base_ms);                                // base_ms scaled by the sleep-time setting (10 min = 1x)
void     zd_keys_usb_plugged(void);                                    // USB power just appeared: Space+Z / Space+X choose the sleep time
