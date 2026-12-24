#pragma once
extern unsigned char via_area[8];
static inline void via_read_custom_config(void *b, uint32_t at, uint32_t n) { memcpy(b, via_area + at, n); }
static inline void via_update_custom_config(const void *b, uint32_t at, uint32_t n) { memcpy(via_area + at, b, n); }
