// SPDX-License-Identifier: GPL-3.0-or-later
// Remembers the last weather (saved in EEPROM) and date/time (RAM, kept running) sent to the
// screen module and sends them again after the module comes back, because the module forgets
// them when it loses power (screen cable unplugged).
#pragma once
#include <stdint.h>

// Call with every complete A5 frame the host sends to the screen (cmd 0x38 date/time, 0xFE weather).
void zd_keep_note(const uint8_t *frame, uint16_t len);
// Call from the main loop; resends when the screen is on and the host has been quiet.
void zd_keep_task(void);
