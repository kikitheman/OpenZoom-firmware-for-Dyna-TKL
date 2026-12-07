// Host stub for QMK's debounce.h
#include <stdint.h>
#include <stdbool.h>
#define MATRIX_ROWS 6
#define MATRIX_COLS 16
typedef uint16_t matrix_row_t;
bool debounce(matrix_row_t raw[], matrix_row_t cooked[], bool changed);
void debounce_init(void);
