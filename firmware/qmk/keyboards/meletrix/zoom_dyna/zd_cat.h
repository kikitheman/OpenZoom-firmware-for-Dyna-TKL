// SPDX-License-Identifier: GPL-3.0-or-later
// Cat mode (docs/cat-mode.md): a paw on the keys locks the keyboard. Hold both Shift keys for a second to unlock it.
// Off in game mode. The lock is in RAM only: re-plugging the cable (or a restart) clears it too.
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include "quantum.h"

void zd_cat_task(void);
bool zd_cat_locked(void);
void zd_cat_lock(bool on);
bool zd_cat_event(keyrecord_t *record); // before anything else sees the key; false = swallowed
void zd_cat_indicators(uint8_t led_min, uint8_t led_max);
