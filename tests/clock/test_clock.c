// Screen clock and deep-sleep counter arithmetic (zd_clock_core.h).
// Run: gcc -Wall -Wextra -I../../firmware/qmk/keyboards/meletrix/zoom_dyna test_clock.c -o t && ./t
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "zd_clock_core.h"

// The date arithmetic the firmware used before (zd_screen_keep.c now_payload up to 2026-12-09), kept as a reference.
static bool ref_leap(uint16_t y) {
    return (y % 4 == 0 && y % 100 != 0) || y % 400 == 0;
}
static void ref_add(uint8_t out[10], uint32_t add) {
    uint32_t sec  = out[8] + (add % 60);
    uint32_t min  = out[7] + (add / 60) % 60 + sec / 60;
    uint32_t hr   = out[6] + (add / 3600) % 24 + min / 60;
    uint32_t days = add / 86400 + hr / 24;
    out[8]        = sec % 60;
    out[7]        = min % 60;
    out[6]        = hr % 24;
    uint16_t year = ((uint16_t)out[2] << 8) | out[3];
    uint8_t  mon = out[4], day = out[5];
    out[9]        = (out[9] + days) % 7;
    static const uint8_t mlen[] = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
    while (days--) {
        uint8_t ml = mlen[(mon - 1) % 12] + ((mon == 2 && ref_leap(year)) ? 1 : 0);
        if (++day > ml) {
            day = 1;
            if (++mon > 12) {
                mon = 1;
                year++;
            }
        }
    }
    out[2] = year >> 8;
    out[3] = year & 0xFF;
    out[4] = mon;
    out[5] = day;
}

static uint32_t bcd2(uint32_t v) {
    return ((v / 10) << 4) | (v % 10);
}
static uint32_t ertc_time(uint32_t h, uint32_t m, uint32_t s) {
    return (bcd2(h) << 16) | (bcd2(m) << 8) | bcd2(s);
}
static uint32_t ertc_date(uint32_t yy, uint32_t mo, uint32_t d) {
    return (bcd2(yy) << 16) | (bcd2(mo) << 8) | bcd2(d) | (1UL << 13); // weekday field is ignored
}

