// Just enough of QMK for tests/keep/test_keep.c.
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
enum { KC_MUTE = 1, KC_MNXT, KC_MPRV, KC_MPLY, QK_MACRO_0 = 100, QK_MACRO_31 = 131 };
enum { QK_KB_0 = 200, QK_KB_1, QK_KB_2, QK_KB_3, QK_KB_4, QK_KB_5, QK_KB_6, QK_KB_7, QK_KB_8, QK_KB_9, QK_KB_10, QK_KB_11, QK_KB_12, QK_KB_13, QK_KB_14, QK_KB_15, QK_KB_16, QK_KB_17, QK_KB_18, QK_KB_19, QK_KB_20, QK_KB_21, QK_KB_22, QK_KB_23, QK_KB_24, QK_KB_25, QK_KB_26, QK_KB_27, QK_KB_28, QK_KB_29, QK_KB_30, QK_KB_31 };

uint32_t timer_read32(void);
static inline uint32_t timer_elapsed32(uint32_t t) { return timer_read32() - t; }
static inline uint32_t last_input_activity_elapsed(void) { return 100000; }
