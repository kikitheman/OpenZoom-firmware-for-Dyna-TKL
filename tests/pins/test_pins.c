// SPDX-License-Identifier: GPL-2.0-or-later
// Host check (docs/latency.md, "Faster column switching"): zd_matrix.c's fast col_select / col_unselect (ZD_FAST_PINS)
// leave every GPIO register exactly as ChibiOS' _pal_lld_setgroupmode + palClearLine do, for random register contents,
// given the invariant that OMODE/ODRVR/HDRV/MUX of the column pin are 0 (both column modes set them to 0).
// The reference is the real driver function, taken from the pinned QMK tree at build time (not copied into this repo).
// Build and run from tests/pins (QMK MSYS or any gcc), QMK = the QMK tree used for the firmware build:
//   sed -n '/^void _pal_lld_setgroupmode/,/^}/p' $QMK/lib/chibios-contrib/os/hal/ports/AT32/LLD/GPIOv2/hal_pal_lld.c > setgroupmode.inc
//   gcc -O1 -Iinc -I. -I../../firmware/qmk/keyboards/meletrix/zoom_dyna test_pins.c -o test_pins && ./test_pins
// Expected: "640000 checks, 0 mismatches". A deliberately broken col_select (PULL not cleared) gives ~225000 mismatches.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "quantum.h"
#include "zd_trace.h"

at32_gpio_t  fake_ports[8];
zd_trace_t   zd_trace;
matrix_row_t raw_matrix[MATRIX_ROWS];

#define _pal_lld_setgroupmode ref_setgroupmode
#include "setgroupmode.inc"

#include "zd_matrix.c"

static uint32_t rnd(void) {
    return ((uint32_t)rand() << 16) ^ (uint32_t)rand();
}

static void randomise(at32_gpio_t *p, uint32_t pad) {
    memset(p, 0, sizeof *p);
    p->CFGR  = rnd();
    p->OMODE = rnd() & 0xFFFF & ~(1U << pad);
    p->ODRVR = rnd() & ~(3U << (pad * 2));
    p->PULL  = rnd();
    p->ODT   = rnd() & 0xFFFF;
    p->MUXL  = rnd();
    p->MUXH  = rnd();
    if (pad < 8) p->MUXL &= ~(15U << (pad * 4));
    else p->MUXH &= ~(15U << ((pad - 8) * 4));
    p->HDRV = rnd() & 0xFFFF & ~(1U << pad);
}

int main(void) {
    int fails = 0, checks = 0;
    for (int trial = 0; trial < 20000; trial++) {
        for (uint8_t c = 0; c < MATRIX_COLS; c++) {
            pin_t       pin  = zd_col_pins[c];
            at32_gpio_t *port = PAL_PORT(pin);
            for (int sel = 0; sel < 2; sel++) {
                randomise(port, PAL_PAD(pin));
                at32_gpio_t start = *port, fast, ref;
                if (sel) col_select(pin); else col_unselect(pin);
                fast  = *port;
                *port = start;
                if (sel) {
                    gpio_set_pin_output(pin);
                    gpio_write_pin_low(pin);
                } else {
                    gpio_set_pin_input_high(pin);
                }
                ref = *port;
                checks++;
                if (memcmp(&fast, &ref, sizeof fast) != 0) {
                    if (fails++ < 5) printf("mismatch col %u %s\n", c, sel ? "select" : "unselect");
                }
            }
        }
    }
    printf("%d checks, %d mismatches\n", checks, fails);
    return fails != 0;
}
