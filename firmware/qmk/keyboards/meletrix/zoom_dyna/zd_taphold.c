// SPDX-License-Identifier: GPL-3.0-or-later
// Self-tuning Mod-Tap, see zd_taphold.h and zd_taphold_core.h. QMK asks for the times through get_tapping_term() and friends.
#include "quantum.h"
#include "zd_health.h"
#include "zd_smart.h"
#include "zd_taphold.h"
#include "zd_taphold_core.h"

_Static_assert(ZD_TH_BYTES == ZT_KEYS * ZT_CELL, "room in flash");

#define FIX_MS 1000 // Backspace this soon after a decision is a correction
#define FLOW_MS 100 // in the middle of fast typing a press is a tap at once

static zt_key_t key[ZT_KEYS];

// The presses going on now, one per key.
static struct {
    uint16_t at, inside; // press; ms until another key was pressed and released inside, 0 = none yet
    keypos_t other;      // the first key pressed inside
    bool     down, others, decided, held;
} now_[ZT_KEYS];

// The last decision that had another key with it.
static struct {
    uint32_t at;
    uint16_t ms;
    uint8_t  key; // 0xFF = none
    bool     held;
} last = {.key = 0xFF};

static uint8_t find(uint16_t code, bool make) {
    if (!IS_QK_MOD_TAP(code) && !IS_QK_LAYER_TAP(code)) return 0xFF;
    uint8_t spare = 0xFF;
    for (uint8_t i = 0; i < ZT_KEYS; i++) {
        if (key[i].code == code) return i;
        if (!key[i].code && spare == 0xFF) spare = i;
    }
    if (!make) return 0xFF;
    if (spare == 0xFF) { // full: the least used one goes
        spare = 0;
        for (uint8_t i = 1; i < ZT_KEYS; i++)
            if ((uint32_t)key[i].taps + key[i].holds < (uint32_t)key[spare].taps + key[spare].holds) spare = i;
    }
    zt_new(&key[spare], code);
    now_[spare].down = false;
    if (last.key == spare) last.key = 0xFF;
    return spare;
}

void zd_taphold_restore(const uint8_t *in) {
    for (uint8_t i = 0; i < ZT_KEYS; i++, in += ZT_CELL) {
        if (in[0] | in[1]) zt_unpack(&key[i], in);
    }
}

void zd_taphold_store(uint8_t *out) {
    for (uint8_t i = 0; i < ZT_KEYS; i++) zt_pack(&key[i], out + i * ZT_CELL);
}

void zd_taphold_forget(void) {
    memset(key, 0, sizeof key);
    memset(now_, 0, sizeof now_);
    last.key = 0xFF;
    zd_health_changed(true); // or the next start brings it back from flash
}

static void released(uint8_t i, uint16_t ms) {
    now_[i].down = false;
    if (!now_[i].decided) return;
    zt_key_t *k = &key[i];
    zd_health_changed(false); // saved also when switch health does not count
    if (now_[i].held) {
        zt_count(k, &k->holds);
        if (now_[i].inside) zt_hold(k, now_[i].inside, 16);
        else if (!now_[i].others && ms < zt_term(k) + 100) { // "held" a moment and nothing done with it: a slow tap
            zt_count(k, &k->misses);
            zt_tap(k, ms, 16);
        }
    } else {
        zt_count(k, &k->taps);
        if (ms < 400) zt_tap(k, ms, 16); // longer: a tap decided by fast typing, then left down
    }
    if (now_[i].others) {
        last.key  = i;
        last.at   = timer_read32();
        last.ms   = now_[i].inside ? now_[i].inside : ms;
        last.held = now_[i].held;
    }
}

void zd_taphold_event(uint16_t keycode, keyrecord_t *record) {
    if (!zd_smart.tap || record->event.type != KEY_EVENT) return;
    keypos_t pos     = record->event.key;
    bool     pressed = record->event.pressed;
    uint8_t  mine    = find(keycode, pressed);
    for (uint8_t i = 0; i < ZT_KEYS; i++) {
        if (!now_[i].down || i == mine) continue;
        if (pressed && !now_[i].others) {
            now_[i].others = true;
            now_[i].other  = pos;
        } else if (!pressed && now_[i].others && !now_[i].inside && KEYEQ(now_[i].other, pos)) {
            now_[i].inside = TIMER_DIFF_16(record->event.time, now_[i].at) | 1;
        }
    }
    if (pressed && keycode == KC_BSPC && last.key != 0xFF) {
        if (timer_elapsed32(last.at) < FIX_MS) {
            zt_key_t *k = &key[last.key];
            zt_count(k, &k->misses);
            if (last.held) zt_tap(k, last.ms, 24); // the other pattern takes it, more carefully: it may have been a plain typo
            else zt_hold(k, last.ms, 24);
        }
        last.key = 0xFF;
    }
    if (mine != 0xFF && pressed) {
        memset(&now_[mine], 0, sizeof now_[mine]);
        now_[mine].down = true;
        now_[mine].at   = record->event.time;
    }
}

void zd_taphold_decided(uint16_t keycode, keyrecord_t *record) {
    uint8_t i = zd_smart.tap ? find(keycode, false) : 0xFF;
    if (i == 0xFF || !now_[i].down) return;
    if (record->event.pressed) {
        now_[i].decided = true;
        now_[i].held    = record->tap.count == 0;
    } else {
        released(i, TIMER_DIFF_16(record->event.time, now_[i].at));
    }
}

bool zd_taphold_get(uint8_t index, uint8_t *out) {
    if (index >= ZT_KEYS) return false;
    memset(out, 0, 16);
    if (!key[index].code) return true;
    zt_pack(&key[index], out);
    uint16_t a = zt_term(&key[index]), b = zt_nested(&key[index]);
    out[12]    = a;
    out[13]    = a >> 8;
    out[14]    = b;
    out[15]    = b >> 8;
    return true;
}

// ---------------------------------------------------------------- asked by QMK (quantum/action_tapping.c)

uint16_t get_tapping_term(uint16_t keycode, keyrecord_t *record) {
    uint8_t i = zd_smart.tap ? find(keycode, false) : 0xFF;
    return i == 0xFF ? TAPPING_TERM : zt_term(&key[i]);
}

// Asked when another key was pressed and released while this one is down and undecided.
bool get_permissive_hold(uint16_t keycode, keyrecord_t *record) {
    uint8_t i = zd_smart.tap ? find(keycode, false) : 0xFF;
    return i != 0xFF && now_[i].inside >= zt_nested(&key[i]);
}

uint16_t get_flow_tap_term(uint16_t keycode, keyrecord_t *record, uint16_t prev_keycode) {
    if (!zd_smart.tap || !is_flow_tap_key(keycode) || !is_flow_tap_key(prev_keycode)) return 0;
    if (IS_QK_MOD_TAP(keycode) && (QK_MOD_TAP_GET_MODS(keycode) & MOD_LSFT)) return 0; // a capital may follow a letter at once
    return FLOW_MS;
}
