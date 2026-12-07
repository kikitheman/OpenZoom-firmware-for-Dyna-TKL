// Run: gcc -I. -I../../firmware/qmk/keyboards/meletrix/zoom_dyna test_debounce.c ../../firmware/qmk/keyboards/meletrix/zoom_dyna/zd_debounce.c -o t && ./t
#include <assert.h>
#include <stdio.h>
#include "debounce.h"
#include "timer.h"
#include "zd_tune.h"

fast_timer_t        fake_now;
static matrix_row_t raw[MATRIX_ROWS], out[MATRIX_ROWS];

static int step(int ms, int pressed) {
    fake_now += ms;
    raw[2] = pressed ? 0x8000 : 0;
    debounce(raw, out, true);
    return out[2] != 0;
}

static void reset(int mode, int ms) {
    raw[2] = out[2] = 0;
    zd_debounce_set(mode, ms);
    debounce_init();
}

int main(void) {
    reset(ZD_DEBOUNCE_NONE, 20);
    assert(step(1, 1) == 1 && step(1, 0) == 0);

    reset(ZD_DEBOUNCE_EAGER, 20);
    assert(step(1, 1) == 1);  // at once
    assert(step(1, 0) == 1);  // bounce ignored
    assert(step(18, 0) == 1); // 19 ms after the press
    assert(step(1, 0) == 0);  // 20 ms

    reset(ZD_DEBOUNCE_DEFER, 20);
    assert(step(1, 1) == 0);
    assert(step(19, 1) == 0);
    assert(step(1, 1) == 1); // held 20 ms
    assert(step(1, 0) == 1);
    assert(step(5, 1) == 1); // bounce restarts the wait
    assert(step(1, 0) == 1);
    assert(step(19, 0) == 1);
    assert(step(1, 0) == 0);

    reset(ZD_DEBOUNCE_DEFER, 200);
    assert(step(1, 1) == 0 && step(1000, 1) == 1); // long gap does not wrap
    puts("debounce tests passed");
    return 0;
}
