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

// The stored block: 'S', version 2, mode, enabled, 4 x (key a, key b), checksum over the 12 bytes before it.
#define ZD_SOCD_BLOCK 13
static inline uint8_t zd_socd_sum(const uint8_t *b, uint8_t n) {
    uint8_t s = 0x5C;
    for (uint8_t i = 0; i < n; i++) s = (uint8_t)(s + b[i] * (i + 1));
    return s;
}

// -> false: nothing usable stored. keys: the 8 pair bytes. Version 1 was one byte short and wrote its checksum over the
// second key of pair 4, so that pair is dropped when such a block is read.
static inline bool zd_socd_unpack(const uint8_t *b, uint8_t *mode, bool *enabled, uint8_t *keys) {
    if (b[0] != 'S' || (b[1] != 1 && b[1] != 2) || b[2] > ZD_SOCD_FIRST) return false;
    uint8_t n = b[1] == 1 ? 11 : 12;
    if (b[n] != zd_socd_sum(b, n)) return false;
    *mode    = b[2];
    *enabled = b[3] != 0;
    for (uint8_t i = 0; i < 8; i++) keys[i] = (b[1] == 1 && i >= 6) ? 0 : b[4 + i];
    return true;
}

