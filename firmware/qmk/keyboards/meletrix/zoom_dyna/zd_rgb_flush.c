// SPDX-License-Identifier: GPL-2.0-or-later
// Skip the RGB frame conversion when no LED colour changed (docs/latency-wireless-and-wake.md, item J2).
//
// QMK's PWM WS2812 driver keeps one DMA transfer running in a loop over a frame buffer in RAM. ws2812_flush() only
// converts the 100 LED colours (ws2812_leds, 3 bytes each) into that buffer, bit by bit: about 2,400 stores, done in
// the main loop once per rendered frame (about every 16 ms). It does not wait for the DMA. With a static effect
// (solid colour, per-key colours) almost every frame is identical to the last one, so the conversion is wasted time
// that lengthens one main-loop pass in sixty or so. The DMA keeps sending the unchanged buffer, so the LEDs are
// refreshed all the same (also after the LED supply was switched off and on again).
//
// Linked with -Wl,--wrap=ws2812_flush (rules.mk). ZD_RGB_FLUSH_SKIP 0 = always convert, as before.
#include <string.h>
#include "quantum.h"
#include "ws2812.h"
#include "zd_trace.h"

#ifndef ZD_RGB_FLUSH_SKIP
#    define ZD_RGB_FLUSH_SKIP 1
#endif

extern ws2812_led_t ws2812_leds[WS2812_LED_COUNT]; // defined in the PWM driver
void                __real_ws2812_flush(void);

void __wrap_ws2812_flush(void) {
    uint32_t t0 = zd_cyc();
#if ZD_RGB_FLUSH_SKIP
    static ws2812_led_t last[WS2812_LED_COUNT];
    static bool         have_last;
    if (have_last && memcmp(last, ws2812_leds, sizeof(last)) == 0) {
        zd_stall_since(ZD_STALL_FLUSH, t0);
        return;
    }
    memcpy(last, ws2812_leds, sizeof(last));
    have_last = true;
#endif
    __real_ws2812_flush();
    zd_stall_since(ZD_STALL_FLUSH, t0);
}
