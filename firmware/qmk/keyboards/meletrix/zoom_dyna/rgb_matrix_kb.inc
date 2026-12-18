// SPDX-License-Identifier: GPL-3.0-or-later
// Custom RGB Matrix effects (rules.mk: RGB_MATRIX_CUSTOM_KB). QMK numbers them after the built-in effects, in this
// order: ZD_PERKEY, ZD_SNOW, ZD_AUDIO_PULSE, ZD_AUDIO_BARS, ZD_THEME. The PC app (via.py EFFECTS) relies on that order.
// Built, not hardware-tested.
//
// ZD_PERKEY: every LED shows its own colour from zd_perkey (set in the PC app).
// Scaled by the current RGB brightness exactly like SOLID_COLOR: value 255 = full user brightness.
RGB_MATRIX_EFFECT(ZD_PERKEY)
// ZD_SNOW: flakes fall down the keys and fade, in the hue and saturation of the user's colour setting. Stateless: no per-LED RAM.
RGB_MATRIX_EFFECT(ZD_SNOW)
// ZD_AUDIO_PULSE / ZD_AUDIO_BARS: driven by the audio level the PC app sends (zd_audio.c, raw HID 0x2B).
RGB_MATRIX_EFFECT(ZD_AUDIO_PULSE)
RGB_MATRIX_EFFECT(ZD_AUDIO_BARS)
// ZD_THEME: the picture of the theme on the screen, every LED one pixel, moving (zd_themelight.c).
RGB_MATRIX_EFFECT(ZD_THEME)
#ifdef RGB_MATRIX_CUSTOM_EFFECT_IMPLS

#    include "zd_perkey.h"
#    include "zd_audio.h"
#    include "zd_themelight.h"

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

// Cheap 8-bit hash for the effects below (no table, no multiply-heavy maths).
static uint8_t fx_hash(uint8_t a, uint8_t b) {
    uint8_t h = (uint8_t)(a * 73u + b * 151u + 0x3Du);
    h ^= (uint8_t)(h >> 4);
    h = (uint8_t)(h * 167u + 13u);
    return h ^ (uint8_t)(h >> 3);
}

// Snow. Keys are grouped in columns 8 units wide. Each column starts a flake in about 60% of its cycles; a cycle
// is 256 phase steps, and the flake falls from the top row (phase 0) to the bottom (phase 255) and fades on the way.
// Everything is computed from the LED position and the clock, so there is no state to keep between frames.
// Speed: one fall takes about 8 s at speed 0 and about 1 s at speed 255.
static bool ZD_SNOW(effect_params_t* params) {
    RGB_MATRIX_USE_LIMITS(led_min, led_max);

    uint16_t t = (uint16_t)(((uint32_t)g_rgb_timer * (rgb_matrix_config.speed + 32u)) >> 10);
    for (uint8_t i = led_min; i < led_max; i++) {
        RGB_MATRIX_TEST_LED_FLAGS();
        uint8_t x = g_led_config.point[i].x;
        uint8_t y = g_led_config.point[i].y;
        uint8_t c = x >> 3;
        uint16_t u = (uint16_t)(t + (uint16_t)c * 97u); // each column has its own phase
        uint8_t ph = (uint8_t)u;
        uint8_t cyc = (uint8_t)(u >> 8);
        uint8_t b = 0;
        if (fx_hash(c, cyc) < 150) {
            uint8_t head = (uint8_t)(((uint16_t)ph * 80u) >> 8); // flake height, rows 0..79
            uint8_t d    = y > head ? (uint8_t)(y - head) : (uint8_t)(head - y);
            if (d < 8) b = scale8((uint8_t)(255 - ph), (uint8_t)(255 - d * 32));
        }
        if (b) {
            hsv_t hsv = {.h = rgb_matrix_config.hsv.h, .s = rgb_matrix_config.hsv.s, .v = scale8(b, rgb_matrix_config.hsv.v)}; // the user's colour (low saturation = white flakes)
            rgb_t rgb = rgb_matrix_hsv_to_rgb(hsv);
            rgb_matrix_set_color(i, rgb.r, rgb.g, rgb.b);
        } else {
            rgb_matrix_set_color(i, 0, 0, 0);
        }
    }
    return rgb_matrix_check_finished_leds(led_max);
}

// Audio pulse: every key lights with the audio level, in the colour and saturation of the user's setting.
static bool ZD_AUDIO_PULSE(effect_params_t* params) {
    RGB_MATRIX_USE_LIMITS(led_min, led_max);

    hsv_t hsv = {.h = rgb_matrix_config.hsv.h, .s = rgb_matrix_config.hsv.s, .v = scale8(zd_audio_level(), rgb_matrix_config.hsv.v)};
    rgb_t rgb = rgb_matrix_hsv_to_rgb(hsv);
    for (uint8_t i = led_min; i < led_max; i++) {
        RGB_MATRIX_TEST_LED_FLAGS();
        rgb_matrix_set_color(i, rgb.r, rgb.g, rgb.b);
    }
    return rgb_matrix_check_finished_leds(led_max);
}

// Audio bars: 15 columns of keys rise from the bottom edge with the audio level. Each column has its own
// height profile (so the bars move differently) and its own hue (a spread across the keyboard).
static bool ZD_AUDIO_BARS(effect_params_t* params) {
    RGB_MATRIX_USE_LIMITS(led_min, led_max);

    uint8_t lvl = zd_audio_level();
    for (uint8_t i = led_min; i < led_max; i++) {
        RGB_MATRIX_TEST_LED_FLAGS();
        uint8_t x   = g_led_config.point[i].x;
        uint8_t y   = g_led_config.point[i].y;
        uint8_t col = x >> 4;
        uint8_t bar = scale8(lvl, (uint8_t)(160u + (fx_hash(col, 5) & 0x5Fu))); // 63..100 % of the level
        uint8_t up  = y >= 80 ? 0 : (uint8_t)((80 - y) * 3);                       // height above the bottom edge
        if (up < bar) {
            hsv_t hsv = {.h = (uint8_t)(rgb_matrix_config.hsv.h + col * 14), .s = rgb_matrix_config.hsv.s, .v = rgb_matrix_config.hsv.v};
            rgb_t rgb = rgb_matrix_hsv_to_rgb(hsv);
            rgb_matrix_set_color(i, rgb.r, rgb.g, rgb.b);
        } else {
            rgb_matrix_set_color(i, 0, 0, 0);
        }
    }
    return rgb_matrix_check_finished_leds(led_max);
}

static bool ZD_THEME(effect_params_t* params) {
    RGB_MATRIX_USE_LIMITS(led_min, led_max);

    const uint8_t* b = zd_themelight();
    uint8_t        v = rgb_matrix_config.hsv.v;
    uint8_t        c[3];
    zd_tl_pos_t    p = {0};
    if (b) {
        p = zd_tl_at(b, g_rgb_timer);
    } else { // no theme was sent yet: the user's own colour
        rgb_t own = rgb_matrix_hsv_to_rgb(rgb_matrix_config.hsv);
        c[0] = own.r, c[1] = own.g, c[2] = own.b;
    }
    for (uint8_t i = led_min; i < led_max; i++) {
        RGB_MATRIX_TEST_LED_FLAGS();
        if (b) zd_tl_led(&p, i, v, c);
        rgb_matrix_set_color(i, c[0], c[1], c[2]);
    }
    return rgb_matrix_check_finished_leds(led_max);
}

#endif // RGB_MATRIX_CUSTOM_EFFECT_IMPLS
