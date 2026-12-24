// SPDX-License-Identifier: GPL-2.0-or-later
// Key logic without hardware, also built on the PC by tests/zoom_dyna_he. Levels are 12-bit converter counts (0.8 mV each).
#pragma once
#include <stdbool.h>
#include <stdint.h>

#define HE_ZERO 2048    // no magnetic field: half the supply
#define HE_CONTACT 100  // below about 80 mV: the contact of a mechanical switch pulls the line to ground. A sensor stays above that.

uint16_t he_adc(uint8_t channel); // one reading
void     he_set_slow(bool on);      // fewer sensors on at a time, for charging from a weak USB port

typedef struct {
    uint16_t rest;    // level with the key up
    uint16_t turn;    // rapid trigger: furthest point since the last change
    bool     pressed;
} he_key_t;

typedef struct {
    uint16_t press, release; // distance from the rest level at which a key goes down and up
    uint16_t rapid;          // rapid trigger: change of direction that counts, 0 = off
} he_set_t;

static inline uint16_t he_apart(uint16_t a, uint16_t b) { return a > b ? a - b : b - a; }

// A magnet may be fitted either way round. Pressing always takes the level further away from HE_ZERO, so a level closer to it than the
// stored rest level means the key was not fully up when that was stored (key held while plugging in): take the new one.
static inline bool he_key_update(he_key_t *k, uint16_t level, const he_set_t *s) {
    if (level < HE_CONTACT) return k->pressed = true;
    if (he_apart(level, HE_ZERO) < he_apart(k->rest, HE_ZERO)) k->rest = level;
    uint16_t moved = he_apart(level, k->rest);
    bool     was   = k->pressed;
    if (moved < s->release) {
        k->pressed = false;
    } else if (!s->rapid) {
        if (moved >= s->press) k->pressed = true;
    } else if (was) {
        if (moved > k->turn) k->turn = moved;
        if (moved + s->rapid <= k->turn) k->pressed = false;
    } else {
        if (moved < k->turn) k->turn = moved;
        if (moved >= s->press && moved >= k->turn + s->rapid) k->pressed = true;
    }
    if (k->pressed != was || moved < s->release) k->turn = moved;
    return k->pressed;
}

// Once a second: the rest level follows slow changes (warmth) by one count. A key that is clearly on its way down is left alone.
static inline void he_key_drift(he_key_t *k, uint16_t level, const he_set_t *s) {
    if (k->pressed || level < HE_CONTACT || he_apart(level, k->rest) >= s->release / 2) return;
    if (level > k->rest) k->rest++;
    if (level < k->rest) k->rest--;
}
