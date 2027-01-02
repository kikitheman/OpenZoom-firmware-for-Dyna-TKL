// SPDX-License-Identifier: GPL-3.0-or-later
// The battery level that is shown: a curve from voltage to percent that adjusts to the battery, and a steadier reading.
// No QMK includes, unit tested on a PC (tests/batlog).
//
// The curve is 11 voltages: what the battery reads with 0, 10 ... 100 % of the charge still to come. It starts as the usual curve of a
// Li-ion cell (zd_bc_typical). Each discharge in the battery log then adjusts it, once:
//  - one that went without the cable from full to empty (5 % or less, or 3.45 V) replaces it;
//  - any other, if it lasted and covered enough, moves the points it passed part of the way to what was measured.
// "Still to come" is counted in time awake, as nothing else measures the charge: the keyboard draws hardly anything while it sleeps.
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
#define ZD_BC_CHARGED_MV 150 // this far above the lowest of a discharge: it was charged where the log did not see it
#define ZD_BC_TOP_MV 4150    // off the cable at this voltage is full, whatever the cable's last word was
#define ZD_BC_PART_RECS 12
#define ZD_BC_PART_PCT 20   // a part discharge has to cover this much
#define ZD_BC_PART_DIV 200  // a point moves (covered percent / this) of the way: half for a whole battery
#define ZD_BC_STRAY_MV 200  // part discharges never take a point further than this from the usual curve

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

static inline uint8_t zd_bc_percent(const zd_bc_curve_t *c, uint16_t mv) {
    if (mv <= c->mv[0]) return 0;
    for (uint8_t k = 1; k < ZD_BC_POINTS; k++) {
        if (mv < c->mv[k]) return (uint8_t)(10u * (k - 1u) + 10u * (mv - c->mv[k - 1]) / (c->mv[k] - c->mv[k - 1]));
    }
    return 100;
}

// A part of a discharge, from record `a` to `b`. Its ends are placed by the curve as it is (or known: `top` = full, `empty`), and the
// points between move toward the voltage measured when that share of the time had passed.
static inline bool zd_bc_adjust(zd_bc_get_t get, const void *ctx, uint32_t a, uint32_t b, bool top, bool empty, zd_bc_curve_t *curve) {
    zd_bl_rec_t first = get(a, ctx);
    uint32_t    total = 0, used = 0, before = first.time;
    uint16_t    low = 0xFFFF;
    for (uint32_t i = a; i <= b; i++) {
        zd_bl_rec_t r = get(i, ctx);
        total += zd_bc_awake(before, r.time);
        before = r.time;
        if (r.mv && r.mv < low) low = r.mv;
    }
    if (total < ZD_BC_MIN_S || b - a + 1 < ZD_BC_PART_RECS || !first.mv || low < 3000 || first.mv > 4270) return false;
    int hi = top ? 100 : zd_bc_percent(curve, first.mv), lo = empty ? 0 : zd_bc_percent(curve, low), span = hi - lo;
    if (span < ZD_BC_PART_PCT) return false;
    zd_bc_curve_t c = *curve;
    int           k = ZD_BC_POINTS - 1;
    uint16_t      now = first.mv;
    while (k >= 0 && (10 * k > hi || (10 * k == hi && !top))) k--;
    before = first.time;
    for (uint32_t i = a; i <= b && k >= 0; i++) {
        zd_bl_rec_t r = get(i, ctx);
        used += zd_bc_awake(before, r.time);
        before = r.time;
        if (r.mv && r.mv < now) now = r.mv;
        while (k >= 0 && (10 * k > lo || (10 * k == lo && empty)) && (uint64_t)used * (uint32_t)span >= (uint64_t)total * (uint32_t)(hi - 10 * k)) {
            c.mv[k] = (uint16_t)(c.mv[k] + ((int)now - c.mv[k]) * span / ZD_BC_PART_DIV);
            k--;
        }
    }
    for (k = 0; k < ZD_BC_POINTS; k++) {
        int least = zd_bc_typical.mv[k] - ZD_BC_STRAY_MV, most = zd_bc_typical.mv[k] + ZD_BC_STRAY_MV;
        if (c.mv[k] != curve->mv[k]) c.mv[k] = (uint16_t)(c.mv[k] < least ? least : c.mv[k] > most ? most : c.mv[k]);
        if (k && c.mv[k] < c.mv[k - 1] + 5) c.mv[k] = (uint16_t)(c.mv[k - 1] + 5);
    }
    for (k = ZD_BC_POINTS - 1; k >= 0; k--) { // and no higher than the stored curve can say
        int most = k == ZD_BC_POINTS - 1 ? 4270 : c.mv[k + 1] - 5;
        if (c.mv[k] > most) c.mv[k] = (uint16_t)most;
    }
    if (!memcmp(&c, curve, sizeof c)) return false;
    *curve = c;
    return true;
}

