// Stand-in for QMK, only what matrix.c and he_usb.c use.
#pragma once
#include <stdbool.h>
#include <stdint.h>
typedef int pin_t;
typedef uint32_t matrix_row_t;
#define NO_PIN -1
enum { B0 = 16, B1 = 17, C0 = 32, C6 = 38, C7 = 39, C8 = 40, C9 = 41, C11 = 43 };
enum { PAL_MODE_INPUT_ANALOG, PAL_MODE_INPUT_PULLUP };
enum { ADC_STS_OCCE = 2, ADC_CTRL2_ADCEN = 1, ADC_CTRL2_RPEN = 2, ADC_CTRL2_ADCAL = 4, ADC_CTRL2_ADCALINIT = 8 };
typedef struct { volatile uint32_t STS, CTRL1, CTRL2, SPT1, OSQ1, OSQ3, ODT; } ADC_TypeDef;
typedef struct { volatile uint32_t CCTRL; } ADC_Common_TypeDef;
extern ADC_Common_TypeDef adc_common;
ADC_TypeDef *adc_access(void);
#define ADC1 adc_access()
#define ADC_COMMON (&adc_common)
#define crmEnableADC1(x) (void)0
#define chSysLock() (void)0
#define chSysUnlock() (void)0
void wait_us(unsigned), wait_ms(unsigned), gpio_write_pin(int, int), palSetLineMode(int, int);
int  gpio_read_pin(int);
#define gpio_write_pin_high(p) gpio_write_pin(p, 1)
#define gpio_write_pin_low(p) gpio_write_pin(p, 0)
#define gpio_set_pin_output(p) (void)(p)
#define WS2812_LED_COUNT 4
#define WS2812_TRST_US 280
#define WS2812_TIMING 1250
#define WS2812_PWM_DMA_STREAM 0
unsigned light_count(void);
void     light_enable(int), light_size(unsigned);
#define dmaStreamGetTransactionSize(s) light_count()
#define dmaStreamSetTransactionSize(s, n) light_size(n)
#define dmaStreamEnable(s) light_enable(1)
#define dmaStreamDisable(s) light_enable(0)
void matrix_init_custom(void);
bool matrix_scan_custom(matrix_row_t *);
