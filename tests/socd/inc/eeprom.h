#pragma once
#include <stdint.h>
static inline void eeprom_read_block(void *d, const void *a, unsigned n) { for (unsigned i = 0; i < n; i++) ((uint8_t *)d)[i] = 0; (void)a; (void)n; }
static inline void eeprom_update_block(const void *d, void *a, unsigned n) { (void)d; (void)a; (void)n; }
