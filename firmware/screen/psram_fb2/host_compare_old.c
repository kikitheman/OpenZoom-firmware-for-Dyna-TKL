// SPDX-License-Identifier: GPL-3.0-or-later
// PC only. Draws N frames with the drawing of psram_fb (read-only use of ../psram_fb/psram_fb_render.h) and writes them as raw
// RGB565, with the same text as host_render.c, for a byte-for-byte comparison with the new drawing.
//   gcc -O2 -o host_old host_compare_old.c && ./host_old old.raw N
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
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
#include "../psram_fb/psram_fb_render.h"
int main(int argc, char **argv) {
    FILE *f = fopen(argc > 1 ? argv[1] : "old.raw", "wb");
    int   n = argc > 2 ? atoi(argv[2]) : 4;
    make_palette();
    for (int row = 0; row < 128; row++) {
        make_map_row(row);
        memcpy(texmem + row * 256, rowbuf32, 256);
    }
    for (int k = 0; k < n; k++) {
        draw_scene((uint32_t)k * 173u);
        fb_text(2, 1, "DMA-PSRAM PASS 12/12", 0x07E0, 2);
        fb_text(2, 18, "FPS 31.4  FRAME 31.8 MS  DRAW 24.1  FL 7.2", 0xFFFF, 1);
        fb_text(2, 150, "FLUSH IDLE 7.0 MS  CPU-BUSY 7.9 MS  7 BLOCKS", 0x8410, 1);
        fb_text(2, 160, "CPU RD DURING DMA 1234567 W ERR 0 TMO 0 DERR 0", 0x8410, 1);
        fwrite(fbmem, 1, sizeof fbmem, f);
    }
    fclose(f);
    return 0;
}
