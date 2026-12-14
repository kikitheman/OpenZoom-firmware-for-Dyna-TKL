// SPDX-License-Identifier: GPL-3.0-or-later
// PC test for the screen firmware's OZA1 decoder (oza_decode.h, the same code the firmware runs). It emulates
// the display's write window (pixels fill the window left to right, top to bottom) and prints, for the key
// frame and then each following change list, the whole screen as RGB565 (little endian) to the output file.
// Usage: oza_host image.oza steps out.bin     (pc-app/tests/test_oza.py builds and runs it)
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define W 320
#define H 172

static uint16_t pal[256];
static uint16_t fb[W * H];
static struct {
    int x0, x1, y0, y1, x, y, open;
} win;
static long puts_outside;

static void put(uint16_t c) {
    if (!win.open || win.y > win.y1) {
        puts_outside++;
        return;
    }
    fb[win.y * W + win.x] = c;
    if (++win.x > win.x1) {
        win.x = win.x0;
        win.y++;
    }
}

static void window(int x, int y, int w, int h) {
    win.x0 = win.x = x;
    win.y0 = win.y = y;
    win.x1         = x + w - 1;
    win.y1         = y + h - 1;
    win.open       = 1;
}

#define OZA_WINDOW(x, y, w, h) window((x), (y), (w), (h))
#define OZA_PUT(c) put(c)
#define OZA_END() (win.open = 0)
#define OZA_POLL() 0
#include "../oza_decode.h"

static uint32_t rd32(const uint8_t *p) {
    return p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}
static uint16_t rd16(const uint8_t *p) {
    return (uint16_t)(p[0] | p[1] << 8);
}

int main(int argc, char **argv) {
    if (argc != 4) {
        return 2;
    }
    FILE *f = fopen(argv[1], "rb");
    if (!f) {
        return 2;
    }
    static uint8_t img[0x4B0000];
    size_t         n = fread(img, 1, sizeof(img), f);
    fclose(f);
    uint32_t frames = rd16(img + 10), colours = rd16(img + 12), total = rd32(img + 16);
    uint32_t pal_off = rd32(img + 24), table = rd32(img + 28), key = rd32(img + 32);
    if (total != n || colours > 256) {
        return 3;
    }
    for (uint32_t i = 0; i < colours; i++) {
        pal[i] = rd16(img + pal_off + 2 * i);
    }
    FILE *o     = fopen(argv[3], "wb");
    int   steps = atoi(argv[2]);
    if (!o || !oza_decode(img, img + total, key)) {
        return 4;
    }
    fwrite(fb, 2, W * H, o);
    for (int s = 1; s <= steps; s++) {
        uint32_t j = (uint32_t)s % frames;
        if (!oza_decode(img, img + total, rd32(img + table + 8 * j))) {
            return 5;
        }
        fwrite(fb, 2, W * H, o);
    }
    fclose(o);
    return puts_outside ? 6 : 0;
}
