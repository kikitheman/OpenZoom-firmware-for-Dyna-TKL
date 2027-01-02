#pragma once
#include <stdint.h>
uint16_t dynamic_keymap_get_keycode(uint8_t layer, uint8_t row, uint8_t col);
uint16_t dynamic_keymap_macro_get_buffer_size(void);
void     dynamic_keymap_macro_get_buffer(uint16_t offset, uint16_t size, uint8_t *data);
void     dynamic_keymap_macro_set_buffer(uint16_t offset, uint16_t size, uint8_t *data);
