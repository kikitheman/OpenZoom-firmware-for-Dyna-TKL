// SPDX-License-Identifier: GPL-3.0-or-later
// The screen's millisecond clock, shared by screen.c and its host test (test/tick_host.c).
//
// SysTick runs round once a millisecond and never stops, but it does not say how often it went round since the last look. The CPU's cycle counter
// does (up to 44 seconds back at 96 MHz), but it may stop while the core sleeps. So: SysTick gives the exact place inside the millisecond, the cycle
// counter only how many whole ones passed. Nothing is lost while a long piece is drawn or the flash is written, and small errors do not add up.
// A sleep is ended by SysTick itself, so at most one millisecond passes in it: the pending bit tells (tick_slept).
//
// Before including, define TICK_ONE: CPU cycles in a millisecond at the clock in use. The caller reads both counters together (interrupts off).
#pragma once
#include <stdint.h>

static uint32_t ms_now;               // milliseconds since the start
static uint32_t tick_cyc, tick_phase; // both counters at the last look (phase: cycles into the millisecond, 0 to TICK_ONE - 1)

static void tick_look(uint32_t phase, uint32_t cyc) {
    uint32_t one = TICK_ONE;
    ms_now += (cyc - tick_cyc + tick_phase + one / 2u - phase) / one; // rounded: the two reads need not be of the very same moment
    tick_phase = phase;
    tick_cyc   = cyc;
}

static inline void tick_slept(uint32_t phase, uint32_t wrapped, uint32_t cyc) { // after a sleep that began right after a look
    ms_now += wrapped && phase < TICK_ONE / 2u; // else it went round just after phase was read: the next look counts it
    tick_phase = phase;
    tick_cyc   = cyc;
}

static inline uint32_t tick_now(uint32_t cyc) { // the time by the cycle counter, for interrupts: ms_now is only as new as the last look
    return ms_now + (cyc - tick_cyc + tick_phase) / TICK_ONE;
}
