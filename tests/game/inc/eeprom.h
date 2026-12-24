#pragma once
#include <string.h>
extern unsigned char ee[4096];
static inline void eeprom_read_block(void *to, const void *from, size_t n) { memcpy(to, ee + (size_t)from, n); }
static inline void eeprom_update_block(const void *from, void *to, size_t n) { memcpy(ee + (size_t)to, from, n); }
