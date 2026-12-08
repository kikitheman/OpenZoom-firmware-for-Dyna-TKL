// SPDX-License-Identifier: GPL-3.0-or-later
// SOCD cleaning. Up to four pairs of basic keys (for example A and D, W and S). When both keys of a pair are held, the mode
// (zd_socd_core.h) decides what the host sees. Settings live in a 16-byte EEPROM block at ZD_SOCD_EEPROM_ADDR (config.h):
// 'S', version 1, mode, enabled, 4 x (key a, key b), checksum. Written only by the PC app's Save and by the ZD_SOCD key.
#include "quantum.h"
#include "eeprom.h"
#include "zd_socd.h"
#include "zd_socd_core.h"

#ifndef ZD_SOCD_EEPROM_ADDR
#    error "ZD_SOCD_EEPROM_ADDR missing (config.h)"
#endif

#define SOCD_BYTES 12

typedef struct {
    uint8_t a, b;
    bool    pa, pb; // held on the keyboard
    bool    oa, ob; // registered with the host by us
    uint8_t last;   // 1 = a pressed last, 2 = b pressed last
} pair_t;

static pair_t  pairs[ZD_SOCD_PAIRS];
static uint8_t mode;
static bool    enabled;

static bool active(void) {
    return enabled && mode != ZD_SOCD_OFF;
}

static uint8_t sum(const uint8_t *b) {
    uint8_t s = 0x5C;
    for (uint8_t i = 0; i < SOCD_BYTES - 1; i++) s = (uint8_t)(s + b[i] * (i + 1));
    return s;
}

void zd_socd_load(void) {
    uint8_t b[SOCD_BYTES];
    eeprom_read_block(b, (void *)(uintptr_t)ZD_SOCD_EEPROM_ADDR, SOCD_BYTES);
    if (b[0] != 'S' || b[1] != 1 || b[SOCD_BYTES - 1] != sum(b) || b[2] > ZD_SOCD_FIRST) return;
    mode    = b[2];
    enabled = b[3] != 0;
    for (uint8_t i = 0; i < ZD_SOCD_PAIRS; i++) {
        pairs[i].a = b[4 + 2 * i];
        pairs[i].b = b[5 + 2 * i];
    }
}

void zd_socd_save(void) {
    uint8_t b[SOCD_BYTES] = {'S', 1, mode, enabled ? 1 : 0};
    for (uint8_t i = 0; i < ZD_SOCD_PAIRS; i++) {
        b[4 + 2 * i] = pairs[i].a;
        b[5 + 2 * i] = pairs[i].b;
    }
    b[SOCD_BYTES - 1] = sum(b);
    eeprom_update_block(b, (void *)(uintptr_t)ZD_SOCD_EEPROM_ADDR, SOCD_BYTES); // changed bytes only
}

static void apply(pair_t *p) {
    bool da, db;
    zd_socd_resolve(mode, p->pa, p->pb, p->last, &da, &db);
    if (p->oa && !da) {
        unregister_code(p->a);
        p->oa = false;
    }
    if (p->ob && !db) {
        unregister_code(p->b);
        p->ob = false;
    }
    if (!p->oa && da) {
        register_code(p->a);
        p->oa = true;
    }
    if (!p->ob && db) {
        register_code(p->b);
        p->ob = true;
    }
}

// Let go of everything we registered and forget the held state (cleaning turned off or settings changed).
static void release_all(void) {
    for (uint8_t i = 0; i < ZD_SOCD_PAIRS; i++) {
        if (pairs[i].oa) unregister_code(pairs[i].a);
        if (pairs[i].ob) unregister_code(pairs[i].b);
        pairs[i].oa = pairs[i].ob = pairs[i].pa = pairs[i].pb = false;
        pairs[i].last = 0;
    }
}

bool zd_socd_process(uint16_t keycode, bool pressed) {
    // Caps Word must see the key itself (it adds Shift to letters), so cleaning pauses while it is on.
    if (!active() || keycode > 0xFF || is_caps_word_on()) return true;
    for (uint8_t i = 0; i < ZD_SOCD_PAIRS; i++) {
        pair_t *p = &pairs[i];
        if (p->a == 0 || p->b == 0 || p->a == p->b) continue;
        if (keycode == p->a) {
            p->pa = pressed;
            if (pressed) p->last = 1;
        } else if (keycode == p->b) {
            p->pb = pressed;
            if (pressed) p->last = 2;
        } else {
            continue;
        }
        apply(p);
        return false;
    }
    return true;
}

void zd_socd_toggle(void) {
    release_all();
    enabled = !enabled;
    zd_socd_save();
}

static bool valid_key(uint8_t k) {
    return k == 0 || (k >= KC_A && k <= KC_RGUI);
}

bool zd_socd_get(uint8_t sub, uint8_t *out) {
    if (sub == 0) {
        out[0] = mode;
        out[1] = enabled ? 1 : 0;
        return true;
    }
    if (sub >= 1 && sub <= ZD_SOCD_PAIRS) {
        out[0] = pairs[sub - 1].a;
        out[1] = pairs[sub - 1].b;
        return true;
    }
    return false;
}

bool zd_socd_set(uint8_t sub, const uint8_t *in) {
    if (sub == 0) {
        if (in[0] > ZD_SOCD_FIRST) return false;
        release_all();
        mode    = in[0];
        enabled = in[1] != 0;
        return true;
    }
    if (sub >= 1 && sub <= ZD_SOCD_PAIRS) {
        if (!valid_key(in[0]) || !valid_key(in[1])) return false;
        release_all();
        pairs[sub - 1].a = in[0];
        pairs[sub - 1].b = in[1];
        return true;
    }
    return false;
}
