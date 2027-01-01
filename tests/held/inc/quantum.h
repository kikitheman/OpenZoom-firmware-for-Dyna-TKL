#pragma once
#include <stdbool.h>
#include <stdint.h>
#define MATRIX_ROWS 2
#define MATRIX_COLS 8
typedef uint8_t matrix_row_t;
typedef struct { uint8_t col, row; } keypos_t;
typedef enum { KEY_EVENT = 1 } keyevent_type_t;
typedef struct { keypos_t key; keyevent_type_t type; bool pressed; } keyevent_t;
typedef struct { keyevent_t event; } keyrecord_t;
enum { KC_A = 0x04, KC_LCTL = 0xE0, KC_LSFT, KC_LALT, KC_LGUI, KC_RCTL, KC_RSFT, KC_RALT, KC_RGUI };
#define MOD_BIT(c) (1u << ((c) & 7))
uint32_t     timer_read32(void);
matrix_row_t matrix_get_row(uint8_t row);
uint16_t     keycode_config(uint16_t code);
uint16_t     keymap_key_to_keycode(uint8_t layer, keypos_t key);
uint8_t      read_source_layers_cache(keypos_t key);
uint8_t      get_mods(void);
void         add_mods(uint8_t m);
void         del_mods(uint8_t m);
void         send_keyboard_report(void);
