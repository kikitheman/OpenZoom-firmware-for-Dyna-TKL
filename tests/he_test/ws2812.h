#pragma once
#include <stdint.h>
void ws2812_init(void), ws2812_flush(void), ws2812_set_color(int, uint8_t, uint8_t, uint8_t);
