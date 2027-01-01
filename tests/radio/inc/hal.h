#pragma once
#include <stdint.h>
#include <stddef.h>
typedef struct { uint16_t CTRL1, CTRL2, CTRL3; } usart_t;
typedef struct { usart_t *usart; } SerialDriver;
typedef struct { uint32_t speed; } SerialConfig;
extern SerialDriver SD2;
size_t fake_write(const uint8_t *p, size_t n);
size_t fake_read(uint8_t *p, size_t n);
#define sdWriteTimeout(d, p, n, t) fake_write((p), (n))
#define sdReadTimeout(d, p, n, t) fake_read((p), (n))
#define TIME_MS2I(x) (x)
#define TIME_IMMEDIATE 0
#define sdStart(d, c) ((void)(c))
#define palSetPadMode(a, b, c) ((void)0)
#define PAL_MODE_MUX(x) 0
#define PAL_AT32_PULL_PULLUP 0
#define USART_CTRL2_BFIEN 0
#define USART_CTRL3_ERRIEN 0
#define USART_CTRL1_PERRIEN 0
#define __get_PRIMASK() 0u
#define __disable_irq() ((void)0)
#define __set_PRIMASK(x) ((void)(x))
#define gpio_write_pin_high(p) ((void)0)
#define gpio_write_pin_low(p) ((void)0)
#define gpio_set_pin_output(p) ((void)0)
uint32_t timer_read32(void);
#define timer_elapsed32(t) (timer_read32() - (t))
void wait_us(unsigned us);
