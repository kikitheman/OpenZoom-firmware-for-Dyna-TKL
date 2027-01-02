// SPDX-License-Identifier: GPL-3.0-or-later
// The battery level that is shown: a curve learned from one full discharge in the battery log, and a steadier reading.
// No QMK includes, unit tested on a PC (tests/batlog).
//
// The curve is 11 voltages: what the battery read with 0, 10 ... 100 % of that discharge still to come. "Still to come" is counted
// in time awake, as nothing else measures the charge: the keyboard draws hardly anything while it sleeps. A discharge counts if it
// went without the cable from full to empty (5 % or less, or 3.45 V). Until there is one, zd_bc_typical is used.
#pragma once
#include "zd_batlog_core.h"

#define ZD_BC_POINTS 11
#define ZD_BC_BYTES (3 + ZD_BC_POINTS + 1) // 'B','C',1, then (mV - 3000) / 5 of each point, then a checksum
#define ZD_BC_FULL 95
#define ZD_BC_FULL_MV 4100
#define ZD_BC_EMPTY 5
#define ZD_BC_EMPTY_MV 3450
#define ZD_BC_MIN_S (3u * 3600u) // awake, for a discharge to say something
#define ZD_BC_MIN_RECS 20
#define ZD_BC_MIN_MV 300 // from empty to full
#define ZD_BC_CHARGED_MV 300 // this far above the lowest of a discharge: it was charged where the log did not see it

typedef struct {
    uint16_t mv[ZD_BC_POINTS];
} zd_bc_curve_t;

// A usual Li-ion or LiPo cell at rest, from a published table (circuits-diy.com, "LiPo Voltage to Charge Percentage Estimator").
// The keyboard's two 4000 mAh cells in parallel are one cell of 8000 mAh to the voltage, and its load is small for that size.
static const zd_bc_curve_t zd_bc_typical = {{3270, 3690, 3730, 3770, 3800, 3840, 3870, 3950, 4020, 4110, 4200}};

// Record `i` of the log (0 = the oldest held).
typedef zd_bl_rec_t (*zd_bc_get_t)(uint32_t i, const void *ctx);

static inline uint32_t zd_bc_awake(uint32_t from, uint32_t to) {
    return to > from && to - from <= ZD_BL_EVERY_S + 300u ? to - from : 0;
}

// The curve of the discharge from record `a` to record `b`. The voltage only ever falls along it (noise and a lighter load are left out).
static inline bool zd_bc_fit(zd_bc_get_t get, const void *ctx, uint32_t a, uint32_t b, zd_bc_curve_t *out) {
    uint32_t total = 0, used = 0, n = 0, before = get(a, ctx).time;
    for (uint32_t i = a + 1; i <= b; i++) {
        zd_bl_rec_t r = get(i, ctx);
        total += zd_bc_awake(before, r.time);
        before = r.time;
    }
    if (total < ZD_BC_MIN_S || b - a + 1 < ZD_BC_MIN_RECS) return false;
    zd_bc_curve_t c;
    uint16_t      low = 0xFFFF;
    int           k   = ZD_BC_POINTS - 1; // the next point to find, from full downwards
    before            = get(a, ctx).time;
    for (uint32_t i = a; i <= b; i++) {
        zd_bl_rec_t r = get(i, ctx);
        used += zd_bc_awake(before, r.time);
        before = r.time;
        if (!r.mv) continue;
        if (r.mv < low) low = r.mv;
        n++;
        // point k stands for k * 10 % to come: reached once (10 - k) tenths of the time are used
        while (k >= 0 && (uint64_t)used * 10u >= (uint64_t)total * (uint32_t)(10 - k)) c.mv[k--] = low;
    }
    while (k >= 0 && n) c.mv[k--] = low;
    if (k >= 0 || c.mv[10] - c.mv[0] < ZD_BC_MIN_MV || c.mv[0] < 3000 || c.mv[10] > 4270) return false;
    *out = c;
    return true;
}

