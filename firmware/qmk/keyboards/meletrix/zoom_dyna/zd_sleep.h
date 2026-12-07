// SPDX-License-Identifier: GPL-3.0-or-later
// Processor deep sleep on battery. Not verified on hardware.
#pragma once

#include <stdbool.h>

// Call every main loop. "blanked" = lights and screen are already switched off.
void zd_sleep_task(bool blanked);
