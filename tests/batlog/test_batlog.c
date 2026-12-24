// SPDX-License-Identifier: GPL-3.0-or-later
// PC test of the battery log's ring: gcc -Wall -Wextra -o test_batlog test_batlog.c && ./test_batlog
#include <assert.h>
#include <stdio.h>
#include "../../firmware/qmk/keyboards/meletrix/zoom_dyna/zd_batlog_core.h"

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
    }
    zd_bl_rec_t r = {.time = t, .mv = 3900, .percent = t % 101, .flags = 4};
    zd_bl_pack(&r, b);
    put(l->sector * ZD_BL_SECTOR + ZD_BL_REC * (1 + l->next % ZD_BL_PER), b);
    l->next++;
}

int main(void) {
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
