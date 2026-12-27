// SPDX-License-Identifier: GPL-3.0-or-later
// After a crash the screen starts again by itself (docs/screen-restart.md). Shared with the PC test (test/crash_host.c).
//
// Every fault ends in fault_stop (screen.c). It leaves a note in the last 20 bytes of the RAM, which a restart does not clear and the self-test of the next
// start writes over, and asks for the same restart as the end of an update. The next start reads the note first. After CRASH_MANY crashes in a row, each
// within CRASH_SOON of its start, the stored theme is left out and the built-in clock is shown, until another theme is sent or the power goes.
#pragma once
#include <stdint.h>

#define CRASH_MAGIC 0x43525300UL // the lowest byte: how many in a row
#define CRASH_WORDS 5u           // magic and number, where (pc), why (CFSR), at which address (BFAR), sum
#define CRASH_MANY 3u
#define CRASH_SLOW 6u // from here on half a minute between two starts: it is not the theme
#define CRASH_SOON 600000u
#ifndef CRASH_CODE
#define CRASH_CODE
#endif

struct crash {
    uint32_t n, pc, why, at; // n = 0: the last start was a normal one
};

CRASH_CODE static uint32_t crash_sum(const volatile uint32_t *r) {
    return ~(r[0] + (r[1] ^ 0x5A5A5A5AUL) + (r[2] << 1 | r[2] >> 31) + (r[3] << 3 | r[3] >> 29));
}

// c: what the last start knew. ms: how long it ran.
CRASH_CODE static uint32_t crash_note(volatile uint32_t *r, const struct crash *c, uint32_t ms, uint32_t pc, uint32_t why, uint32_t at) {
    uint32_t n = ms < CRASH_SOON || c->n >= CRASH_MANY ? c->n + 1u : 1u; // without the theme it stays without it
    n          = n > 255u ? 255u : n;
    r[0]       = CRASH_MAGIC | n;
    r[1]       = pc;
    r[2]       = why;
    r[3]       = at;
    r[4]       = crash_sum(r);
    return n;
}

CRASH_CODE static void crash_read(volatile uint32_t *r, struct crash *c) {
    if ((r[0] & 0xFFFFFF00UL) == CRASH_MAGIC && r[4] == crash_sum(r)) {
        c->n   = r[0] & 255u;
        c->pc  = r[1];
        c->why = r[2];
        c->at  = r[3];
    }
    r[0] = 0; // read once
}
