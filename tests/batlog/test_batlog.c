// SPDX-License-Identifier: GPL-3.0-or-later
// PC test of the battery log's ring: gcc -Wall -Wextra -o test_batlog test_batlog.c && ./test_batlog
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include "../../firmware/qmk/keyboards/meletrix/zoom_dyna/zd_batcal_core.h"

static uint8_t area[ZD_BL_SECTORS * ZD_BL_SECTOR];

static void put(uint32_t at, const uint8_t *b) { // flash: a place is written once
    assert(zd_bl_blank(area + at, ZD_BL_REC));
    memcpy(area + at, b, ZD_BL_REC);
}

// The steps of zd_batlog.c store(), against an array.
static void add(zd_bl_t *l, uint32_t t) {
    uint8_t b[ZD_BL_REC];
    if (!l->any || (l->next && l->next % ZD_BL_PER == 0 && !zd_bl_blank(area + l->sector * ZD_BL_SECTOR + ZD_BL_REC * ZD_BL_PER, ZD_BL_REC))) {
        uint8_t  s = l->any ? (l->sector + 1) % ZD_BL_SECTORS : 0;
        uint32_t n = l->any ? l->next / ZD_BL_PER : 0;
        memset(area + s * ZD_BL_SECTOR, 0xFF, ZD_BL_SECTOR);
        zd_bl_t cut = zd_bl_scan(area); // power lost right after the erase: the newest records are still there
        assert(cut.next == l->next || !l->any);
        uint8_t h[ZD_BL_REC] = {'B', 'A', 'T', 1};
        zd_bl_put32(&h[4], n);
        put(s * ZD_BL_SECTOR, h);
        zd_bl_t old = *l;
        *l = zd_bl_scan(area);
        assert(l->any && l->sector == s && l->next == (old.any ? old.next : 0));
        // the app may read now, before the first record of the new sector: every record is still found in its place
        for (uint32_t k = l->first; k < l->next; k++) assert(zd_bl_u32(area + zd_bl_at(l, k)) == 1000 + k);
    }
    zd_bl_rec_t r = {.time = t, .mv = 3900, .percent = t % 101, .flags = 4};
    zd_bl_pack(&r, b);
    put(l->sector * ZD_BL_SECTOR + ZD_BL_REC * (1 + l->next % ZD_BL_PER), b);
    l->next++;
}

static zd_bl_rec_t recs[600];
static zd_bl_rec_t held(uint32_t i, const void *ctx) {
    (void)ctx;
    return recs[i];
}

// A discharge of 100 hours, a record every half hour: fast down at both ends, flat in the middle.
static uint16_t cell_mv(int left) { // left: 0 .. 100 % of the time still to come
    return (uint16_t)(left < 10 ? 3450 + 25 * left : left > 90 ? 3960 + 22 * (left - 90) : 3700 + 13 * (left - 10) / 4);
}

// Learns the whole log from the usual curve: true = a full discharge was found.
static bool learn(uint32_t count, zd_bc_curve_t *out) {
    zd_bc_learned_t l = {.curve = zd_bc_typical};
    zd_bc_learn(held, NULL, count, &l);
    *out = l.curve;
    return l.full;
}

