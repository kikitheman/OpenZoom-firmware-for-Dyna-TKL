// Differential test: the firmware debounce (zd_debounce.c) must give the same output as the
// reference copy (reference_debounce.c, the version before the row fast path) for random input.
// Run from tests/debounce:
//   gcc -O1 -I. -I../../firmware/qmk/keyboards/meletrix/zoom_dyna -c reference_debounce.c -o ref.o \
//       -Ddebounce=ref_debounce -Ddebounce_init=ref_debounce_init -Dzd_debounce_set=ref_debounce_set
//   gcc -O1 -I. -I../../firmware/qmk/keyboards/meletrix/zoom_dyna test_equiv.c ref.o \
//       ../../firmware/qmk/keyboards/meletrix/zoom_dyna/zd_debounce.c -o equiv && ./equiv
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "debounce.h"
#include "timer.h"
#include "zd_tune.h"

// No key has a filter here: these tests are about the normal debounce.
#include "zd_health.h"
uint8_t zd_health_filter(uint8_t r, uint8_t c) { return (void)r, (void)c, 0; }
void    zd_health_edge(uint8_t r, uint8_t c, bool p, bool b, uint8_t l) { (void)r, (void)c, (void)p, (void)b, (void)l; }
void    zd_health_late(uint8_t r, uint8_t c, uint32_t ms) { (void)r, (void)c, (void)ms; }

bool ref_debounce(matrix_row_t raw[], matrix_row_t cooked[], bool changed);
void ref_debounce_init(void);
void ref_debounce_set(uint8_t mode, uint8_t ms);

fast_timer_t fake_now;

static uint32_t rng = 12345;
static uint32_t rnd(void) {
    rng ^= rng << 13;
    rng ^= rng >> 17;
    rng ^= rng << 5;
    return rng;
}

int main(void) {
    static const uint8_t mss[] = {0, 1, 2, 5, 8, 20, 255};
    unsigned long        steps = 0;
    for (int mode = ZD_DEBOUNCE_NONE; mode <= ZD_DEBOUNCE_DEFER; mode++) {
        for (unsigned m = 0; m < sizeof mss; m++) {
            for (int run = 0; run < 200; run++) {
                matrix_row_t raw[MATRIX_ROWS] = {0}, a[MATRIX_ROWS] = {0}, b[MATRIX_ROWS] = {0};
                fake_now = rnd();
                zd_debounce_set(mode, mss[m]);
                ref_debounce_set(mode, mss[m]);
                debounce_init();
                ref_debounce_init();
                for (int i = 0; i < 3000; i++) {
                    // Time steps: mostly 0 (several scans per ms), sometimes 1..3 ms, rarely long gaps.
                    uint32_t t = rnd() % 100;
                    fake_now += t < 70 ? 0 : t < 97 ? 1 + t % 3 : rnd() % 400;
                    // Input: mostly stable, sometimes one key flips (press, release, bounce), rarely noise.
                    uint32_t k = rnd() % 100;
                    if (k < 8) {
                        raw[rnd() % MATRIX_ROWS] ^= (matrix_row_t)(1u << (rnd() % MATRIX_COLS));
                    } else if (k < 9) {
                        raw[rnd() % MATRIX_ROWS] = (matrix_row_t)rnd();
                    }
                    bool changed = rnd() & 1;
                    bool ra      = debounce(raw, a, changed);
                    bool rb      = ref_debounce(raw, b, changed);
                    steps++;
                    if (ra != rb || memcmp(a, b, sizeof a) != 0) {
                        printf("MISMATCH mode %d ms %u run %d step %d\n", mode, mss[m], run, i);
                        return 1;
                    }
                }
            }
        }
    }
    printf("debounce equivalence passed (%lu steps)\n", steps);
    return 0;
}
