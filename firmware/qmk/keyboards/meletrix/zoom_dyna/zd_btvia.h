// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include <stdint.h>

#define ZD_BTVIA_CMD 0x7D // screen frame: 00 + one 32-byte raw HID report, both directions

// Runs one report as if it came over USB and puts the answer in out (32 bytes). Refused ones answer 0xFF.
void zd_btvia_handle(const uint8_t *report, uint8_t *out);
