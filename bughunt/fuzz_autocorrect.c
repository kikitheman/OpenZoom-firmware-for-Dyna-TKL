
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../firmware/qmk/keyboards/meletrix/zoom_dyna/zd_autocorrect_core.h"
static void put32(uint8_t *p, uint32_t v) { for (int i = 0; i < 4; i++) p[i] = v >> 8 * i; }
int main(void) {
    srand(11);
    long opened = 0, fixes = 0;
    for (long i = 0; i < 40000; i++) {
        uint32_t entries = rand() % 40, blocks = (entries + ZC_BLOCK - 1) / ZC_BLOCK;
        uint32_t len = ZC_HEAD + 2 * blocks + rand() % 400;
        uint8_t *b = malloc(len);
        for (uint32_t k = 0; k < len; k++) b[k] = rand() % 2 ? rand() % 8 : rand();
        memcpy(b, "OZAC", 4); b[4] = 1; b[5] = 0; b[7] = rand() % 9;
        put32(b + 8, len); b[16] = entries; b[17] = entries >> 8; b[18] = blocks; b[19] = blocks >> 8;
        for (int k = 0; k < 256; k++) b[20 + k] = rand() % 4 == 0 ? rand() % 4 : (uint8_t)k;
        for (uint32_t k = 0; k < blocks; k++) { uint32_t o = rand() % 4 ? rand() % 300 : rand(); b[ZC_HEAD + 2 * k] = o; b[ZC_HEAD + 2 * k + 1] = o >> 8; }
        for (uint32_t at = ZC_HEAD + 2 * blocks; at + 4 < len; at += 4 + rand() % 12) if (rand() % 2) { b[at] = rand() % 4 ? 0 : rand() % 6; b[at + 1] = rand() % 6; b[at + 2] = rand() % 8; b[at + 3] = rand() % 6; }
        put32(b + 12, zc_crc(zc_crc(0, b + 4, 8), b + 16, len - 16));
        zc_lists_t l; memset(&l, 0, sizeof l);
        if (zc_open(&l.words, b, len, 0)) {
            opened++;
            zc_t z; memset(&z, 0, sizeof z);
            for (int k = 0; k < 300; k++) {
                uint8_t s = rand() % 3 ? 4 + rand() % 6 : rand();
                if (rand() % 6 == 0) s = 0x2C;
                zc_do_t d = rand() % 10 == 0 ? zc_backspace(&z, &l, k) : rand() % 20 == 0 ? zc_line(&z, &l, true, rand() % 2, k) : zc_typed(&z, &l, s, rand() % 4 == 0, k);
                if (d != ZC_PASS) { fixes++; if (z.out_n > ZC_OUT) abort(); }
            }
        }
        free(b);
    }
    printf("autocorrect ok, lists opened %ld, corrections/undos %ld\n", opened, fixes);
    return 0;
}
