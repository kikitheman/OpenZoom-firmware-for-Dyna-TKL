#pragma once
// Key lights, same timer and DMA channel as firmware/qmk/keyboards/meletrix/zoom_dyna.
#define WS2812_LED_COUNT 4
#define WS2812_PWM_DRIVER PWMD10
#define WS2812_PWM_CHANNEL 1
#define WS2812_PWM_PAL_MODE 3
#define WS2812_PWM_DMA_STREAM AT32_DMA1_STREAM2
#define WS2812_PWM_DMA_CHANNEL 2
#define WS2812_PWM_DMAMUX_ID AT32_DMAMUX_TMR10_OVERFLOW
#define WS2812_TIMING 1250
#define WS2812_T0H 290
#define WS2812_T1H 670
#define WS2812_TRST_US 280
