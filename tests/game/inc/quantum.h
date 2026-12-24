// Just enough of QMK for tests/game: what the code calls is recorded, not done.
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#define KC_A 4
#define KC_D 7
#define KC_S 22
#define KC_W 26
#define KC_E 8
#define KC_Q 20
#define KC_R 21
#define KC_F 9
#define KC_C 6
#define KC_TAB 43
#define KC_ESC 41
#define KC_SPC 44
#define KC_RGHT 79
#define KC_LEFT 80
#define KC_DOWN 81
#define KC_UP 82
#define KC_LCTL 0xE0
#define KC_LSFT 0xE1
#define KC_LALT 0xE2
#define KC_LGUI 0xE3
#define KC_RGUI 0xE7
#define QK_KB_0 0x7E00
#define QK_KB_8 (QK_KB_0 + 8)
#define QK_KB_9 (QK_KB_0 + 9)
#define QK_KB_10 (QK_KB_0 + 10)
#define QK_KB_11 (QK_KB_0 + 11)
#define QK_KB_13 (QK_KB_0 + 13)
#define IS_QK_TAP_DANCE(k) ((k) >= 0x5700 && (k) <= 0x57FF)
#define QK_TAP_DANCE_GET_INDEX(k) ((k) & 0xFF)
#define NO_LED 255
#define RGB_MATRIX_MAXIMUM_BRIGHTNESS 128
typedef struct { struct { bool pressed; } event; } keyrecord_t;
extern struct { uint8_t matrix_co[6][16]; } g_led_config;
extern uint32_t now_ms;
extern bool     swap_alt_gui, down[0x10000];
extern int      radio_told, combo_state;
static inline uint32_t timer_read32(void) { return now_ms; }
static inline uint32_t timer_elapsed32(uint32_t t) { return now_ms - t; }
static inline uint16_t keycode_config(uint16_t k) { return swap_alt_gui && k == KC_LALT ? KC_LGUI : swap_alt_gui && k == KC_LGUI ? KC_LALT : k; }
static inline void register_code(uint8_t k) { down[k] = true; }
static inline void unregister_code(uint8_t k) { down[k] = false; }
static inline void register_code16(uint16_t k) { down[k] = true; }
static inline void unregister_code16(uint16_t k) { down[k] = false; }
static inline bool is_caps_word_on(void) { return false; }
static inline void combo_enable(void) { combo_state = 1; }
static inline void combo_disable(void) { combo_state = 0; }
static inline void rgb_matrix_set_color(int i, uint8_t r, uint8_t g, uint8_t b) { (void)i; (void)r; (void)g; (void)b; }
