// SPDX-License-Identifier: GPL-3.0-or-later
// Switch health: the counts of one key, and the copy of all counts in flash. No QMK includes, unit tested on a PC (tests/smart).
//
// Only numbers per key position, never an order or a time, so nothing here tells what was typed.
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include <string.h>

#define ZH_LATE_MS 2    // a contact still moving this long after the first touch counts as a long bounce
#define ZH_DOUBLE_MS 20 // pressed again this soon after the release: no finger does that, the contact broke
#define ZH_RAISE_AT 1   // this many doubles and the key gets a filter
#define ZH_FILTER_MIN 15 // longer than nearly every bounce (tests/smart)
#define ZH_FILTER_MAX 25

typedef struct {
    uint32_t presses; // stops at 24 bits
    uint32_t up_at;   // ms of the last release
    uint16_t slow;    // presses with a long bounce
    uint8_t  doubles, filter;
    uint8_t  recent; // share of long bounces lately, 255 = every press (about the last 32 presses count)
    bool     bad, been_up;
} zh_key_t;

// A press or release was reported to the PC. bounces: false when debounce is off, where raw bounces look like presses.
static inline void zh_edge(zh_key_t *k, bool pressed, uint32_t now, bool bounces, bool may_filter) {
    if (!pressed) {
        k->up_at   = now;
        k->been_up = true;
        return;
    }
    // the press before this one is over: was it a clean one?
    if (k->presses && bounces) {
        if (k->bad) k->recent += (255 - k->recent + 31) / 32;
        else k->recent -= (k->recent + 31) / 32;
    }
    uint32_t gap = now - k->up_at;
    k->bad       = false;
    if (bounces && k->been_up && gap <= ZH_DOUBLE_MS) {
        k->bad = true;
        if (k->doubles < 255) k->doubles++;
        if (may_filter && k->doubles >= ZH_RAISE_AT) {
            uint8_t want = gap + 5 < ZH_FILTER_MIN ? ZH_FILTER_MIN : gap + 5 > ZH_FILTER_MAX ? ZH_FILTER_MAX : gap + 5;
            if (want > k->filter) k->filter = want;
        }
        return; // the same press once more, not a new one
    }
    if (k->presses < 0xFFFFFF) k->presses++;
}

// The contact moved `ms` after the last reported change, while the key was being filtered.
static inline void zh_late(zh_key_t *k, uint32_t ms) {
    if (ms < ZH_LATE_MS || k->bad) return;
    k->bad = true;
    if (k->slow < 0xFFFF) k->slow++;
}

#define ZH_CELL 8
static inline void zh_pack(const zh_key_t *k, uint8_t *b) {
    b[0] = k->presses;
    b[1] = k->presses >> 8;
    b[2] = k->presses >> 16;
    b[3] = k->slow;
    b[4] = k->slow >> 8;
    b[5] = k->doubles;
    b[6] = k->recent;
    b[7] = k->filter;
}
static inline void zh_unpack(zh_key_t *k, const uint8_t *b) {
    memset(k, 0, sizeof *k);
    k->presses = b[0] | b[1] << 8 | (uint32_t)b[2] << 16;
    k->slow    = b[3] | b[4] << 8;
    k->doubles = b[5];
    k->recent  = b[6];
    k->filter  = b[7] > ZH_FILTER_MAX ? 0 : b[7] && b[7] < ZH_FILTER_MIN ? ZH_FILTER_MIN : b[7]; // older versions began at 8
}

// ---- the copy in flash: 4 places of 1 KB in 2 sectors, written in turn, so a cut in power never loses the last good one.
// Place: 'H','L',1,0, running number (4), the keys, the Mod-Tap memory, checksum (4).
#define ZH_PLACE 1024u
#define ZH_PLACES 4
#define ZH_SECTOR 2048u
#define ZH_DATA 8
#define ZH_DATA_MAX (ZH_PLACE - ZH_DATA - 4)

static inline uint32_t zh_u32(const uint8_t *p) {
    return p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}
static inline void zh_put32(uint8_t *p, uint32_t v) {
    for (uint8_t i = 0; i < 4; i++) p[i] = v >> (8 * i);
}
static inline uint32_t zh_crc(const uint8_t *p, uint32_t n) {
    uint32_t c = 0xFFFFFFFF;
    while (n--) {
        c ^= *p++;
        for (uint8_t i = 0; i < 8; i++) c = c >> 1 ^ (c & 1 ? 0xEDB88320u : 0);
    }
    return ~c;
}
static inline bool zh_blank(const uint8_t *p, uint32_t n) {
    while (n--)
        if (*p++ != 0xFF) return false;
    return true;
}
static inline void zh_seal(uint8_t *place, uint32_t number) {
    memcpy(place, "HL\1", 4);
    zh_put32(place + 4, number);
    zh_put32(place + ZH_PLACE - 4, zh_crc(place, ZH_PLACE - 4));
}
static inline bool zh_good(const uint8_t *place) {
    return memcmp(place, "HL\1", 4) == 0 && zh_u32(place + ZH_PLACE - 4) == zh_crc(place, ZH_PLACE - 4);
}
// The newest good place, or -1.
static inline int8_t zh_newest(const uint8_t *area) {
    int8_t best = -1;
    for (uint8_t i = 0; i < ZH_PLACES; i++) {
        const uint8_t *p = area + i * ZH_PLACE;
        if (zh_good(p) && (best < 0 || zh_u32(p + 4) > zh_u32(area + best * ZH_PLACE + 4))) best = i;
    }
    return best;
}
// Where the next copy goes. *erase: that sector has to be erased first (it never holds the newest copy).
static inline uint8_t zh_next(const uint8_t *area, int8_t newest, bool *erase) {
    uint8_t p = newest < 0 ? 0 : (newest + 1) % ZH_PLACES;
    if (p % 2 && !zh_blank(area + p * ZH_PLACE, ZH_PLACE)) p = (p + 1) % ZH_PLACES; // a half-written one: on to the next sector
    *erase = p % 2 == 0 && !zh_blank(area + p * ZH_PLACE, ZH_SECTOR);
    return p;
}
