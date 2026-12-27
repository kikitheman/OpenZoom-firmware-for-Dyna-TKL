// SPDX-License-Identifier: GPL-3.0-or-later
// crash.h on the PC: crash_host MS...     each number: how long the screen ran before it crashed. Prints how many in a row the next start knows of.
#include <stdio.h>
#include <stdlib.h>

#include "../crash.h"

int main(int argc, char **argv) {
    uint32_t     ram[CRASH_WORDS] = {0x12345678, 1, 2, 3, 4};
    struct crash c                = {0};
    crash_read(ram, &c); // what a start with the power off before it finds
    printf("%u", c.n);
    for (int i = 1; i < argc; i++) {
        crash_note(ram, &c, (uint32_t)atoi(argv[i]), 0x10001234, 0x8200, 0x364ca69d);
        for (int bit = 0; bit < 160; bit++) { // one wrong bit, and it is no note
            uint32_t     bad[CRASH_WORDS];
            struct crash none = {0};
            for (uint32_t k = 0; k < CRASH_WORDS; k++) bad[k] = ram[k];
            bad[bit / 32] ^= 1u << bit % 32;
            crash_read(bad, &none);
            if (none.n) { printf(" bit %d not seen", bit); return 1; }
        }
        c = (struct crash){0};
        crash_read(ram, &c);
        if (c.pc != 0x10001234 || c.why != 0x8200 || c.at != 0x364ca69d) return 1;
        printf(" %u", c.n);
        struct crash again = {0};
        crash_read(ram, &again);
        if (again.n) return 1; // read once
    }
    printf("\n");
    return 0;
}
