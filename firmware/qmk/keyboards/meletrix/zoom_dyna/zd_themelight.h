// SPDX-License-Identifier: GPL-3.0-or-later
// Theme picture effect (ZD_THEME in rgb_matrix_kb.inc): plays a loop of LED frames that the PC app makes from the theme on the screen. The loop
// is kept in flash of its own (not in the settings), so it plays without the PC and after a power cycle.
//
// VIA custom value id 9 (zd_tune.c), also accepted over the screen's Bluetooth:
//   get 0      -> [version 1] [frames at most] [LEDs] [frames now, 0 = none] [step ms, 2] [CRC-32, 4] [1 = stored in flash]
//   set 1 begin   [frames] [step ms, 2] [CRC-32, 4]      the CRC covers frames, step and the data
//   set 2 data    [offset, 2] [26 bytes]                 what reaches past the end is ignored
//   set 3 commit  refused when the CRC does not fit; else it plays at once and is stored in the background
#pragma once
#include "quantum.h"
#include "zd_themelight_core.h"

void           zd_themelight_load(void); // at start-up
void           zd_themelight_task(void); // every pass: stores a new loop in small steps while nobody types
bool           zd_themelight_get(uint8_t sub, uint8_t *out);
bool           zd_themelight_set(uint8_t sub, const uint8_t *in);
const uint8_t *zd_themelight(void); // the block to play, NULL = none
