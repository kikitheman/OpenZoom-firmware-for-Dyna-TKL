// Stub of the QMK pieces zd_matrix.c uses, backed by an RC model of the matrix (sim.c).
#pragma once
#include <stdint.h>
#include <stdbool.h>

typedef uint16_t matrix_row_t;
typedef int      pin_t;
#define MATRIX_ROWS 6
#define MATRIX_COLS 16
#define MATRIX_ROW_PINS {0, 1, 2, 3, 4, 5}
#define MATRIX_COL_PINS {100, 101, 102, 103, 104, 105, 106, 107, 108, 109, 110, 111, 112, 113, 114, 115}
#define ATOMIC_BLOCK_FORCEON for (int _once = 1; _once; _once = 0)

void sim_col_output_low(pin_t p);
void sim_col_input_pullup(pin_t p);
int  sim_read_row(pin_t p);
void sim_wait_ns(int ns);

#define gpio_set_pin_output(p) ((void)0)
#define gpio_write_pin_low(p) sim_col_output_low(p)
#define gpio_set_pin_input_high(p) sim_col_input_pullup(p)
#define gpio_read_pin(p) sim_read_row(p)
#define wait_us(us) sim_wait_ns((us) * 1000)
#define matrix_output_select_delay() sim_wait_ns(250)
