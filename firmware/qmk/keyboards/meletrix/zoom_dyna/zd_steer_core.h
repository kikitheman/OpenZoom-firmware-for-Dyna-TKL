// SPDX-License-Identifier: GPL-3.0-or-later
// Smooth steering: how far the wheel or a pedal moves in a given time. No QMK includes, unit tested on a PC (tests/steer).
#pragma once
#include <stdbool.h>
#include <stdint.h>

// The steering settings, in the order of the settings report. Keys are basic keycodes (0 = none), times x10 ms, angles percent.
enum {
    ZS_PAD,        // 1 = the controller is part of the USB connection
    ZS_LEFT,       // keys
    ZS_RIGHT,
    ZS_GAS,
    ZS_BRAKE,
    ZS_PRECISE,    // held: smaller and slower turns
    ZS_FULL,       // held: a pedal goes to the floor at once
    ZS_TURN,       // middle to full lock
    ZS_BACK,       // full lock to the middle after letting go
    ZS_CATCH,      // the same way against the present turn (catching a slide), and on to the other side
    ZS_PEDAL,      // released to the floor
    ZS_MAX,        // largest angle
    ZS_PRECISE_MAX, // largest angle while the precision key is held
    ZS_CURVE,      // 0 = steady, 100 = starts gently and gets faster
    ZS_SKIP_WHEEL, // where the wheel starts, to skip the game's dead zone
    ZS_SKIP_PEDAL,
    ZS_COUNT
};
enum { ZS_KEYS = ZS_FULL - ZS_LEFT + 1 };

// Controller buttons that can have a key, in the order of the second settings report.
#define ZD_PAD_BUTTONS 14
static const uint16_t zd_pad_bit[ZD_PAD_BUTTONS] = {
    0x1000, 0x2000, 0x4000, 0x8000, // A B X Y
    0x0100, 0x0200,                 // LB RB
    0x0020, 0x0010,                 // Back Start
    0x0040, 0x0080,                 // left and right stick pressed
    0x0001, 0x0002, 0x0004, 0x0008, // up down left right
};

typedef struct {
    float   at;       // -1 left .. 1 right, before the curve
    int8_t  dir;      // the direction of the last step
    bool    catching; // steering against the turn: the faster speed, until the key is let go
} zd_wheel_t;

// The curve: the wheel's angle (0..1) at the point `at` (0..1) of its way.
static inline float zd_steer_curve(float at, uint8_t curve) {
    float c = curve / 100.0f;
    return (1.0f - c) * at + c * at * at;
}
static inline float zd_steer_uncurve(float angle, uint8_t curve) {
    float lo = 0, hi = 1;
    if (angle >= 1.0f) return 1.0f;
    for (uint8_t i = 0; i < 16; i++) {
        float mid = (lo + hi) / 2;
        if (zd_steer_curve(mid, curve) < angle) lo = mid; else hi = mid;
    }
    return lo;
}

static inline float zd_steer_toward(float at, float target, float step) {
    if (at < target) return target - at > step ? at + step : target;
    return at - target > step ? at - step : target;
}
static inline float zd_steer_step(uint32_t dt, uint8_t ms10) {
    uint32_t ms = ms10 * 10u;
    return dt >= ms ? 1.0f : (float)dt / ms;
}

// One step of the wheel. dir -1 left, 0 released, 1 right; limit = largest angle in percent for the present speed.
static inline void zd_steer_wheel(zd_wheel_t *w, const uint8_t *s, int8_t dir, bool precise, uint8_t limit, uint32_t dt) {
    if (dir != w->dir) w->catching = false;
    w->dir = dir;
    if (dir == 0) {
        w->at = zd_steer_toward(w->at, 0, zd_steer_step(dt, s[ZS_BACK]));
        return;
    }
    if (w->at * dir < 0) w->catching = true;
    uint8_t most = s[ZS_MAX];
    if (precise && s[ZS_PRECISE_MAX] < most) most = s[ZS_PRECISE_MAX];
    if (limit < most) most = limit;
    float end = zd_steer_uncurve(most / 100.0f, s[ZS_CURVE]), here = w->at * dir, step;
    if (here > end) step = zd_steer_step(dt, s[ZS_BACK]); // the limit came down: ease back to it
    else if (w->catching) step = zd_steer_step(dt, s[ZS_CATCH]);
    else {
        step = zd_steer_step(dt, s[ZS_TURN]);
        if (precise) step = step * s[ZS_PRECISE_MAX] / 100.0f;
    }
    w->at = zd_steer_toward(w->at, end * dir, step);
}

// What the game gets: the curve, then the dead zone is skipped. The middle stays exactly 0.
static inline int16_t zd_steer_axis(const zd_wheel_t *w, const uint8_t *s) {
    float a = w->at < 0 ? -w->at : w->at;
    if (a < 0.0005f) return 0;
    float skip = s[ZS_SKIP_WHEEL] / 100.0f, out = skip + (1.0f - skip) * zd_steer_curve(a, s[ZS_CURVE]);
    int32_t v = (int32_t)(out * 32767.0f + 0.5f);
    if (v > 32767) v = 32767;
    return (int16_t)(w->at < 0 ? -v : v);
}

// Pedals: 0 = released .. 1 = pressed down.
static inline float zd_steer_pedal(float at, const uint8_t *s, bool down, bool full, uint32_t dt) {
    if (down && full) return 1.0f;
    return zd_steer_toward(at, down ? 1.0f : 0.0f, zd_steer_step(dt, s[ZS_PEDAL]));
}
static inline uint8_t zd_steer_trigger(float at, const uint8_t *s) {
    if (at < 0.0005f) return 0;
    float skip = s[ZS_SKIP_PEDAL] / 100.0f;
    return (uint8_t)((skip + (1.0f - skip) * at) * 255.0f + 0.5f);
}

static inline bool zd_steer_keys_ok(const uint8_t *k, uint8_t n) { // each key once
    for (uint8_t i = 0; i < n; i++) {
        if (k[i] && (k[i] < 4 || k[i] > 231)) return false;
        for (uint8_t j = 0; j < i; j++) {
            if (k[i] && k[i] == k[j]) return false;
        }
    }
    return true;
}
static inline bool zd_steer_valid(const uint8_t *s) {
    if (s[ZS_PAD] > 1 || !zd_steer_keys_ok(&s[ZS_LEFT], ZS_KEYS)) return false;
    for (uint8_t i = ZS_TURN; i <= ZS_PEDAL; i++) {
        if (s[i] < 1 || s[i] > 200) return false;
    }
    return s[ZS_MAX] >= 10 && s[ZS_MAX] <= 100 && s[ZS_PRECISE_MAX] >= 10 && s[ZS_PRECISE_MAX] <= 100 && s[ZS_CURVE] <= 100 && s[ZS_SKIP_WHEEL] <= 50 &&
           s[ZS_SKIP_PEDAL] <= 50;
}

// Saved block: 'W', version, steering settings, button keys, checksum.
#define ZD_STEER_BLOCK (2 + ZS_COUNT + ZD_PAD_BUTTONS + 1)
static inline uint8_t zd_steer_sum(const uint8_t *b) {
    uint8_t x = 0x3C;
    for (uint8_t i = 0; i < ZD_STEER_BLOCK - 1; i++) x = (uint8_t)(x * 3 + b[i]);
    return x;
}
