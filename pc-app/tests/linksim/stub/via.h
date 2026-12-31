#pragma once
#include "quantum.h"
void raw_hid_send(uint8_t *data, uint8_t length);
bool via_command_kb(uint8_t *data, uint8_t length);
enum { id_custom_set_value = 0x07, id_custom_get_value = 0x08, id_custom_save = 0x09, id_qmk_rgb_matrix_channel = 3 }; // as in QMK
