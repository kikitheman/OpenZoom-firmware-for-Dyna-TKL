// Host stub for QMK's timer.h
#include <stdint.h>
typedef uint32_t fast_timer_t;
extern fast_timer_t fake_now;
#define timer_read_fast() fake_now
#define TIMER_DIFF_FAST(a, b) ((a) - (b))
