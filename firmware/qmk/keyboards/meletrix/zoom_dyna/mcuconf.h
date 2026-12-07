// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once

#include_next <mcuconf.h>

#undef AT32_PWM_USE_TMR10
#define AT32_PWM_USE_TMR10 TRUE // RGB data on PB8

#undef AT32_SERIAL_USE_USART2
#define AT32_SERIAL_USE_USART2 TRUE // radio, PA2/PA3

#undef AT32_SERIAL_USE_UART5
#define AT32_SERIAL_USE_UART5 TRUE // screen, PB6/PB4
