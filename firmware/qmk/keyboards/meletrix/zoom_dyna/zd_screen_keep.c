// SPDX-License-Identifier: GPL-3.0-or-later
#include <string.h>
#include "quantum.h"
#include "eeprom.h"
#include "zd_screen.h"
#include "zd_screen_keep.h"
#include "zd_trace.h"

#define CMD_DATETIME 0x38
#define CMD_WEATHER 0xFE
#define WEATHER_LEN 8  // 00, icon, current(2), max(2), min(2)
#define DATETIME_LEN 10 // 00 01 year(2) month day hour minute second weekday
#define QUIET_MS 5000   // never interleave with host traffic (uploads!)
#define FIRST_DELAY_MS 800   // after the screen comes up (was 3000: the clock showed the default for 3 s)
#define SECOND_SEND_MS 4000 // sent again this long after the first one, in case the module's own start-up overwrote it
#define TIME_EVERY_MS 60000UL
#define WEATHER_EVERY_MS 300000UL

// Last 16 bytes of the wear-levelled EEPROM; config.h keeps the VIA macro buffer out of them.
#define KEEP_ADDR (WEAR_LEVELING_LOGICAL_SIZE - 16)
#define KEEP_MAGIC 0xA7

// 16 bytes: magic, weather, time of the last save (year hi/lo, month, day, hour, minute; year 0 = none), one check byte over all.
// The saved time lets the clock start from the last known time after all power was removed (screen unplugged and battery
// disconnected). It is only the time of the last save: the outage itself cannot be counted, so the clock is behind until the
// PC app (or phone) sends the real time.
#define TIME_SAVE_EVERY_MS (3UL * 60UL * 1000UL)
// The PC app's system monitor sends a frame every second or so, so the host is never quiet: after waiting this long past
// the due time the save goes ahead anyway (one short flash write, still only while no key is being used).
#define TIME_SAVE_FORCE_MS 60000UL
typedef struct {
    uint8_t magic;
    uint8_t weather[WEATHER_LEN];
    uint8_t time[6];
    uint8_t check;
} keep_t;

static bool     loaded;
static bool     weather_ok, time_ok;
static uint8_t  weather[WEATHER_LEN];
static uint8_t  dt[DATETIME_LEN];
static uint32_t dt_ms;       // timer_read32() when dt was set
static uint32_t last_host_ms;
static bool     was_on;
static uint32_t due_time, due_weather;
static bool     second_due; // one extra clock send shortly after the screen came up
static bool     weather_dirty; // RAM copy newer than the flash copy
static uint32_t time_saved_ms;

// The flash write (a sector erase now and then) stops the processor for a while, so it waits for a quiet moment:
// no key or knob input for KEEP_SAVE_IDLE_MS and no host frame for KEEP_SAVE_HOST_QUIET_MS. A power loss in between
// only loses the cached weather, which the PC app sends again.
#ifndef KEEP_SAVE_IDLE_MS
#    define KEEP_SAVE_IDLE_MS 1500
#endif
#ifndef KEEP_SAVE_HOST_QUIET_MS
#    define KEEP_SAVE_HOST_QUIET_MS 1000
#endif

static uint8_t xor_check(const keep_t *k) {
    const uint8_t *p = (const uint8_t *)k;
    uint8_t x = KEEP_MAGIC;
    for (uint8_t i = 1; i < sizeof(keep_t) - 1; i++) x ^= (uint8_t)(p[i] + i);
    return x;
}

static bool leap(uint16_t y);
static void now_payload(uint8_t out[DATETIME_LEN]);

// Screen weekday byte: Sunday = 0 .. Saturday = 6 (same as the PC app).
static uint8_t weekday_of(uint16_t y, uint8_t m, uint8_t d) {
    static const uint8_t t[] = {0, 3, 2, 5, 0, 3, 5, 1, 4, 6, 2, 4};
    if (m < 3) y--;
    return (y + y / 4 - y / 100 + y / 400 + t[(m - 1) % 12] + d) % 7; // 0 = Sunday
}

static void load(void) {
    loaded = true;
    keep_t k;
    eeprom_read_block(&k, (void *)(uintptr_t)KEEP_ADDR, sizeof(k));
    zd_trace.keep_load = 1 | (k.magic == KEEP_MAGIC ? 2 : 0) | (k.check == xor_check(&k) ? 4 : 0);
    zd_trace.keep_year = ((uint16_t)k.time[0] << 8) | k.time[1];
    if (k.magic == KEEP_MAGIC && k.check == xor_check(&k)) {
        memcpy(weather, k.weather, WEATHER_LEN);
        weather_ok = true;
        uint16_t y = ((uint16_t)k.time[0] << 8) | k.time[1];
        if (y >= 2024 && y <= 2099 && k.time[2] >= 1 && k.time[2] <= 12 && k.time[3] >= 1 && k.time[3] <= 31 && k.time[4] < 24 && k.time[5] < 60) {
            dt[0] = 0;
            dt[1] = 1;
            dt[2] = k.time[0];
            dt[3] = k.time[1];
            dt[4] = k.time[2];
            dt[5] = k.time[3];
            dt[6] = k.time[4];
            dt[7] = k.time[5];
            dt[8] = 0;
            dt[9] = weekday_of(y, k.time[2], k.time[3]);
            dt_ms   = timer_read32();
            zd_trace.keep_load |= 8;
            time_ok = true; // approximate until the host sends the real time (it replaces this)
        }
    }
}

