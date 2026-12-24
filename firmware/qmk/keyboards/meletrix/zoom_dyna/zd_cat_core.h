// SPDX-License-Identifier: GPL-3.0-or-later
// Cat mode: does this look like a paw? No QMK includes, unit tested on a PC (tests/smart).
//
// A paw presses keys that touch each other, over more than one row, at the same moment. Hands do not: shortcuts use modifiers
// (the caller leaves those out) and fast typing overlaps two or three keys.
#pragma once
#include <stdbool.h>
#include <stdint.h>

#define ZC_KEYS_MAX 24

typedef struct {
    uint8_t x, y; // place of the key's LED: one key is about 13 units wide and high
} zc_key_t;

static inline bool zc_touch(zc_key_t a, zc_key_t b) {
    uint8_t dx = a.x > b.x ? a.x - b.x : b.x - a.x, dy = a.y > b.y ? a.y - b.y : b.y - a.y;
    return dy < 5 ? dx <= 17 : dy <= 14 && dx <= 11;
}

// need: that many touching keys over two rows or more
static inline bool zc_paw(const zc_key_t *k, uint8_t n, uint8_t need) {
    uint32_t seen = 0;
    if (n > ZC_KEYS_MAX) n = ZC_KEYS_MAX;
    for (uint8_t s = 0; s < n; s++) {
        if (seen >> s & 1) continue;
        uint32_t group = 1ul << s, before = 0;
        while (group != before) {
            before = group;
            for (uint8_t a = 0; a < n; a++)
                for (uint8_t b = 0; b < n; b++)
                    if ((group >> a & 1) && zc_touch(k[a], k[b])) group |= 1ul << b;
        }
        seen |= group;
        uint8_t count = 0, low = 255, high = 0;
        for (uint8_t a = 0; a < n; a++) {
            if (!(group >> a & 1)) continue;
            count++;
            if (k[a].y < low) low = k[a].y;
            if (k[a].y > high) high = k[a].y;
        }
        if (count >= need && high - low >= 5) return true;
    }
    return false;
}
