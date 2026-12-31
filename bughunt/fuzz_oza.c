
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define W 320
#define H 172
static uint16_t pal[256];
static long outside; static int ww, wh, open_, cx, cy;
static void window(int x, int y, int w, int h) { if (x < 0 || y < 0 || w <= 0 || h <= 0 || x + w > W || y + h > H) { printf("bad window %d %d %d %d\n", x, y, w, h); abort(); } ww = w; wh = h; cx = cy = 0; open_ = 1; }
static void put(void) { if (!open_ || cy >= wh) outside++; if (++cx == ww) { cx = 0; cy++; } }
#define OZA_WINDOW(x, y, w, h) window((x), (y), (w), (h))
#define OZA_PUT(c) ((void)(c), put())
#define OZA_END() (open_ = 0)
#define OZA_POLL() 0
#include "../firmware/screen/app/oza_decode.h"
int main(void) {
    srand(7);
    for (long i = 0; i < 100000; i++) {
        size_t n = rand() % 300;
        uint8_t *b = malloc(n ? n : 1);
        for (size_t k = 0; k < n; k++) b[k] = rand() % 3 ? rand() : 0xC0 + rand() % 3;
        (void)oza_decode(b, b + n, rand() % (n + 3));
        free(b);
    }
    printf("oza ok, pixels outside window: %ld\n", outside);
    return 0;
}
