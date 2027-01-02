// Just enough of QMK for tests/fuzz/fuzz_smart.c.
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
#define MATRIX_ROWS 6
#define MATRIX_COLS 16
#define DYNAMIC_KEYMAP_MACRO_COUNT 16
#define TAPPING_TERM 200
#define TAP_CODE_DELAY 0
#define RGB_MATRIX_MAXIMUM_BRIGHTNESS 200
#define NO_LED 255
#define WEAR_LEVELING_EFL_FIRST_SECTOR 120
typedef uint32_t matrix_row_t;
typedef struct { uint8_t col, row; } keypos_t;
#define KEYEQ(a, b) ((a).col == (b).col && (a).row == (b).row)
typedef enum { TICK_EVENT, KEY_EVENT, ENCODER_EVENT } keyevent_type_t;
typedef struct { keypos_t key; uint16_t time; uint8_t type; bool pressed; } keyevent_t;
typedef struct { uint8_t count; } tap_t;
typedef struct { keyevent_t event; tap_t tap; } keyrecord_t;
#define KC_ENT 0x28
#define KC_ESC 0x29
#define KC_BSPC 0x2A
#define KC_TAB 0x2B
#define IS_QK_MOD_TAP(c) ((c) >= 0x2000 && (c) <= 0x3FFF)
#define IS_QK_LAYER_TAP(c) ((c) >= 0x4000 && (c) <= 0x4FFF)
#define IS_QK_MODS(c) ((c) >= 0x0100 && (c) <= 0x1FFF)
#define IS_QK_MOMENTARY(c) ((c) >= 0x5220 && (c) <= 0x523F)
#define IS_MODIFIER_KEYCODE(c) ((c) >= 0xE0 && (c) <= 0xE7)
#define QK_MOD_TAP_GET_TAP_KEYCODE(c) ((c) & 0xFF)
#define QK_MOD_TAP_GET_MODS(c) (((c) >> 8) & 0x1F)
#define QK_LAYER_TAP_GET_TAP_KEYCODE(c) ((c) & 0xFF)
#define QK_MODS_GET_MODS(c) (((c) >> 8) & 0x1F)
#define QK_MODS_GET_BASIC_KEYCODE(c) ((c) & 0xFF)
#define MOD_LSFT 0x02
#define QK_MACRO 0x7700
uint32_t timer_read32(void);
uint32_t timer_elapsed32(uint32_t t);
#define TIMER_DIFF_16(a, b) ((uint16_t)((a) - (b)))
uint32_t     last_input_activity_elapsed(void);
uint8_t      get_mods(void);
matrix_row_t matrix_get_row(uint8_t row);
void         clear_keyboard(void);
bool         is_flow_tap_key(uint16_t keycode);
bool         rgb_matrix_is_enabled(void);
void         rgb_matrix_enable_noeeprom(void);
void         rgb_matrix_disable_noeeprom(void);
void         rgb_matrix_set_color(int i, uint8_t r, uint8_t g, uint8_t b);
typedef struct { struct { uint8_t x, y; } point[128]; uint8_t matrix_co[MATRIX_ROWS][MATRIX_COLS]; } led_config_t;
extern led_config_t g_led_config;
enum { QK_KB_0 = 0x7E00, QK_KB_1, QK_KB_2, QK_KB_3, QK_KB_4, QK_KB_5, QK_KB_6, QK_KB_7, QK_KB_8, QK_KB_9, QK_KB_10, QK_KB_11, QK_KB_12, QK_KB_13, QK_KB_14, QK_KB_15, QK_KB_16, QK_KB_17, QK_KB_18, QK_KB_19, QK_KB_20, QK_KB_21, QK_KB_22, QK_KB_23, QK_KB_24, QK_KB_25, QK_KB_26, QK_KB_27, QK_KB_28, QK_KB_29, QK_KB_30, QK_KB_31 };
bool zd_shifts_held(void);
