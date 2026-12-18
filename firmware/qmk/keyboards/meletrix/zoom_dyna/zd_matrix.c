// SPDX-License-Identifier: GPL-2.0-or-later
// Fast matrix scan for the 6 x 16 ROW2COL matrix (docs/latency.md, stage 1).
//
// QMK's reader waits MATRIX_IO_DELAY (30 us) after every one of the 16 columns: about 480 us of the
// ~590 us main-loop pass. The wait lets a row that a pressed key pulled low recover through its
// pull-up before the next column is read. This reader keeps that wait where it is needed and drops it
// elsewhere, and checks the one case the shortcut leaves open:
//
//   1. After a column in which a key is down, wait ZD_SCAN_PRESSED_US (default 30 = QMK's value). Without it
//      the next column would read the still-low row as a pressed key (a held key would ghost its neighbour
//      on every pass, or hide a neighbour's release).
//   2. After a column with no pressed key no row was pulled low, so no wait.
//   3. A column that was just unselected is only pulled up (input, pull-up), so it recovers slowly. A key in
//      that column pressed within a few us after its read pulls the row low through the still-low column and
//      shows as a press in the columns read next. Whenever a column's reading differs from the previous scan
//      it is therefore read again after a ZD_SCAN_CONFIRM_US settle (column held low), and the second reading
//      is used. A real press costs one extra column read of 30 us; an idle matrix costs nothing.
//
// ZD_FAST_SCAN 0 = QMK's reader (unchanged behaviour). Pin handling is the same as QMK's (push-pull low to
// select, input with pull-up to unselect), so the sleep code's restore of the columns stays valid.
#include "quantum.h"
#include "matrix.h"
#include "wait.h"
#include "atomic_util.h"
#include "zd_trace.h"

#ifndef ZD_FAST_SCAN
#    define ZD_FAST_SCAN 1
#endif
#ifndef ZD_SCAN_PRESSED_US
#    define ZD_SCAN_PRESSED_US 30
#endif
#ifndef ZD_SCAN_CONFIRM_US
#    define ZD_SCAN_CONFIRM_US 30
#endif

#ifndef MATRIX_INPUT_PRESSED_STATE
#    define MATRIX_INPUT_PRESSED_STATE 0 // QMK default: a pressed key pulls the row pin low
#endif

#if ZD_FAST_SCAN
extern matrix_row_t raw_matrix[MATRIX_ROWS]; // previous scan's raw state (quantum/matrix_common.c)

static const pin_t zd_row_pins[MATRIX_ROWS] = MATRIX_ROW_PINS;
static const pin_t zd_col_pins[MATRIX_COLS] = MATRIX_COL_PINS;

// ZD_FAST_PINS 1 (default): switch a column between the two modes by writing only the two GPIO fields that differ
// between them (docs/latency.md, "Faster column switching"). gpio_set_pin_output() / gpio_set_pin_input_high() go
// through ChibiOS' generic _pal_lld_setgroupmode(), which walks the pin mask bit by bit and rewrites six registers
// (OMODE, ODRVR, PULL, HDRV, CFGR, MUX) for one pin: about 125 instructions, twice per column, 32 calls per scan.
// For PAL_MODE_OUTPUT_PUSHPULL and PAL_MODE_INPUT_PULLUP the OMODE, ODRVR, HDRV and MUX fields are all 0 (checked
// below at compile time), and every path that sets up a column pin uses one of these two modes (QMK's matrix_init and
// the sleep code's restore both use gpio_set_pin_input_high), so those fields never change and only PULL and CFGR need
// writing. Written in the driver's order (PULL, then CFGR), so the pin passes through the same states as before.
// ZD_FAST_PINS 0 = QMK's gpio calls. Only on the AT32 GPIOv2 PAL driver; anything else (the PC test) uses the gpio calls.
#ifndef ZD_FAST_PINS
#    define ZD_FAST_PINS 1
#endif

#if ZD_FAST_PINS && defined(PAL_AT32_MODE_MASK) && defined(PAL_AT32_PULL_MASK)
_Static_assert(PAL_MODE_OUTPUT_PUSHPULL == PAL_AT32_MODE_OUTPUT, "output mode must differ from input-pullup only in CFGR and PULL");
_Static_assert(PAL_MODE_INPUT_PULLUP == (PAL_AT32_MODE_INPUT | PAL_AT32_PULL_PULLUP), "input-pullup must differ from output only in CFGR and PULL");

