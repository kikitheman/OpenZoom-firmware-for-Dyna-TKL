// SPDX-License-Identifier: GPL-3.0-or-later
// Run-time tables for QMK's tap dance, combo and key override engines (see zd_extras.h). The tables live in RAM, are
// loaded from a 176-byte EEPROM block at ZD_EXTRAS_EEPROM_ADDR (config.h) and are written only by the PC app's Save.
// Block: 'X', version 1, 8 tap dances (8 B), 8 combos (4 B), 40 reserved bytes (were leader sequences, unused), 8 key overrides (4 B), checksum.
#include "quantum.h"
#include "eeprom.h"
#include "keymap_introspection.h"
#include "action_tapping.h"
#include "zd_extras.h"
#include "zd_blocks.h"

#ifndef ZD_EXTRAS_EEPROM_ADDR
#    error "ZD_EXTRAS_EEPROM_ADDR missing (config.h)"
#endif

#define TD_BYTES 8
#define CB_BYTES 4
#define RES_BYTES 5 // per entry, kept so saved tables stay readable
#define KO_BYTES 4
#define N ZD_X_COUNT
#define BLOCK_BYTES (2 + N * (TD_BYTES + CB_BYTES + RES_BYTES + KO_BYTES) + 1)

static uint8_t td_raw[N][TD_BYTES];
static uint8_t cb_raw[N][CB_BYTES];
static uint8_t res_raw[N][RES_BYTES]; // reserved, written back unchanged
static uint8_t ko_raw[N][KO_BYTES];

static uint16_t rd16(const uint8_t *p) {
    return (uint16_t)(p[0] | (p[1] << 8));
}

// ---- tap dance -------------------------------------------------------------------------------------------------------------
static uint16_t td_sent[N];

static uint16_t td_code(uint8_t idx, uint8_t slot) {
    return rd16(&td_raw[idx][slot * 2]);
}

uint16_t zd_extras_tap_key(uint8_t idx) {
    return td_code(idx, 0);
}

static void td_finished(tap_dance_state_t *state, void *user_data) {
    uint8_t  idx = (uint8_t)(uintptr_t)user_data;
    uint16_t kc  = 0;
    if (state->count == 1) {
        kc = state->pressed ? td_code(idx, 1) : 0;
    } else if (state->count >= 2) {
        kc = state->pressed ? td_code(idx, 3) : td_code(idx, 2);
        if (kc == 0) kc = state->pressed ? td_code(idx, 1) : td_code(idx, 0);
    }
    if (state->count == 1 && kc == 0) kc = td_code(idx, 0); // no hold set: held or tapped, it is the tap key
    td_sent[idx] = kc;
    if (kc) register_code16(kc);
}

static void td_reset(tap_dance_state_t *state, void *user_data) {
    uint8_t idx = (uint8_t)(uintptr_t)user_data;
    if (td_sent[idx]) unregister_code16(td_sent[idx]);
    td_sent[idx] = 0;
}

static tap_dance_action_t td_actions[N];

uint16_t tap_dance_count(void) {
    return N;
}
tap_dance_action_t *tap_dance_get(uint16_t i) {
    return i < N ? &td_actions[i] : NULL;
}

// ---- combos ----------------------------------------------------------------------------------------------------------------
static uint16_t ck[N][3];
static combo_t  cmb[N];
static uint8_t  cmb_n;

// A combo that is held keeps its state in cmb[]. Before the table is written over, let go of what it pressed, the way QMK does.
static void combos_let_go(void) {
    for (uint8_t i = 0; i < cmb_n; i++) {
        if (!cmb[i].active || !cmb[i].keycode) continue;
        keyrecord_t record = {.event = MAKE_COMBOEVENT(false), .keycode = cmb[i].keycode};
#ifndef NO_ACTION_TAPPING
        action_tapping_process(record);
#else
        process_record(&record);
#endif
        cmb[i].active = false;
    }
    if (is_combo_enabled()) { // keys a combo is still holding back refer to the old table: hand them on
        combo_disable();
        combo_enable();
    }
}

static void combos_build(void) {
    cmb_n = 0;
    for (uint8_t i = 0; i < N; i++) {
        const uint8_t *e = cb_raw[i];
        if (e[0] == 0 || e[1] == 0 || e[0] == e[1]) continue;
        ck[cmb_n][0] = e[0];
        ck[cmb_n][1] = e[1];
        ck[cmb_n][2] = COMBO_END;
        cmb[cmb_n]   = (combo_t)COMBO(ck[cmb_n], rd16(&e[2]));
        cmb_n++;
    }
}

uint16_t combo_count(void) {
    return cmb_n;
}
combo_t *combo_get(uint16_t i) {
    return i < cmb_n ? &cmb[i] : NULL;
}

// ---- key overrides ---------------------------------------------------------------------------------------------------------
static key_override_t        kov[N];
static const key_override_t *kop[N];
static uint8_t               kop_n;

