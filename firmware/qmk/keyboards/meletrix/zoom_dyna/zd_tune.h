// SPDX-License-Identifier: GPL-3.0-or-later
// Settings on the "Tool" page of the Meletrix web configurator.
#pragma once
#include <stdint.h>

enum { ZD_DEBOUNCE_NONE = 0, ZD_DEBOUNCE_EAGER = 1, ZD_DEBOUNCE_DEFER = 2 };

void zd_tune_load(void); // call once, before USB starts
void zd_tune_keymap_check(void); // call after VIA is up
void zd_debounce_set(uint8_t mode, uint8_t ms);

// Idle time on battery before processor and radio deep sleep, in minutes, set from the PC app (Tool page). 0 = the build default
// (ZW_DEEP_MS). The screen goes off at the same time when this is shorter than the normal screen-off time.
uint8_t zd_tune_deep_minutes(void);

// More idle timers from the PC app (Tool page). 0 = the build default for each (ZW_LIGHTS_MS, normal screen-off time, ZD_BT_DIM_MS).
uint32_t zd_tune_lights_ms(void);   // lights off on battery, 5 s steps (stored), returned in ms
uint32_t zd_tune_screen_ms(void);   // screen off on battery (all modes), minutes (stored), returned in ms
uint32_t zd_tune_bt_dim_ms(void);   // Bluetooth dim time, seconds (stored), returned in ms

// "Enter DFU" from the PC app (Tool page, sub 9, value 0xD5): the reply goes out first, then the bootloader starts ~300 ms later.
void zd_tune_task(void); // call from housekeeping