static void save_weather(void) {
    keep_t k = {.magic = KEEP_MAGIC};
    memcpy(k.weather, weather, WEATHER_LEN);
    if (time_ok) {
        uint8_t p[DATETIME_LEN];
        now_payload(p);
        k.time[0] = p[2];
        k.time[1] = p[3];
        k.time[2] = p[4];
        k.time[3] = p[5];
        k.time[4] = p[6];
        k.time[5] = p[7];
    }
    time_saved_ms = timer_read32();
    k.check = xor_check(&k);
    uint32_t t0 = zd_cyc();
    eeprom_update_block(&k, (void *)(uintptr_t)KEEP_ADDR, sizeof(k)); // writes only changed bytes
    zd_stall_since(ZD_STALL_EEPROM, t0);
}

void zd_keep_note(const uint8_t *f, uint16_t len) {
    if (!loaded) load();
    // Small periodic frames (clock, weather, the PC app's system monitor every few seconds) do not count as host traffic: they
    // used to keep the quiet window from ever opening, so the clock was not re-sent for minutes after the screen came back.
    bool periodic = len >= 5 && f[0] == 0xA5 && (f[1] == CMD_DATETIME || f[1] == CMD_WEATHER || f[1] == 0xFF);
    if (!periodic) last_host_ms = timer_read32();
    if (len < 5 || f[0] != 0xA5) return;
    uint16_t plen = ((uint16_t)f[2] << 8) | f[3];
    if (plen + 5u > len) return;
    const uint8_t *p = &f[4];
    if (f[1] == CMD_WEATHER && plen == WEATHER_LEN) {
        if (!weather_ok || memcmp(weather, p, WEATHER_LEN)) {
            memcpy(weather, p, WEATHER_LEN);
            weather_ok    = true;
            weather_dirty = true; // written by zd_keep_task when the keyboard is quiet
        }
    } else if (f[1] == CMD_DATETIME && plen == DATETIME_LEN) {
        memcpy(dt, p, DATETIME_LEN);
        dt_ms   = timer_read32();
        if (!time_ok) time_saved_ms = dt_ms;
        time_ok = true;
    }
}

void zd_keep_slept(uint32_t ms) {
    if (time_ok) dt_ms -= ms; // now_payload adds (timer - dt_ms), so this adds the time the timer missed
}

static bool leap(uint16_t y) {
    return (y % 4 == 0 && y % 100 != 0) || y % 400 == 0;
}

// dt advanced by the time since it was set. Only valid while the keyboard has kept running.
static void now_payload(uint8_t out[DATETIME_LEN]) {
    memcpy(out, dt, DATETIME_LEN);
    uint32_t add = (timer_read32() - dt_ms) / 1000;
    uint32_t sec = out[8] + (add % 60);
    uint32_t min = out[7] + (add / 60) % 60 + sec / 60;
    uint32_t hr  = out[6] + (add / 3600) % 24 + min / 60;
    uint32_t days = add / 86400 + hr / 24;
    out[8] = sec % 60;
    out[7] = min % 60;
    out[6] = hr % 24;
    uint16_t year = ((uint16_t)out[2] << 8) | out[3];
    uint8_t  mon = out[4], day = out[5];
    out[9] = (out[9] + days) % 7;
    static const uint8_t mlen[] = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
    while (days--) {
        uint8_t ml = mlen[(mon - 1) % 12] + ((mon == 2 && leap(year)) ? 1 : 0);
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

void zd_keep_task(void) {
    if (!loaded) load();
    if (time_ok && !weather_dirty && timer_elapsed32(time_saved_ms) >= TIME_SAVE_EVERY_MS) weather_dirty = true; // save the time too
    if (weather_dirty && last_input_activity_elapsed() >= KEEP_SAVE_IDLE_MS && (!last_host_ms || timer_elapsed32(last_host_ms) >= KEEP_SAVE_HOST_QUIET_MS || timer_elapsed32(time_saved_ms) >= TIME_SAVE_EVERY_MS + TIME_SAVE_FORCE_MS)) {
        weather_dirty = false;
        save_weather();
    }
    bool on = zd_screen_is_on() && !zd_screen_user_off();
    uint32_t now = timer_read32();
    if (on && !was_on) { // screen (re)started: send what we know soon
        due_time    = now + FIRST_DELAY_MS;
        second_due  = true;
        due_weather = now + FIRST_DELAY_MS + 500;
    }
    was_on = on;
    if (!on || (last_host_ms && timer_elapsed32(last_host_ms) < QUIET_MS)) return;
    if (time_ok && (int32_t)(now - due_time) >= 0) {
        uint8_t p[DATETIME_LEN];
        now_payload(p);
        if (zd_screen_send(CMD_DATETIME, p, DATETIME_LEN)) {
            due_time = now + (second_due ? SECOND_SEND_MS : TIME_EVERY_MS);
            second_due = false;
        }
        return;
    }
    if (weather_ok && (int32_t)(now - due_weather) >= 0) {
        if (zd_screen_send(CMD_WEATHER, weather, WEATHER_LEN)) due_weather = now + WEATHER_EVERY_MS;
    }
}
