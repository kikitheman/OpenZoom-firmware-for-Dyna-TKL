// SPDX-License-Identifier: GPL-3.0-or-later
// SOCD (simultaneous opposing cardinal directions) cleaning: the pure decision, no QMK includes so it can be unit tested on a PC
// (tests/socd). zd_socd.c keeps the pair state and registers the keys.
#pragma once
#include <stdbool.h>
#include <stdint.h>

enum {
    ZD_SOCD_OFF     = 0, // both keys pass through
    ZD_SOCD_LAST    = 1, // last pressed key wins, the older one is released until the newer one goes up
    ZD_SOCD_NEUTRAL = 2, // both held = neither is sent
    ZD_SOCD_FIRST   = 3, // first pressed key wins, the newer one is ignored while the older one is held
};

// pa, pb: the two keys of the pair are physically held. last: 1 = a was pressed after b, 2 = b was pressed after a.
// da, db: what the host should see.
static inline void zd_socd_resolve(uint8_t mode, bool pa, bool pb, uint8_t last, bool *da, bool *db) {
    *da = pa;
    *db = pb;
    if (!(pa && pb)) return;
    switch (mode) {
        case ZD_SOCD_LAST:
            *da = (last == 1);
            *db = (last == 2);
            break;
        case ZD_SOCD_FIRST:
            *da = (last == 2);
            *db = (last == 1);
            break;
        case ZD_SOCD_NEUTRAL:
            *da = false;
            *db = false;
            break;
        default:
            break;
    }
}
