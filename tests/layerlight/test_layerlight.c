// SPDX-License-Identifier: GPL-3.0-or-later
// Lighting per layer (zd_layerlight.c): a layer's lighting never becomes the user's own.
// Run: gcc -Wall -Iinc -I../../firmware/qmk/keyboards/meletrix/zoom_dyna test_layerlight.c -o t && ./t
#include <assert.h>
#include <stdio.h>
#include "quantum.h"
#define ZD_LAYERLIGHT_EEPROM_ADDR 0
#include "zd_layerlight.c"

layer_state_t  layer_state;
uint32_t       fake_now = 5000;
static uint8_t mode = 3;
static hsv_t   hsv = {10, 20, 30};

layer_state_t layer_state_set_user(layer_state_t s) { return s; }
uint8_t       rgb_matrix_get_mode(void) { return mode; }
hsv_t         rgb_matrix_get_hsv(void) { return hsv; }
void          rgb_matrix_mode_noeeprom(uint8_t m) { mode = m; }
void          rgb_matrix_sethsv_noeeprom(uint8_t h, uint8_t s, uint8_t v) { hsv = (hsv_t){h, s, v}; }

static void layer(layer_state_t s) { layer_state = layer_state_set_kb(s); }

int main(void) {
    const uint8_t red[] = {1, 1, 0, 255, 200};
    assert(zd_layerlight_set(1, red));
    layer(2);
    assert(mode == 1 && hsv.v == 200);

    zd_layerlight_own(false); // Fn held, a key for the lights: it works on the user's own lighting
    assert(mode == 3 && hsv.h == 10 && hsv.v == 30);
    hsv.h = 18;
    fake_now += 5000;
    zd_layerlight_task();
    assert(mode == 3); // and stays in sight until the layer changes
    layer(0);
    assert(mode == 3 && hsv.h == 18);
    layer(2);
    assert(mode == 1);

    zd_layerlight_own(true); // the app reads, changes and saves
    assert(mode == 3 && hsv.h == 18);
    hsv.h = 40;
    fake_now += 900;
    zd_layerlight_own(true);
    fake_now += 900;
    zd_layerlight_task();
    assert(mode == 3 && hsv.h == 40);
    fake_now += 200;
    zd_layerlight_task();
    assert(mode == 1 && hsv.v == 200); // then the layer has its lighting back
    layer(0);
    assert(mode == 3 && hsv.h == 40);

    zd_layerlight_own(true); // nothing shown: nothing happens
    fake_now += 2000;
    zd_layerlight_task();
    assert(mode == 3 && hsv.h == 40);
    puts("layer lights: all tests passed");
    return 0;
}