int main(void) {
    // Calendar basics.
    assert(zd_clock_days(2000, 1, 1) == 0);
    assert(zd_clock_days(2000, 3, 1) == 60); // 2000 is a leap year
    assert(zd_clock_days(2001, 1, 1) == 366);
    assert(zd_clock_days(2100, 2, 29) == ZD_CLOCK_INVALID); // 2100 is not
    assert(zd_clock_days(2024, 2, 30) == ZD_CLOCK_INVALID);
    assert(zd_clock_days(2024, 13, 1) == ZD_CLOCK_INVALID);
    assert(zd_clock_to_secs(2026, 12, 13, 24, 0, 0) == ZD_CLOCK_INVALID);
    // Weekdays (Sunday = 0): 2000-01-01 Saturday, 2026-12-13 Sunday, 2024-02-29 Thursday.
    assert(zd_clock_weekday(zd_clock_days(2000, 1, 1)) == 6);
    assert(zd_clock_weekday(zd_clock_days(2026, 12, 13)) == 0);
    assert(zd_clock_weekday(zd_clock_days(2024, 2, 29)) == 4);

    // Round trip seconds <-> civil over the whole range used (every 7919 s from 2000 to 2099).
    for (uint32_t s = 0; s < zd_clock_to_secs(2099, 12, 31, 23, 59, 59); s += 7919) {
        zd_civil_t c = zd_clock_from_secs(s);
        assert(zd_clock_to_secs(c.year, c.month, c.day, c.hour, c.minute, c.second) == s);
        assert(c.weekday == zd_clock_weekday(s / 86400));
    }

    // Payload: same result as the old arithmetic for random start times and random elapsed times up to 400 days.
    srand(12345);
    for (int i = 0; i < 200000; i++) {
        uint32_t start = (uint32_t)(((uint64_t)rand() * 32768 + rand()) % zd_clock_to_secs(2090, 1, 1, 0, 0, 0));
        uint32_t add   = (uint32_t)(((uint64_t)rand() * 32768 + rand()) % (400UL * 86400UL));
        uint8_t  head[2] = {0, 1}, a[10], b[10];
        zd_clock_payload(start, head, a);
        assert(zd_clock_payload_secs(a) == start);
        memcpy(b, a, 10);
        ref_add(b, add);
        zd_clock_payload(start + add, head, a);
        assert(memcmp(a, b, 10) == 0);
    }

    // ERTC registers: BCD time and date to a count of seconds since 2000-01-01.
    assert(zd_ertc_time_sod(0) == 0);
    assert(zd_ertc_time_sod(ertc_time(23, 59, 59)) == 86399);
    assert(zd_ertc_time_sod(ertc_time(12, 34, 56)) == 45296);
    assert(zd_ertc_time_sod(ertc_time(24, 0, 0)) == ZD_CLOCK_INVALID);
    assert(zd_ertc_time_sod(0x0000000A) == ZD_CLOCK_INVALID); // not BCD
    assert(zd_ertc_date_days(ZD_ERTC_DATE_START) == 0);
    assert(zd_ertc_date_days(0) == ZD_CLOCK_INVALID); // reset value of a never started calendar has no valid month/day
    assert(zd_ertc_count(ertc_time(0, 0, 5), ZD_ERTC_DATE_START) == 5);
    assert(zd_ertc_count(ertc_time(1, 0, 0), ertc_date(0, 1, 3)) == 2 * 86400 + 3600);
    // A sleep across midnight and across several days is counted in full (the old code only read seconds of the day).
    {
        uint32_t before = zd_ertc_count(ertc_time(22, 0, 0), ertc_date(0, 1, 1));
        uint32_t after  = zd_ertc_count(ertc_time(7, 30, 0), ertc_date(0, 1, 4));
        assert(after - before == 2 * 86400 + 9 * 3600 + 1800);
    }

    // Ticks to milliseconds.
    assert(zd_ertc_ticks_to_ms(1000, 0) == 998400);                 // nominal
    assert(zd_ertc_ticks_to_ms(600, 1000000) == 600000);            // calibrated at exactly 1 s per tick
    assert(zd_ertc_ticks_to_ms(4000000, 2500000) == 0xFFFFFFFFUL);   // saturates
    assert(zd_ertc_us_per_tick(59999, 60, 60000) == 0);             // too little data
    assert(zd_ertc_us_per_tick(120000, 100, 60000) == 1200000);     // LICK slow: 1.2 s per tick
    assert(zd_ertc_us_per_tick(120000, 1000, 60000) == 0);          // 120 ms per tick: implausible, nominal used
    assert(zd_ertc_us_per_tick(120000, 0, 60000) == 0);

    // Anchor in the battery powered registers: wall time rebuilt after a reset.
    {
        uint32_t w[ZD_ANCHOR_WORDS];
        uint32_t wall = zd_clock_to_secs(2026, 12, 13, 23, 50, 0);
        zd_anchor_make(w, wall, 5000, 1100000); // LICK at 1.1 s per tick
        // 600 ticks later = 660 s at the calibrated rate.
        assert(zd_anchor_wall_now(w, 5600) == wall + 660);
        zd_civil_t c = zd_clock_from_secs(zd_anchor_wall_now(w, 5600));
        assert(c.year == 2026 && c.month == 12 && c.day == 14 && c.hour == 0 && c.minute == 1 && c.second == 0 && c.weekday == 1);
        assert(zd_anchor_wall_now(w, 4999) == ZD_CLOCK_INVALID); // count went backwards: ERTC restarted
        w[1] ^= 1;                                               // a flipped bit
        assert(zd_anchor_wall_now(w, 5600) == ZD_CLOCK_INVALID);
        uint32_t z[ZD_ANCHOR_WORDS] = {0};                       // registers after a power loss
        assert(zd_anchor_wall_now(z, 5600) == ZD_CLOCK_INVALID);
    }

    // The owner's case end to end: the time is set, the keyboard sleeps 7 h 15 min (ERTC counts, timer stops), wakes.
    {
        uint32_t wall0 = zd_clock_to_secs(2026, 12, 12, 23, 10, 0);
        uint32_t c0    = zd_ertc_count(ertc_time(5, 0, 0), ertc_date(0, 1, 1)); // ERTC started 5 h earlier
        uint32_t ticks = (7 * 3600 + 15 * 60) * 1000ULL / 998;                  // ticks at 998 ms per tick
        uint32_t ms    = zd_ertc_ticks_to_ms(ticks, 998000);
        uint8_t  head[2] = {0, 1}, p[10];
        zd_clock_payload(wall0 + ms / 1000, head, p);
        assert(p[4] == 12 && p[5] == 13 && p[6] == 6 && (p[7] == 24 || p[7] == 25)); // 06:25, give or take a second
        (void)c0;
    }

    printf("clock tests passed\n");
    return 0;
}
