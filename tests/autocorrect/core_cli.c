// SPDX-License-Identifier: GPL-3.0-or-later
// The auto-correct core as a program for pc-app/tests/test_autocorrect.py: core_cli LISTS.bin OWN.bin, then one line each on stdin:
//   k <ms> <stroke> <caps>   a key    b <ms>   Backspace    e <ms> <fix>   Enter    x   something else
// Answers "<what: 0 pass, 1 fix, 2 undo> <backspaces> <strokes in hex>".
#include <stdio.h>
#include <stdlib.h>
#include "zd_autocorrect_core.h"

static uint8_t *load(const char *path, uint32_t *n) {
    FILE    *f = fopen(path, "rb");
    uint8_t *b = calloc(1, 70000);
    *n = f ? fread(b, 1, 70000, f) : 0;
    if (f) fclose(f);
    return realloc(b, *n ? *n : 1); // exact, so that a read past the end is found by the address checker
}

int main(int argc, char **argv) {
    if (argc != 3) return 2;
    uint32_t   n;
    uint8_t   *lb = load(argv[1], &n);
    zc_lists_t l;
    printf("%d", zc_open(&l.words, lb, n, 0));
    uint8_t *ob = load(argv[2], &n);
    printf(" %d", zc_open(&l.own, ob, n, 1));
    zc_agree(&l);
    printf(" %d\n", l.words.b != NULL);
    zc_t z;
    zc_forget(&z);
    char     what;
    unsigned ms, a, b;
    char     line[80];
    while (fgets(line, sizeof line, stdin)) {
        ms = a = b = 0;
        if (sscanf(line, "%c %u %u %u", &what, &ms, &a, &b) < 1) continue;
        zc_do_t r = ZC_PASS;
        if (what == 'k') r = zc_typed(&z, &l, a, b, ms);
        else if (what == 'b') r = zc_backspace(&z, &l, ms);
        else if (what == 'e') r = zc_line(&z, &l, a, b, ms);
        else zc_cancel(&z);
        printf("%d %d ", r, r ? z.back : 0);
        for (unsigned i = 0; r && i < z.out_n; i++) printf("%02x", z.out[i]);
        puts("");
    }
    free(lb);
    free(ob);
    return 0;
}
