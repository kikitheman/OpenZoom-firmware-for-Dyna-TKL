// SPDX-License-Identifier: GPL-2.0-or-later
// Per-key debounce whose mode and time can change at run time.
//   none:  raw state passes straight through
//   eager: report a change at once, then ignore that key for `ms`
//   defer: report a change once it has held for `ms`
#include <string.h>
#include "debounce.h"
#include "timer.h"
#include "zd_tune.h"

// Default eager (docs/latency.md): a press or release is reported on the first scan that sees it, then that
// key ignores further changes for debounce_ms. Deferred mode (report only after the change held for debounce_ms)
// adds debounce_ms to every press and release.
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

            if (debounce_mode == ZD_DEBOUNCE_NONE || debounce_ms == 0) {
                apply = differs;
            } else if (debounce_mode == ZD_DEBOUNCE_EAGER) {
                *left = *left > elapsed ? *left - elapsed : 0;
                if (differs && *left == 0) {
                    apply = true;
                    *left = debounce_ms;
                }
            } else if (!differs) {
                *left = 0;
            } else if (*left == 0) {
                *left = debounce_ms;
            } else if (*left > elapsed) {
                *left -= elapsed;
            } else {
                *left = 0;
                apply = true;
            }

            if (apply) {
                cooked[r] ^= bit;
                result = true;
            }
        }
    }
    return result;
}
