// SPDX-License-Identifier: GPL-3.0-or-later
// Tap dance, combos and key overrides, set from the PC app (Keyboard > Advanced keys) instead of at compile time.
// QMK's own engines do the work; this file only fills their tables from a block in the keyboard's EEPROM.
#pragma once
#include <stdbool.h>
#include <stdint.h>

enum { ZD_X_TAPDANCE = 0, ZD_X_COMBO = 1, ZD_X_OVERRIDE = 3 }; // 2 was leader sequences (removed)
#define ZD_X_COUNT 8 // entries per table

void zd_extras_load(void); // once at start-up
void zd_extras_save(void);

// PC app access (VIA custom value id 6). sub = (table << 4) | index; the entry bytes follow (little endian keycodes):
//   tap dance : tap, hold, double tap, tap then hold            (4 x u16 = 8 bytes)
//   combo     : key a, key b (basic keys), result u16           (4 bytes)
//   override  : trigger mods (bit 0 Ctrl, 1 Shift, 2 Alt, 3 GUI; +0x10 right side), trigger key (basic), replacement u16 (4 bytes)
// An entry that is all zero is unused. Return false for a bad table, index or value.
uint16_t zd_extras_tap_key(uint8_t index); // what a single tap of tap dance `index` sends (game mode)
bool zd_extras_overrides(uint8_t key, uint8_t mods); // a key override may change this key with these modifiers
bool zd_extras_get(uint8_t sub, uint8_t *out);
bool zd_extras_set(uint8_t sub, const uint8_t *in);