// The newest full discharge among `count` records -> its curve. It ends with the last record before the cable: how low the keyboard
// was run, not the first time the module's figure said "empty".
static inline bool zd_bc_learn(zd_bc_get_t get, const void *ctx, uint32_t count, zd_bc_curve_t *out) {
    bool     found = false, run = false, empty = false;
    uint32_t start = 0, end = 0;
    uint8_t  was = 0, was_pct = 0;
    uint16_t low = 0xFFFF; // of the discharge under way
    for (uint32_t i = 0; i < count; i++) {
        zd_bl_rec_t r = get(i, ctx);
        if (r.time == 0xFFFFFFFFu) continue; // an unwritten place
        if (r.flags == 0xFF && r.percent > 100) continue; // half written: the power went
        bool cable   = r.flags & ZD_BL_CABLE;
        bool changed = i && (was & ZD_BL_CABLE) && !cable; // written as the cable came out: its voltage is from before
        bool topped  = changed && was_pct >= ZD_BC_FULL; // the charger's last word; under load the voltage alone reads lower
        was          = r.flags;
        was_pct      = r.percent;
        if (cable) {
            if (run && empty) found |= zd_bc_fit(get, ctx, start, end, out);
            run = false;
            continue;
        }
        if (run && r.mv && r.mv > (uint32_t)low + ZD_BC_CHARGED_MV) { // with the keyboard off, or while it did not know the time
            if (empty) found |= zd_bc_fit(get, ctx, start, end, out);
            run = false;
        }
        if (!run) {
            if (!topped && (r.percent < ZD_BC_FULL || r.percent > 100) && r.mv < ZD_BC_FULL_MV) continue;
            run   = true;
            empty = false;
            low   = 0xFFFF;
            start = changed && i + 1 < count ? i + 1 : i;
        }
        if (i > start) {
            end = i;
            // never `percent`: that comes from the curve itself, and the empty point would creep up with each discharge
            empty |= (r.flags & ZD_BL_EMPTY) || (r.mv && r.mv <= ZD_BC_EMPTY_MV);
            if (r.mv && r.mv < low) low = r.mv;
        }
    }
    if (run && empty) found |= zd_bc_fit(get, ctx, start, end, out);
    return found;
}

static inline uint8_t zd_bc_percent(const zd_bc_curve_t *c, uint16_t mv) {
    if (mv <= c->mv[0]) return 0;
    for (uint8_t k = 1; k < ZD_BC_POINTS; k++) {
        if (mv < c->mv[k]) return (uint8_t)(10u * (k - 1u) + 10u * (mv - c->mv[k - 1]) / (c->mv[k] - c->mv[k - 1]));
    }
    return 100;
}

static inline uint8_t zd_bc_sum(const uint8_t *b) {
    uint8_t s = 0x3B;
    for (uint8_t i = 0; i < ZD_BC_BYTES - 1; i++) s = (uint8_t)(s * 3 + b[i]);
    return s;
}
static inline void zd_bc_pack(const zd_bc_curve_t *c, uint8_t b[ZD_BC_BYTES]) {
    b[0] = 'B', b[1] = 'C', b[2] = 1;
    for (uint8_t k = 0; k < ZD_BC_POINTS; k++) b[3 + k] = (uint8_t)((c->mv[k] - 3000u) / 5u);
    b[ZD_BC_BYTES - 1] = zd_bc_sum(b);
}
static inline bool zd_bc_unpack(const uint8_t b[ZD_BC_BYTES], zd_bc_curve_t *c) {
    if (b[0] != 'B' || b[1] != 'C' || b[2] != 1 || b[ZD_BC_BYTES - 1] != zd_bc_sum(b)) return false;
    for (uint8_t k = 0; k < ZD_BC_POINTS; k++) c->mv[k] = (uint16_t)(3000u + 5u * b[3 + k]);
    return true;
}

// ---------------------------------------------------------------- the steadier reading

typedef struct {
    uint16_t mv; // evened out over the last readings, 0 = none
    uint8_t  shown;
    bool     known, powered;
} zd_bc_state_t;

// One answer of the radio module (its percent and millivolts) -> the percent to show.
// On the cable the module's own figure is taken (the voltage of a charging battery says little) and the level never falls.
// On the battery it comes from the curve, if there is one, and never rises, unless by so much that the level shown must be wrong.
// It moves by 1 % a reading (a reading a minute). The first reading, and the first one after the cable came out, is taken as it is.
static inline uint8_t zd_bc_step(zd_bc_state_t *s, const zd_bc_curve_t *curve, uint8_t module, uint16_t mv, bool powered) {
    bool unplugged = s->known && s->powered && !powered;
    if (!s->known || s->powered != powered) s->mv = 0;
    if (mv) s->mv = s->mv ? (uint16_t)((3u * s->mv + mv + 2u) / 4u) : mv;
    uint8_t now = !powered && curve && s->mv ? zd_bc_percent(curve, s->mv) : module;
    if (!s->known || unplugged) {
        s->shown = now;
    } else if (powered) {
        if (now > s->shown) s->shown++;
    } else if (now < s->shown) {
        s->shown--;
    } else if (now >= s->shown + 15u) {
        s->shown = now;
    }
    s->known   = true;
    s->powered = powered;
    return s->shown;
}
