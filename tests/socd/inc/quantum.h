// Just enough of QMK for tests/socd/test_socd_keys.c.
#pragma once
#include <stdbool.h>
#include <stdint.h>
enum { KC_A = 4, KC_D = 7, KC_S = 22, KC_W = 26, KC_LGUI = 0xE3, KC_RGUI = 0xE7 };
void register_code(uint8_t k);
void unregister_code(uint8_t k);
bool is_caps_word_on(void);
