// SPDX-License-Identifier: GPL-3.0-or-later
// Smooth steering, see zd_steer.h.
#include <string.h>
#include "quantum.h"
#include "eeprom.h"
#include "wireless.h"
#include "zd_game.h"
#include "zd_steer.h"
#include "zd_steer_core.h"
#include "zd_xpad.h"
#include "zd_blocks.h"

typedef struct {
    uint8_t s[ZS_COUNT];
    uint8_t button[ZD_PAD_BUTTONS];
} setup_t;

static setup_t own = {
    // A D W S, precision Left Shift, full pedals Left Ctrl
    {0, KC_A, KC_D, KC_W, KC_S, KC_LSFT, KC_LCTL, 25, 15, 10, 10, 100, 50, 50, 0, 0},
    {KC_SPC, KC_E, KC_Q, KC_R, KC_F, KC_C, KC_TAB, KC_ESC, 0, 0, KC_UP, KC_DOWN, KC_LEFT, KC_RGHT},
};
static setup_t        game;        // the game in front has its own
static const setup_t *cur = &own;

#define JOB_BUTTON ZS_KEYS // jobs: the driving keys, then the buttons
#define JOBS (ZS_KEYS + ZD_PAD_BUTTONS)
#define JOB(zs) (1UL << ((zs) - ZS_LEFT))

static zd_switch_t sw;
static uint32_t    held; // one bit per job
static bool        right_last;
static zd_wheel_t  wheel;
static float       gas, brake;
static uint8_t     limit = 100;
static uint32_t    limit_at;
static zd_pad_t    pad; // what the PC gets

static void use(const setup_t *s) {
    cur  = s;
    held = 0;
}

void zd_steer_load(void) {
    uint8_t b[ZD_STEER_BLOCK];
    eeprom_read_block(b, (void *)(uintptr_t)ZD_STEER_EEPROM_ADDR, ZD_STEER_BLOCK);
    if (b[0] != 'W' || b[1] != 2) return;
    if (b[ZD_STEER_BLOCK - 1] != zd_steer_sum(b)) {
        zd_blocks_bad |= ZD_BAD_STEER;
        return;
    }
    if (!zd_steer_valid(&b[2]) || !zd_steer_keys_ok(&b[2 + ZS_COUNT], ZD_PAD_BUTTONS)) return;
    memcpy(own.s, &b[2], ZS_COUNT);
    memcpy(own.button, &b[2 + ZS_COUNT], ZD_PAD_BUTTONS);
}

void zd_steer_save(void) {
    uint8_t b[ZD_STEER_BLOCK] = {'W', 2};
    memcpy(&b[2], own.s, ZS_COUNT);
    memcpy(&b[2 + ZS_COUNT], own.button, ZD_PAD_BUTTONS);
    b[ZD_STEER_BLOCK - 1] = zd_steer_sum(b);
    eeprom_update_block(b, (void *)(uintptr_t)ZD_STEER_EEPROM_ADDR, ZD_STEER_BLOCK);
    zd_xpad_refresh(); // the controller was switched on or off: connect to the PC anew
}

bool zd_steer_on(void) {
    return zd_switch_on(&sw);
}

bool zd_steer_wanted(void) {
    return own.s[ZS_PAD];
}

bool zd_steer_present(void) {
    return !zw_output_is_wireless() && zd_xpad_ready();
}

void zd_steer_key(void) {
    zd_switch_key(&sw);
    zd_game_flash(7, zd_steer_on() && zd_steer_present()); // J; red also when no controller is there to steer
}

void zd_steer_app(bool on) {
    zd_switch_app(&sw, on);
}

static bool working(void) {
    return zd_steer_on() && zd_steer_present();
}

bool zd_steer_process(uint16_t keycode, bool pressed) {
    if (keycode == 0 || keycode > 0xFF) return true;
    for (uint8_t job = 0; job < JOBS; job++) {
        if ((job < JOB_BUTTON ? cur->s[ZS_LEFT + job] : cur->button[job - JOB_BUTTON]) != keycode) continue;
        uint32_t bit = 1UL << job;
        if (pressed ? !working() : !(held & bit)) return true; // a key pressed as a letter is also released as one
        if (pressed) {
            held |= bit;
            if (bit & (JOB(ZS_LEFT) | JOB(ZS_RIGHT))) right_last = bit == JOB(ZS_RIGHT);
        } else {
            held &= ~bit;
        }
        return false;
    }
    return true;
}

void zd_steer_task(void) {
    static uint32_t last;
    uint32_t        now = timer_read32(), dt = now - last;
    if (dt == 0) return;
    last = now;
    if (limit != 100 && now - limit_at > 1000) limit = 100;
    zd_pad_t p = {0};
    if (!working()) {
        held  = 0;
        wheel = (zd_wheel_t){0};
        gas = brake = 0;
    } else {
        const uint8_t *s = cur->s;
        bool           l = held & JOB(ZS_LEFT), r = held & JOB(ZS_RIGHT), full = held & JOB(ZS_FULL);
        zd_steer_wheel(&wheel, s, l && r ? (right_last ? 1 : -1) : r - l, held & JOB(ZS_PRECISE), limit, dt);
        gas     = zd_steer_pedal(gas, s, held & JOB(ZS_GAS), full, dt);
        brake   = zd_steer_pedal(brake, s, held & JOB(ZS_BRAKE), full, dt);
        p.wheel = zd_steer_axis(&wheel, s);
        p.gas   = zd_steer_trigger(gas, s);
        p.brake = zd_steer_trigger(brake, s);
        for (uint8_t i = 0; i < ZD_PAD_BUTTONS; i++) {
            if (held & (1UL << (JOB_BUTTON + i))) p.buttons |= zd_pad_bit[i];
        }
    }
    pad = p;
    zd_xpad_task(&pad);
}

bool zd_steer_get(uint8_t sub, uint8_t *out) {
    if (sub == 0) {
        memcpy(out, own.s, ZS_COUNT);
        return true;
    }
    if (sub == 1) {
        out[0] = pad.wheel & 0xFF;
        out[1] = (uint16_t)pad.wheel >> 8;
        out[2] = pad.gas;
        out[3] = pad.brake;
        out[4] = pad.buttons & 0xFF;
        out[5] = pad.buttons >> 8;
        out[6] = zd_steer_on();
        out[7] = zd_steer_present();
        return true;
    }
    if (sub == 2) {
        memcpy(out, own.button, ZD_PAD_BUTTONS);
        return true;
    }
    return false;
}

bool zd_steer_set(uint8_t sub, const uint8_t *in) {
    switch (sub) {
        case 0:
        case 4:
            if (!zd_steer_valid(in)) return false;
            memcpy(sub ? game.s : own.s, in, ZS_COUNT);
            use(sub ? &game : cur);
            return true;
        case 2:
        case 5:
            if (!zd_steer_keys_ok(in, ZD_PAD_BUTTONS)) return false;
            memcpy(sub == 5 ? game.button : own.button, in, ZD_PAD_BUTTONS);
            held = 0;
            return true;
        case 3:
            if (in[0] < 10 || in[0] > 100) return false;
            limit    = in[0];
            limit_at = timer_read32();
            return true;
        case 6:
            use(&own);
            return true;
    }
    return false;
}
