// SPDX-License-Identifier: GPL-3.0-or-later
#include <string.h>
#include "quantum.h"
#include "eeprom.h"
#include "zd_screen.h"
#include "zd_screen_keep.h"
#include "zoom_dyna.h"
#include "zd_trace.h"
#include "zd_sleep.h"
#include "zd_clock_core.h"

#define CMD_DATETIME 0x38
#define CMD_WEATHER 0xFE
#define WEATHER_LEN 8  // 00, icon, current(2), max(2), min(2)
#define DATETIME_LEN ZD_DT_LEN // 00 01 year(2) month day hour minute second weekday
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
// PC app (or phone) sends the real time. After a processor reset without a power loss the ERTC anchor (zd_sleep.c) is used
// instead: it has counted through the reset.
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
static bool     time_stale;  // a deep sleep of unknown length happened since the time was set: do not show or save it
static uint8_t  weather[WEATHER_LEN];
static uint8_t  dt[DATETIME_LEN]; // bytes 0 and 1 are the host's frame head (00 01); the time itself is dt_secs
static uint32_t dt_secs;     // date/time as seconds since 2000-01-01 at dt_ms
static uint32_t dt_ms;       // timer_read32() when dt_secs was valid
static uint8_t  flash_time[6]; // time fields of the flash copy, kept when the RAM time is stale or unknown
static uint32_t last_host_ms;
static bool     was_on;
static uint32_t due_time, due_weather;
static bool     second_due; // one extra clock send shortly after the screen came up
static bool     weather_dirty; // RAM copy newer than the flash copy
static uint32_t time_saved_ms;

// ---- screen brightness (command 0x77, `00 percent`), see docs/screen-brightness.md
#define CMD_BRIGHT 0x77
#define CMD_INFO 0xFB
#define BRIGHT_MIN 5
#define BRIGHT_ASK_TIMEOUT_MS 1500
#define BRIGHT_ASK_TRIES 3
typedef enum { OZ_UNKNOWN, OZ_ASKED, OZ_YES, OZ_NO } oz_t;
static uint8_t  bright = 100;       // percent, what the screen should show
static bool     bright_set;         // the user or the PC app chose a level: otherwise nothing is sent
static bool     bright_pending;     // the level has to be sent (again)
static bool     bright_again;       // and once more a few seconds later (the module's own start-up may overwrite it)
static oz_t     oz;
static uint8_t  oz_tries;
static uint32_t bright_due, oz_at;

#define BRIGHT_STEP 5
#define BRIGHT_REPEAT_FIRST_MS 350 // held this long: start repeating
#define BRIGHT_REPEAT_MS 80        // then a step every so often (5 to 100 % in about 2 s)
static int8_t   bright_held;       // the key held down: -1 dimmer, 1 brighter, 0 none
static uint32_t bright_repeat_at;

static void bright_step(int8_t direction) { // to the next multiple of 5 (the PC app can set any percent)
    uint8_t v = direction < 0 ? (bright - 1) / BRIGHT_STEP * BRIGHT_STEP : (bright / BRIGHT_STEP + 1) * BRIGHT_STEP;
    bright    = v > 100 ? 100 : v < BRIGHT_MIN ? BRIGHT_MIN : v;
    bright_set = bright_pending = true;
    bright_again = false;
    bright_due   = timer_read32();
    if (oz == OZ_NO) oz = OZ_UNKNOWN; // ask again: the screen firmware may have been replaced
    oz_tries = 0;
}

void zd_screen_bright_key(int8_t direction, bool pressed) {
    if (pressed) {
        bright_step(direction);
        bright_held      = direction;
        bright_repeat_at = timer_read32() + BRIGHT_REPEAT_FIRST_MS;
    } else if (bright_held == direction) {
        bright_held = 0;
    }
}

static void bright_repeat(uint32_t now) {
    if (!bright_held || (int32_t)(now - bright_repeat_at) < 0) return;
    if (bright == (bright_held < 0 ? BRIGHT_MIN : 100)) { // at the end: stop (also if the release was never seen)
        bright_held = 0;
        return;
    }
    bright_step(bright_held);
    bright_repeat_at = now + BRIGHT_REPEAT_MS;
}

void zd_screen_bright_frame(const uint8_t *f, uint16_t len) {
    if (len >= 11 && f[1] == CMD_INFO && f[0] == 0xA5 && f[6] == 'O' && f[7] == 'Z' && f[8] == 'S' && f[9] == 'C' && f[10] == 'R') {
        oz = OZ_YES;
    } else if (len >= 5 && f[1] == CMD_INFO && oz == OZ_ASKED) {
        oz = OZ_NO; // a stock screen answered the info query: send it nothing else
    }
}

static bool probe; // the extras (timer keys, banners, counter) want to know whether the screen is an OpenZoom one

