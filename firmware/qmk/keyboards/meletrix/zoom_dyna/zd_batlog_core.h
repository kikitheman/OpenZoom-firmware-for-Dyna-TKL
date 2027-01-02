// SPDX-License-Identifier: GPL-3.0-or-later
// Battery log: layout of its flash area and the decision when to write. No QMK includes, unit tested on a PC (tests/batlog).
//
// The area is a ring of 2 KB sectors. A sector starts with 'B','A','T',1 and a running number (4 bytes, low first); then
// 255 records of 8 bytes: time (seconds since 2000-01-01, the clock of the screen), millivolts (2), percent, flags. Unwritten =
// all FF. Record number = running number * 255 + place, so numbers only ever grow. When the ring is full the oldest sector is
// erased for new records.
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include <string.h>

#define ZD_BL_SECTORS 4
#define ZD_BL_SECTOR 2048u
#define ZD_BL_PER 255u
#define ZD_BL_REC 8u

#define ZD_BL_CABLE 1    // USB power present
#define ZD_BL_CHARGING 2
#define ZD_BL_WIRELESS 4 // keys go over the air ...
#define ZD_BL_24G 8      // ... over 2.4 GHz (else Bluetooth)
#define ZD_BL_LIGHTS 16  // key lights switched on
#define ZD_BL_GAME 32    // game mode on
#define ZD_BL_START 64   // first record after the keyboard started
#define ZD_BL_EMPTY 128  // the radio module's own figure says empty (`percent` is what the keyboard shows, from the curve)

#define ZD_BL_EVERY_S 3600u // at least this often while awake
#define ZD_BL_STEP_S 300u   // at most this often when only the level moved (it may flicker between two values)

typedef struct {
    uint32_t first, next; // record numbers held: first .. next - 1
    uint32_t number;      // running number of that sector's header; right after a new header, next - 1 still lies in the one before
    uint8_t  sector;      // the sector being written
    bool     any;         // a valid sector exists
} zd_bl_t;

static inline uint32_t zd_bl_u32(const uint8_t *p) {
    return p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}
static inline void zd_bl_put32(uint8_t *p, uint32_t v) {
    for (uint8_t i = 0; i < 4; i++) p[i] = v >> (8 * i);
}
static inline bool zd_bl_blank(const uint8_t *p, uint32_t n) {
    while (n--)
        if (*p++ != 0xFF) return false;
    return true;
}
static inline bool zd_bl_head(const uint8_t *sec, uint32_t *number) {
    if (sec[0] != 'B' || sec[1] != 'A' || sec[2] != 'T' || sec[3] != 1) return false;
    *number = zd_bl_u32(&sec[4]);
    return *number < 0xFFFFFFu; // record numbers stay inside 32 bits
}

static inline zd_bl_t zd_bl_scan(const uint8_t *area) {
    zd_bl_t  r = {0};
    uint32_t top = 0, n;
    for (uint8_t s = 0; s < ZD_BL_SECTORS; s++) {
        if (zd_bl_head(area + s * ZD_BL_SECTOR, &n) && (!r.any || n > top)) {
            r.any    = true;
            r.sector = s;
            top      = n;
        }
    }
    if (!r.any) return r;
    const uint8_t *sec = area + r.sector * ZD_BL_SECTOR;
    uint32_t       used = 0;
    while (used < ZD_BL_PER && !zd_bl_blank(sec + ZD_BL_REC * (1 + used), ZD_BL_REC)) used++;
    r.number = top;
    r.next   = top * ZD_BL_PER + used;
    r.first = top * ZD_BL_PER;
    for (uint8_t back = 1; back < ZD_BL_SECTORS && back <= top; back++) { // the sectors before it, as long as they follow on
        const uint8_t *p = area + ((r.sector + ZD_BL_SECTORS - back) % ZD_BL_SECTORS) * ZD_BL_SECTOR;
        if (!zd_bl_head(p, &n) || n != top - back) break;
        r.first = n * ZD_BL_PER;
    }
    return r;
}

// Where record `i` lies in the area (only for first <= i < next).
static inline uint32_t zd_bl_at(const zd_bl_t *b, uint32_t i) {
    uint32_t back = b->number - i / ZD_BL_PER;
    return ((b->sector + ZD_BL_SECTORS - back) % ZD_BL_SECTORS) * ZD_BL_SECTOR + ZD_BL_REC * (1 + i % ZD_BL_PER);
}

typedef struct {
    uint32_t time;
    uint16_t mv;
    uint8_t  percent, flags;
} zd_bl_rec_t;

static inline void zd_bl_pack(const zd_bl_rec_t *r, uint8_t out[ZD_BL_REC]) {
    zd_bl_put32(out, r->time);
    out[4] = r->mv & 0xFF;
    out[5] = r->mv >> 8;
    out[6] = r->percent;
    out[7] = r->flags;
}

// Is `now` worth a record after `last`? have_last false = nothing written since the start. fresh = the level was just read.
static inline bool zd_bl_due(const zd_bl_rec_t *last, bool have_last, const zd_bl_rec_t *now, bool fresh) {
    const uint8_t how = ZD_BL_CABLE | ZD_BL_CHARGING | ZD_BL_WIRELESS | ZD_BL_24G;
    if (!have_last) return fresh;
    if ((now->flags ^ last->flags) & how) return true;
    if (!fresh) return false;
    if (now->time < last->time) return true; // the clock was set back
    uint32_t gone = now->time - last->time;
    return gone >= ZD_BL_EVERY_S || (now->percent != last->percent && gone >= ZD_BL_STEP_S);
}
