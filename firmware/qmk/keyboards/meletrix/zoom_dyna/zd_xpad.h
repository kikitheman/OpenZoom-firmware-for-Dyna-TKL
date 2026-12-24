// SPDX-License-Identifier: GPL-3.0-or-later
// An Xbox controller next to the keyboard on the same USB cable, for smooth steering (zd_steer.c). Only part of the USB
// connection while the setting is on.
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include "zd_xpad_core.h"

bool zd_xpad_ready(void);                // the PC sees the controller now
void zd_xpad_task(const zd_pad_t *pad);  // every pass: sends when something changed, never waits
void zd_xpad_refresh(void);              // the setting was saved: connect anew if the PC sees something else

// Called with each descriptor the PC reads (zd_tune.c). `size` and `*address` as QMK made them, `copy` = room for changes.
uint16_t zd_xpad_descriptor(uint16_t value, uint16_t size, const void **address, uint8_t *copy, uint16_t room, uint8_t interval);