static void curve_tests(void) {
    uint32_t n = 0, t = 1000;
    recs[n++] = (zd_bl_rec_t){t, 4190, 100, ZD_BL_CABLE};
    recs[n++] = (zd_bl_rec_t){t, 4190, 100, 0}; // written as the cable came out: not used
    for (int h = 0; h <= 200; h++) {
        int left = 100 - h / 2;
        recs[n++] = (zd_bl_rec_t){t += 1800, cell_mv(left), (uint8_t)left, ZD_BL_WIRELESS};
        if (h == 60) t += 40000; // asleep for a night: counts for nothing
    }
    zd_bc_curve_t c, d;
    bool          full;
    assert(learn(n, &c));
    for (int left = 5; left <= 95; left += 5) {
        int got = zd_bc_percent(&c, cell_mv(left));
        assert(got >= left - 3 && got <= left + 3);
    }
    assert(zd_bc_percent(&c, 3000) == 0 && zd_bc_percent(&c, 4300) == 100);

    uint8_t b[ZD_BC_BYTES];
    zd_bc_pack(&c, true, b);
    assert(zd_bc_unpack(b, &d, &full) && full);
    for (int k = 0; k < ZD_BC_POINTS; k++) assert(abs(d.mv[k] - c.mv[k]) <= 2);
    zd_bc_pack(&c, false, b);
    assert(zd_bc_unpack(b, &d, &full) && !full);
    b[5] ^= 1;
    assert(!zd_bc_unpack(b, &d, &full));

    // under load the level just off the charger may read below full: the record on the cable tells
    recs[0].percent = 100;
    for (uint32_t i = 1; i < 12; i++) recs[i].percent = 91, recs[i].mv = recs[i].mv > 4080 ? 4080 : recs[i].mv;
    assert(learn(n, &d));

    // "empty" is not taken from `percent`, which comes from the curve itself
    zd_bl_rec_t saved[600];
    memcpy(saved, recs, sizeof recs);
    for (uint32_t i = 0; i < n; i++)
        if (recs[i].mv < 3500) recs[i].mv = 3500, recs[i].percent = 2;
    assert(!learn(n, &c));
    recs[n - 1].flags |= ZD_BL_EMPTY; // the module's own figure says so
    assert(learn(n, &c));
    // charged where the log did not see it: the discharge ends there, and what follows is not part of it
    memcpy(recs, saved, sizeof recs);
    assert(learn(n, &d));
    for (uint32_t i = n; i < n + 40; i++) recs[i] = (zd_bl_rec_t){.time = recs[n - 1].time + (i - n + 1) * 1800, .mv = 4000, .percent = 80, .flags = 4};
    assert(learn(n + 40, &c) && !memcmp(&c, &d, sizeof c));
    // a record half written as the power went is not "on the cable with a full battery"
    memcpy(recs, saved, sizeof recs);
    recs[0] = (zd_bl_rec_t){.time = 900, .mv = 0xFFFF, .percent = 0xFF, .flags = 0xFF};
    for (uint32_t i = 1; i < n; i++)
        if (recs[i].mv > 3900) recs[i].mv = 3900, recs[i].percent = 70; // from here on: a partial discharge
    assert(!learn(n, &c));
    memcpy(recs, saved, sizeof recs);
    assert(zd_bc_percent(&zd_bc_typical, 3840) == 50 && zd_bc_percent(&zd_bc_typical, 4200) == 100 && zd_bc_percent(&zd_bc_typical, 3270) == 0);

    assert(!learn(100, &c)); // not run down to empty, and still going: nothing to take in yet
    assert(!zd_bc_learn(held, NULL, 0, &(zd_bc_learned_t){.curve = zd_bc_typical}));

    // part of a discharge: from full, half way, then the cable
    zd_bc_learned_t l = {.curve = zd_bc_typical};
    recs[100]         = (zd_bl_rec_t){recs[99].time + 60, 4000, 60, ZD_BL_CABLE};
    assert(zd_bc_learn(held, NULL, 101, &l) && !l.full && l.mark == recs[99].time);
    assert(!zd_bc_learn(held, NULL, 101, &l)); // the same discharge is not taken in twice
    int moved = 0;
    for (int k = 0; k < ZD_BC_POINTS; k++) {
        assert(abs(l.curve.mv[k] - zd_bc_typical.mv[k]) <= ZD_BC_STRAY_MV);
        if (k) assert(l.curve.mv[k] > l.curve.mv[k - 1]);
        moved += l.curve.mv[k] != zd_bc_typical.mv[k];
    }
    assert(moved >= 3 && l.curve.mv[0] == zd_bc_typical.mv[0]); // nothing below where it got to
    // the same again and again brings the curve closer to what this battery does
    int before = abs(zd_bc_percent(&zd_bc_typical, cell_mv(70)) - 70);
    for (int i = 0; i < 8; i++) l.mark = 0, zd_bc_learn(held, NULL, 101, &l);
    assert(abs(zd_bc_percent(&l.curve, cell_mv(70)) - 70) <= before);
    // too short says nothing
    l            = (zd_bc_learned_t){.curve = zd_bc_typical};
    recs[12]     = (zd_bl_rec_t){recs[11].time + 60, 4000, 90, ZD_BL_CABLE};
    assert(!zd_bc_learn(held, NULL, 13, &l));
    // the clock set back: what follows counts again
    l.mark = 0xF0000000u;
    assert(zd_bc_learn(held, NULL, 13, &l) && l.mark <= recs[12].time);
    memcpy(recs, saved, sizeof recs);
}