typedef struct {
    zd_bc_curve_t curve;
    bool          full; // a full discharge has been seen
    uint32_t      mark; // time of the last record of the newest discharge taken in: none is taken in twice
} zd_bc_learned_t;

static inline bool zd_bc_take(zd_bc_get_t get, const void *ctx, uint32_t a, uint32_t b, bool began_full, bool top, bool empty, zd_bc_learned_t *l) {
    if (b <= a) return false;
    uint32_t at = get(b, ctx).time;
    if (at <= l->mark) return false;
    if (began_full && empty && zd_bc_fit(get, ctx, a, b, &l->curve)) l->full = true;
    else if (!zd_bc_adjust(get, ctx, a, b, top, empty, &l->curve)) return false;
    l->mark = at;
    return true;
}

// The discharges among `count` records that are not in `l` yet -> into it, oldest first. One ends with the last record before the
// cable (how low the keyboard was run, not the first time the module's figure said "empty"); one still going is left for later,
// unless it has run empty. true = `l` changed.
static inline bool zd_bc_learn(zd_bc_get_t get, const void *ctx, uint32_t count, zd_bc_learned_t *l) {
    bool     changed_l = false, run = false, empty = false, top = false, began_full = false;
    uint32_t start = 0, end = 0, newest = 0;
    uint8_t  was = 0, was_pct = 0;
    uint16_t low = 0xFFFF; // of the discharge under way
    for (uint32_t i = 0; i < count; i++) {
        zd_bl_rec_t r = get(i, ctx);
        if (r.time != 0xFFFFFFFFu && !(r.flags == 0xFF && r.percent > 100)) newest = r.time;
    }
    if (count && l->mark > newest) l->mark = newest, changed_l = true; // the clock was set back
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
            if (run) changed_l |= zd_bc_take(get, ctx, start, end, began_full, top, empty, l);
            run = false;
            continue;
        }
        if (run && r.mv && r.mv > (uint32_t)low + ZD_BC_CHARGED_MV) { // with the keyboard off, or while it did not know the time
            changed_l |= zd_bc_take(get, ctx, start, end, began_full, top, empty, l);
            run = false;
        }
        if (!run) {
            run        = true;
            empty      = false;
            top        = topped || r.mv >= ZD_BC_TOP_MV;
            began_full = topped || (r.percent >= ZD_BC_FULL && r.percent <= 100) || r.mv >= ZD_BC_FULL_MV;
            low        = 0xFFFF;
            start      = changed && i + 1 < count ? i + 1 : i;
            end        = start;
        }
        if (i > start) {
            end = i;
            // never `percent`: that comes from the curve itself, and the empty point would creep up with each discharge
            empty |= (r.flags & ZD_BL_EMPTY) || (r.mv && r.mv <= ZD_BC_EMPTY_MV);
            if (r.mv && r.mv < low) low = r.mv;
        }
    }
    if (run && empty) changed_l |= zd_bc_take(get, ctx, start, end, began_full, top, empty, l);
    return changed_l;
}

static inline uint8_t zd_bc_sum(const uint8_t *b) {
    uint8_t s = 0x3B;
    for (uint8_t i = 0; i < ZD_BC_BYTES - 1; i++) s = (uint8_t)(s * 3 + b[i]);
    return s;
}
static inline void zd_bc_pack(const zd_bc_curve_t *c, bool full, uint8_t b[ZD_BC_BYTES]) {
    b[0] = 'B', b[1] = 'C', b[2] = full ? 1 : 2;
    for (uint8_t k = 0; k < ZD_BC_POINTS; k++) b[3 + k] = (uint8_t)((c->mv[k] - 3000u + 2u) / 5u); // to the nearest: small moves add up
    b[ZD_BC_BYTES - 1] = zd_bc_sum(b);
}
static inline bool zd_bc_unpack(const uint8_t b[ZD_BC_BYTES], zd_bc_curve_t *c, bool *full) {
    if (b[0] != 'B' || b[1] != 'C' || (b[2] != 1 && b[2] != 2) || b[ZD_BC_BYTES - 1] != zd_bc_sum(b)) return false;
    for (uint8_t k = 0; k < ZD_BC_POINTS; k++) c->mv[k] = (uint16_t)(3000u + 5u * b[3 + k]);
    *full = b[2] == 1;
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
