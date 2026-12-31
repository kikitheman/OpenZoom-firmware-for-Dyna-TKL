// Just enough of QMK for tests/autocorrect: keys go to a pretended PC, flash is an array.
#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>
enum { KC_NO = 0, KC_A = 4, KC_ENT = 40, KC_ESC, KC_BSPC, KC_TAB, KC_SPC, KC_CAPS = 57, KC_LEFT = 80, KC_KP_ENTER = 88, KC_LCTL = 0xE0, KC_LSFT, KC_LALT, KC_LGUI, KC_RCTL, KC_RSFT, KC_RALT, KC_RGUI };
#define MOD_BIT(k) (1 << ((k) & 7))
#define MOD_MASK_SHIFT 0x22
#define MOD_LSFT 0x02
#define MOD_RALT 0x14
enum { QK_KB_0 = 0x7E00, QK_KB_1, QK_KB_2, QK_KB_8 = 0x7E08, QK_KB_9, QK_KB_10, QK_KB_11, QK_KB_13 = 0x7E0D };
#define QK_REPEAT_KEY 0x7C79
#define QK_ALT_REPEAT_KEY 0x7C7A
#define IS_QK_MODS(k) ((k) >= 0x0100 && (k) <= 0x1FFF)
#define QK_MODS_GET_MODS(k) (((k) >> 8) & 0x1F)
#define QK_MODS_GET_BASIC_KEYCODE(k) ((k) & 0xFF)
#define IS_QK_MOD_TAP(k) ((k) >= 0x2000 && (k) <= 0x3FFF)
#define QK_MOD_TAP_GET_MODS(k) (((k) >> 8) & 0x1F)
#define QK_MOD_TAP_GET_TAP_KEYCODE(k) ((k) & 0xFF)
#define IS_QK_LAYER_TAP(k) ((k) >= 0x4000 && (k) <= 0x4FFF)
#define QK_LAYER_TAP_GET_TAP_KEYCODE(k) ((k) & 0xFF)
#define IS_QK_MOMENTARY(k) ((k) >= 0x5220 && (k) <= 0x523F)
#define IS_CONSUMER_KEYCODE(k) ((k) >= 0xA8 && (k) <= 0xC2)
#define IS_RGB_MATRIX_KEYCODE(k) ((k) >= 0x7840 && (k) <= 0x784F)
typedef struct {
    struct { struct { uint8_t row, col; } key; bool pressed; uint16_t time; } event;
    struct { uint8_t count; } tap;
    uint16_t keycode;
} keyrecord_t;
extern uint32_t now_ms;
static inline uint32_t timer_read32(void) { return now_ms; }
static inline uint32_t timer_elapsed32(uint32_t t) { return now_ms - t; }
uint32_t last_matrix_activity_elapsed(void);
uint8_t  get_mods(void);
uint8_t  get_oneshot_mods(void);
void     set_mods(uint8_t m);
void     clear_mods(void);
void     set_weak_mods(uint8_t m);
void     clear_weak_mods(void);
void     send_keyboard_report(void);
void     register_code(uint8_t k);
void     unregister_code(uint8_t k);
void     process_record(keyrecord_t *r);
bool     is_caps_word_on(void);
typedef struct { bool caps_lock; } led_t;
led_t host_keyboard_led_state(void);
