// SPDX-License-Identifier: GPL-3.0-or-later
// SOCD cleaning for opposing keys such as A/D and W/S, set from the PC app (Settings > Keyboard).
#pragma once
#include <stdbool.h>
#include <stdint.h>

#define ZD_SOCD_PAIRS 4

void zd_socd_load(void);                              // call once at start-up (after the EEPROM is up)
bool zd_socd_process(uint16_t keycode, bool pressed); // false = handled here, QMK must not register the key itself
bool zd_socd_active(void);                            // on now, by its setting or for the game in front
void zd_socd_toggle(void);                            // the ZD_SOCD key

void    zd_socd_force(uint8_t choice); // for the game in front, RAM only: 0 = the keyboard's own setting, 1 = on, 2 = off
uint8_t zd_socd_forced(void);

// PC app access (VIA custom value id 5): sub 0 = [mode, enabled], sub 1..4 = pair n [key a, key b]. Return false for a bad value.
bool zd_socd_get(uint8_t sub, uint8_t *out);
bool zd_socd_set(uint8_t sub, const uint8_t *in);
void zd_socd_save(void);
