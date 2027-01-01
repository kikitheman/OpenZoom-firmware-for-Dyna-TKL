// SPDX-License-Identifier: GPL-3.0-or-later
// A program's lighting profile is on (the PC app lights the keyboard without saving). The keyboard holds the user's own values
// meanwhile, so that a lighting key changes and saves those and never the program's. RAM only.
#pragma once
#include <stdbool.h>
#include <stdint.h>

// VIA custom value id 17, sub 0. set: [on, effect, hue, sat, brightness] in VIA's units, effect 0 = lights off. get: [on].
bool zd_proglight_get(uint8_t sub, uint8_t *out);
bool zd_proglight_set(uint8_t sub, const uint8_t *in);

// A lighting key was pressed: the user's own lighting is back before the key acts, and the program's is over.
void zd_proglight_key(void);