static void overrides_build(void) {
    kop_n = 0;
    for (uint8_t i = 0; i < N; i++) {
        const uint8_t *e = ko_raw[i];
        if (e[1] == 0) continue;
        kov[kop_n] = ko_make_basic(e[0], e[1], rd16(&e[2]));
        kop[kop_n] = &kov[kop_n];
        kop_n++;
    }
}

uint16_t key_override_count(void) {
    return kop_n;
}
const key_override_t *key_override_get(uint16_t i) {
    return i < kop_n ? kop[i] : NULL;
}

bool zd_extras_overrides(uint8_t key, uint8_t mods) {
    for (uint8_t i = 0; i < N; i++) {
        const uint8_t *e = ko_raw[i];
        if (e[1] && e[1] == key && (!e[0] || (e[0] & (mods | mods >> 4)))) return true;
    }
    return false;
}

// ---- storage and PC app access ---------------------------------------------------------------------------------------------
static uint8_t sum(const uint8_t *b, uint16_t n) {
    uint8_t s = 0xA7;
    for (uint16_t i = 0; i < n; i++) s = (uint8_t)(s + b[i] * (uint8_t)(i % 251 + 1));
    return s;
}

static void build_all(void) {
    for (uint8_t i = 0; i < N; i++) {
        td_actions[i] = (tap_dance_action_t){.fn = {NULL, td_finished, td_reset, NULL}, .user_data = (void *)(uintptr_t)i};
    }
    combos_build();
    overrides_build();
}

void zd_extras_load(void) {
    uint8_t b[BLOCK_BYTES];
    eeprom_read_block(b, (void *)(uintptr_t)ZD_EXTRAS_EEPROM_ADDR, BLOCK_BYTES);
    if (b[0] == 'X' && b[1] == 1 && b[BLOCK_BYTES - 1] == sum(b, BLOCK_BYTES - 1)) {
        const uint8_t *p = b + 2;
        memcpy(td_raw, p, sizeof td_raw);
        p += sizeof td_raw;
        memcpy(cb_raw, p, sizeof cb_raw);
        p += sizeof cb_raw;
        memcpy(res_raw, p, sizeof res_raw);
        p += sizeof res_raw;
        memcpy(ko_raw, p, sizeof ko_raw);
    } else if (b[0] == 'X' && b[1] == 1) {
        zd_blocks_bad |= ZD_BAD_EXTRAS;
    }
    build_all();
}

void zd_extras_save(void) {
    uint8_t b[BLOCK_BYTES] = {'X', 1};
    uint8_t *p             = b + 2;
    memcpy(p, td_raw, sizeof td_raw);
    p += sizeof td_raw;
    memcpy(p, cb_raw, sizeof cb_raw);
    p += sizeof cb_raw;
    memcpy(p, res_raw, sizeof res_raw);
    p += sizeof res_raw;
    memcpy(p, ko_raw, sizeof ko_raw);
    b[BLOCK_BYTES - 1] = sum(b, BLOCK_BYTES - 1);
    eeprom_update_block(b, (void *)(uintptr_t)ZD_EXTRAS_EEPROM_ADDR, BLOCK_BYTES); // changed bytes only
}

static uint8_t *entry(uint8_t sub, uint8_t *size) {
    uint8_t t = sub >> 4, i = sub & 0x0F;
    if (i >= N) return NULL;
    switch (t) {
        case ZD_X_TAPDANCE: *size = TD_BYTES; return td_raw[i];
        case ZD_X_COMBO: *size = CB_BYTES; return cb_raw[i];
        case ZD_X_OVERRIDE: *size = KO_BYTES; return ko_raw[i];
    }
    return NULL;
}

bool zd_extras_get(uint8_t sub, uint8_t *out) {
    uint8_t size;
    uint8_t *e = entry(sub, &size);
    if (e == NULL) return false;
    memcpy(out, e, size);
    return true;
}

bool zd_extras_set(uint8_t sub, const uint8_t *in) {
    uint8_t size;
    uint8_t *e = entry(sub, &size);
    if (e == NULL) return false;
    // Basic-key fields must be real keys (4..231) or 0 for "unused".
    uint8_t t = sub >> 4;
    if (t == ZD_X_COMBO && ((in[0] && (in[0] < 4 || in[0] > 231)) || (in[1] && (in[1] < 4 || in[1] > 231)))) return false;
    if (t == ZD_X_OVERRIDE && ((in[1] && (in[1] < 4 || in[1] > 231)) || (in[0] & 0xE0))) return false;
    if (memcmp(e, in, size) == 0) return true; // nothing changes: keys that are held stay as they are
    bool overrides = t == ZD_X_OVERRIDE && key_override_is_enabled();
    if (t == ZD_X_COMBO) combos_let_go();
    if (overrides) key_override_off(); // lets go of a replacement that is held, while its entry is still the old one
    memcpy(e, in, size);
    // Only the table that changed: writing the combos anew forgets which one is held. Tap dances read td_raw as they go.
    if (t == ZD_X_COMBO) combos_build();
    if (t == ZD_X_OVERRIDE) overrides_build();
    if (overrides) key_override_on();
    return true;
}
