// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once

#include_next <mcuconf.h>

#undef AT32_PWM_USE_TMR10
#define AT32_PWM_USE_TMR10 TRUE // RGB data on PB8

#undef AT32_SERIAL_USE_USART2
#define AT32_SERIAL_USE_USART2 TRUE // radio, PA2/PA3

#undef AT32_SERIAL_USE_UART5
#define AT32_SERIAL_USE_UART5 TRUE // screen, PB6/PB4

// The ERTC runs from LICK (zd_sleep.c: it counts the time spent in deep sleep for the screen clock). With the board default
// (NOCLOCK) ChibiOS resets the whole battery powered domain at every start because the clock choice differs
// (hal_lld_battery_powered_domain_init), which threw the ERTC count and its anchor away at any processor reset. Naming LICK
// here keeps the domain; HAL_USE_RTC stays off (zd_sleep.c drives the ERTC itself). LICK is also started at clock set-up so
// the ERTC keeps counting right after a reset instead of from keyboard_post_init.
#undef AT32_LICK_ENABLED
#define AT32_LICK_ENABLED TRUE
#undef AT32_ERTCSEL
#define AT32_ERTCSEL AT32_ERTCSEL_LICK
