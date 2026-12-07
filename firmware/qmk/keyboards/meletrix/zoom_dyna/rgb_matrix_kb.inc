// SPDX-License-Identifier: GPL-3.0-or-later
// Custom RGB Matrix effect: every LED shows its own colour from zd_perkey (set in the PC app).
// Scaled by the current RGB brightness exactly like SOLID_COLOR: value 255 = full user brightness.
RGB_MATRIX_EFFECT(ZD_PERKEY)
#ifdef RGB_MATRIX_CUSTOM_EFFECT_IMPLS

#    include "zd_perkey.h"

static bool ZD_PERKEY(effect_params_t* params) {
    RGB_MATRIX_USE_LIMITS(led_min, led_max);

    uint16_t v = rgb_matrix_config.hsv.v;
    for (uint8_t i = led_min; i < led_max; i++) {
        RGB_MATRIX_TEST_LED_FLAGS();
        uint8_t r, g, b;
        zd_perkey_get(i, &r, &g, &b);
        rgb_matrix_set_color(i, (uint8_t)((r * v) / 255), (uint8_t)((g * v) / 255), (uint8_t)((b * v) / 255));
    }
    return rgb_matrix_check_finished_leds(led_max);
}

#endif // RGB_MATRIX_CUSTOM_EFFECT_IMPLS
