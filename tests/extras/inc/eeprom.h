#pragma once
#include <stdint.h>
#include <string.h>
extern uint8_t fake_eeprom[4096];
static inline void eeprom_read_block(void *d, const void *a, unsigned n) { memcpy(d, &fake_eeprom[(uintptr_t)a], n); }
static inline void eeprom_update_block(const void *d, void *a, unsigned n) { memcpy(&fake_eeprom[(uintptr_t)a], d, n); }
