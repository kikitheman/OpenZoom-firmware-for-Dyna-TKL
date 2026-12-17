// SPDX-License-Identifier: GPL-3.0-or-later
// Host check of psram_fb2_render.h (PC only, not part of the firmware).
//   gcc -O2 -Wall -Wextra -o host_new host_render.c && ./host_new out_prefix        pictures (PPM) of four moments
//   ./host_new raw frames.raw N                                                     N frames, raw RGB565, for the comparison
//   ./host_new shade                                                                shade565 against the old one, every colour and scale
// host_compare_old.c writes the same frames with psram_fb's drawing; the two raw files must be identical (cmp).
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "../app/font5x7.h"
#define W 320
#define H 172
static uint8_t texmem[256 * 128];
#define TEX texmem
static void burst_copy(volatile uint32_t *dst, const volatile uint32_t *src, uint32_t blocks) {
    memcpy((void *)dst, (const void *)src, blocks * 32u);
}
static void burst_fill(volatile uint32_t *dst, const uint32_t *pat8, uint32_t blocks) {
    for (uint32_t b = 0; b < blocks; b++) {
        memcpy((void *)(dst + 8u * b), pat8, 32);
    }
}
#include "psram_fb2_render.h"

static uint32_t fbmem32[W * H / 2];
static void save(const char *name) {
    FILE *f = fopen(name, "wb");
    fprintf(f, "P6\n%d %d\n255\n", W, H);
    const uint16_t *fb = (const uint16_t *)fbmem32;
    for (int i = 0; i < W * H; i++) {
        uint16_t c = fb[i];
        fputc((c >> 8) & 0xF8, f);
        fputc((c >> 3) & 0xFC, f);
        fputc((c << 3) & 0xF8, f);
    }
    fclose(f);
}

// The old shade565, copied from psram_fb_render.h for the comparison.
static uint16_t shade_old(uint16_t c, uint32_t a) {
    uint32_t rb = (((uint32_t)(c & 0xF81Fu) * a) >> 5) & 0xF81Fu;
    uint32_t g  = (((uint32_t)(c & 0x07E0u) * a) >> 5) & 0x07E0u;
    return (uint16_t)(rb | g);
}

static void setup(void) {
    make_palette();
    for (int row = 0; row < 128; row++) {
        make_map_row(row);
        memcpy(texmem + row * 256, rowbuf32, 256);
    }
    render_init();
}

static const struct txt hud[4] = {
    {2, 1, 2, 0x07E0, "DMA-PSRAM PASS 12/12"},
    {2, 18, 1, 0xFFFF, "FPS 31.4  FRAME 31.8 MS  DRAW 24.1  FL 7.2"},
    {2, 150, 1, 0x8410, "FLUSH IDLE 7.0 MS  CPU-BUSY 7.9 MS  7 BLOCKS"},
    {2, 160, 1, 0x8410, "CPU RD DURING DMA 1234567 W ERR 0 TMO 0 DERR 0"},
};

int main(int argc, char **argv) {
    if (argc > 1 && !strcmp(argv[1], "shade")) {
        unsigned bad = 0;
        for (uint32_t c = 0; c < 65536; c++) {
            for (uint32_t a = 0; a <= 32; a++) {
                bad += shade565((uint16_t)c, a) != shade_old((uint16_t)c, a);
            }
        }
        printf("shade565: %u differences over 65536 x 33\n", bad);
        return bad != 0;
    }
    setup();
    if (argc > 3 && !strcmp(argv[1], "raw")) {
        FILE *f = fopen(argv[2], "wb");
        int   n = atoi(argv[3]);
        for (int k = 0; k < n; k++) {
            render_frame((uint32_t)k * 173u, (volatile uint32_t *)fbmem32, hud, 4);
            fwrite(fbmem32, 1, sizeof fbmem32, f);
        }
        fclose(f);
        return 0;
    }
    const char *pre = argc > 1 ? argv[1] : "frame2_";
    static const uint32_t times[4] = {0, 2500, 5200, 8000};
    for (int i = 0; i < 4; i++) {
        char name[256];
        render_frame(times[i], (volatile uint32_t *)fbmem32, hud, 4);
        snprintf(name, sizeof name, "%s%d.ppm", pre, i);
        save(name);
    }
    static const struct txt card[3] = {
        {28, 32, 2, 0xFFFF, "PSRAM FRAME - DMA TEST"}, {28, 58, 2, 0x07E0, "DMA-PSRAM PASS 6/6"}, {28, 80, 2, 0xFFE0, "BUFFER A"}};
    render_card((volatile uint32_t *)fbmem32, card, 3);
    char name[256];
    snprintf(name, sizeof name, "%scard.ppm", pre);
    save(name);
    return 0;
}
