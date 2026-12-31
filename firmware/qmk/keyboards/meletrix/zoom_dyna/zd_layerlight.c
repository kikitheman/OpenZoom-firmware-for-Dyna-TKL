// SPDX-License-Identifier: GPL-3.0-or-later
// Lighting per layer, see zd_layerlight.h.
#include "zd_layerlight.h"
#include "eeprom.h"
#include "zd_blocks.h"

#ifndef ZD_LAYERLIGHT_EEPROM_ADDR
#    error "ZD_LAYERLIGHT_EEPROM_ADDR missing (config.h)"
#endif

#define LL_BYTES 20 // 'L', version 1, 3 x [on, effect, hue, sat, val], checksum, 1 spare

typedef struct {
    uint8_t on, effect, h, s, v;
} entry_t;

static entry_t ent[ZD_LAYERLIGHT_LAYERS];

static uint8_t sum(const uint8_t *b) {
    uint8_t x = 0x4C;
    for (uint8_t i = 0; i < LL_BYTES - 2; i++) x = (uint8_t)(x + b[i] * (uint8_t)(i + 1));
    return x;
}

void zd_layerlight_load(void) {
    uint8_t b[LL_BYTES];
    eeprom_read_block(b, (void *)(uintptr_t)ZD_LAYERLIGHT_EEPROM_ADDR, LL_BYTES);
    if (b[0] != 'L' || b[1] != 1) return;
    if (b[LL_BYTES - 2] != sum(b)) {
        zd_blocks_bad |= ZD_BAD_LAYERLIGHT;
        return;
    }
    for (uint8_t i = 0; i < ZD_LAYERLIGHT_LAYERS; i++) {
        const uint8_t *p = &b[2 + 5 * i];
        ent[i] = (entry_t){p[0] != 0, p[1], p[2], p[3], p[4]};
    }
}

void zd_layerlight_save(void) {
    uint8_t b[LL_BYTES] = {'L', 1};
    for (uint8_t i = 0; i < ZD_LAYERLIGHT_LAYERS; i++) {
        uint8_t *p = &b[2 + 5 * i];
        p[0] = ent[i].on ? 1 : 0;
        p[1] = ent[i].effect;
        p[2] = ent[i].h;
        p[3] = ent[i].s;
        p[4] = ent[i].v;
    }
    b[LL_BYTES - 2] = sum(b);
    eeprom_update_block(b, (void *)(uintptr_t)ZD_LAYERLIGHT_EEPROM_ADDR, LL_BYTES); // changed bytes only
}

uint8_t zd_layerlight_pick(uint8_t highest_layer, const bool *on) {
    return (highest_layer >= 1 && highest_layer <= ZD_LAYERLIGHT_LAYERS && on[highest_layer - 1]) ? highest_layer : 0;
}

// What the lighting was before a layer took it over; valid while `shown` != 0.
static uint8_t shown;
static uint8_t base_mode;
static hsv_t   base_hsv;

static void show(uint8_t layer) {
    if (layer == shown) return;
    if (layer == 0) { // back to the user's own lighting
        rgb_matrix_mode_noeeprom(base_mode);
        rgb_matrix_sethsv_noeeprom(base_hsv.h, base_hsv.s, base_hsv.v);
        shown = 0;
        return;
    }
    if (shown == 0) { // first takeover: remember the base
        base_mode = rgb_matrix_get_mode();
        base_hsv  = rgb_matrix_get_hsv();
    }
    const entry_t *e = &ent[layer - 1];
    rgb_matrix_mode_noeeprom(e->effect);
    rgb_matrix_sethsv_noeeprom(e->h, e->s, e->v);
    shown = layer;
}

static uint32_t lent_at; // 0 = not

void zd_layerlight_own(bool for_app) {
    if (shown == 0 && !lent_at) return;
    show(0);
    lent_at = for_app ? timer_read32() | 1 : 0;
}

void zd_layerlight_task(void) {
    if (!lent_at || timer_elapsed32(lent_at) < 1000) return;
    lent_at = 0;
    layer_state_set_kb(layer_state);
}

layer_state_t layer_state_set_kb(layer_state_t state) {
    state = layer_state_set_user(state);
    bool on[ZD_LAYERLIGHT_LAYERS];
    for (uint8_t i = 0; i < ZD_LAYERLIGHT_LAYERS; i++) on[i] = ent[i].on;
    show(zd_layerlight_pick(get_highest_layer(state), on));
    return state;
}

bool zd_layerlight_get(uint8_t sub, uint8_t *out) {
    if (sub == 0) {
        uint8_t n = 0;
        for (uint8_t i = 0; i < ZD_LAYERLIGHT_LAYERS; i++) n += ent[i].on != 0;
        out[0] = n;
        return true;
    }
    if (sub > ZD_LAYERLIGHT_LAYERS) return false;
    const entry_t *e = &ent[sub - 1];
    out[0] = e->on;
    out[1] = e->effect;
    out[2] = e->h;
    out[3] = e->s;
    out[4] = e->v;
    return true;
}

bool zd_layerlight_set(uint8_t sub, const uint8_t *in) {
    if (sub == 0) {
        for (uint8_t i = 0; i < ZD_LAYERLIGHT_LAYERS; i++) ent[i].on = 0;
        layer_state_set_kb(layer_state); // a layer that was showing its lighting gives it back now
        return true;
    }
    if (sub > ZD_LAYERLIGHT_LAYERS) return false;
    ent[sub - 1] = (entry_t){in[0] != 0, in[1], in[2], in[3], in[4]};
    if (shown == sub) shown = 0xFF; // edited while shown: 0xFF forces show() to apply the new values and keeps the saved base
    layer_state_set_kb(layer_state);
    return true;
}
