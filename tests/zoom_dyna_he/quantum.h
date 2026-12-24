// Stand-in for QMK, only what matrix.c uses.
#pragma once
#include <stdbool.h>
#include <stdint.h>
typedef int pin_t;
typedef uint16_t matrix_row_t;
#define MATRIX_ROWS 6
enum { A0, A1, A5 = 5, A6, A8 = 8, F6 = 86, B0 = 16, B1, B2, B5 = 21, B9 = 25, B10, B12 = 28, B13, C0 = 32, C1, C2, C3, C4, C5, C6, C7, C8, C9, C11 = 43 };
enum { PAL_MODE_INPUT_ANALOG };
enum { ADC_STS_OCCE = 2, ADC_CTRL2_ADCEN = 1, ADC_CTRL2_ADCAL = 4, ADC_CTRL2_ADCALINIT = 8 };
typedef struct { volatile uint32_t STS, CTRL1, CTRL2, SPT1, SPT2, OSQ1, OSQ3, ODT; } ADC_TypeDef;
typedef struct { volatile uint32_t CCTRL; } ADC_Common_TypeDef;
extern ADC_Common_TypeDef adc_common;
ADC_TypeDef *adc_access(void);
#define ADC1 adc_access()
#define ADC_COMMON (&adc_common)
#define crmEnableADC1(x) (void)0
void wait_us(unsigned), wait_ms(unsigned), gpio_write_pin(int, int), palSetLineMode(int, int);
#define gpio_write_pin_high(p) gpio_write_pin(p, 1)
#define gpio_write_pin_low(p) gpio_write_pin(p, 0)
#define gpio_set_pin_output(p) (void)(p)
#define gpio_set_pin_input_high(p) (void)(p)
int gpio_read_pin(int);
void rgb_matrix_set_suspend_state(bool);
uint16_t timer_read(void), timer_elapsed(uint16_t);
void matrix_init_custom(void);
bool matrix_scan_custom(matrix_row_t *);
void keyboard_pre_init_kb(void), keyboard_post_init_kb(void), housekeeping_task_kb(void), suspend_power_down_kb(void), suspend_wakeup_init_kb(void);
static inline void keyboard_pre_init_user(void) {}
static inline void keyboard_post_init_user(void) {}
static inline void housekeeping_task_user(void) {}
static inline void suspend_power_down_user(void) {}
static inline void suspend_wakeup_init_user(void) {}
