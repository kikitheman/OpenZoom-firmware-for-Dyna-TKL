// SPDX-License-Identifier: GPL-3.0-or-later
// SOCD cleaning. Up to four pairs of basic keys (for example A and D, W and S). When both keys of a pair are held, the mode
// (zd_socd_core.h) decides what the host sees. Settings live in a 16-byte EEPROM block at ZD_SOCD_EEPROM_ADDR (config.h):
// see zd_socd_core.h (13 bytes: 'S', version, mode, enabled, 4 x (key a, key b), checksum). Written only by the PC app's Save and by the ZD_SOCD key.
#include "quantum.h"
#include "eeprom.h"
#include "zd_socd.h"
#include "zd_socd_core.h"
#include "zd_game.h"
#include "zd_blocks.h"

#ifndef ZD_SOCD_EEPROM_ADDR
#    error "ZD_SOCD_EEPROM_ADDR missing (config.h)"
#endif

typedef struct {
    uint8_t a, b;
    bool    pa, pb; // held on the keyboard
    bool    oa, ob; // registered with the host by us
    uint8_t last;   // 1 = a pressed last, 2 = b pressed last
} pair_t;

static pair_t  pairs[ZD_SOCD_PAIRS];
static uint8_t mode;
static bool    enabled;
static uint8_t forced; // 1 on, 2 off, 0 = as set

bool zd_socd_active(void) {
    return forced ? forced == 1 : enabled && mode != ZD_SOCD_OFF;
}

// Never set up: the SOCD key and "On in this game" would be on without any key to work on. Then it is A/D and W/S, last key wins.
// Version 1.1.0 saved the empty state along with other settings, and its SOCD key switched that on without any effect: off now.
static void set_up(void) {
    if (mode == ZD_SOCD_OFF) {
        for (uint8_t i = 0; i < ZD_SOCD_PAIRS; i++) {
            if (pairs[i].a || pairs[i].b) return;
        }
        mode       = ZD_SOCD_LAST;
        enabled    = false;
        pairs[0].a = KC_A;
        pairs[0].b = KC_D;
        pairs[1].a = KC_W;
        pairs[1].b = KC_S;
    }
}

void zd_socd_load(void) {
    uint8_t b[ZD_SOCD_BLOCK], keys[2 * ZD_SOCD_PAIRS];
    eeprom_read_block(b, (void *)(uintptr_t)ZD_SOCD_EEPROM_ADDR, ZD_SOCD_BLOCK);
    if (zd_socd_unpack(b, &mode, &enabled, keys)) {
        for (uint8_t i = 0; i < ZD_SOCD_PAIRS; i++) {
            pairs[i].a = keys[2 * i];
            pairs[i].b = keys[2 * i + 1];
        }
    } else if (b[0] == 'S' && (b[1] == 1 || b[1] == 2)) {
        zd_blocks_bad |= ZD_BAD_SOCD;
    }
    set_up();
}

void zd_socd_save(void) {
    uint8_t b[ZD_SOCD_BLOCK] = {'S', 2, mode, enabled ? 1 : 0};
    for (uint8_t i = 0; i < ZD_SOCD_PAIRS; i++) {
        b[4 + 2 * i] = pairs[i].a;
        b[5 + 2 * i] = pairs[i].b;
    }
    b[ZD_SOCD_BLOCK - 1] = zd_socd_sum(b, ZD_SOCD_BLOCK - 1);
    eeprom_update_block(b, (void *)(uintptr_t)ZD_SOCD_EEPROM_ADDR, ZD_SOCD_BLOCK); // changed bytes only
}

static void apply(pair_t *p) {
    bool da, db;
    zd_socd_resolve(forced && mode == ZD_SOCD_OFF ? ZD_SOCD_LAST : mode, p->pa, p->pb, p->last, &da, &db);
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
    // Only presses: what was pressed as a cleaned key is also released as one, else its pair would count it as held from then on.
    if (keycode > 0xFF || (pressed && (!zd_socd_active() || is_caps_word_on()))) return true;
    if (pressed && (keycode == KC_LGUI || keycode == KC_RGUI) && zd_game_blocks_win()) return true; // game mode decides about the Windows key
    for (uint8_t i = 0; i < ZD_SOCD_PAIRS; i++) {
        pair_t *p = &pairs[i];
        if (p->a == 0 || p->b == 0 || p->a == p->b) continue;
        if (!pressed && !(keycode == p->a ? p->pa : keycode == p->b && p->pb)) continue; // pressed before cleaning came on: QMK has to release it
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

void zd_socd_force(uint8_t choice) {
    if (choice == forced) return;
    release_all();
    forced = choice;
}

uint8_t zd_socd_forced(void) {
    return forced;
}

void zd_socd_toggle(void) {
    release_all();
    if (forced) { // a game's own choice is in force: flip that, not the saved setting
        forced = forced == 1 ? 2 : 1;
        return;
    }
    set_up(); // settings restored from an old backup may be empty
    if (mode == ZD_SOCD_OFF) { // on, but without an effect
        mode    = ZD_SOCD_LAST;
        enabled = false;
    }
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