static void bright_task(bool on, uint32_t now) {
    if (!on || !((bright_set && bright_pending) || probe) || (int32_t)(now - bright_due) < 0) return;
    if (oz == OZ_YES) {
        if (!bright_set) { probe = false; return; }
        const uint8_t p[2] = {0x00, bright};
        if (zd_screen_send(CMD_BRIGHT, p, 2)) {
            if (bright_again) {
                bright_again = false;
                bright_due   = now + SECOND_SEND_MS;
            } else {
                bright_pending = false;
            }
        }
    } else if (oz == OZ_UNKNOWN) {
        const uint8_t p[1] = {0x00};
        if (oz_tries < BRIGHT_ASK_TRIES && zd_screen_send(CMD_INFO, p, 1)) {
            oz = OZ_ASKED;
            oz_at = now;
            oz_tries++;
        }
    } else if (oz == OZ_ASKED && (int32_t)(now - oz_at) > BRIGHT_ASK_TIMEOUT_MS) {
        oz = OZ_UNKNOWN; // no answer: try again (a few times)
    } else if (oz == OZ_NO) {
        bright_pending = false;
        probe          = false;
    }
}

// ---- extras for the OpenZoom screen firmware: timer keys, mute and media banners, keystroke counter. Nothing is sent to a stock screen.
#define CMD_VALUES 0x70
#define CMD_TOAST 0x72
#define CMD_TIMER 0x73
#define SLOT_KEYS 37
#define COUNT_EVERY_MS 2000
static uint32_t key_count, count_sent, count_at;
static bool     timer_running;
static uint32_t toast_at;

static bool oz_send(uint8_t cmd, const uint8_t *p, uint16_t n) {
    if (oz == OZ_YES) return zd_screen_send(cmd, p, n);
    if (oz == OZ_UNKNOWN) {
        probe   = true;
        bright_due = timer_read32();
    }
    return false;
}

static void toast(const char *text) {
    uint8_t p[2 + 16];
    uint8_t n = 0;
    p[0] = 0;
    p[1] = 2;
    while (n < 16 && text[n]) { p[2 + n] = (uint8_t)text[n]; n++; }
    if (timer_elapsed32(toast_at) < 120) return; // key repeat: one banner is enough
    if (oz_send(CMD_TOAST, p, 2 + n)) toast_at = timer_read32();
}

void zd_screen_extra_key(uint16_t keycode, bool pressed) {
    if (!pressed) return;
    key_count++;
    switch (keycode) {
        case ZD_TMR: {
            const uint8_t p[2] = {0, timer_running ? 2 : 1}; // first press starts a stopwatch, then pause / resume
            if (oz_send(CMD_TIMER, p, 2)) timer_running = true;
            break;
        }
        case ZD_TMRX: {
            const uint8_t p[2] = {0, 0};
            if (oz_send(CMD_TIMER, p, 2)) timer_running = false;
            break;
        }
        case ZD_POMO: {
            const uint8_t p[4] = {0, 4, 25, 5};
            if (oz_send(CMD_TIMER, p, 4)) timer_running = true;
            break;
        }
        case KC_MUTE: toast("MUTE"); break;
        case KC_MNXT: toast("NEXT TRACK"); break;
        case KC_MPRV: toast("PREVIOUS TRACK"); break;
        case KC_MPLY: toast("PLAY / PAUSE"); break;
        default:
            if (keycode >= QK_MACRO_0 && keycode <= QK_MACRO_31) { // a macro key from the Macros page
                char t[10] = "MACRO ";
                uint8_t n  = (uint8_t)(keycode - QK_MACRO_0);
                uint8_t i  = 6;
                if (n >= 10) t[i++] = (char)('0' + n / 10);
                t[i++] = (char)('0' + n % 10);
                t[i]   = 0;
                toast(t);
            }
            break;
    }
}

static void extra_task(bool on, uint32_t now) {
    if (!on || oz != OZ_YES || key_count == count_sent || (uint32_t)(count_at - now - 1) < COUNT_EVERY_MS) return; // waits only for a time just ahead: an old one never holds it
    uint16_t v = key_count > 32767 ? 32767 : (uint16_t)key_count;
    const uint8_t p[5] = {0, SLOT_KEYS, 1, (uint8_t)(v & 0xFF), (uint8_t)(v >> 8)};
    if (zd_screen_send(CMD_VALUES, p, 5)) {
        count_sent = key_count;
        count_at   = now + COUNT_EVERY_MS;
    }
}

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

static void now_payload(uint8_t out[DATETIME_LEN]);

static void set_time(uint32_t secs) {
    dt[0]      = 0;
    dt[1]      = 1;
    dt_secs    = secs;
    dt_ms      = timer_read32();
    time_ok    = true;
    time_stale = false;
}

