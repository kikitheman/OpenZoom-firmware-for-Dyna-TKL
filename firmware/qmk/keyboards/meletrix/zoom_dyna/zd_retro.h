// SPDX-License-Identifier: GPL-3.0-or-later
// Macros after the fact and macros with blanks (docs/macros.md).
//   ZD_RETRO saves the keys typed in the last moments as a macro. They are kept in RAM only, are forgotten after a pause of a few
//   seconds, and can not be read by the PC. Nothing is saved until the key is pressed.
//   A macro with a blank (bytes 0x01 0x05) stops there: type, press Tab, and it goes on. Esc ends it.
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include "quantum.h"

void zd_retro_task(void);
void zd_retro_key(void);    // the ZD_RETRO key
void zd_retro_forget(void);
bool zd_retro_waiting(void);
void zd_retro_typed(uint16_t keycode, keyrecord_t *record);   // every key that went to the PC as itself
bool zd_retro_process(uint16_t keycode, keyrecord_t *record); // macro keys, Tab and Esc at a blank; false = handled here
void zd_retro_indicators(uint8_t led_min, uint8_t led_max);
