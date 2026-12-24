// Stand-in for QMK's via.h. The numbers are the ones of the real file.
#pragma once
#include <stdint.h>
enum { id_custom_set_value = 0x07, id_custom_get_value = 0x08, id_custom_save = 0x09, id_unhandled = 0xFF, id_custom_channel = 0 };
void via_read_custom_config(void *, uint32_t, uint32_t), via_update_custom_config(const void *, uint32_t, uint32_t);
void via_custom_value_command_kb(uint8_t *, uint8_t);