static void load(void) {
    loaded = true;
    keep_t k;
    eeprom_read_block(&k, (void *)(uintptr_t)KEEP_ADDR, sizeof(k));
    zd_trace.keep_load = 1 | (k.magic == KEEP_MAGIC ? 2 : 0) | (k.check == xor_check(&k) ? 4 : 0);
    zd_trace.keep_year = ((uint16_t)k.time[0] << 8) | k.time[1];
    bool flash_ok = k.magic == KEEP_MAGIC && k.check == xor_check(&k);
    if (flash_ok) {
        memcpy(weather, k.weather, WEATHER_LEN);
        memcpy(flash_time, k.time, sizeof(flash_time));
        for (uint8_t i = 0; i < WEATHER_LEN; i++) { // all zero = saved for the time alone, no weather had come yet
            if (weather[i]) weather_ok = true;
        }
    }
    // A processor reset without a power loss: the ERTC counted through it, so its anchor gives the real time (to LICK
    // accuracy). Only after a power loss is the flash copy, up to 3 minutes old and not counting the outage, the best guess.
    uint32_t secs;
    if (zd_ertc_boot_wall(&secs)) {
        set_time(secs);
        zd_trace.keep_load |= 16;
        return;
    }
    if (flash_ok) {
        uint16_t y = ((uint16_t)k.time[0] << 8) | k.time[1];
        secs       = zd_clock_to_secs(y, k.time[2], k.time[3], k.time[4], k.time[5], 0);
        if (y >= 2024 && y <= 2099 && secs != ZD_CLOCK_INVALID) {
            set_time(secs); // approximate until the host sends the real time (it replaces this)
            zd_trace.keep_load |= 8;
        }
    }
}

static void save_weather(void) {
    keep_t k = {.magic = KEEP_MAGIC};
    memcpy(k.weather, weather, WEATHER_LEN);
    if (time_ok && !time_stale) {
        uint8_t p[DATETIME_LEN];
        now_payload(p);
        k.time[0] = p[2];
        k.time[1] = p[3];
        k.time[2] = p[4];
        k.time[3] = p[5];
        k.time[4] = p[6];
        k.time[5] = p[7];
    } else {
        memcpy(k.time, flash_time, sizeof(flash_time)); // keep the last good time rather than a wrong one
    }
    memcpy(flash_time, k.time, sizeof(flash_time));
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
    if (len >= 7 && f[0] == 0xA5 && f[1] == CMD_BRIGHT && f[4] == 0x00 && f[5] <= 100) { // the PC app sets it: remember (it sent it itself)
        bright     = f[5] < BRIGHT_MIN ? BRIGHT_MIN : f[5];
        bright_set = true;
        oz         = OZ_YES; // only the OpenZoom screen firmware gets this command from the app
        bright_pending = false;
        bright_again   = false;
    }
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
        uint32_t secs = zd_clock_payload_secs(p);
        if (secs != ZD_CLOCK_INVALID) {
            bool was_ok = time_ok;
            set_time(secs);
            dt[0] = p[0];
            dt[1] = p[1];
            if (!was_ok) time_saved_ms = dt_ms;
            zd_ertc_anchor(secs); // the real time, kept through a processor reset
        }
    }
}

// Whole seconds since dt_ms are moved into dt_secs, so timer_read32() - dt_ms stays small (no wrap after 49 days).
static uint32_t now_secs(void) {
    uint32_t el = timer_read32() - dt_ms;
    dt_secs += el / 1000;
    dt_ms += (el / 1000) * 1000;
    return dt_secs;
}

void zd_keep_slept(uint32_t ms) {
    if (!time_ok) return;
    now_secs();
    dt_secs += ms / 1000; // the time the timer missed
    dt_ms -= ms % 1000;
}

void zd_keep_slept_unknown(void) {
    if (time_ok) time_stale = true;
}

bool zd_keep_now_secs(uint32_t *secs) {
    if (!loaded || !time_ok || time_stale) return false;
    *secs = now_secs();
    return true;
}

// The stored date/time advanced by the time since it was set.
static void now_payload(uint8_t out[DATETIME_LEN]) {
    zd_clock_payload(now_secs(), dt, out);
}

void zd_keep_task(void) {
    if (!loaded) load();
    if (time_ok && !time_stale && !weather_dirty && timer_elapsed32(time_saved_ms) >= TIME_SAVE_EVERY_MS) weather_dirty = true; // save the time too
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
        if (bright_set) { // the screen came back: it may have restarted and lost the level
            bright_pending = bright_again = true;
            bright_due                    = now + FIRST_DELAY_MS + 250;
            oz                            = OZ_UNKNOWN; // ask again, whatever is running now
            oz_tries                      = 0;
        }
    }
    was_on = on;
    bright_repeat(now);
    bright_task(on, now);
    extra_task(on, now);
    if (!on || (last_host_ms && timer_elapsed32(last_host_ms) < QUIET_MS)) return;
    if (time_ok && !time_stale && (int32_t)(now - due_time) >= 0) { // a stale time is not shown as if it were right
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
