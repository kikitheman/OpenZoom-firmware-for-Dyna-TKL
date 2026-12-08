// SPDX-License-Identifier: GPL-3.0-or-later
// Processor deep sleep on battery. Not verified on hardware.
#pragma once

#include <stdbool.h>

// Call every main loop. "blanked" = lights and screen are already switched off.
void zd_sleep_task(bool blanked);

// Start the ERTC (runs through deep sleep) used to correct the screen clock. Call once at start-up, after the
// cycle counter is on. Does nothing when ZD_SLEEP_TIME_FIX is 0.
void zd_ertc_init(void);
