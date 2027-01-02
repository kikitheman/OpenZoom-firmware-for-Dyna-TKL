// SPDX-License-Identifier: GPL-3.0-or-later
// Switch health (docs/switch-health.md): presses and contact bounces per key, more filtering for a key that types double.
#pragma once
#include <stdbool.h>
#include <stdint.h>

// ---- for the debounce code (zd_debounce.c)
uint8_t zd_health_filter(uint8_t row, uint8_t col);              // ms a release has to last on this key, 0 = the normal way
void    zd_health_edge(uint8_t row, uint8_t col, bool pressed, bool bounces, uint8_t late);
void    zd_health_late(uint8_t row, uint8_t col, uint32_t ms); // the contact moved ms after the last change

void zd_health_load(void);
void zd_health_task(void);  // housekeeping, every pass
void zd_health_flush(void); // before a restart: write now what is not in flash yet

// PC app (zd_smart.h). The numbers given out are renewed once a minute: read faster they would show which key was just pressed.
void zd_health_changed(bool at_once); // something else kept in the same copy changed (zd_taphold.c)
bool zd_health_get(uint8_t index, uint8_t *out); // three keys of 8 bytes (zh_pack) from cell `index` = row * 16 + column
void zd_health_reset(uint8_t index);             // a new switch in this place; 0xFF = all keys
