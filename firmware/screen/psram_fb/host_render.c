// SPDX-License-Identifier: GPL-3.0-or-later
// Host check of psram_fb_render.h: draws frames into ordinary memory and writes them as PPM pictures, so the scene and the
// text can be looked at on the PC. Not part of the firmware build.
//   gcc -O1 -Wall -Wextra -o host_render host_render.c && ./host_render out_prefix
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "../app/font5x7.h"
#define W 320
#define H 172
static uint16_t fbmem[W * H];
static uint8_t  texmem[256 * 128];
#define FB fbmem
#define TEX texmem
static void burst_copy(volatile uint32_t *dst, const volatile uint32_t *src, uint32_t blocks) {
    memcpy((void *)dst, (const void *)src, blocks * 32u);
}
static void burst_fill(volatile uint32_t *dst, const uint32_t *pat8, uint32_t blocks) {
    for (uint32_t b = 0; b < blocks; b++) {
        memcpy((void *)(dst + 8u * b), pat8, 32);
    }
}
#include "psram_fb_render.h"

static void save(const char *name) {
    FILE *f = fopen(name, "wb");
    fprintf(f, "P6\n%d %d\n255\n", W, H);
    for (int i = 0; i < W * H; i++) {
        uint16_t c = fbmem[i];
        fputc((c >> 8) & 0xF8, f);
        fputc((c >> 3) & 0xFC, f);
        fputc((c << 3) & 0xF8, f);
    }
    fclose(f);
}

int main(int argc, char **argv) {
    const char *pre = argc > 1 ? argv[1] : "frame";
    make_palette();
    for (int row = 0; row < 128; row++) {
        make_map_row(row);
        memcpy(texmem + row * 256, rowbuf32, 256);
    }
    static const uint32_t times[4] = {0, 2500, 5200, 8000};
    for (int i = 0; i < 4; i++) {
        char name[256];
        draw_scene(times[i]);
        fb_text(2, 1, "DMA-PSRAM PASS 12/12", 0x07E0, 2);
        fb_text(2, 18, "FPS 31.4  FRAME 31.8 MS  DRAW 24.1  FL 7.2", 0xFFFF, 1);
        fb_text(2, 150, "FLUSH IDLE 7.0 MS  CPU-BUSY 7.9 MS  7 BLOCKS", 0x8410, 1);
        fb_text(2, 160, "CPU RD DURING DMA 1234567 W ERR 0 TMO 0 DERR 0", 0x8410, 1);
        snprintf(name, sizeof name, "%s%d.ppm", pre, i);
        save(name);
    }
    return 0;
}
