// SPDX-License-Identifier: GPL-3.0-or-later
// Host test of the RAM test (selftest.h): good memory passes; a stuck bit, aliased addresses and missing memory are found.
#include <stdint.h>
#include <stdio.h>

#define WORDS 6400u
static uint32_t mem[WORDS];
static int      fault; // 0 none, 1 stuck low, 2 stuck high, 3 upper half aliases the lower half, 4 nothing there
static uint32_t at(uint32_t i) { return fault == 3 ? i % (WORDS / 2u) : i; }
static void     wr(uint32_t i, uint32_t v) { mem[at(i)] = v; }
static uint32_t rd(uint32_t i) {
    uint32_t v = mem[at(i)];
    return fault == 1 && i == 77u ? v & ~8u : fault == 2 && i == 6399u ? v | 0x80000000u : fault == 4 ? 0u : v;
}
#define RT_CODE
#define RT_WRITE(i, v) wr((i), (v))
#define RT_READ(i) rd(i)
#include "../selftest.h"

int main(void) {
    const uint32_t want[5] = {WORDS, 77, 6399, 0, 0};
    int            fails   = 0;
    for (fault = 0; fault < 5; fault++) {
        uint32_t r  = ram_test(WORDS);
        // aliased or missing memory: any bad word will do
        int      ok = fault < 3 ? r == want[fault] : r < WORDS;
        printf("%s fault %d: %u\n", ok ? "ok  " : "FAIL", fault, (unsigned)r);
        fails += !ok;
    }
    fault = 0;
    ram_test(WORDS);
    uint32_t all = ram_kept(WORDS);
    mem[4242] ^= 1u;
    fails += all != WORDS || ram_kept(WORDS) != 4242u;
    printf("%s kept: %u, then a changed word\n", all == WORDS ? "ok  " : "FAIL", (unsigned)all);
    return fails != 0;
}
