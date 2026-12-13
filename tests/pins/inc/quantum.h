// SPDX-License-Identifier: GPL-2.0-or-later
// Host mock: AT32 GPIOv2 register block and PAL macros, enough to compile zd_matrix.c's fast pin path.
#pragma once
#include <stdint.h>
#include <stdbool.h>

typedef uint16_t matrix_row_t;
typedef uint32_t pin_t;

typedef struct {
    volatile uint32_t CFGR, OMODE, ODRVR, PULL, IDT, ODT;
    union {
        volatile uint32_t W;
        struct {
            volatile uint16_t set, clear;
        } H;
    } SCR;
    volatile uint32_t WPR, MUXL, MUXH, CLR, TOGR, rsv[3], HDRV;
} at32_gpio_t;
typedef at32_gpio_t *ioportid_t;
typedef uint32_t     ioportmask_t;
typedef uint32_t     iomode_t;

extern at32_gpio_t fake_ports[8];
#define PAL_PORT(line) (&fake_ports[(line) >> 4])
#define PAL_PAD(line) ((uint32_t)(line) & 15U)

#define PAL_AT32_MODE_MASK (3U << 0U)
#define PAL_AT32_MODE_INPUT (0U << 0U)
#define PAL_AT32_MODE_OUTPUT (1U << 0U)
#define PAL_AT32_MODE_MUX (2U << 0U)
#define PAL_AT32_OMODE_MASK (1U << 2U)
#define PAL_AT32_OMODE_PUSHPULL (0U << 2U)
#define PAL_AT32_ODRVR_MASK (3U << 3U)
#define PAL_AT32_PULL_MASK (3U << 5U)
#define PAL_AT32_PULL_PULLUP (1U << 5U)
#define PAL_AT32_MUX_MASK (15U << 7U)
#define PAL_AT32_HDRV_MASK (1U << 11U)
#define PAL_MODE_INPUT_PULLUP (PAL_AT32_MODE_INPUT | PAL_AT32_PULL_PULLUP)
#define PAL_MODE_OUTPUT_PUSHPULL (PAL_AT32_MODE_OUTPUT | PAL_AT32_OMODE_PUSHPULL)

// Port index * 16 + pad; same pads as keyboard.json (C=2, B=1, F=5, A=0, D=3)
#define MATRIX_ROWS 6
#define MATRIX_COLS 16
#define P(port, pad) ((port) * 16 + (pad))
#define MATRIX_ROW_PINS {P(1, 12), P(3, 2), P(1, 1), P(1, 0), P(2, 5), P(2, 4)}
#define MATRIX_COL_PINS {P(2, 3), P(2, 2), P(2, 1), P(2, 0), P(2, 13), P(1, 7), P(1, 3), P(2, 12), P(2, 11), P(5, 7), P(5, 6), P(0, 8), P(2, 9), P(2, 8), P(2, 7), P(2, 6)}

#define ATOMIC_BLOCK_FORCEON for (int _once = 1; _once; _once = 0)
void ref_setgroupmode(ioportid_t port, ioportmask_t mask, iomode_t mode);
#define gpio_set_pin_output(p) ref_setgroupmode(PAL_PORT(p), 1U << PAL_PAD(p), PAL_MODE_OUTPUT_PUSHPULL)
#define gpio_set_pin_input_high(p) ref_setgroupmode(PAL_PORT(p), 1U << PAL_PAD(p), PAL_MODE_INPUT_PULLUP)
#define gpio_write_pin_low(p) (PAL_PORT(p)->SCR.H.clear = (uint16_t)(1U << PAL_PAD(p)))
#define gpio_read_pin(p) ((PAL_PORT(p)->IDT >> PAL_PAD(p)) & 1U)
#define wait_us(us) ((void)0)
#define matrix_output_select_delay() ((void)0)
