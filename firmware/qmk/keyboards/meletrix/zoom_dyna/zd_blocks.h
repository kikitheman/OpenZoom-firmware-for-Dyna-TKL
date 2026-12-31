// SPDX-License-Identifier: GPL-3.0-or-later
// Which settings blocks were found damaged at start (their mark is there, the checksum is wrong: power was lost while saving).
// Such a block is at its defaults; the PC app asks (id BLOCKS_VALUE_ID) and says so.
#pragma once
#include <stdint.h>

enum { ZD_BAD_SOCD = 1, ZD_BAD_EXTRAS = 2, ZD_BAD_LAYERLIGHT = 4, ZD_BAD_SMART = 8, ZD_BAD_STEER = 16, ZD_BAD_TIMERS = 32, ZD_BAD_PERKEY = 64 };

__attribute__((weak)) uint8_t zd_blocks_bad; // one definition however many files include this (the PC tests build single files)
