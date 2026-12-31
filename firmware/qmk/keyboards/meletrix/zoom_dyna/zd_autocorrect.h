// SPDX-License-Identifier: GPL-3.0-or-later
// Auto-correct (docs/autocorrect.md): a whole word is looked up when it ends, and corrected by Backspace and typing. Off until switched
// on with Fn+A or in the PC app. Only the word being typed and the last correction are remembered, in RAM: never stored, never sent
// to the PC. The lists come from the PC app over the cable and lie in flash sectors 72 to 103; the keyboard never gives them back.
//
// PC app, custom channel 0, value id 15 (zd_tune.c). Over Bluetooth only sub 0 and 6 are taken (zd_btvia_core.h).
//   get 0  [version 1, flags, why it rests (bits 0, 1 as in set 6, 2 game mode, 3 steering, 4 SOCD), store (0 idle, 1 busy, 2 failed), entries (2), CRC (4), own entries (2), own CRC (4),
//           sectors for lists, sectors for own words, corrections (4), layout]
//   set 0  flags: bit 0 on, bit 1 on Enter too
//   set 1  area (0 lists, 1 own words): stop using it, new data follows
//   set 2  chunk (26 bytes each) of a 2 KB sector: [sector, chunk, data]
//   set 3  store that sector: [area, sector, CRC-32 of the 2 KB (4)]; get 0 says when it is done
//   set 4  area complete: check it and use it
//   set 5  erase area
//   set 6  pause: bit 0 a program where it is off is in front, bit 1 a password field. Ends by itself after a minute, so repeat it.
//   set 7  corrections back to 0
#pragma once
#include "quantum.h"

void zd_autocorrect_load(void);
void zd_autocorrect_save(void);
void zd_autocorrect_key(void);                                          // Fn + A
bool zd_autocorrect_process(uint16_t keycode, keyrecord_t *record);     // first of all; false = kept back, it comes again later
void zd_autocorrect_task(void);
bool zd_autocorrect_get(uint8_t sub, uint8_t *out);
bool zd_autocorrect_set(uint8_t sub, const uint8_t *in);
