#pragma once
#include <stdint.h>
void send_string_with_delay_impl(char (*getter)(void *), void *arg, uint8_t interval);
