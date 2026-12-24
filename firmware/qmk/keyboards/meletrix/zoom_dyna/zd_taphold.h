// SPDX-License-Identifier: GPL-3.0-or-later
// Self-tuning Mod-Tap (docs/mod-tap.md): keys that do one thing on a tap and another when held learn how their owner types.
// Only averages are kept, never which key was pressed when.
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include "quantum.h"

#define ZD_TH_BYTES 192 // 16 keys of 12 bytes (zt_pack), kept in flash by zd_health.c

void zd_taphold_restore(const uint8_t *in);
void zd_taphold_store(uint8_t *out);
void zd_taphold_event(uint16_t keycode, keyrecord_t *record);   // every key event, before the decision
void zd_taphold_decided(uint16_t keycode, keyrecord_t *record); // a Mod-Tap or Layer-Tap key was decided
void zd_taphold_forget(void);
// Key number `index`: 12 bytes as in flash, then [hold after ms (2), hold with another key after ms (2)]. false = no such place
bool zd_taphold_get(uint8_t index, uint8_t *out);
