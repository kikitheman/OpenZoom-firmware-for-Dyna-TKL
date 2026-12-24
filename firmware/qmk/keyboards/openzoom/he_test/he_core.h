// SPDX-License-Identifier: GPL-2.0-or-later
// Key logic without hardware, also built on the PC by tests/he_test. All levels are 12-bit converter counts.
#pragma once
#include <stdbool.h>
#include <stdint.h>

#define HE_NO_REST 0xFFFF

typedef struct {
    uint16_t rest; // level with the key up, HE_NO_REST until measured
    bool     pressed;
} he_key_t;

// contact: the contact of a normal mechanical switch is closed, read with the sensor off. It wins over the magnet.
// A magnet may be fitted either way round, so only the distance from the rest level counts.
static inline bool he_key_update(he_key_t *k, uint16_t level, bool contact, uint16_t press, uint16_t release) {
    if (contact) return k->pressed = true;
    if (k->rest == HE_NO_REST) return k->pressed = false;
    uint16_t moved = level > k->rest ? level - k->rest : k->rest - level;
    return k->pressed = moved >= (k->pressed ? release : press);
}

typedef struct {
    uint32_t n;
    uint64_t sum, squares;
    uint16_t min, max;
} he_stats_t;

static inline void he_stats_add(he_stats_t *s, const uint16_t *v, uint16_t n) {
    if (!s->n) s->min = 0xFFFF, s->max = 0;
    for (uint16_t i = 0; i < n; i++) {
        s->sum += v[i];
        s->squares += (uint32_t)v[i] * v[i];
        if (v[i] < s->min) s->min = v[i];
        if (v[i] > s->max) s->max = v[i];
    }
    s->n += n;
}
