// SPDX-License-Identifier: GPL-3.0-or-later
// Pure clock arithmetic for the screen clock and the deep-sleep counter (zd_screen_keep.c, zd_sleep.c). No QMK or
// register includes, so it is unit tested on a PC (tests/clock).
//
// "Wall seconds" = seconds since 2000-01-01 00:00:00 (the screen's date/time, local time as the host sent it).
// "ERTC count"   = seconds since the ERTC was started, read from its BCD DATE and TIME registers. The ERTC is started at
//                  2000-01-01 00:00:00, so both use the same day numbering. Range: until 2099 (two-digit BCD year).
#pragma once
#include <stdbool.h>
#include <stdint.h>

#define ZD_CLOCK_INVALID 0xFFFFFFFFUL

static inline bool zd_clock_leap(uint16_t y) {
    return (y % 4 == 0 && y % 100 != 0) || y % 400 == 0;
}

static inline uint8_t zd_clock_month_len(uint16_t y, uint8_t m) {
    static const uint8_t mlen[] = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
    return (uint8_t)(mlen[(m - 1) % 12] + ((m == 2 && zd_clock_leap(y)) ? 1 : 0));
}

// Days since 2000-01-01 for y-m-d (2000..2135). ZD_CLOCK_INVALID if the date is not valid.
static inline uint32_t zd_clock_days(uint16_t y, uint8_t m, uint8_t d) {
    if (y < 2000 || y > 2135 || m < 1 || m > 12 || d < 1 || d > zd_clock_month_len(y, m)) return ZD_CLOCK_INVALID;
    uint32_t days = 0;
    for (uint16_t yy = 2000; yy < y; yy++) days += zd_clock_leap(yy) ? 366 : 365;
    for (uint8_t mm = 1; mm < m; mm++) days += zd_clock_month_len(y, mm);
    return days + d - 1;
}

// Weekday as the screen wants it: Sunday = 0 .. Saturday = 6. 2000-01-01 was a Saturday.
static inline uint8_t zd_clock_weekday(uint32_t days) {
    return (uint8_t)((days + 6) % 7);
}

// Wall seconds from year, month, day, hour, minute, second. ZD_CLOCK_INVALID if any field is out of range.
static inline uint32_t zd_clock_to_secs(uint16_t y, uint8_t mo, uint8_t d, uint8_t h, uint8_t mi, uint8_t s) {
    uint32_t days = zd_clock_days(y, mo, d);
    if (days == ZD_CLOCK_INVALID || h > 23 || mi > 59 || s > 59) return ZD_CLOCK_INVALID;
    return days * 86400UL + h * 3600UL + mi * 60UL + s;
}

typedef struct {
    uint16_t year;
    uint8_t  month, day, hour, minute, second, weekday;
} zd_civil_t;

static inline zd_civil_t zd_clock_from_secs(uint32_t secs) {
    zd_civil_t c;
    uint32_t   days = secs / 86400UL, sod = secs % 86400UL;
    c.hour    = (uint8_t)(sod / 3600);
    c.minute  = (uint8_t)(sod / 60 % 60);
    c.second  = (uint8_t)(sod % 60);
    c.weekday = zd_clock_weekday(days);
    uint16_t y = 2000;
    while (days >= (zd_clock_leap(y) ? 366UL : 365UL)) days -= zd_clock_leap(y++) ? 366 : 365;
    uint8_t m = 1;
    while (days >= zd_clock_month_len(y, m)) days -= zd_clock_month_len(y, m++);
    c.year  = y;
    c.month = m;
    c.day   = (uint8_t)(days + 1);
    return c;
}

// ---- Screen date/time frame payload (command 0x38): 00 01 year(2, big endian) month day hour minute second weekday ----

#define ZD_DT_LEN 10

// Wall seconds of a payload; ZD_CLOCK_INVALID if it does not hold a valid date and time.
static inline uint32_t zd_clock_payload_secs(const uint8_t p[ZD_DT_LEN]) {
    return zd_clock_to_secs((uint16_t)((p[2] << 8) | p[3]), p[4], p[5], p[6], p[7], p[8]);
}

// Payload for wall seconds. Bytes 0 and 1 are copied from "head" (the host's own, normally 00 01).
static inline void zd_clock_payload(uint32_t secs, const uint8_t head[2], uint8_t out[ZD_DT_LEN]) {
    zd_civil_t c = zd_clock_from_secs(secs);
    out[0]       = head[0];
    out[1]       = head[1];
    out[2]       = (uint8_t)(c.year >> 8);
    out[3]       = (uint8_t)(c.year & 0xFF);
    out[4]       = c.month;
    out[5]       = c.day;
    out[6]       = c.hour;
    out[7]       = c.minute;
    out[8]       = c.second;
    out[9]       = c.weekday;
}

// ---- ERTC registers (BCD, layout of the AT32 ERTC TIME and DATE registers as in the device header) ----

// TIME: HT[21:20] HU[19:16] MNT[14:12] MNU[11:8] ST[6:4] SU[3:0], 24 h format. Seconds of day or ZD_CLOCK_INVALID.
static inline uint32_t zd_ertc_time_sod(uint32_t t) {
    uint32_t h = ((t >> 20) & 3) * 10 + ((t >> 16) & 15);
    uint32_t m = ((t >> 12) & 7) * 10 + ((t >> 8) & 15);
    uint32_t s = ((t >> 4) & 7) * 10 + (t & 15);
    if (h > 23 || m > 59 || s > 59 || ((t >> 16) & 15) > 9 || ((t >> 8) & 15) > 9 || (t & 15) > 9) return ZD_CLOCK_INVALID;
    return h * 3600 + m * 60 + s;
}

