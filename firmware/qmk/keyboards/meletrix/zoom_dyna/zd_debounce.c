// SPDX-License-Identifier: GPL-2.0-or-later
// Per-key debounce whose mode and time can change at run time.
//   none:  raw state passes straight through
//   eager: report a change at once, then ignore that key for `ms`
//   defer: report a change once it has held for `ms`
#include <string.h>
#include "debounce.h"
#include "timer.h"
#include "zd_tune.h"
#include "zd_health.h"

// Default eager (docs/latency.md): a press or release is reported on the first scan that sees it, then that
// key ignores further changes for debounce_ms. Deferred mode (report only after the change held for debounce_ms)
// adds debounce_ms to every press and release.
//
// A key whose contact was caught breaking (zd_health.c) has a filter: its press is still reported at once, but its release only
// after the contact stayed open for that many ms, so a short break no longer ends the press. Not in mode none.
static uint8_t      debounce_mode = ZD_DEBOUNCE_EAGER;
static uint8_t      debounce_ms   = 5;
static uint8_t      counters[MATRIX_ROWS][MATRIX_COLS];
static fast_timer_t last_time;

void zd_debounce_set(uint8_t mode, uint8_t ms) {
    debounce_mode = mode;
    debounce_ms   = ms;
    memset(counters, 0, sizeof(counters));
}

void debounce_init(void) {
    last_time = timer_read_fast();
}

static bool row_counters_zero(uint8_t r) {
    uint8_t any = 0;
    for (uint8_t c = 0; c < MATRIX_COLS; c++) any |= counters[r][c];
    return any == 0;
}

bool debounce(matrix_row_t raw[], matrix_row_t cooked[], bool changed) {
    fast_timer_t now     = timer_read_fast();
    fast_timer_t elapsed = TIMER_DIFF_FAST(now, last_time);
    bool         result  = false;
    (void)changed;
    last_time = now;

    for (uint8_t r = 0; r < MATRIX_ROWS; r++) {
        // Fast paths for a row where raw and cooked agree (nearly every row on nearly every scan).
        // They give exactly the result of the per-key loop below (checked on the PC, tests/debounce).
        if (raw[r] == cooked[r]) {
            if (debounce_mode == ZD_DEBOUNCE_NONE || debounce_ms == 0) continue; // nothing to apply
            if (debounce_mode == ZD_DEBOUNCE_EAGER) {
                if (elapsed == 0 || row_counters_zero(r)) continue; // no counter would change
            } else {
                memset(counters[r], 0, sizeof(counters[r])); // defer: a key that agrees restarts its wait
                continue;
            }
        }
        for (uint8_t c = 0; c < MATRIX_COLS; c++) {
            matrix_row_t bit     = (matrix_row_t)1 << c;
            bool         differs = (raw[r] ^ cooked[r]) & bit;
            uint8_t     *left    = &counters[r][c];
            bool         apply   = false;
            const bool   off     = debounce_mode == ZD_DEBOUNCE_NONE || debounce_ms == 0;
            uint8_t      filter  = off || !(cooked[r] & bit) ? 0 : zd_health_filter(r, c); // of a key that is down
            uint8_t      wait    = filter > debounce_ms ? filter : debounce_ms;

            if (filter && debounce_mode == ZD_DEBOUNCE_EAGER) { // *left = what the release still has to last, `wait` = the contact is closed
                if (!differs) {
                    if (*left < wait) zd_health_late(r, c, wait - *left);
                    *left = wait;
                } else if (*left >= wait) {
                    *left = wait - 1;
                } else if (*left > elapsed) {
                    *left -= elapsed;
                } else {
                    *left = debounce_ms; // the release bounces too: no new press before it is over
                    apply = true;
                }
            } else if (off) {
                apply = differs;
            } else if (debounce_mode == ZD_DEBOUNCE_EAGER) {
                *left = *left > elapsed ? *left - elapsed : 0;
                if (differs && *left == 0) {
                    uint8_t f = cooked[r] & bit ? 0 : zd_health_filter(r, c); // going down: the filter holds from the first touch on
                    apply     = true;
                    *left     = f > debounce_ms ? f : debounce_ms;
                } else if (differs) {
                    zd_health_late(r, c, debounce_ms - *left);
                }
            } else if (!differs) {
                *left = 0;
            } else if (*left == 0) {
                *left = wait;
            } else if (*left > elapsed) {
                *left -= elapsed;
            } else {
                *left = 0;
                apply = true;
            }

            if (apply) {
                cooked[r] ^= bit;
                result = true;
                zd_health_edge(r, c, cooked[r] & bit, !off, filter ? wait : 0); // a filtered release is reported that late
            }
        }
    }
    return result;
}
