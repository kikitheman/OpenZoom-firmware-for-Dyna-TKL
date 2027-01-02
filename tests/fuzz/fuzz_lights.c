// SPDX-License-Identifier: GPL-3.0-or-later
// Random packets for the theme-light and lamp channels. The theme-light flash area is mapped where the chip has it.
//   cd tests/autocorrect && gcc -g -fsanitize=address,undefined -fno-sanitize-recover -Iinc -I$K -o /tmp/f ../fuzz/fuzz_lights.c && /tmp/f
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>
#include "quantum.h"
#include <hal.h>
#include "zd_themelight_core.h"
#define WEAR_LEVELING_EFL_FIRST_SECTOR 120
#define RGB_MATRIX_LED_COUNT ZD_TL_LEDS
#include "zd_themelight.c"
#include "zd_lamps_core.h"

uint32_t  now_ms = 1000;
BaseFlash EFLD1;
uint32_t  last_matrix_activity_elapsed(void) { return 1000; }
uint32_t  zd_cyc(void) { return 0; }
void      zd_stall_since(uint8_t what, uint32_t t0) { (void)what, (void)t0; }
static uint8_t *chip;
flash_error_t   flashStartEraseSector(BaseFlash *f, uint32_t s) {
    (void)f;
    assert(s >= TL_SECTOR && s < TL_SECTOR + TL_SECTORS);
    memset(chip + s * 2048, 0xFF, 2048);
    return 0;
}
flash_error_t flashProgram(BaseFlash *f, uint32_t at, uint32_t n, const uint8_t *d) {
    (void)f;
    assert(at >= TL_OFFSET && at + n <= TL_OFFSET + TL_SECTORS * 2048u);
    memcpy(chip + at, d, n);
    return 0;
}
static uint32_t rnd(uint32_t n) { return (uint32_t)rand() % n; }

int main(void) {
    chip = mmap((void *)0x08000000, 256 * 1024, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED, -1, 0);
    assert(chip == (void *)0x08000000);
    memset(chip, 0xFF, 256 * 1024);
    srand(1);
    zd_themelight_load();
    long stored = 0, played = 0;
    zl_t z = {0};
    for (int i = 0; i < 400000; i++) {
        uint8_t in[28], out[28] = {0};
        for (int k = 0; k < 28; k++) in[k] = rnd(3) ? rnd(3) : rnd(256);
        zd_themelight_set((uint8_t)rnd(5), in);
        if (rnd(3000) == 0) { // a whole good loop, so that storing is reached too
            uint8_t head[28] = {(uint8_t)(1 + rnd(ZD_TL_FRAMES)), 100, 0}, zero[28] = {0};
            uint32_t c = zd_tl_crc(0, head, 3);
            for (uint32_t b = 0; b < head[0] * ZD_TL_FRAME; b++) c = zd_tl_crc(c, zero, 1);
            for (int b = 0; b < 4; b++) head[3 + b] = c >> 8 * b;
            zd_themelight_set(1, head);
            for (uint32_t at = 0; at < head[0] * ZD_TL_FRAME; at += 26) {
                zero[0] = at, zero[1] = at >> 8;
                zd_themelight_set(2, zero);
            }
            stored += zd_themelight_set(3, zero);
        }
        zd_themelight_get((uint8_t)rnd(2), out);
        now_ms += rnd(30);
        zd_themelight_task();
        const uint8_t *b = zd_themelight();
        if (b) {
            zd_tl_pos_t p = zd_tl_at(b, now_ms);
            for (int led = 0; led < ZD_TL_LEDS; led++) zd_tl_led(&p, led, 255, out);
            played++;
        }
        zl_out_t o;
        if (rnd(5) == 0) zl_say(&z, (uint8_t)rnd(256), now_ms);
        zl_draw(&z, now_ms, &o);
    }
    printf("ok: %ld loops stored, played on %ld passes, no memory error\n", stored, played);
    return 0;
}
