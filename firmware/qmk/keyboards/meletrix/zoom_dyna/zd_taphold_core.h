// SPDX-License-Identifier: GPL-3.0-or-later
// Self-tuning Mod-Tap: what one key learned about its owner's hand. No QMK includes, unit tested on a PC (tests/smart).
//
// Two patterns per key, each an average and a usual deviation in ms:
//   tap  = how long the key is down when it is tapped
//   hold = how long after it another key is tapped inside a wanted hold
// A press is judged against both. It learns from clear cases, and a little from corrections: Backspace right after a decision
// says it was probably wrong. Everything stays inside fixed limits, so a bad day can not ruin it.
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include <string.h>

#define ZT_KEYS 16
#define ZT_CELL 12

typedef struct {
    uint16_t code;                // the Mod-Tap or Layer-Tap keycode, 0 = free
    uint16_t tap, tap_dev;        // 1/16 ms
    uint16_t hold, hold_dev;      // 1/16 ms
    uint16_t taps, holds, misses; // since the last reset; halved together when one is full
} zt_key_t;

static inline uint16_t zt_limit(int32_t v, uint16_t low, uint16_t high) {
    return v < low * 16 ? low * 16 : v > high * 16 ? high * 16 : v;
}
static inline void zt_limits(zt_key_t *k) {
    k->tap      = zt_limit(k->tap, 50, 200);
    k->tap_dev  = zt_limit(k->tap_dev, 8, 40);
    k->hold     = zt_limit(k->hold, 120, 400);
    k->hold_dev = zt_limit(k->hold_dev, 15, 100);
    if (k->hold < k->tap + 40 * 16) k->hold = k->tap + 40 * 16; // the two never meet
}
static inline void zt_new(zt_key_t *k, uint16_t code) {
    *k = (zt_key_t){code, 90 * 16, 25 * 16, 220 * 16, 60 * 16, 0, 0, 0};
}
static inline void zt_count(zt_key_t *k, uint16_t *which) {
    if (++*which == 0xFFFF) {
        k->taps /= 2;
        k->holds /= 2;
        k->misses /= 2;
    }
}
static inline void zt_learn(uint16_t *mean, uint16_t *dev, uint16_t ms, uint8_t part) {
    int32_t off  = (int32_t)ms * 16 - *mean;
    int32_t far_ = off < 0 ? -off : off;
    int32_t cap  = *dev * 4; // one strange press counts no more than an unusual one
    if (far_ > cap) {
        off  = off < 0 ? -cap : cap;
        far_ = cap;
    }
    *mean += off / part;
    *dev += (far_ - *dev) / part;
}
static inline void zt_tap(zt_key_t *k, uint16_t ms, uint8_t part) {
    zt_learn(&k->tap, &k->tap_dev, ms, part);
    zt_limits(k);
}
static inline void zt_hold(zt_key_t *k, uint16_t ms, uint8_t part) {
    zt_learn(&k->hold, &k->hold_dev, ms, part);
    zt_limits(k);
}

// Down this long with no other key: a hold.
static inline uint16_t zt_term(const zt_key_t *k) {
    uint16_t t = (k->tap + 4 * k->tap_dev) / 16;
    return t < 130 ? 130 : t > 300 ? 300 : t;
}
// Another key was tapped inside: a hold from this time on, where both patterns are equally many deviations away.
static inline uint16_t zt_nested(const zt_key_t *k) {
    return ((uint32_t)k->tap * k->hold_dev + (uint32_t)k->hold * k->tap_dev) / (k->tap_dev + k->hold_dev) / 16;
}

static inline void zt_pack(const zt_key_t *k, uint8_t *b) {
    b[0]                = k->code;
    b[1]                = k->code >> 8;
    b[2]                = k->tap / 32; // 2 ms steps
    b[3]                = k->tap_dev / 32;
    b[4]                = k->hold / 32;
    b[5]                = k->hold_dev / 32;
    const uint16_t n[3] = {k->taps, k->holds, k->misses};
    for (uint8_t i = 0; i < 3; i++) {
        b[6 + 2 * i] = n[i];
        b[7 + 2 * i] = n[i] >> 8;
    }
}
static inline void zt_unpack(zt_key_t *k, const uint8_t *b) {
    *k = (zt_key_t){b[0] | b[1] << 8, b[2] * 32, b[3] * 32, b[4] * 32, b[5] * 32, b[6] | b[7] << 8, b[8] | b[9] << 8, b[10] | b[11] << 8};
    zt_limits(k);
}
