// Just enough of QMK for tests/extras/test_extras.c.
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
#define COMBO_END 0
#define MATRIX_ROWS 6
#define MATRIX_COLS 18
#define KEY_EVENT 1
enum { KC_LGUI = 0xE3, KC_RGUI = 0xE7 };
typedef struct { uint8_t type; bool pressed; struct { uint8_t row, col; } key; } keyevent_t;
typedef struct { keyevent_t event; uint16_t keycode; } keyrecord_t;
#define MAKE_COMBOEVENT(p) ((keyevent_t){.type = 2, .pressed = (p)})
typedef struct { const uint16_t *keys; uint16_t keycode; bool disabled, active; uint8_t state; } combo_t;
#define COMBO(ck, ca) {.keys = &(ck)[0], .keycode = (ca)}
typedef struct { uint8_t count; bool pressed; } tap_dance_state_t;
typedef struct { struct { void (*a)(void); void (*f)(tap_dance_state_t *, void *); void (*r)(tap_dance_state_t *, void *); void (*l)(void); } fn; void *user_data; } tap_dance_action_t;
typedef struct { uint8_t mods, trigger; uint16_t replacement; } key_override_t;
#define ko_make_basic(m, t, r) ((key_override_t){(m), (t), (r)})
bool                  key_override_is_enabled(void);
void                  key_override_on(void);
void                  key_override_off(void);
const key_override_t *key_override_get(uint16_t i);
extern uint32_t layer_state;
static inline uint8_t get_highest_layer(uint32_t s) { return s ? 1 : 0; }
void register_code16(uint16_t k);
void unregister_code16(uint16_t k);
void process_record(keyrecord_t *r);
bool is_combo_enabled(void);
void combo_enable(void);
void combo_disable(void);