static void step_tests(void) {
    zd_bc_state_t s = {0};
    assert(zd_bc_step(&s, NULL, 70, 3850, false) == 70); // the first reading as it is
    assert(zd_bc_step(&s, NULL, 75, 3900, false) == 70); // never up on the battery
    assert(zd_bc_step(&s, NULL, 60, 3800, false) == 69); // 1 % at a time
    assert(zd_bc_step(&s, NULL, 90, 4000, false) == 90); // far off: taken
    assert(zd_bc_step(&s, NULL, 88, 4100, true) == 90);  // on the cable never down
    assert(zd_bc_step(&s, NULL, 99, 4150, true) == 91);
    assert(zd_bc_step(&s, NULL, 80, 3950, false) == 80); // the cable came out: taken as it is
    zd_bc_curve_t c = {{3450, 3700, 3730, 3760, 3800, 3830, 3860, 3900, 3930, 3960, 4180}};
    memset(&s, 0, sizeof s);
    assert(zd_bc_step(&s, &c, 20, 3830, false) == 50); // the curve, not the module's figure
    assert(zd_bc_step(&s, &c, 20, 3830, true) == 50);  // on the cable the module's, which does not pull it down
    memset(&s, 0, sizeof s);
    assert(zd_bc_step(&s, &c, 20, 0, false) == 20); // no voltage: the module's figure
}

int main(void) {
    curve_tests();
    step_tests();
    memset(area, 0xFF, sizeof area);
    zd_bl_t l = zd_bl_scan(area);
    assert(!l.any && l.first == 0 && l.next == 0);
    memset(area, 0x5A, sizeof area); // leftovers of something else are not taken for a log
    assert(!zd_bl_scan(area).any);

    for (uint32_t i = 0; i < 5000; i++) {
        add(&l, 1000 + i);
        zd_bl_t s = zd_bl_scan(area); // a restart at any moment finds the same place
        assert(s.first == l.first && s.next == l.next && s.sector == l.sector && s.next == i + 1);
        assert(s.next - s.first <= ZD_BL_SECTORS * ZD_BL_PER && (s.first == 0 || s.next - s.first > (ZD_BL_SECTORS - 1) * ZD_BL_PER));
        if (i % 7 == 0 || i > 4900) {
            for (uint32_t k = s.first; k < s.next; k++) assert(zd_bl_u32(area + zd_bl_at(&s, k)) == 1000 + k);
        }
    }

    // When is a record due?
    zd_bl_rec_t a = {.time = 10000, .percent = 80, .flags = ZD_BL_WIRELESS}, b = a;
    assert(zd_bl_due(&a, false, &b, true) && !zd_bl_due(&a, false, &b, false));
    b.time += 60;
    assert(!zd_bl_due(&a, true, &b, true));
    b.percent = 79;
    assert(!zd_bl_due(&a, true, &b, true)); // too soon: the level may flicker
    b.time = a.time + ZD_BL_STEP_S;
    assert(zd_bl_due(&a, true, &b, true) && !zd_bl_due(&a, true, &b, false));
    b = a;
    b.time += ZD_BL_EVERY_S;
    assert(zd_bl_due(&a, true, &b, true));
    b = a;
    b.flags |= ZD_BL_CABLE; // the cable: at once
    assert(zd_bl_due(&a, true, &b, false));
    b = a;
    b.flags |= ZD_BL_LIGHTS | ZD_BL_GAME; // noted with the next record, not a reason for one
    assert(!zd_bl_due(&a, true, &b, true));
    b = a;
    b.time -= 500;
    assert(zd_bl_due(&a, true, &b, true)); // the clock was set back
    puts("batlog: all tests passed");
    return 0;
}
