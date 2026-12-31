// Just enough of QMK for tests/layerlight.
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
typedef uint32_t layer_state_t;
typedef struct {
    uint8_t h, s, v;
} hsv_t;
extern layer_state_t layer_state;
extern uint32_t      fake_now;
static inline uint8_t get_highest_layer(layer_state_t s) {
    return s ? 31 - __builtin_clz(s) : 0;
}
static inline uint32_t timer_read32(void) { return fake_now; }
static inline uint32_t timer_elapsed32(uint32_t t) { return fake_now - t; }
layer_state_t layer_state_set_user(layer_state_t s);
layer_state_t layer_state_set_kb(layer_state_t s);
uint8_t       rgb_matrix_get_mode(void);
hsv_t         rgb_matrix_get_hsv(void);
void          rgb_matrix_mode_noeeprom(uint8_t m);
void          rgb_matrix_sethsv_noeeprom(uint8_t h, uint8_t s, uint8_t v);
