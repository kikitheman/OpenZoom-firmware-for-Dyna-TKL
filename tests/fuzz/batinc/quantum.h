// Just enough of QMK for tests/fuzz/fuzz_batlog.c.
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
#define WEAR_LEVELING_EFL_FIRST_SECTOR 120
uint32_t timer_read32(void);
uint32_t timer_elapsed32(uint32_t t);
uint32_t last_input_activity_elapsed(void);
bool     rgb_matrix_is_enabled(void);
enum { QK_KB_0 = 0x7E00, QK_KB_1, QK_KB_2, QK_KB_3, QK_KB_4, QK_KB_5, QK_KB_6, QK_KB_7, QK_KB_8, QK_KB_9, QK_KB_10, QK_KB_11, QK_KB_12, QK_KB_13, QK_KB_14, QK_KB_15, QK_KB_16, QK_KB_17, QK_KB_18 };
typedef struct { int unused; } keyrecord_t;