// DATE: YT[23:20] YU[19:16] WK[15:13] MT[12] MU[11:8] DT[5:4] DU[3:0]. Days since 2000-01-01 or ZD_CLOCK_INVALID.
static inline uint32_t zd_ertc_date_days(uint32_t d) {
    uint32_t yt = (d >> 20) & 15, yu = (d >> 16) & 15, mu = (d >> 8) & 15, du = d & 15;
    if (yt > 9 || yu > 9 || mu > 9 || du > 9) return ZD_CLOCK_INVALID;
    return zd_clock_days((uint16_t)(2000 + yt * 10 + yu), (uint8_t)(((d >> 12) & 1) * 10 + mu), (uint8_t)(((d >> 4) & 3) * 10 + du));
}

// ERTC count (seconds since the ERTC start) from TIME and DATE read as one pair. ZD_CLOCK_INVALID if not valid.
static inline uint32_t zd_ertc_count(uint32_t time_reg, uint32_t date_reg) {
    uint32_t sod = zd_ertc_time_sod(time_reg), days = zd_ertc_date_days(date_reg);
    if (sod == ZD_CLOCK_INVALID || days == ZD_CLOCK_INVALID) return ZD_CLOCK_INVALID;
    return days * 86400UL + sod;
}

// DATE register value for 2000-01-01 (a Saturday: WK = 6, ERTC weekday 1 = Monday .. 7 = Sunday).
#define ZD_ERTC_DATE_START ((6UL << 13) | (0UL << 12) | (1UL << 8) | 1UL)

// ---- ERTC ticks to milliseconds ----------------------------------------------------------------------------------

// Nominal: LICK 40 kHz / (128 * 312) = 1.0016 Hz, 998.4 ms per tick.
#define ZD_ERTC_NOMINAL_US_PER_TICK 998400UL
// Plausible range for LICK (the datasheet range is wide): outside it something is wrong and the nominal value is used.
#define ZD_ERTC_MIN_US_PER_TICK 400000UL
#define ZD_ERTC_MAX_US_PER_TICK 2500000UL

// Microseconds per tick from an awake measurement (cal_ms of timer time against cal_ticks of ERTC time).
// Returns 0 when there is too little data (< min_ms) or the ratio is implausible.
static inline uint32_t zd_ertc_us_per_tick(uint32_t cal_ms, uint32_t cal_ticks, uint32_t min_ms) {
    if (cal_ms < min_ms || cal_ticks == 0) return 0;
    uint64_t us = (uint64_t)cal_ms * 1000ULL / cal_ticks;
    if (us < ZD_ERTC_MIN_US_PER_TICK || us > ZD_ERTC_MAX_US_PER_TICK) return 0;
    return (uint32_t)us;
}

// ticks * us_per_tick / 1000, with 0 meaning "use the nominal value". Saturates at 0xFFFFFFFF ms (49 days).
static inline uint32_t zd_ertc_ticks_to_ms(uint32_t ticks, uint32_t us_per_tick) {
    if (us_per_tick == 0) us_per_tick = ZD_ERTC_NOMINAL_US_PER_TICK;
    uint64_t ms = (uint64_t)ticks * us_per_tick / 1000ULL;
    return ms > 0xFFFFFFFFULL ? 0xFFFFFFFFUL : (uint32_t)ms;
}

// ---- Anchor kept in the ERTC battery-powered data registers (survives a processor reset, not a power loss) ----------
// w[0] magic and version, w[1] wall seconds at the anchor, w[2] ERTC count at the anchor, w[3] us per tick (0 = nominal),
// w[4] check word.
#define ZD_ANCHOR_MAGIC 0x5A434B02UL // "ZCK", layout 2
#define ZD_ANCHOR_WORDS 5

static inline uint32_t zd_anchor_check(const uint32_t w[ZD_ANCHOR_WORDS]) {
    return (w[0] ^ (w[1] * 2654435761UL) ^ (w[2] + 0x9E3779B9UL) ^ (w[3] << 7) ^ (w[3] >> 25)) + 0x1234567UL;
}

static inline void zd_anchor_make(uint32_t w[ZD_ANCHOR_WORDS], uint32_t wall, uint32_t count, uint32_t us_per_tick) {
    w[0] = ZD_ANCHOR_MAGIC;
    w[1] = wall;
    w[2] = count;
    w[3] = us_per_tick;
    w[4] = zd_anchor_check(w);
}

// Wall seconds now, from an anchor and the current ERTC count. ZD_CLOCK_INVALID if the anchor is not valid or the count
// went backwards (ERTC restarted since the anchor was written).
static inline uint32_t zd_anchor_wall_now(const uint32_t w[ZD_ANCHOR_WORDS], uint32_t count_now) {
    if (w[0] != ZD_ANCHOR_MAGIC || w[4] != zd_anchor_check(w)) return ZD_CLOCK_INVALID;
    if (w[1] == ZD_CLOCK_INVALID || w[2] == ZD_CLOCK_INVALID || count_now == ZD_CLOCK_INVALID || count_now < w[2]) return ZD_CLOCK_INVALID;
    uint64_t wall = (uint64_t)w[1] + zd_ertc_ticks_to_ms(count_now - w[2], w[3]) / 1000UL;
    return wall >= 0xFFFFFFFFULL ? ZD_CLOCK_INVALID : (uint32_t)wall;
}
