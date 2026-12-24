#pragma once
#include_next <mcuconf.h>
#undef AT32_PWM_USE_TMR10
#define AT32_PWM_USE_TMR10 TRUE // key light data on PB8
