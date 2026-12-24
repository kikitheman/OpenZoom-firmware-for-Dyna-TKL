// SPDX-License-Identifier: GPL-3.0-or-later
// Host test of the millisecond clock (tick.h) against a made-up CPU: SysTick runs always, the cycle counter stops in sleep or not, looks come after
// anything from a few cycles to seconds, the CPU clock changes. Prints one line per check; exit 1 on failure.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

static uint32_t mhz = 48;
#define TICK_ONE (mhz * 1000u)
#include "../tick.h"

static uint32_t cyc, phase;  // the counters of the made-up CPU
static uint32_t truth;       // how often SysTick went round
static int      cyc_sleeps;  // the cycle counter stops in sleep

static void run(uint64_t cycles, int asleep) {
    uint64_t p = phase + cycles;
    truth += (uint32_t)(p / TICK_ONE);
    phase = (uint32_t)(p % TICK_ONE);
    if (!asleep || !cyc_sleeps) {
        cyc += (uint32_t)cycles;
    }
}
static void look(void) { tick_look(phase, cyc); }
static void sleep_until(uint32_t cycles) { // as cpu_idle: look, sleep (SysTick ends it), look at the pending bit
    look();
    uint32_t left = TICK_ONE - phase, was = truth;
    run(cycles < left ? cycles : left + 12u, 1);
    tick_slept(phase, truth != was, cyc);
}
static void clock_to(uint32_t to) { // as clk_set: the millisecond that had begun is dropped
    look();
    mhz   = to;
    phase = tick_phase = 0;
    tick_cyc = cyc;
}
static void start(uint32_t ms, uint32_t c, uint32_t m) {
    mhz    = m;
    ms_now = truth = ms;
    cyc = tick_cyc = c;
    phase = tick_phase = 0;
}

static int  fails;
static void check(int ok, const char *what) {
    printf("%s %s\n", ok ? "ok  " : "FAIL", what);
    fails += !ok;
}

int main(void) {
    start(0, 0, 96);
    run(96000u * 23u + 500u, 0);
    look();
    check(ms_now == 23 && tick_phase == 500, "23 ms in one look");
    run(95499u, 0);
    look();
    check(ms_now == 23, "one cycle short of the next");
    run(1, 0);
    look();
    look();
    check(ms_now == 24, "that cycle, counted once");

    start(7, 0xFFFFFF00u, 96);
    run(96000u * 3u, 0);
    look();
    check(ms_now == 10, "the cycle counter wraps");
    start(0xFFFFFFFEu, 0, 48);
    run(48000u * 5u, 0);
    look();
    check(ms_now == 3, "the millisecond count wraps");
    start(0, 1000, 96);
    run(96000ull * 44000u, 0);
    look();
    check(ms_now == 44000, "44 s in one look");

    start(0, 0, 96);
    run(96000u * 7u + 90000u, 0);
    check(tick_now(cyc) == 7 && ms_now == 0, "an interrupt sees the time while the main loop is busy");
    look();
    check(tick_now(cyc) == 7 && ms_now == 7, "and the same after the look");

    start(0, 0, 96); // the phase was read just before SysTick went round, the pending bit just after
    run(95990u, 1);
    uint32_t before = phase;
    run(20u, 1);
    tick_slept(before, 1, cyc);
    run(40u, 0);
    look();
    check(ms_now == 1 && truth == 1, "round between the two reads after a sleep: counted once");

    for (cyc_sleeps = 0; cyc_sleeps < 2; cyc_sleeps++) {
        static const uint32_t clocks[] = {16, 48, 96};
        uint32_t              bad      = 0;
        srand(1);
        start(0xFFFF0000u, 0xF0000000u, 48);
        for (uint32_t i = 0; i < 2000000u; i++) {
            uint32_t r = ((uint32_t)rand() << 15) ^ (uint32_t)rand();
            if (r % 1000u == 0) {
                clock_to(clocks[(r >> 12) % 3u]);
            } else if (r % 3u == 0) {
                sleep_until((r >> 8) % (2u * TICK_ONE));
            } else {
                run(r % 97u == 0 ? (r >> 4) % (TICK_ONE * 300u) : (r >> 8) % 3000u, 0);
                if (r % 5u) {
                    look();
                }
            }
            look();
            bad += ms_now != truth;
        }
        check(!bad, cyc_sleeps ? "2 million looks, sleeps and clock changes, cycle counter stops in sleep" : "the same, cycle counter runs in sleep");
    }
    return fails != 0;
}
