// SPDX-License-Identifier: GPL-3.0-or-later
// Processor deep sleep on battery. Not verified on hardware.
#pragma once

#include <stdbool.h>
#include <stdint.h>

// Call every main loop. "blanked" = lights and screen are already switched off.
void zd_sleep_task(bool blanked);

// Sleep until a key, the knob, USB power or any interrupt (radio, screen), at most "us" microseconds. Only while no key is
// down; returns false at once (nothing done) if one is.
bool zd_key_wait(uint32_t us);

// Start the ERTC (runs through deep sleep) used to correct the screen clock, or keep it if it survived a processor reset.
// Call once at start-up, after the cycle counter is on. Does nothing when ZD_SLEEP_TIME_FIX is 0.
void zd_ertc_init(void);

// Wall time (seconds since 2000-01-01, zd_clock_core.h) rebuilt from the ERTC after a processor reset, if the ERTC and the
// anchor in its data registers survived it. Answers once; false if there is nothing to rebuild from.
bool zd_ertc_boot_wall(uint32_t *wall);

// The wall time is known to be "wall" now: store it with the current ERTC count (survives a processor reset).
void zd_ertc_anchor(uint32_t wall);
