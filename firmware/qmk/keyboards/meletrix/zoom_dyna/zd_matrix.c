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

// Bit r set = row r reads low (key down in the selected column).
static inline uint8_t rows_down(void) {
    uint8_t down = 0;
    for (uint8_t r = 0; r < MATRIX_ROWS; r++) {
        if (gpio_read_pin(zd_row_pins[r]) == MATRIX_INPUT_PRESSED_STATE) down |= 1U << r;
    }
    return down;
}

void matrix_read_rows_on_col(matrix_row_t current_matrix[], uint8_t current_col, matrix_row_t row_shifter) {
    const pin_t pin = zd_col_pins[current_col];

    // The same column in the previous scan, as bits r.
    uint8_t prev = 0;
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

    for (uint8_t r = 0; r < MATRIX_ROWS; r++) {
        if (down & (1U << r))
            current_matrix[r] |= row_shifter;
        else
            current_matrix[r] &= ~row_shifter;
    }
}
#endif // ZD_FAST_SCAN
