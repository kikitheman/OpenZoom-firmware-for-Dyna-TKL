// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
// Key lights, same timer and DMA channel as firmware/qmk/keyboards/meletrix/zoom_dyna. Brightness is capped at 15 of 255 in keyboard.json:
// all lights white then take about 190 mA (36 mA each at full). With at most 240 mA for the sensors and 60 mA for the chips that is
// 490 mA, so a basic 500 mA USB port is enough as long as nothing charges. All calculated, not measured.
#define WS2812_PWM_DRIVER PWMD10
#define WS2812_PWM_CHANNEL 1
#define WS2812_PWM_PAL_MODE 3
#define WS2812_PWM_DMA_STREAM AT32_DMA1_STREAM2
#define WS2812_PWM_DMA_CHANNEL 2
#define WS2812_PWM_DMAMUX_ID AT32_DMAMUX_TMR10_OVERFLOW
#define WS2812_T0H 290
#define WS2812_T1H 670

// Settings: the same flash sectors as on the stock board, far above the program.
#define WEAR_LEVELING_EFL_FLASH_SIZE (256 * 1024)
#define WEAR_LEVELING_EFL_FIRST_SECTOR 120
#define WEAR_LEVELING_BACKING_SIZE 8192
#define WEAR_LEVELING_LOGICAL_SIZE 4096

#define LED_POWER_PIN A1      // high: 5 V supply of the lights on
#define CHARGER_1_OFF_PIN A8  // high: charger 1 off
#define PORT_STRONG 819       // 0.66 V on a CC line: above it the port gives 1.5 A or more (USB-C: 0.61 V at most for 500 mA, 0.70 V at least for 1.5 A)
#define PORT_THERE 248        // 0.2 V: below it no port is connected (a 500 mA port gives 0.25 V at least)
#define CHARGING_PIN A0       // low: a charger is working
#define SAVED_MAGIC 0x48      // marks the settings block below as ours
#define VIA_EEPROM_CUSTOM_CONFIG_SIZE 2
#define CHARGER_2_ON_PIN F6   // high: charger 2 on
