#pragma once
#include <stdbool.h>
#include <stdint.h>
#define RGB_MATRIX_MAXIMUM_BRIGHTNESS 50
#define scale8(i, s) ((uint8_t)(((uint16_t)(i) * (1 + (uint16_t)(s))) >> 8))
void rgb_matrix_sethsv_noeeprom(uint8_t h, uint8_t s, uint8_t v);
void rgb_matrix_mode_noeeprom(uint8_t m);
void rgb_matrix_enable_noeeprom(void);
void rgb_matrix_disable_noeeprom(void);
