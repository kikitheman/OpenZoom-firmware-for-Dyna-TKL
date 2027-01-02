#pragma once
#include <string.h>
extern unsigned char ee[4096];
static inline void eeprom_read_block(void *d, const void *a, size_t n) { memcpy(d, ee + (uintptr_t)a, n); }
static inline void eeprom_update_block(const void *d, void *a, size_t n) { memcpy(ee + (uintptr_t)a, d, n); }
