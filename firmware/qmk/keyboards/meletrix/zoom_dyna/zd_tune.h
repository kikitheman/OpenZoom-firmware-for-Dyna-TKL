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
