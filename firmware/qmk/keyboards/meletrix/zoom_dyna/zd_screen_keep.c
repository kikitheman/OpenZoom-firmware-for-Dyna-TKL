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
#define FIRST_DELAY_MS 3000
#define TIME_EVERY_MS 60000UL
#define WEATHER_EVERY_MS 300000UL

// Last 16 bytes of the wear-levelled EEPROM; config.h keeps the VIA macro buffer out of them.
#define KEEP_ADDR (WEAR_LEVELING_LOGICAL_SIZE - 16)
#define KEEP_MAGIC 0xA7

typedef struct {
    uint8_t magic;
    uint8_t weather[WEATHER_LEN];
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
static bool     weather_dirty; // RAM copy newer than the flash copy

// The flash write (a sector erase now and then) stops the processor for a while, so it waits for a quiet moment:
// no key or knob input for KEEP_SAVE_IDLE_MS and no host frame for KEEP_SAVE_HOST_QUIET_MS. A power loss in between
// only loses the cached weather, which the PC app sends again.
#ifndef KEEP_SAVE_IDLE_MS
#    define KEEP_SAVE_IDLE_MS 1500
#endif
#ifndef KEEP_SAVE_HOST_QUIET_MS
#    define KEEP_SAVE_HOST_QUIET_MS 1000
#endif

static uint8_t xor_check(const uint8_t *p, uint8_t n) {
    uint8_t x = KEEP_MAGIC;
    while (n--) x ^= *p++;
    return x;
}

static void load(void) {
    loaded = true;
    keep_t k;
    eeprom_read_block(&k, (void *)(uintptr_t)KEEP_ADDR, sizeof(k));
    if (k.magic == KEEP_MAGIC && k.check == xor_check(k.weather, WEATHER_LEN)) {
        memcpy(weather, k.weather, WEATHER_LEN);
        weather_ok = true;
    }
}

static void save_weather(void) {
    keep_t k = {.magic = KEEP_MAGIC};
    memcpy(k.weather, weather, WEATHER_LEN);
    k.check = xor_check(weather, WEATHER_LEN);
    uint32_t t0 = zd_cyc();
    eeprom_update_block(&k, (void *)(uintptr_t)KEEP_ADDR, sizeof(k)); // writes only changed bytes
    zd_stall_since(ZD_STALL_EEPROM, t0);
}

void zd_keep_note(const uint8_t *f, uint16_t len) {
    if (!loaded) load();
    last_host_ms = timer_read32();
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
    if (weather_dirty && last_input_activity_elapsed() >= KEEP_SAVE_IDLE_MS && (!last_host_ms || timer_elapsed32(last_host_ms) >= KEEP_SAVE_HOST_QUIET_MS)) {
        weather_dirty = false;
        save_weather();
    }
    bool on = zd_screen_is_on() && !zd_screen_user_off();
    uint32_t now = timer_read32();
    if (on && !was_on) { // screen (re)started: send what we know soon
        due_time    = now + FIRST_DELAY_MS;
        due_weather = now + FIRST_DELAY_MS + 500;
    }
    was_on = on;
    if (!on || (last_host_ms && timer_elapsed32(last_host_ms) < QUIET_MS)) return;
    if (time_ok && (int32_t)(now - due_time) >= 0) {
        uint8_t p[DATETIME_LEN];
        now_payload(p);
        if (zd_screen_send(CMD_DATETIME, p, DATETIME_LEN)) due_time = now + TIME_EVERY_MS;
        return;
    }
    if (weather_ok && (int32_t)(now - due_weather) >= 0) {
        if (zd_screen_send(CMD_WEATHER, weather, WEATHER_LEN)) due_weather = now + WEATHER_EVERY_MS;
    }
}
