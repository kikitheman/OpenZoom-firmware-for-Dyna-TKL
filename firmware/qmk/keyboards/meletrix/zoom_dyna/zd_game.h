// SPDX-License-Identifier: GPL-3.0-or-later
// Game mode (docs/game-mode.md): blocks the Windows key, pauses combos and tap dance, keeps the 2.4 GHz link awake.
// Switched by the ZD_GAME key or by the PC app when a game is in front. State is RAM only; the options are saved.
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include "quantum.h"

enum {
    ZD_GAME_WIN   = 1, // block the Windows key
    ZD_GAME_PLAIN = 2, // pause combos and tap dance
    ZD_GAME_AWAKE = 4, // keep the 2.4 GHz link fully awake
    ZD_GAME_ALL   = 7,
};

// A switch with two hands on it: the PC app follows the program in front, the key overrides it until the app changes its mind.
typedef struct {
    bool    app;
    uint8_t user; // 0 = follow the app, 1 = on, 2 = off
} zd_switch_t;
static inline bool zd_switch_on(const zd_switch_t *s) {
    return s->user ? s->user == 1 : s->app;
}
static inline void zd_switch_key(zd_switch_t *s) {
    s->user = zd_switch_on(s) ? 2 : 1;
}
static inline void zd_switch_app(zd_switch_t *s, bool on) {
    if (on != s->app) s->user = 0;
    s->app = on;
}

// Game mode left on by mistake must not empty the battery: this long without a key the keyboard sleeps as usual.
#define ZD_GAME_AWAKE_MS (60UL * 60UL * 1000UL)

void zd_game_load(void); // start-up, after the EEPROM is up
void zd_game_save(void); // options only
void zd_game_task(void); // housekeeping, every pass
bool zd_game_on(void);
bool zd_game_awake(void); // game mode asks for a fully awake 2.4 GHz link (wireless.c, zoom_dyna.c)
bool zd_game_process(uint16_t keycode, bool pressed); // false = handled here
bool zd_game_blocks_win(void);
void zd_game_key(void);                               // the ZD_GAME key
void zd_game_flash(uint8_t col, bool on);             // key in matrix row 3 lights green (on) or red (off) for half a second
void zd_game_flash_at(uint8_t row, uint8_t col, bool on);
void zd_game_indicators(uint8_t led_min, uint8_t led_max);

// PC app access (VIA custom value id 10):
//   sub 0 get: [game mode on, by app, by key, SOCD choice, steering on, controller present]
//   sub 1 set: [game in front, SOCD 0 own / 1 on / 2 off, steering wanted] (RAM only)
//   sub 2    : [options, ZD_GAME_*] (kept by Save)
bool zd_game_get(uint8_t sub, uint8_t *out);
bool zd_game_set(uint8_t sub, const uint8_t *in);
