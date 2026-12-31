// SPDX-License-Identifier: GPL-3.0-or-later
// Per-program key replacements, see zd_appmap.h.
#include "zd_appmap.h"
#include "quantum.h"
#include "zd_game.h"

typedef struct {
    uint8_t  row; // 0xFF = unused
    uint8_t  col;
    uint16_t kc;
} entry_t;

typedef struct {
    bool     used;
    uint8_t  row, col;
    uint16_t kc; // what was pressed, so the release matches even if the table changes while the key is held
} held_t;

#define HELD_MAX 8

static entry_t map[ZD_APPMAP_MAX];
static held_t  held[HELD_MAX];
static bool    inited;

static void init_once(void) {
    if (inited) return;
    inited = true;
    for (uint8_t i = 0; i < ZD_APPMAP_MAX; i++) map[i].row = 0xFF;
}

bool zd_appmap_process(keyrecord_t *record) {
    if (record->event.type != KEY_EVENT) return false;
    uint8_t row = record->event.key.row, col = record->event.key.col;
    if (!record->event.pressed) {
        // A release is always paired with the press that was replaced, whatever the table says now.
        for (uint8_t i = 0; i < HELD_MAX; i++) {
            if (held[i].used && held[i].row == row && held[i].col == col) {
                held[i].used = false;
                unregister_code16(held[i].kc);
                return true;
            }
        }
        return false;
    }
    if (!inited) return false;
    // Only on the base layer: Fn and its layers keep their own keys.
    if (get_highest_layer(layer_state) != 0) return false;
    for (uint8_t i = 0; i < ZD_APPMAP_MAX; i++) {
        if (map[i].row != row || map[i].col != col) continue;
        uint16_t basic = map[i].kc & 0xFF;
        if (zd_game_blocks_win() && map[i].kc <= 0x1FFF && (basic == KC_LGUI || basic == KC_RGUI || (map[i].kc & 0x0800))) return true; // no Windows key in a game
        for (uint8_t h = 0; h < HELD_MAX; h++) {
            if (!held[h].used) {
                held[h] = (held_t){true, row, col, map[i].kc};
                register_code16(map[i].kc);
                return true;
            }
        }
        return false; // 8 replaced keys already held: let the key work normally
    }
    return false;
}

bool zd_appmap_replaces(const keyrecord_t *record) {
    if (!inited || record->event.type != KEY_EVENT || get_highest_layer(layer_state) != 0) return false;
    for (uint8_t i = 0; i < ZD_APPMAP_MAX; i++) {
        if (map[i].row == record->event.key.row && map[i].col == record->event.key.col) return true;
    }
    return false;
}

bool zd_appmap_get(uint8_t sub, uint8_t *out) {
    init_once();
    if (sub == 0) {
        uint8_t n = 0;
        for (uint8_t i = 0; i < ZD_APPMAP_MAX; i++) n += map[i].row != 0xFF;
        out[0] = n;
        return true;
    }
    if (sub > ZD_APPMAP_MAX) return false;
    out[0] = map[sub - 1].row;
    out[1] = map[sub - 1].col;
    out[2] = map[sub - 1].kc & 0xFF;
    out[3] = map[sub - 1].kc >> 8;
    return true;
}

bool zd_appmap_set(uint8_t sub, const uint8_t *in) {
    init_once();
    if (sub == 0) {
        for (uint8_t i = 0; i < ZD_APPMAP_MAX; i++) map[i].row = 0xFF;
        return true;
    }
    if (sub > ZD_APPMAP_MAX) return false;
    if (in[0] != 0xFF && (in[0] >= MATRIX_ROWS || in[1] >= MATRIX_COLS)) return false;
    map[sub - 1].row = in[0];
    map[sub - 1].col = in[1];
    map[sub - 1].kc  = (uint16_t)(in[2] | (in[3] << 8));
    return true;
}
