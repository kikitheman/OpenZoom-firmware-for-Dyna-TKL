// SPDX-License-Identifier: GPL-3.0-or-later
// Test patterns for RAM this firmware does not use yet (command 0x78 00 FC, docs/screen-ram-clock.md), shared by
// screen.c and the PC test (test/selftest_host.c). Before including, define RT_CODE (placement), RT_WRITE(i, v) and
// RT_READ(i): word i of the area under test.
#include <stdint.h>

// Every word gets a value made from its own index, the whole area is written before it is read back (so two addresses
// that reach the same cell show up), then the same with all bits inverted. -> index of the first bad word, or words.
RT_CODE static uint32_t ram_test(uint32_t words) {
    for (uint32_t inv = 0; inv < 2u; inv++) {
        uint32_t flip = inv ? 0xFFFFFFFFu : 0u;
        for (uint32_t i = 0; i < words; i++) {
            RT_WRITE(i, (i * 0x9E3779B1u) ^ flip);
        }
        for (uint32_t i = 0; i < words; i++) {
            if (RT_READ(i) != ((i * 0x9E3779B1u) ^ flip)) {
                return i;
            }
        }
    }
    return words;
}

// Is what a passed ram_test left there (the inverted pattern) still there? Nobody else writes to the area then.
RT_CODE static uint32_t ram_kept(uint32_t words) {
    for (uint32_t i = 0; i < words; i++) {
        if (RT_READ(i) != ~(i * 0x9E3779B1u)) {
            return i;
        }
    }
    return words;
}
