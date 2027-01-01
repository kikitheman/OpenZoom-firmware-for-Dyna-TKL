// SPDX-License-Identifier: GPL-3.0-or-later
// Battery log (docs/battery-log.md): the battery level over the days, kept in the keyboard's flash for the PC app.
#pragma once
#include <stdbool.h>
#include <stdint.h>

void zd_batlog_load(void);
void zd_batlog_task(void); // housekeeping, every pass

// PC app access (VIA custom value id 12, read only):
//   sub 0: [1, first record number (4, low first), number of the next one (4), clock now (4, 0 = unknown), percent, millivolts (2), flags,
//          1 = the level comes from a curve learned from a full discharge]
//   sub 1: in [record number (4)] -> [the same number, then up to three records of 8 bytes; FF = none]
bool zd_batlog_get(uint8_t sub, uint8_t *data);

// The level to show for one answer of the radio module (zd_batcal_core.h). The log holds this level too.
uint8_t zd_batlog_level(uint8_t module_percent, uint16_t mv, bool powered);
