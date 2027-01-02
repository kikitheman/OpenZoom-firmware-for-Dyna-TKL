// SPDX-License-Identifier: GPL-3.0-or-later
// Random input for auto-correct: damaged word lists with a right checksum, random keys, random packets from the PC.
//   cd tests/autocorrect && gcc -g -fsanitize=address,undefined -fno-sanitize-recover -Iinc -I$K -o /tmp/f ../fuzz/fuzz_autocorrect.c && /tmp/f
#define main autocorrect_test_main
#include "../autocorrect/test_autocorrect.c"
#undef main

static uint32_t rnd(uint32_t n) { return (uint32_t)rand() % n; }

// A list that is nearly right: real entries (whole typos, nothing shared), then a few bytes damaged, then the right checksum.
// In a buffer of exactly its length.
static uint8_t *bad_list(uint32_t *len) {
    uint8_t  body[4000];
    uint16_t entries = (uint16_t)(1 + rnd(80)), blocks = (entries + ZC_BLOCK - 1) / ZC_BLOCK, start[8];
    uint32_t m = 0;
    for (uint16_t i = 0; i < entries; i++) {
        uint8_t more = 1 + rnd(3), keep = rnd(more + 1), add = rnd(6) ? rnd(5) : rnd(ZC_NEW + 1);
        if (m + 4 + more + add > sizeof body) {
            add = 0;
        }
        if (i % ZC_BLOCK == 0) start[i / ZC_BLOCK] = (uint16_t)m;
        body[m++] = 0, body[m++] = more, body[m++] = keep, body[m++] = add;
        for (int k = 0; k < more + add; k++) body[m++] = 4 + rnd(4);
    }
    uint32_t n = ZC_HEAD + 2u * blocks + m;
    uint8_t *b = calloc(n, 1);
    memcpy(b, "OZAC", 4);
    b[4] = 1;
    for (int t = 0; t < 256; t++) b[20 + t] = t == ZC_SPACE ? ZC_END : t == 0x37 ? ZC_STOP : t == 0x34 ? ZC_APOS : t & ~ZC_SHIFT;
    b[7] = rnd(3);
    for (int d = 0; d < b[7]; d++) {
        b[276 + 9 * d] = 4 + rnd(4);
        for (int k = 1; k < 9; k++) b[276 + 9 * d + k] = rnd(256);
    }
    for (uint16_t i = 0; i < blocks; i++) b[ZC_HEAD + 2 * i] = start[i], b[ZC_HEAD + 2 * i + 1] = start[i] >> 8;
    memcpy(b + ZC_HEAD + 2u * blocks, body, m);
    for (uint32_t i = rnd(3) ? rnd(6) : 0; i; i--) b[rnd(2) ? ZC_HEAD + rnd(n - ZC_HEAD) : 20 + rnd(256 + 72)] = rnd(2) ? rnd(8) : rnd(256);
    for (int i = 0; i < 4; i++) b[8 + i] = n >> 8 * i;
    b[16] = entries, b[17] = entries >> 8, b[18] = blocks, b[19] = blocks >> 8;
    uint32_t c = zc_crc(zc_crc(0, b + 4, 8), b + 16, n - 16);
    for (int i = 0; i < 4; i++) b[12 + i] = c >> 8 * i;
    *len = n;
    return b;
}

int main(void) {
    srand(1);
    long fixes = 0;
    for (int round = 0; round < 20000; round++) {
        uint32_t   n;
        uint8_t   *b = bad_list(&n);
        zc_lists_t l = {0};
        zc_t       z = {0};
        assert(zc_open(&l.words, b, n, 0));
        for (uint32_t t = 0; t < 400; t++) {
            uint32_t what = rnd(20);
            zc_do_t  r    = what == 0 ? zc_backspace(&z, &l, t) : what == 1 ? zc_line(&z, &l, true, rnd(2), t) : zc_typed(&z, &l, (uint8_t)(rnd(30) == 0 ? rnd(256) : rnd(4) == 0 ? ZC_SPACE : 4 + rnd(4)), rnd(9) == 0, t);
            fixes += r != ZC_PASS;
            assert(z.n <= ZC_WORD && z.out_n <= ZC_OUT && z.undo_n <= ZC_OUT);
        }
        free(b);
    }
    // packets from the PC and keys, mixed
    memset(flash, 0xFF, sizeof flash);
    zd_autocorrect_load();
    zd_autocorrect_key();
    for (int i = 0; i < 200000; i++) {
        uint8_t in[28], out[28];
        for (int k = 0; k < 28; k++) in[k] = rnd(3) ? rnd(3) : rnd(256);
        zd_autocorrect_set((uint8_t)rnd(9), in);
        zd_autocorrect_get((uint8_t)rnd(2), out);
        if (rnd(4) == 0) tap((uint16_t)(rnd(8) ? 4 + rnd(40) : rnd(256)));
        pass(rnd(20));
        screen[at = 0] = 0;
    }
    printf("ok: %ld corrections from damaged lists, no memory error\n", fixes);
    return 0;
}
