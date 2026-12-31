// SPDX-License-Identifier: GPL-3.0-or-later
// Per-program key replacements. The PC app watches the active window and, when the program changes, sends the key
// replacements for that program. They live in RAM only: nothing is written to EEPROM (no flash wear when switching
// windows), and they are gone after a reset or unplug, so the keyboard always starts with its normal layout.
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include "quantum.h"

#define ZD_APPMAP_MAX 24

// Called first thing for every key event. Returns true when the event was handled here (a replaced key).
bool zd_appmap_process(keyrecord_t *record);
bool zd_appmap_replaces(const keyrecord_t *record); // this press will be replaced

// PC app access (VIA custom value id 7).
//   sub 0     : get -> [number of replacements]; set -> clear all
//   sub 1..24 : [row, col, keycode low, keycode high]; row 0xFF = unused entry
bool zd_appmap_get(uint8_t sub, uint8_t *out);
bool zd_appmap_set(uint8_t sub, const uint8_t *in);