static inline void col_select(pin_t pin) {
    at32_gpio_t   *port = PAL_PORT(pin);
    const uint32_t sh   = PAL_PAD(pin) * 2U;
    const uint32_t m2   = 3U << sh;
    ATOMIC_BLOCK_FORCEON {
        port->PULL = port->PULL & ~m2;                                     // PAL_AT32_PULL_FLOATING
        port->CFGR = (port->CFGR & ~m2) | ((uint32_t)PAL_AT32_MODE_OUTPUT << sh); // push-pull output
        gpio_write_pin_low(pin);
    }
}

static inline void col_unselect(pin_t pin) {
    at32_gpio_t   *port = PAL_PORT(pin);
    const uint32_t sh   = PAL_PAD(pin) * 2U;
    const uint32_t m2   = 3U << sh;
    ATOMIC_BLOCK_FORCEON {
        port->PULL = (port->PULL & ~m2) | ((uint32_t)(PAL_AT32_PULL_PULLUP >> 5U) << sh); // pull-up
        port->CFGR = port->CFGR & ~m2;                                                    // input
    }
}
#else
static inline void col_select(pin_t pin) {
    ATOMIC_BLOCK_FORCEON {
        gpio_set_pin_output(pin);
        gpio_write_pin_low(pin);
    }
}

static inline void col_unselect(pin_t pin) {
    ATOMIC_BLOCK_FORCEON {
        gpio_set_pin_input_high(pin);
    }
}
#endif

// The three per-column row loops below are unrolled (the build uses -Os, which keeps them as loops with a variable
// shift: 55 to 70 instructions each). Unrolled, the row pins and bit positions become constants. Same reads, same order.
// Bit r set = row r reads low (key down in the selected column).
static inline uint8_t rows_down(void) {
    uint8_t down = 0;
#pragma GCC unroll 8
    for (uint8_t r = 0; r < MATRIX_ROWS; r++) {
        if (gpio_read_pin(zd_row_pins[r]) == MATRIX_INPUT_PRESSED_STATE) down |= 1U << r;
    }
    return down;
}

void matrix_read_rows_on_col(matrix_row_t current_matrix[], uint8_t current_col, matrix_row_t row_shifter) {
    const pin_t pin = zd_col_pins[current_col];

    // The same column in the previous scan, as bits r.
    uint8_t prev = 0;
#pragma GCC unroll 8
    for (uint8_t r = 0; r < MATRIX_ROWS; r++) {
        if (raw_matrix[r] & row_shifter) prev |= 1U << r;
    }

    col_select(pin);
    matrix_output_select_delay();
    uint8_t down = rows_down();
    col_unselect(pin);

    if (down != prev) {
        // Changed: possibly a real press or release, possibly a glitch from the previous column's
        // recovery. Confirm with a settled reading.
        col_select(pin);
        wait_us(ZD_SCAN_CONFIRM_US);
        uint8_t again = rows_down();
        col_unselect(pin);
        if (again == prev && zd_trace.scan_rejects != 0xFF) zd_trace.scan_rejects++;
        down = again;
    }
    if (down != 0) wait_us(ZD_SCAN_PRESSED_US);

#pragma GCC unroll 8
    for (uint8_t r = 0; r < MATRIX_ROWS; r++) {
        if (down & (1U << r))
            current_matrix[r] |= row_shifter;
        else
            current_matrix[r] &= ~row_shifter;
    }
}

// All columns low (a press of any key then pulls its row low), or back to the state between two scans. For zd_key_wait().
void zd_cols_all(bool low) {
    for (uint8_t c = 0; c < MATRIX_COLS; c++) {
        if (low)
            col_select(zd_col_pins[c]);
        else
            col_unselect(zd_col_pins[c]);
    }
}
#else
void zd_cols_all(bool low) {
    static const pin_t pins[MATRIX_COLS] = MATRIX_COL_PINS;
    for (uint8_t c = 0; c < MATRIX_COLS; c++) {
        if (low) {
            gpio_set_pin_output(pins[c]);
            gpio_write_pin_low(pins[c]);
        } else {
            gpio_set_pin_input_high(pins[c]);
        }
    }
}
#endif // ZD_FAST_SCAN
